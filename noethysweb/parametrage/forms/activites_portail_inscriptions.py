# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django import forms
from django.forms import ModelForm
from core.forms.base import FormulaireBase
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, HTML, Fieldset, Div
from crispy_forms.bootstrap import Field, InlineCheckboxes
from core.utils.utils_commandes import Commandes
from core.models import Activite
from core.widgets import DateTimePickerWidget, DatePickerWidget


class Formulaire(FormulaireBase, ModelForm):
    portail_inscriptions_date_debut = forms.DateTimeField(label="Date de début*", required=False, widget=DateTimePickerWidget(), help_text="Saisissez la date et l'heure à partir desquelles les usagers peuvent demander une inscription depuis le portail.")
    portail_inscriptions_date_fin = forms.DateTimeField(label="Date de fin*", required=False, widget=DateTimePickerWidget(), help_text="Saisissez la date et l'heure jusqu'auxquelles les usagers peuvent demander une inscription depuis le portail.")

    class Meta:
        model = Activite
        fields = ["portail_inscriptions_affichage", "portail_inscriptions_date_debut", "portail_inscriptions_date_fin",
                  "portail_inscriptions_bloquer_si_complet", "portail_inscriptions_imposer_pieces",
                  "portail_inscriptions_categories", "portail_inscriptions_age_min", "portail_inscriptions_age_max", "portail_inscriptions_age_date",
                  "portail_inscriptions_age_date_specifique", "portail_inscriptions_non_eligibles",
                  ]
        widgets = {
            "portail_inscriptions_categories": forms.CheckboxSelectMultiple,
            "portail_inscriptions_age_date_specifique": DatePickerWidget(),
            "portail_inscriptions_age_min": forms.NumberInput(attrs={"min": 0, "max": 120, "placeholder": "Aucun"}),
            "portail_inscriptions_age_max": forms.NumberInput(attrs={"min": 0, "max": 120, "placeholder": "Aucun"}),
        }
        help_texts = {
            "portail_inscriptions_affichage": "Sélectionnez Autoriser pour permettre aux usagers de demander une inscription à cette activité depuis le portail. Cette demande devra être validée par un utilisateur.",
            "portail_inscriptions_bloquer_si_complet": "L'usager ne peut pas envoyer sa demande d'inscription si l'activité est complète.",
            "portail_inscriptions_imposer_pieces": "Cochez cette case si vous souhaitez que l'usager fournisse obligatoirement les pièces manquantes depuis le portail pour valider sa demande d'inscription.",
            "portail_inscriptions_categories": "Seuls les membres rattachés à la famille dans les catégories cochées pourront être sélectionnés. Aucune case cochée = pas de restriction.",
            "portail_inscriptions_age_min": "Laissez vide pour ne pas limiter. Âge inclus.",
            "portail_inscriptions_age_max": "Laissez vide pour ne pas limiter. Âge inclus.",
            "portail_inscriptions_age_date": "Sélectionnez la date à laquelle l'âge de l'individu est calculé. Si l'activité n'a pas de date de début, la date de la demande est utilisée.",
            "portail_inscriptions_age_date_specifique": "Saisissez la date à laquelle l'âge est calculé.",
            "portail_inscriptions_non_eligibles": "Sélectionnez si les membres de la famille qui ne remplissent pas les conditions doivent apparaître grisés avec le motif ou ne pas apparaître du tout.",
        }

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = 'activites_portail_inscriptions_form'
        self.helper.form_method = 'post'
        self.helper.use_custom_control = False

        self.helper.form_class = 'form-horizontal'
        self.helper.label_class = 'col-md-3 col-form-label'
        self.helper.field_class = 'col-md-9'

        # Création des boutons de commande
        if self.mode == "CONSULTATION":
            commandes = Commandes(modifier_url="activites_portail_inscriptions_modifier", modifier_args="idactivite=activite.idactivite", modifier=True, enregistrer=False, annuler=False, ajouter=False)
            self.Set_mode_consultation()
        else:
            commandes = Commandes(annuler_url="{% url 'activites_portail_inscriptions' idactivite=activite.idactivite %}", ajouter=False)

        # Affichage
        self.helper.layout = Layout(
            commandes,
            Fieldset("Inscriptions",
                Field("portail_inscriptions_affichage"),
                Div(
                    Field("portail_inscriptions_date_debut"),
                    Field("portail_inscriptions_date_fin"),
                    id="bloc_inscriptions_periode"
                ),
                Field("portail_inscriptions_bloquer_si_complet"),
                Field("portail_inscriptions_imposer_pieces"),
            ),
            Fieldset("Individus autorisés à l'inscription",
                InlineCheckboxes("portail_inscriptions_categories"),
                Field("portail_inscriptions_age_min"),
                Field("portail_inscriptions_age_max"),
                Field("portail_inscriptions_age_date"),
                Div(
                    Field("portail_inscriptions_age_date_specifique"),
                    id="bloc_age_date_specifique"
                ),
                Field("portail_inscriptions_non_eligibles"),
            ),
            HTML(EXTRA_SCRIPT),
        )

    def clean(self):
        # Individus autorisés à l'inscription
        age_min, age_max = self.cleaned_data.get("portail_inscriptions_age_min"), self.cleaned_data.get("portail_inscriptions_age_max")
        if age_min is not None and age_max is not None and age_min > age_max:
            self.add_error("portail_inscriptions_age_max", "L'âge maximal doit être supérieur ou égal à l'âge minimal")
            return
        if self.cleaned_data.get("portail_inscriptions_age_date") == "DATE":
            if not self.cleaned_data.get("portail_inscriptions_age_date_specifique"):
                self.add_error("portail_inscriptions_age_date_specifique", "Vous devez saisir la date de calcul de l'âge")
                return
        else:
            self.cleaned_data["portail_inscriptions_age_date_specifique"] = None

        # Inscriptions
        if self.cleaned_data["portail_inscriptions_affichage"] == "PERIODE":
            if self.has_error("portail_inscriptions_date_debut") or self.has_error("portail_inscriptions_date_fin"):
                return
            if not self.cleaned_data["portail_inscriptions_date_debut"]:
                self.add_error('portail_inscriptions_date_debut', "Vous devez sélectionner une date de début d'affichage")
                return
            if not self.cleaned_data["portail_inscriptions_date_fin"]:
                self.add_error('portail_inscriptions_date_fin', "Vous devez sélectionner une date de fin d'affichage")
                return
            if self.cleaned_data["portail_inscriptions_date_debut"] > self.cleaned_data["portail_inscriptions_date_fin"] :
                self.add_error('portail_inscriptions_date_fin', "La date de fin d'affichage doit être supérieure à la date de début")
                return
        else:
            # Dates non utilisées : une saisie invalide dans le bloc masqué ne doit pas bloquer l'enregistrement
            for champ in ("portail_inscriptions_date_debut", "portail_inscriptions_date_fin"):
                self.errors.pop(champ, None)
                self.cleaned_data[champ] = None

        return self.cleaned_data


EXTRA_SCRIPT = """
<script nonce='{% csp_nonce %}'>

// Inscriptions
function On_change_affichage_inscriptions() {
    $('#bloc_inscriptions_periode').hide();
    if($(this).val() == 'PERIODE') {
        $('#bloc_inscriptions_periode').show();
    }
}
$(document).ready(function() {
    $('#id_portail_inscriptions_affichage').change(On_change_affichage_inscriptions);
    On_change_affichage_inscriptions.call($('#id_portail_inscriptions_affichage').get(0));
});

// Date de calcul de l'âge
function On_change_age_date() {
    $('#bloc_age_date_specifique').toggle($(this).val() == 'DATE');
}
$(document).ready(function() {
    $('#id_portail_inscriptions_age_date').change(On_change_age_date);
    On_change_age_date.call($('#id_portail_inscriptions_age_date').get(0));
});

</script>
"""
