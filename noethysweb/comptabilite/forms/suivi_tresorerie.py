# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django import forms
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout
from crispy_forms.bootstrap import Field, PrependedText
from core.forms.base import FormulaireBase
from core.models import CompteBancaire
from core.utils import utils_preferences
from comptabilite.utils import utils_compta


class Formulaire(FormulaireBase, forms.Form):
    comptes = forms.ModelMultipleChoiceField(label="Comptes", queryset=CompteBancaire.objects.none(), widget=forms.CheckboxSelectMultiple(), required=True, error_messages={"required": "Cochez au moins un compte."})
    periode = forms.ChoiceField(label="Période", choices=[], required=True)
    previsionnel = forms.TypedChoiceField(label="Prévisionnel", coerce=int, choices=[(0, "Aucun"), (3, "3 mois"), (6, "6 mois"), (12, "12 mois")], required=True, help_text="Calculé d'après les opérations récurrentes et les opérations déjà saisies à une date future.")
    seuil = forms.DecimalField(label="Seuil d'alerte", max_digits=10, decimal_places=2, required=False, help_text="Laissez vide pour ne pas être alerté.")

    def __init__(self, *args, **kwargs):
        avec_periode = kwargs.pop("avec_periode", True)
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = 'form_parametres'
        self.helper.form_method = 'post'

        self.fields["comptes"].queryset = utils_compta.Get_comptes(self.request.user)
        annee = datetime.date.today().year
        self.fields["periode"].choices = [("12mois", "12 derniers mois")] + [(str(a), "Année %d" % a) for a in range(annee, annee - 6, -1)]

        # La période n'est pas paramétrable dans la synthèse comptable
        if not avec_periode:
            del self.fields["periode"]

        self.helper.layout = Layout(
            Field("comptes"),
            *([Field("periode")] if avec_periode else []),
            Field("previsionnel"),
            PrependedText("seuil", utils_preferences.Get_symbole_monnaie()),
        )
