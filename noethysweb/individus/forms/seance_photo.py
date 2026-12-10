# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django import forms
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout
from crispy_forms.bootstrap import Field
from core.forms.base import FormulaireBase
from core.widgets import SelectionActivitesWidget, DateRangePickerWidget


class Formulaire(FormulaireBase, forms.Form):
    activites = forms.CharField(label="Activités ou groupes", required=True, widget=SelectionActivitesWidget(attrs={"afficher_colonne_detail": False, "afficher_groupes": True}))
    presents = forms.CharField(label="Uniquement les présents", required=False, widget=DateRangePickerWidget(attrs={"afficher_check": True}))
    afficher = forms.ChoiceField(label="Individus à afficher", widget=forms.RadioSelect, initial="sans_photo", required=True,
                                 choices=[("sans_photo", "Uniquement ceux sans photo"), ("tous", "Tous les individus")])

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = "form_parametres"
        self.helper.form_method = "post"
        self.helper.layout = Layout(
            Field("activites"),
            Field("presents"),
            Field("afficher"),
        )
