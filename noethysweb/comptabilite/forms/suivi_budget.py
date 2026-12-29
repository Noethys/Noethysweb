# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django import forms
from django.db.models import Q
from core.forms.base import FormulaireBase
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout
from crispy_forms.bootstrap import Field
from django_select2.forms import ModelSelect2Widget
from core.models import ComptaBudget
from core.widgets import DatePickerWidget


class Widget_budget(ModelSelect2Widget):
    search_fields = ["nom__icontains"]

    def label_from_instance(widget, instance):
        return instance.nom


class Formulaire(FormulaireBase, forms.Form):
    budget = forms.ModelChoiceField(label="Budget", widget=Widget_budget({"lang": "fr", "data-width": "100%", "data-minimum-input-length": 0}), queryset=ComptaBudget.objects.none(), required=True)
    budget_comparaison = forms.ModelChoiceField(label="Comparer avec", widget=Widget_budget({"lang": "fr", "data-width": "100%", "data-minimum-input-length": 0}), queryset=ComptaBudget.objects.none(), required=False,
                                                help_text="Le réalisé de ce budget est arrêté au même stade de sa période.")
    date_arret = forms.DateField(label="Arrêté au", required=False, widget=DatePickerWidget(), help_text="Laissez vide pour inclure toutes les opérations du budget, même à venir.")
    recettes_familles = forms.ChoiceField(label="Recettes familles", choices=[("", "Selon le budget"), ("facture", "Facturé"), ("encaisse", "Encaissé")], required=False, help_text="Permet de comparer sans modifier le budget. S'applique aux recettes dont la source est « Recettes familles ».")
    afficher_categories_non_budgetees = forms.BooleanField(label="Inclure les catégories non budgétées", initial=False, required=False)

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = 'form_parametres'
        self.helper.form_method = 'post'

        condition_structure = Q(structure__in=self.request.user.structures.all()) | Q(structure__isnull=True)
        for champ in ("budget", "budget_comparaison"):
            self.fields[champ].queryset = ComptaBudget.objects.filter(condition_structure).order_by("-date_debut", "nom")
        self.fields["date_arret"].initial = datetime.date.today()

        self.helper.layout = Layout(
            Field("budget"),
            Field("budget_comparaison"),
            Field("date_arret"),
            Field("recettes_familles"),
            Field("afficher_categories_non_budgetees"),
        )

    def Get_budget_defaut(self):
        """ Budget de la période en cours ou, à défaut, le plus récent """
        budgets = self.fields["budget"].queryset
        aujourdhui = datetime.date.today()
        return budgets.filter(date_debut__lte=aujourdhui, date_fin__gte=aujourdhui).first() or budgets.first()
