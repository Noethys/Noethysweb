# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django import forms
from django.forms import ModelForm
from django.utils.functional import cached_property
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Hidden, HTML, Div, Fieldset
from crispy_forms.bootstrap import Field
from core.forms.base import FormulaireBase
from core.utils import utils_dates
from core.utils.utils_commandes import Commandes
from core.models import PortailPeriode, ModeleEmail, CategorieCompteInternet, Unite
from core.widgets import DateHeureWidget, DateRangePickerWidget
from core.forms.select2 import Select2MultipleWidget


class Widget_periode(DateRangePickerWidget):
    """ Sélecteur de période sans les périodes prédéfinies (aujourd'hui, l'année dernière...), inutiles pour des dates à réserver """
    def get_context(self, name, value, attrs=None):
        return super(Widget_periode, self).get_context(name, value, dict(attrs or {}, afficher_periodes_predefinies=False))


def Blocs_ouverture_fermeture(label, *champs, css_id=None):
    """ Affiche l'ouverture et la fermeture dans deux blocs côte à côte, avec un label commun à gauche """
    return Div(
        HTML("""<div class="col-md-2 col-form-label pr-label-groupe" id="%s_label" aria-hidden="true">%s</div>""" % (css_id, label)),
        Div(
            Div(*[Field(champ, template="parametrage/widgets/champ_ouverture_fermeture.html") for champ in champs], css_class="row gx-2"),
            css_class="col-md-10",
        ),
        css_class="form-group row", id=css_id,
    )


class Formulaire(FormulaireBase, ModelForm):
    introduction = forms.CharField(label="Introduction", widget=forms.Textarea(attrs={'rows': 2}), required=False, help_text="Facultatif. Texte mis en évidence au-dessus du planning des réservations. Exemple : Annulation possible jusqu'à 48h avant.")
    periode = forms.CharField(label="Dates", required=True, widget=Widget_periode())
    affichage_date_debut = forms.DateTimeField(label="Ouverture", required=False, widget=DateHeureWidget(attrs={"heure_defaut": "08:00"}), error_messages={"invalid": "Saisissez une date et une heure valides"})
    affichage_date_fin = forms.DateTimeField(label="Fermeture", required=False, widget=DateHeureWidget(attrs={"heure_defaut": "23:59"}), error_messages={"invalid": "Saisissez une date et une heure valides"})
    modele = forms.ModelChoiceField(label="Modèle d'Email", queryset=ModeleEmail.objects.filter(categorie="portail_demande_reservation"), required=False, help_text="Laissez vide si vous souhaitez que le modèle par défaut soit automatiquement sélectionné.")
    mode_consultation_choix = forms.ChoiceField(label="Consultation seule", choices=[("NON", "Désactivé"), ("OUI", "Activé"), ("DATE", "Activé à partir d'une date donnée")], initial="NON", required=False, help_text="Les familles voient leurs réservations sans pouvoir les modifier.")
    mode_consultation_date = forms.DateTimeField(label="Date d'activation*", required=False, widget=DateHeureWidget(attrs={"heure_defaut": "00:00"}), error_messages={"invalid": "Saisissez une date et une heure valides"}, help_text="Date à partir de laquelle les réservations ne seront plus modifiables par les familles.")
    categories = forms.ModelMultipleChoiceField(label="Catégories*", widget=Select2MultipleWidget(),
                                                queryset=CategorieCompteInternet.objects.all().order_by("nom"), required=False,
                                                help_text="Sélectionnez une ou plusieurs catégories de compte internet.")
    unites = forms.ModelMultipleChoiceField(label="Unités affichées", widget=Select2MultipleWidget(), queryset=Unite.objects.none(), required=False, help_text="Laissez vide pour afficher toutes les unités de consommation.")

    class Meta:
        model = PortailPeriode
        exclude = ["date_debut", "date_fin"]
        labels = {
            "type_date": "Jours proposés",
            "types_categories": "Comptes internet",
            "types_villes": "Villes",
            "villes": "Liste des villes*",
        }
        help_texts = {
            "nom": "Nom affiché aux familles. Exemples : Décembre 2026, Vacances d'été 2027, 1er trimestre 2027.",
            "villes": "Séparez les noms de villes par des virgules.",
        }

    def __init__(self, *args, **kwargs):
        idactivite = kwargs.pop("idactivite")
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = 'activites_portail_periodes_form'
        self.helper.form_method = 'post'

        self.helper.form_class = 'form-horizontal'
        self.helper.label_class = 'col-md-2'
        self.helper.field_class = 'col-md-10'

        # Dates réservables
        if self.instance.pk:
            self.fields["periode"].initial = "%s;%s" % (self.instance.date_debut, self.instance.date_fin)

        # Unités
        self.fields["unites"].queryset = Unite.objects.filter(activite_id=idactivite)

        # Mode consultation
        if self.instance.pk and self.instance.mode_consultation:
            self.fields["mode_consultation_choix"].initial = "DATE" if self.instance.mode_consultation_date else "OUI"

        # Affichage
        self.helper.layout = Layout(
            Commandes(annuler_url="{{ view.get_success_url }}"),
            Hidden('activite', value=idactivite),
            HTML("""<div class="co-app pr-resume" id="pr_resume" hidden></div>"""),
            Fieldset("Généralités",
                Field("nom"),
                Field("introduction"),
            ),
            Fieldset("Dates réservables",
                Field("periode"),
                Field("type_date"),
            ),
            Fieldset("Visibilité sur le portail",
                Field("affichage"),
                Blocs_ouverture_fermeture("Dates*", "affichage_date_debut", "affichage_date_fin", css_id="bloc_affichage"),
                Field("mode_consultation_choix"),
                Field("mode_consultation_date"),
            ),
            # Fieldset("Email de réponse",
            #     Field("modele"),
            # ),
            Fieldset("Familles et unités concernées",
                Field("types_categories"),
                Field("categories"),
                Field("types_villes"),
                Field("villes"),
                Field("unites"),
            ),
            Fieldset("Préfacturation",
                Field("prefacturation"),
            ),
            HTML(EXTRA_SCRIPT),
        )

    @cached_property
    def changed_data(self):
        """ Remplace la période par ses deux dates pour conserver leur détail dans l'historique """
        champs = []
        for champ in super(Formulaire, self).changed_data:
            champs.extend(["date_debut", "date_fin"] if champ == "periode" else [champ])
        return champs

    def clean_periode(self):
        """ Enregistre les deux dates de la période dans l'instance """
        try:
            date_debut, date_fin = utils_dates.ConvertDateRangePicker(self.cleaned_data["periode"])
        except (ValueError, IndexError):
            date_debut, date_fin = None, None
        if not date_debut or not date_fin:
            raise forms.ValidationError("Vous devez sélectionner une date de début et une date de fin valides")
        if date_debut > date_fin:
            raise forms.ValidationError("La date de fin doit être supérieure à la date de début")
        self.instance.date_debut, self.instance.date_fin = date_debut, date_fin
        return self.cleaned_data["periode"]

    def clean(self):
        if self.has_error("periode"):
            return

        # Affichage
        if self.cleaned_data["affichage"] == "PERIODE":
            if self.has_error("affichage_date_debut") or self.has_error("affichage_date_fin"):
                return
            if not self.cleaned_data["affichage_date_debut"]:
                self.add_error('affichage_date_debut', "Vous devez sélectionner une date de début d'affichage")
                return
            if not self.cleaned_data["affichage_date_fin"]:
                self.add_error('affichage_date_fin', "Vous devez sélectionner une date de fin d'affichage")
                return
            if self.cleaned_data["affichage_date_debut"] > self.cleaned_data["affichage_date_fin"] :
                self.add_error('affichage_date_fin', "La date de fin d'affichage doit être supérieure à la date de début")
                return
        else:
            # Dates non utilisées : une saisie invalide dans le bloc masqué ne doit pas bloquer l'enregistrement
            for champ in ("affichage_date_debut", "affichage_date_fin"):
                self.errors.pop(champ, None)
                self.cleaned_data[champ] = None

        # Catégories
        if self.cleaned_data["types_categories"] == "SELECTION":
            if not self.cleaned_data["categories"]:
                self.add_error('categories', "Vous devez sélectionner au moins une catégorie")
                return

        # Villes
        if self.cleaned_data["types_villes"] in ("SELECTION", "SELECTION_INVERSE"):
            if not self.cleaned_data["villes"]:
                self.add_error('villes', "Vous devez saisir au moins une ville")
                return

        # Mode consultation
        if self.cleaned_data["mode_consultation_choix"] == "DATE":
            if self.has_error("mode_consultation_date"):
                return
            if not self.cleaned_data["mode_consultation_date"]:
                self.add_error("mode_consultation_date", "Vous devez saisir une date d'activation valide")
                return
            if self.cleaned_data["mode_consultation_date"].date() < datetime.date(2020, 1, 1):
                self.add_error("mode_consultation_date", "La date d'activation du mode consultation semble erronée")
                return
        else:
            self.errors.pop("mode_consultation_date", None)
            self.cleaned_data["mode_consultation_date"] = None
        self.cleaned_data["mode_consultation"] = self.cleaned_data["mode_consultation_choix"] in ("OUI", "DATE")

        return self.cleaned_data


EXTRA_SCRIPT = """
<script nonce='{% csp_nonce %}'>

// validite_type
function On_change_affichage() {
    $('#bloc_affichage').hide();
    if($(this).val() == 'PERIODE') {
        $('#bloc_affichage').show();
    }
}
$(document).ready(function() {
    $('#id_affichage').change(On_change_affichage);
    On_change_affichage.call($('#id_affichage').get(0));
});

// types_categories
function On_change_types_categories() {
    $('#div_id_categories').hide();
    if($(this).val() == 'SELECTION') {
        $('#div_id_categories').show();
    }
}
$(document).ready(function() {
    $('#id_types_categories').change(On_change_types_categories);
    On_change_types_categories.call($('#id_types_categories').get(0));
});

// types_villes
function On_change_types_villes() {
    $('#div_id_villes').hide();
    if ($(this).val() == 'SELECTION') {
        $('#div_id_villes').show();
    }
    if ($(this).val() == 'SELECTION_INVERSE') {
        $('#div_id_villes').show();
    }
}
$(document).ready(function() {
    $('#id_types_villes').change(On_change_types_villes);
    On_change_types_villes.call($('#id_types_villes').get(0));
});

// mode_consultation_choix
function On_change_mode_consultation_choix() {
    $('#div_id_mode_consultation_date').hide();
    if ($(this).val() == 'DATE') {
        $('#div_id_mode_consultation_date').show();
    }
}
$(document).ready(function() {
    $('#id_mode_consultation_choix').change(On_change_mode_consultation_choix);
    On_change_mode_consultation_choix.call($('#id_mode_consultation_choix').get(0));
});

</script>
"""
