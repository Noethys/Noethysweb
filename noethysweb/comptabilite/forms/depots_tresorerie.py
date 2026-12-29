# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django import forms
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Div
from crispy_forms.bootstrap import Field
from core.forms.base import FormulaireBase
from core.models import ComptaCategorie, ComptaAnalytique
from core.widgets import DatePickerWidget
from comptabilite.utils import utils_compta


class Formulaire(FormulaireBase, forms.Form):
    date_min = forms.DateField(label="Dépôts à partir du", required=True, widget=DatePickerWidget())
    categorie = forms.ModelChoiceField(label="Catégorie", queryset=ComptaCategorie.objects.none(), required=False, empty_label="Choisir une catégorie")
    analytique = forms.ModelChoiceField(label="Poste analytique", queryset=ComptaAnalytique.objects.none(), required=False, empty_label="Choisir un poste analytique")

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_tag = False
        self.helper.disable_csrf = True

        self.fields["categorie"].queryset = utils_compta.Get_categories(self.request.user, "credit")
        self.fields["analytique"].queryset = utils_compta.Get_analytiques(self.request.user)

        self.helper.layout = Layout(
            Div(
                Div(Field("date_min"), css_class="col-md-4"),
                Div(Field("categorie"), css_class="col-md-4"),
                Div(Field("analytique"), css_class="col-md-4"),
                css_class="row",
            ),
        )
