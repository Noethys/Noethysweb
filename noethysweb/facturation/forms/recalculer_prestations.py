# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django import forms
from crispy_forms.helper import FormHelper
from core.widgets import DateRangePickerWidget, Select_activite
from core.models import Activite
from core.forms.base import FormulaireBase


class Formulaire(FormulaireBase, forms.Form):
    periode = forms.CharField(label="Période", required=True, widget=DateRangePickerWidget())
    activite = forms.ModelChoiceField(label="Activité", widget=Select_activite(), queryset=Activite.objects.none(), required=True)

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        # Les champs sont placés un par un dans le template (labels au-dessus des champs)
        self.helper = FormHelper()
        self.helper.form_tag = False

        # Uniquement les activités autorisées pour l'utilisateur
        self.fields["activite"].widget.attrs["request"] = self.request
        self.fields["activite"].queryset = Activite.objects.filter(structure__in=self.request.user.structures.all())

        # Période : le mois en cours
        debut = datetime.date.today().replace(day=1)
        fin = (debut + datetime.timedelta(days=32)).replace(day=1) - datetime.timedelta(days=1)
        self.fields["periode"].initial = "%s;%s" % (debut, fin)
