# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django import forms
from core.widgets import MonthPickerWidget, DatePickerWidget, DateRangePickerWidget
from core.utils import utils_dates
from core.models import JOURS_SEMAINE
from core.forms.base import FormulaireBase
from parametrage.utils import utils_calendrier_ouvertures


class Formulaire(FormulaireBase, forms.Form):
    choix_mois = forms.DateField(label="Sélection du mois", required=False, widget=MonthPickerWidget(attrs={"class": "form-control monthpickerwidget"}))


class Form_lot(forms.Form):
    # Action
    choix_action = [("OUVRIR", "Ouvrir des unités"), ("FERMER", "Fermer des unités"), ("CAPACITES", "Modifier les capacités"),
                    ("COPIER_DATE", "Recopier une date"), ("COPIER_SEMAINE", "Recopier une semaine"), ("REINIT", "Réinitialiser des dates")]
    action_type = forms.ChoiceField(label="Action à réaliser", choices=choix_action)
    # Unités à ouvrir ou à fermer pour chaque groupe ("IDgroupe_IDunite")
    cases = forms.TypedMultipleChoiceField(label="Unités", coerce=lambda valeur: tuple(int(pk) for pk in valeur.split("_")), required=False)
    vider_capacites = forms.BooleanField(label="Supprimer les capacités laissées vides", required=False)
    dates_ouvertes = forms.BooleanField(label="Uniquement sur les dates ouvertes", required=False)
    date_modele = forms.DateField(label="Date à recopier", required=False, widget=DatePickerWidget(attrs={"class": "form-control"}))

    # Dates cochées dans la grille (format ISO, séparées par des points-virgules)
    dates = forms.CharField(required=False)

    # Période d'application
    periode = forms.CharField(label="Période", required=False, widget=DateRangePickerWidget())
    inclure_feries = forms.BooleanField(label="Inclure les fériés", required=False)
    jours_scolaires = forms.MultipleChoiceField(label="Jours scolaires", required=False, choices=JOURS_SEMAINE)
    jours_vacances = forms.MultipleChoiceField(label="Jours vacances", required=False, choices=JOURS_SEMAINE)
    choix_frequence = [(1, "Toutes les semaines"), (2, "Une semaine sur deux"),
                        (3, "Une semaine sur trois"), (4, "Une semaine sur quatre"),
                        (5, "Les semaines paires"), (6, "Les semaines impaires")]
    frequence_type = forms.TypedChoiceField(label="Fréquence", choices=choix_frequence, coerce=int, empty_value=1, initial=1, required=False)

    def __init__(self, *args, **kwargs):
        self.structure = kwargs.pop("structure")
        super(Form_lot, self).__init__(*args, **kwargs)
        self.fields["cases"].choices = [("%d_%d" % (groupe.pk, unite.pk), "%s : %s" % (groupe.nom, unite.nom)) for groupe in self.structure.groupes for unite in self.structure.unites]

    def get_periode(self):
        """ Sélecteur de période sans les périodes prédéfinies (aujourd'hui, le mois dernier...), inutiles ici """
        return self["periode"].as_widget(attrs={"class": "form-control", "auto_application": True, "afficher_periodes_predefinies": False})

    def clean_dates(self):
        try:
            return [datetime.date.fromisoformat(date) for date in self.cleaned_data["dates"].split(";") if date]
        except ValueError:
            raise forms.ValidationError("La sélection de dates n'est pas valide")

    def clean(self):
        action = self.cleaned_data.get("action_type")

        # Capacités saisies : {(idgroupe ou 0 pour le total, idunite_remplissage): nombre de places ou None}
        self.cleaned_data["capacites"] = {}
        for idgroupe in [0] + list(self.structure.dict_groupes):
            for idunite_remplissage in self.structure.dict_unites_remplissage:
                valeur = utils_calendrier_ouvertures.Convertit_places(self.data.get("places_%d_%d" % (idgroupe, idunite_remplissage)))
                self.cleaned_data["capacites"][(idgroupe, idunite_remplissage)] = valeur

        # Action
        if action in ("OUVRIR", "FERMER") and "cases" not in self.errors and not self.cleaned_data.get("cases"):
            self.add_error("cases", "Vous devez sélectionner au moins une unité")
        if action == "CAPACITES" and not any(self.cleaned_data["capacites"].values()) and not self.cleaned_data.get("vider_capacites"):
            self.add_error(None, "Vous devez saisir au moins une capacité")
        if action in ("COPIER_DATE", "COPIER_SEMAINE") and "date_modele" not in self.errors and not self.cleaned_data.get("date_modele"):
            self.add_error("date_modele", "Vous devez sélectionner la date à recopier" if action == "COPIER_DATE" else "Vous devez sélectionner une date de la semaine à recopier")

        # Période d'application
        if not self.cleaned_data.get("dates") and "dates" not in self.errors:
            try:
                date_debut, date_fin = utils_dates.ConvertDateRangePicker(self.cleaned_data.get("periode"))
            except (AttributeError, IndexError, TypeError, ValueError):
                date_debut, date_fin = None, None
            if not date_debut or not date_fin:
                self.add_error("periode", "Vous devez sélectionner une période")
            elif date_debut > date_fin:
                self.add_error("periode", "La date de fin doit être supérieure à la date de début")
            elif (date_fin - date_debut).days > utils_calendrier_ouvertures.NBRE_JOURS_MAX:
                self.add_error("periode", "La période ne peut pas dépasser 3 ans")
            self.cleaned_data["date_debut"], self.cleaned_data["date_fin"] = date_debut, date_fin

        return self.cleaned_data
