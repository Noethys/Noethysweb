# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django import forms
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout
from crispy_forms.bootstrap import Field
from core.forms.base import FormulaireBase
from core.models import ComptaAnalytique, ComptaCategorie, ComptaTiers
from core.utils import utils_structures
from comptabilite.utils import utils_compta


class Formulaire(FormulaireBase, forms.Form):
    """ Modification de plusieurs opérations de trésorerie ou opérations budgétaires (avec_tiers=False) """
    lot_categorie = forms.ModelChoiceField(label="Catégorie", queryset=ComptaCategorie.objects.none(), required=False)
    lot_analytique = forms.ModelChoiceField(label="Poste analytique", queryset=ComptaAnalytique.objects.none(), required=False, empty_label="Ne pas modifier")
    lot_tiers = forms.ModelChoiceField(label="Tiers", queryset=ComptaTiers.objects.none(), required=False, empty_label="Ne pas modifier")

    def __init__(self, *args, **kwargs):
        avec_tiers = kwargs.pop("avec_tiers", True)
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = "form_modifier_lot"
        self.helper.form_method = "post"
        categories = utils_compta.Get_categories(self.request.user)
        self.fields["lot_categorie"].queryset = categories
        self.fields["lot_categorie"].choices = [("", "Ne pas modifier")] + [(label, [(categorie.pk, categorie.nom) for categorie in categories if categorie.type == code])
                                                                            for code, label in (("debit", "Dépenses"), ("credit", "Recettes"))]
        self.fields["lot_analytique"].queryset = utils_compta.Get_analytiques(self.request.user)
        self.fields["lot_tiers"].queryset = ComptaTiers.objects.filter(utils_structures.Get_condition(self.request.user)).order_by("nom")
        if not avec_tiers:
            del self.fields["lot_tiers"]
        self.helper.layout = Layout(*[Field(champ) for champ in self.fields])

    def clean(self):
        if not self.errors and not any(self.cleaned_data.values()):
            raise forms.ValidationError("Choisissez au moins une valeur à appliquer.")
        return self.cleaned_data
