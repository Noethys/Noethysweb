# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django import forms
from django.utils.html import format_html
from crispy_forms.helper import FormHelper
from core.forms.base import FormulaireBase
from core.forms.select2 import Select2MultipleWidget, Select2Widget
from core.models import LotRappels, Famille, LotFactures
from core.utils import utils_parametres
from core.widgets import DatePickerWidget, Select_avec_commandes, SelectionActivitesWidget, DateRangePickerWidget
from facturation.utils.utils_rappels import CHOIX_IMPAYES


class Formulaire(FormulaireBase, forms.Form):
    date_reference = forms.DateField(label="Date de référence", required=True, widget=DatePickerWidget(attrs={'afficher_fleches': True}), help_text="Les impayés sont recherchés à cette date. Elle apparaît sur la lettre : Situation au...")
    impayes = forms.ChoiceField(label="Prestations à prendre en compte", choices=CHOIX_IMPAYES, required=True)
    lot_rappels = forms.ModelChoiceField(label="Lot de rappels", queryset=LotRappels.objects.all().order_by("-pk"), required=False, widget=Select_avec_commandes({
            "donnees_extra": {}, "url_ajax": "ajax_modifier_lot_rappels",
            "textes": {"champ": "Nom du lot", "ajouter": "Saisir un lot de rappels", "modifier": "Modifier un lot de rappels"}}), help_text="Il est possible d'associer les lettres à un lot, c'est-à-dire un nom qui vous permettra de les retrouver plus facilement. Exemple : Rappels janvier 2027.")
    date_emission = forms.DateField(label="Date d'émission", required=True, widget=DatePickerWidget(attrs={'afficher_fleches': True}), help_text="Date de la lettre. Le nombre de jours de retard est calculé jusqu'à cette date.")
    choix_categories = [("consommation", "Consommations"), ("cotisation", "Adhésions"), ("location", "Locations"), ("autre", "Autres"), ]
    categories = forms.MultipleChoiceField(label="Catégories de prestations", widget=Select2MultipleWidget(), choices=choix_categories, required=True)
    activites = forms.CharField(label="Activités", required=False, widget=SelectionActivitesWidget(), help_text="Cochez les activités ou les groupes d'activités dont les impayés sont à relancer.")
    choix_selection_familles = [("TOUTES", "Toutes les familles"), ("FAMILLE", "Uniquement la famille sélectionnée"),
                                ("SANS_PRESTATION", "Uniquement les familles qui n'ont pas de prestations sur une période donnée"),
                                ("ABSENT_LOT_FACTURES", "Uniquement les familles qui n'ont aucune facture dans un lot de factures donné")]
    selection_familles = forms.TypedChoiceField(label="Sélection des familles", choices=choix_selection_familles, initial="TOUTES", required=False)
    famille = forms.ModelChoiceField(label="Famille", widget=Select2Widget(), queryset=Famille.objects.all().order_by("nom"), required=False)
    periode = forms.CharField(label="Période sans prestations", required=False, widget=DateRangePickerWidget())
    lot_factures = forms.ModelChoiceField(label="Lot de factures", widget=Select2Widget(), queryset=LotFactures.objects.all().order_by("-pk"), required=False)

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop('request', None)
        idfamille = kwargs.pop('idfamille', None)
        super(Formulaire, self).__init__(*args, **kwargs)

        # Les champs sont placés un par un dans le template (labels au-dessus des champs)
        self.helper = FormHelper()
        self.helper.form_tag = False

        # L'aide de chaque champ est affichée dans une infobulle à côté du label
        for field in self.fields.values():
            if field.help_text:
                field.label = format_html("{} <i class='fa fa-question-circle-o gf_aide' title='{}' aria-hidden='true'></i>", field.label, field.help_text)

        # Dates de référence et d'émission
        self.fields["date_reference"].initial = datetime.date.today()
        self.fields["date_emission"].initial = datetime.date.today()

        # Impayés à prendre en compte
        impayes = utils_parametres.Get(nom="impayes", categorie="generation_rappels", utilisateur=self.request.user, valeur="ECHEANCE")
        self.fields["impayes"].initial = impayes if impayes in dict(CHOIX_IMPAYES) else "ECHEANCE"

        # Catégories
        self.fields["categories"].initial = ["consommation", "cotisation", "location", "autre"]

        # Sélection famille
        if idfamille:
            self.fields["selection_familles"].initial = "FAMILLE"
            self.fields["famille"].initial = idfamille

    def clean(self):
        # Sélection des familles
        selection_familles = self.cleaned_data.get("selection_familles")
        if selection_familles == "FAMILLE" and not self.cleaned_data.get("famille"):
            self.add_error('famille', "Vous devez sélectionner une famille dans la liste")
        if selection_familles == "SANS_PRESTATION" and not self.cleaned_data.get("periode"):
            self.add_error('periode', "Vous devez sélectionner une période")
        if selection_familles == "ABSENT_LOT_FACTURES" and not self.cleaned_data.get("lot_factures"):
            self.add_error('lot_factures', "Vous devez sélectionner un lot de factures dans la liste")
        return self.cleaned_data
