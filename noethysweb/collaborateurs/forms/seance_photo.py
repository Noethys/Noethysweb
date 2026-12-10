# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django import forms
from crispy_forms.helper import FormHelper
import datetime
from crispy_forms.layout import Layout
from crispy_forms.bootstrap import Field
from core.forms.base import FormulaireBase
from core.forms.select2 import Select2MultipleWidget
from core.models import GroupeCollaborateurs
from core.widgets import DateRangePickerWidget
from collaborateurs.utils.utils_affectations import Arbre


class Formulaire(FormulaireBase, forms.Form):
    situation = forms.ChoiceField(label="Collaborateurs", required=True, initial="en_poste",
                                  choices=[("en_poste", "En poste aujourd'hui"), ("a_venir", "En poste ou dont le contrat est à venir"), ("tous", "Tous les collaborateurs")])
    groupes = forms.ModelMultipleChoiceField(label="Groupes de collaborateurs", queryset=GroupeCollaborateurs.objects.all().order_by("nom"), required=False,
                                             widget=Select2MultipleWidget({"data-minimum-input-length": 0}), help_text="Laissez vide pour tous les collaborateurs.")
    affectations = forms.MultipleChoiceField(label="Affectations", choices=[], required=False, widget=Select2MultipleWidget({"data-minimum-input-length": 0}),
                                             help_text="Collaborateurs ayant un évènement dans ces affectations (sous-affectations incluses) pendant la période. Laissez vide pour ne pas filtrer.")
    periode = forms.CharField(label="Période des évènements", required=True, widget=DateRangePickerWidget(),
                              help_text="Utilisée uniquement si des affectations sont sélectionnées.")
    afficher = forms.ChoiceField(label="Collaborateurs à afficher", widget=forms.RadioSelect, initial="sans_photo", required=True,
                                 choices=[("sans_photo", "Uniquement ceux sans photo"), ("tous", "Tous les collaborateurs")])

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = "form_parametres"
        self.helper.form_method = "post"
        aujourdhui = datetime.date.today()
        self.fields["periode"].initial = "%s;%s" % (aujourdhui, aujourdhui)
        self.fields["affectations"].choices = Arbre().Get_choix()
        self.helper.layout = Layout(
            Field("situation"),
            Field("groupes"),
            Field("affectations"),
            Field("periode"),
            Field("afficher"),
        )

    def clean_affectations(self):
        return [int(valeur) for valeur in self.cleaned_data.get("affectations", [])]
