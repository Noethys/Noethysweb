# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django import forms
from django.forms import ModelForm
from core.forms.base import FormulaireBase
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Fieldset
from crispy_forms.bootstrap import Field, PrependedText
from core.widgets import DatePickerWidget
from core.utils.utils_commandes import Commandes
from core.utils import utils_preferences, utils_structures
from django.db.models import Q
from core.models import ComptaVirement, ComptaReleve, CompteBancaire
from comptabilite.utils import utils_cloture


class Formulaire(FormulaireBase, ModelForm):
    class Meta:
        model = ComptaVirement
        fields = "__all__"
        widgets = {
            "date": DatePickerWidget(),
            "observations": forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = "liste_virements_form"
        self.helper.form_method = 'post'

        self.helper.form_class = 'form-horizontal'
        self.helper.label_class = 'col-md-2'
        self.helper.field_class = 'col-md-10'

        # Date
        if not self.instance.pk:
            self.fields["date"].initial = datetime.date.today()

        # Relevés : on reprend le pointage réel des opérations associées
        if self.instance.pk:
            if self.instance.operation_debit:
                self.initial["releve_debit"] = self.instance.operation_debit.releve_id
            if self.instance.operation_credit:
                self.initial["releve_credit"] = self.instance.operation_credit.releve_id

        # Comptes accessibles à l'utilisateur
        comptes = CompteBancaire.objects.filter(utils_structures.Get_condition(self.request.user) | Q(pk__in=[pk for pk in (self.instance.compte_debit_id, self.instance.compte_credit_id) if pk])).order_by("nom")
        for champ in ("compte_debit", "compte_credit"):
            self.fields[champ].queryset = comptes

        # Un relevé verrouillé n'est plus modifiable
        for champ in ("releve_debit", "releve_credit"):
            self.fields[champ].queryset = ComptaReleve.objects.select_related("compte").filter(Q(verrouille=False, compte__in=comptes) | Q(pk=self.initial.get(champ))).order_by("compte__nom", "-date_debut")
            self.fields[champ].label_from_instance = lambda releve: "%s (%s)" % (releve.nom, releve.compte.nom)

        # Affichage
        self.helper.layout = Layout(
            Commandes(annuler_url="{% url 'virements_liste' %}"),
            Fieldset("Généralités",
                Field("date"),
                Field("compte_debit"),
                Field("compte_credit"),
                PrependedText("montant", utils_preferences.Get_symbole_monnaie()),
            ),
            Fieldset("Options",
                Field("releve_debit"),
                Field("releve_credit"),
                Field("observations"),
            ),
        )

    def clean(self):
        compte_debit, compte_credit = self.cleaned_data.get("compte_debit"), self.cleaned_data.get("compte_credit")
        if compte_debit and compte_debit == compte_credit:
            self.add_error("compte_debit", "Vous devez sélectionner des comptes différents")
            return

        if not self.cleaned_data.get("montant"):
            self.add_error("montant", "Vous devez saisir un montant.")
            return

        # Exercice clos
        if not utils_cloture.Verifier_formulaire(self, compte_debit):
            utils_cloture.Verifier_formulaire(self, compte_credit)

        # Vérifie que les relevés correspondent aux comptes
        for champ, compte in (("releve_debit", compte_debit), ("releve_credit", compte_credit)):
            releve = self.cleaned_data.get(champ)
            if releve and compte and releve.compte_id != compte.pk:
                self.add_error(champ, "Ce relevé est associé à un autre compte bancaire.")

        return self.cleaned_data
