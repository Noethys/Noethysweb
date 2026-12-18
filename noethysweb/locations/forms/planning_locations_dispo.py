# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django import forms
from core.forms.base import FormulaireBase
from core.widgets import DatePickerWidget


class Formulaire(FormulaireBase, forms.Form):
    """ Recherche d'un produit disponible (cadre de gauche du planning des locations) """
    dispo_date_debut = forms.DateField(label="Du", initial=datetime.date.today, widget=DatePickerWidget(attrs={"class": "form-control", "afficher_fleches": False, "aria_label": "Date de début"}))
    dispo_heure_debut = forms.TimeField(label="Heure de début", initial="09:00", widget=forms.TimeInput(attrs={"type": "time", "class": "form-control", "aria-label": "Heure de début"}))
    dispo_date_fin = forms.DateField(label="Au", initial=datetime.date.today, widget=DatePickerWidget(attrs={"class": "form-control", "afficher_fleches": False, "aria_label": "Date de fin"}))
    dispo_heure_fin = forms.TimeField(label="Heure de fin", initial="18:00", widget=forms.TimeInput(attrs={"type": "time", "class": "form-control", "aria-label": "Heure de fin"}))
