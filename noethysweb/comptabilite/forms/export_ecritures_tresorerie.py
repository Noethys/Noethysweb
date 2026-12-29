# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, datetime
from django import forms
from django.db.models import Q
from django_select2.forms import Select2MultipleWidget
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, HTML, Fieldset, Div
from crispy_forms.bootstrap import Field
from core.models import ComptaCategorie, CompteBancaire, Parametre
from core.widgets import Profil_configuration
from facturation.forms.export_ecritures_generique import Formulaire as Formulaire_generique
from facturation.utils import utils_export_generique as moteur
from comptabilite.utils import utils_compta, utils_editions

CATEGORIE_PROFIL = "export_ecritures_tresorerie"
PRESET_DEFAUT = "fec"
CHAMPS_FORMAT = ["type_fichier", "separateur", "qualificateur", "encodage", "fin_ligne", "entete", "extension", "format_date", "mode_montants", "separateur_decimal", "montants_zero", "lettre_debit", "lettre_credit"]


class Formulaire(Formulaire_generique):
    """ Reprend le format du fichier et les colonnes de l'export générique """
    # Champs propres à la facturation
    inclure_factures = inclure_avoirs = inclure_reglements = detail_ventes = contrepartie_banque = None
    journal_ventes = compte_clients = compte_tiers = compte_produits_defaut = None
    libelle_facture = libelle_reglement = libelle_depot = None

    profil = forms.ModelChoiceField(label="Profil de configuration", queryset=Parametre.objects.none(), required=False,
                                    widget=Profil_configuration({"categorie": CATEGORIE_PROFIL, "module": "comptabilite.views.export_ecritures_tresorerie"}))
    comptes = forms.ModelMultipleChoiceField(label="Comptes", queryset=CompteBancaire.objects.none(), widget=forms.CheckboxSelectMultiple(), required=True, error_messages={"required": "Cochez au moins un compte."})
    categories_exclues = forms.ModelMultipleChoiceField(label="Catégories à exclure", queryset=ComptaCategorie.objects.none(), required=False, widget=Select2MultipleWidget({"lang": "fr", "data-width": "100%", "data-minimum-input-length": 0}),
                                                        help_text="Les opérations de ces catégories ne seront pas exportées.")
    exclure_depots = forms.BooleanField(label="Exclure les dépôts de règlements repris", required=False, initial=False, help_text="Cochez cette case si les règlements des familles sont déjà exportés depuis le menu Facturation.")
    journal_banque = forms.CharField(label="Journal par défaut", max_length=20, initial="BQ", help_text="Pour les comptes bancaires sans code journal.")
    compte_banque_defaut = forms.CharField(label="Compte de banque par défaut", max_length=50, required=False, initial="512000", help_text="Pour les comptes bancaires sans compte comptable.")
    compte_virements = forms.CharField(label="Compte de virements internes", max_length=50, required=False, initial="580000")
    libelle_operation = forms.CharField(label="Libellé des écritures", max_length=200, initial="{libelle}", help_text="Variables : {libelle}, {tiers_nom}, {piece}, {reference}, {mode_reglement}.")

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.fields["profil"].queryset = Parametre.objects.filter(Q(categorie=CATEGORIE_PROFIL) & (Q(utilisateur=self.request.user) | Q(utilisateur__isnull=True))
                                                                  & (Q(structure__in=self.request.user.structures.all()) | Q(structure__isnull=True))).order_by("nom")
        self.fields["profil"].widget.request = self.request
        self.fields["comptes"].queryset = utils_compta.Get_comptes(self.request.user)
        self.fields["comptes"].initial = [compte.pk for compte in self.fields["comptes"].queryset]
        self.fields["categories_exclues"].queryset = utils_compta.Get_categories(self.request.user)

        # Période par défaut : le mois précédent
        fin = datetime.date.today().replace(day=1) - datetime.timedelta(days=1)
        self.fields["periode"].initial = "%s;%s" % (fin.replace(day=1), fin)

        # Format par défaut
        preset = moteur.Get_preset(PRESET_DEFAUT)
        for champ in CHAMPS_FORMAT:
            self.fields[champ].initial = preset[champ]
        self.fields["colonnes"].initial = json.dumps(preset["colonnes"])

        self.helper = FormHelper()
        self.helper.form_id = "form_parametres"
        self.helper.form_method = "post"
        self.helper.layout = Layout(
            Div(
                Div(
                    Field("profil"),
                    Field("periode"),
                    Field("comptes"),
                    Field("exclure_depots"),
                    Field("categories_exclues"),
                    Field("compte_virements"),
                    Field("compte_banque_defaut"),
                    Field("journal_banque"),
                    Field("libelle_operation"),
                    HTML("""<div class="mb-3"><label class="form-label" for="preset_export">Format</label>
                            <select class="form-select" id="preset_export" aria-describedby="aide_preset_export"><option value="">Conserver le format actuel</option></select>
                            <div id="aide_preset_export" class="form-text">Le préréglage choisi remplace le format et les colonnes.</div></div>
                            <button type="button" class="btn btn-default btn-sm mb-3" data-bs-toggle="collapse" data-bs-target="#zone_format" aria-expanded="false" aria-controls="zone_format"><i class="fa fa-columns margin-r-5"></i>Personnaliser le format</button>"""),
                    css_class="col-lg-3 cpt-parametres"
                ),
                Div(
                    HTML("""<div id="zone_apercu" aria-live="polite"></div>"""),
                    Div(
                        Fieldset("Format du fichier",
                            Div(*[Div(Field(champ), css_class="col-md-4") for champ in CHAMPS_FORMAT], css_class="row"),
                        ),
                        Fieldset("Colonnes",
                            Field("colonnes"),
                        ),
                        css_id="zone_format", css_class="collapse mt-4"
                    ),
                    css_class="col-lg-9"
                ),
                css_class="row"
            )
        )

    def clean_periode(self):
        try:
            date_debut, date_fin = utils_editions.Get_dates(self.cleaned_data["periode"])
            if date_debut <= date_fin:
                return self.cleaned_data["periode"]
        except (ValueError, TypeError):
            pass
        raise forms.ValidationError("La période n'est pas valide.")

    def clean(self):
        # Les contrôles du formulaire générique portent sur les factures et règlements
        return super(Formulaire_generique, self).clean()
