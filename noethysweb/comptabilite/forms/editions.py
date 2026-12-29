# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django import forms
from django.db.models import Q
from django_select2.forms import Select2MultipleWidget, Select2Widget
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout
from crispy_forms.bootstrap import Field
from core.forms.base import FormulaireBase
from core.models import ComptaAnalytique, ComptaBudget, CompteBancaire
from core.utils import utils_structures
from core.widgets import DateRangePickerWidget
from comptabilite.utils import utils_compta, utils_editions


class Formulaire(FormulaireBase, forms.Form):
    document = forms.ChoiceField(label="Document", choices=[(code, edition["label"]) for code, edition in utils_editions.EDITIONS.items()])
    periode = forms.CharField(label="Période", required=True, widget=DateRangePickerWidget())

    # Journal
    compte = forms.ModelChoiceField(label="Compte", queryset=CompteBancaire.objects.none(), required=False, empty_label="Tous les comptes")
    regroupement = forms.ChoiceField(label="Regrouper par", required=False, choices=[("", "Ne pas regrouper"), ("mois", "Mois"), ("tiers", "Tiers"), ("categorie", "Catégorie"), ("analytique", "Poste analytique"), ("mode", "Mode de règlement")])
    afficher_solde = forms.BooleanField(label="Afficher le solde progressif", required=False, initial=True, help_text="Sans regroupement ou par mois.")
    afficher_ventilation = forms.BooleanField(label="Afficher la ventilation", required=False, initial=True)

    # Situation de trésorerie
    detail_situation = forms.ChoiceField(label="Détail", required=False, initial="categorie", choices=[("categorie", "Par catégorie"), ("analytique", "Par poste analytique"), ("", "Totaux seulement")])

    # Compte de résultat
    lignes = forms.ChoiceField(label="Lignes", required=False, choices=[("categorie", "Catégories"), ("compte", "Comptes comptables")])
    colonnes = forms.ChoiceField(label="Colonnes", required=False, choices=[("analytique", "Postes analytiques"), ("mois", "Mois"), ("total", "Total seul")])
    comparer = forms.BooleanField(label="Comparer à la période précédente", required=False, initial=True)
    analytiques = forms.ModelMultipleChoiceField(label="Postes analytiques", queryset=ComptaAnalytique.objects.none(), required=False, widget=Select2MultipleWidget({"lang": "fr", "data-width": "100%", "data-minimum-input-length": 0}), help_text="Laissez vide pour tous les postes.")

    # Budget prévisionnel
    budget_edite = forms.ModelChoiceField(label="Budget", queryset=ComptaBudget.objects.none(), required=False, empty_label="Choisir un budget")
    presentation_budget = forms.ChoiceField(label="Présentation", required=False, choices=[("vis_a_vis", "Dépenses et recettes en vis-à-vis"), ("liste", "Dépenses puis recettes, avec la part de chaque ligne")])
    comparaison_budget = forms.ChoiceField(label="Comparer", required=False, choices=[("", "Ne pas comparer"), ("realise", "Au réalisé de l'année précédente"), ("budget", "À un autre budget")])
    budget_compare = forms.ModelChoiceField(label="Budget à comparer", queryset=ComptaBudget.objects.none(), required=False, empty_label="Choisir un budget")

    # Bilan d'une action
    analytique = forms.ModelChoiceField(label="Poste analytique", queryset=ComptaAnalytique.objects.none(), required=False, widget=Select2Widget({"lang": "fr", "data-width": "100%", "data-minimum-input-length": 0}))
    budget = forms.ModelChoiceField(label="Budget prévu", queryset=ComptaBudget.objects.none(), required=False, empty_label="Aucun", help_text="Ajoute les colonnes Prévu et Écart.")
    participants = forms.IntegerField(label="Nombre de participants", required=False, min_value=1, max_value=1000000, help_text="Calcule le coût par participant.")
    inclure_budgetaires = forms.BooleanField(label="Inclure les opérations budgétaires", required=False, initial=True)
    observations = forms.CharField(label="Observations", required=False, max_length=5000, widget=forms.Textarea(attrs={"rows": 4}))
    signature = forms.BooleanField(label="Cadre pour la signature", required=False, initial=False)

    orientation = forms.ChoiceField(label="Orientation du PDF", choices=[("portrait", "Portrait"), ("paysage", "Paysage")])

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = "form_parametres"
        self.helper.form_method = "post"

        self.fields["compte"].queryset = utils_compta.Get_comptes(self.request.user)
        self.fields["analytiques"].queryset = utils_compta.Get_analytiques(self.request.user)
        self.fields["analytique"].queryset = utils_compta.Get_analytiques(self.request.user)
        for champ in ("budget", "budget_edite", "budget_compare"):
            self.fields[champ].queryset = ComptaBudget.objects.filter(utils_structures.Get_condition(self.request.user)).order_by("-date_debut", "nom")
            self.fields[champ].label_from_instance = lambda budget: budget.nom
        compte_defaut = self.fields["compte"].queryset.filter(Q(defaut=True)).first()
        self.fields["compte"].initial = compte_defaut.pk if compte_defaut else None
        annee = datetime.date.today().year
        self.fields["periode"].initial = "%d-01-01;%d-12-31" % (annee, annee)
        self.fields["orientation"].initial = utils_editions.EDITIONS["journal"]["orientation"]

        self.helper.layout = Layout(*[Field(nom) for nom in (
            "document", "periode", "budget_edite", "presentation_budget", "compte", "regroupement", "afficher_solde", "afficher_ventilation", "detail_situation", "lignes", "colonnes", "comparer", "analytiques",
            "comparaison_budget", "budget_compare", "analytique", "budget", "participants", "inclure_budgetaires", "observations", "signature", "orientation")])

    def clean_periode(self):
        try:
            date_debut, date_fin = utils_editions.Get_dates(self.cleaned_data["periode"])
            if date_debut <= date_fin:
                return self.cleaned_data["periode"]
        except (ValueError, TypeError):
            pass
        raise forms.ValidationError("La période n'est pas valide.")
