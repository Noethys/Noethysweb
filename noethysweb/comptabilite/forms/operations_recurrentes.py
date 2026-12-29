# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django import forms
from django.db.models import Q
from django.forms import ModelForm
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Fieldset
from crispy_forms.bootstrap import Field, PrependedText
from core.forms.base import FormulaireBase
from core.utils import utils_preferences, utils_structures
from core.utils.utils_commandes import Commandes
from core.models import ComptaRecurrence, ComptaTiers, CompteBancaire
from core.widgets import DatePickerWidget, Select_avec_commandes_advanced
from comptabilite.utils import utils_ventilation
from comptabilite.widgets import Ventilation_operation


class Formulaire(FormulaireBase, ModelForm):
    ventilation = forms.CharField(label="Ventilation", required=True, widget=Ventilation_operation(attrs={}))

    class Meta:
        model = ComptaRecurrence
        fields = ["compte", "tiers", "libelle", "mode", "montant", "frequence", "date_debut", "date_fin", "observations"]
        widgets = {
            "date_debut": DatePickerWidget(),
            "date_fin": DatePickerWidget(),
            "observations": forms.Textarea(attrs={'rows': 3}),
            "tiers": Select_avec_commandes_advanced(attrs={"id_form": "tiers_form", "module_form": "parametrage.forms.tiers", "nom_objet": "un tiers", "champ_nom": "nom"}),
            "mode": Select_avec_commandes_advanced(attrs={"id_form": "modes_reglements_form", "module_form": "parametrage.forms.modes_reglements", "nom_objet": "un mode de règlement", "champ_nom": "label"}),
        }
        help_texts = {
            "date_debut": "Les échéances suivantes sont calculées à partir de cette date.",
            "date_fin": "Laissez vide pour une durée indéterminée.",
            "montant": "Si le montant varie, saisissez un montant moyen : vous pourrez corriger chaque opération après son enregistrement.",
        }

    def __init__(self, *args, **kwargs):
        self.type_operation = kwargs.pop("type")
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = "operations_recurrentes_form"
        self.helper.form_method = 'post'

        self.helper.form_class = 'form-horizontal'
        self.helper.label_class = 'col-md-2'
        self.helper.field_class = 'col-md-10'

        if self.instance.pk:
            self.type_operation = self.instance.type
        else:
            self.fields["date_debut"].initial = datetime.date.today()

        # Compte et tiers
        condition_structure = utils_structures.Get_condition(self.request.user)
        self.fields["compte"].queryset = CompteBancaire.objects.filter(condition_structure | Q(pk=self.instance.compte_id)).order_by("nom")
        self.fields["tiers"].queryset = ComptaTiers.objects.filter(condition_structure | Q(pk=self.instance.tiers_id)).order_by("nom")

        # Ventilation
        self.ventilations = list(self.instance.ventilations.all()) if self.instance.pk else []
        utils_ventilation.Preparer_widget(self.fields["ventilation"], request=self.request, type_operation=self.type_operation, ventilations=self.ventilations, avec_dates=False)
        self.fields["ventilation"].initial = utils_ventilation.En_json(self.ventilations)

        # Affichage
        self.helper.layout = Layout(
            Commandes(annuler_url="{% url 'operations_recurrentes_liste' %}", ajouter=False),
            Fieldset("Généralités",
                Field("compte"),
                Field("tiers"),
                Field("libelle"),
                Field("mode"),
                PrependedText("montant", utils_preferences.Get_symbole_monnaie()),
            ),
            Fieldset("Échéances",
                Field("frequence"),
                Field("date_debut"),
                Field("date_fin"),
            ),
            Fieldset("Ventilation",
                Field("ventilation"),
            ),
            Fieldset("Options",
                Field("observations"),
            ),
        )

    def clean_ventilation(self):
        return utils_ventilation.Valider(self.cleaned_data["ventilation"], request=self.request, type_operation=self.type_operation, existantes=self.ventilations, avec_dates=False)

    def clean(self):
        if not self.cleaned_data.get("montant"):
            self.add_error("montant", "Vous devez saisir un montant.")
            return
        date_debut, date_fin = self.cleaned_data.get("date_debut"), self.cleaned_data.get("date_fin")
        if date_debut and date_fin and date_fin < date_debut:
            self.add_error("date_fin", "La date de fin doit être postérieure à la première échéance.")
        self.instance.type = self.type_operation
        utils_ventilation.Verifier_total(self)
        return self.cleaned_data
