# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django import forms
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout
from crispy_forms.bootstrap import Field
from core.forms.base import FormulaireBase
from core.widgets import DatePickerWidget


class Formulaire(FormulaireBase, forms.Form):
    date = forms.DateField(label="Date de fin de l'exercice", required=True, widget=DatePickerWidget())

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_tag = False
        self.helper.disable_csrf = True
        self.helper.layout = Layout(Field("date"))

    def clean_date(self):
        if self.cleaned_data["date"] > datetime.date.today():
            raise forms.ValidationError("La date de clôture ne peut pas être postérieure à la date du jour.")
        return self.cleaned_data["date"]
