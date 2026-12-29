# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django import forms
from django.db.models import Q
from django.forms import ModelForm
from core.forms.base import FormulaireBase
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Fieldset
from crispy_forms.bootstrap import Field, PrependedText
from core.widgets import DatePickerWidget
from core.utils.utils_commandes import Commandes
from core.utils import utils_preferences, utils_structures
from core.models import ComptaReleve, ComptaOperation, CompteBancaire


class Formulaire(FormulaireBase, ModelForm):
    url_annuler = "{% url 'releves_bancaires_liste' %}"
    ajouter = True

    class Meta:
        model = ComptaReleve
        exclude = ["verrouille"]
        widgets = {
            "date_debut": DatePickerWidget(),
            "date_fin": DatePickerWidget(),
        }
        help_texts = {
            "nom": "Saisissez le nom du relevé bancaire. Exemple : Relevé n°12 - Septembre 2025.",
            "date_debut": "Saisissez la date de début de la période couverte par le relevé.",
            "date_fin": "Saisissez la date de fin de la période couverte par le relevé.",
            "compte": "Sélectionnez le compte bancaire concerné par ce relevé.",
            "solde_debut": "Laissez vide pour reprendre automatiquement le solde de fin du relevé précédent.",
            "solde_fin": "Saisissez le solde indiqué par la banque à la fin du relevé. Il est nécessaire pour calculer l'écart et verrouiller le relevé.",
        }

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = "releves_bancaires_form"
        self.helper.form_method = 'post'

        self.helper.form_class = 'form-horizontal'
        self.helper.label_class = 'col-md-2'
        self.helper.field_class = 'col-md-10'

        # Compte
        self.fields["compte"].queryset = CompteBancaire.objects.filter(utils_structures.Get_condition(self.request.user) | Q(pk=self.instance.compte_id)).order_by("nom")

        # Affichage
        self.helper.layout = Layout(
            Commandes(annuler_url=self.url_annuler, ajouter=self.ajouter),
            Fieldset("Généralités",
                Field("nom"),
                Field("compte"),
            ),
            Fieldset("Période",
                Field("date_debut"),
                Field("date_fin"),
            ),
            Fieldset("Soldes",
                PrependedText("solde_debut", utils_preferences.Get_symbole_monnaie()),
                PrependedText("solde_fin", utils_preferences.Get_symbole_monnaie()),
            ),
        )

    def clean(self):
        date_debut, date_fin = self.cleaned_data.get("date_debut"), self.cleaned_data.get("date_fin")
        if date_debut and date_fin and date_debut > date_fin:
            self.add_error("date_fin", "La date de fin doit être postérieure à la date de début.")
        if self.instance.pk and "compte" in self.changed_data and ComptaOperation.objects.filter(releve_id=self.instance.pk).exists():
            self.add_error("compte", "Le compte ne peut plus être modifié car des opérations sont pointées sur ce relevé.")
        return self.cleaned_data
