# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime, json
from django import forms
from django.db.models import Max
from django.utils.html import format_html
from crispy_forms.helper import FormHelper
from core.forms.base import FormulaireBase
from core.forms.select2 import Select2Widget
from core.models import LotAttestationsFiscales, Famille, AttestationFiscale
from core.widgets import DatePickerWidget, Select_avec_commandes, SelectionActivitesWidget, DateRangePickerWidget
from facturation.widgets import ChampAutomatiqueWidget

AGE_LIMITE = 6
NUMERO_MAX = 2000000000


def Calc_prochain_numero():
    """ Renvoie le prochain numéro d'attestation fiscale """
    return (AttestationFiscale.objects.aggregate(Max("numero"))["numero__max"] or 0) + 1


class Formulaire(FormulaireBase, forms.Form):
    periode = forms.CharField(label="Période", required=True, widget=DateRangePickerWidget())
    date_naiss_min = forms.DateField(label="Enfants nés à partir du", required=False, widget=DatePickerWidget(attrs={'afficher_fleches': False}), help_text="Le crédit d'impôt pour frais de garde concerne les enfants de moins de 6 ans au 1er janvier de l'année. Laissez vide pour sélectionner tous les individus, quel que soit leur âge.")
    type_donnee = forms.ChoiceField(label="Montants à prendre en compte", choices=[("REGLE_PERIODE", "Sommes réglées pendant la période"), ("REGLE", "Prestations de la période, part réglée"), ("FACTURE", "Prestations de la période, réglées ou non")], initial="REGLE_PERIODE", required=True)
    choix_selection_prestations = [("TOUTES", "Toutes les prestations individuelles"), ("ACTIVITES", "Uniquement les prestations individuelles des activités sélectionnées")]
    selection_prestations = forms.TypedChoiceField(label="Sélection des prestations", choices=choix_selection_prestations, initial="ACTIVITES", required=True)
    activites = forms.CharField(label="Activités", required=False, widget=SelectionActivitesWidget())
    date_emission = forms.DateField(label="Date d'émission", required=True, widget=DatePickerWidget(attrs={'afficher_fleches': True}))
    choix_selection_familles = [("TOUTES", "Toutes les familles"), ("FAMILLE", "Uniquement la famille sélectionnée")]
    selection_familles = forms.TypedChoiceField(label="Sélection des familles", choices=choix_selection_familles, initial="TOUTES", required=True)
    famille = forms.ModelChoiceField(label="Famille", widget=Select2Widget({"lang": "fr", "data-width": "100%"}), queryset=Famille.objects.all().order_by("nom"), required=False)
    lot_attestations_fiscales = forms.ModelChoiceField(label="Lot d'attestations fiscales", queryset=LotAttestationsFiscales.objects.all().order_by("-pk"), required=False, widget=Select_avec_commandes({
            "donnees_extra": {}, "url_ajax": "ajax_modifier_lot_attestations_fiscales",
            "textes": {"champ": "Nom du lot", "ajouter": "Saisir un lot d'attestations fiscales", "modifier": "Modifier un lot d'attestations fiscales"}}), help_text="Il est possible d'associer les attestations à un lot, c'est-à-dire un nom qui vous permettra de les retrouver plus facilement. Exemple : Attestations fiscales 2026.")
    prochain_numero = forms.CharField(label="Prochain numéro", required=True, widget=ChampAutomatiqueWidget({"label_checkbox": "Automatique", "title": "Attribuez ici le prochain numéro de la première attestation générée. Les attestations suivantes seront incrémentées automatiquement.", "type": "number"}), help_text="Le numéro est incrémenté automatiquement. Mais vous pouvez le modifier manuellement si besoin.")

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

        # Période : année précédente
        annee_precedente = datetime.date.today().year - 1
        self.fields["periode"].initial = "%s;%s" % (datetime.date(annee_precedente, 1, 1), datetime.date(annee_precedente, 12, 31))

        # Date de naissance min
        self.fields["date_naiss_min"].initial = datetime.date(annee_precedente - AGE_LIMITE, 1, 1)

        # Date d'émission
        self.fields["date_emission"].initial = datetime.date.today()

        # Prochain numéro
        self.fields["prochain_numero"].initial = Calc_prochain_numero()

        # Sélection famille
        if idfamille:
            self.fields["selection_familles"].initial = "FAMILLE"
            self.fields["famille"].initial = idfamille

    def clean_periode(self):
        date_debut, date_fin = self.cleaned_data["periode"].split(";")
        if "None" in (date_debut, date_fin) or date_debut > date_fin:
            raise forms.ValidationError("La période n'est pas valide")
        return self.cleaned_data["periode"]

    def clean_prochain_numero(self):
        numero = self.cleaned_data["prochain_numero"]
        if not numero.isdecimal() or not 0 < int(numero) <= NUMERO_MAX:
            raise forms.ValidationError("Vous devez saisir un nombre entier positif")
        return numero

    def clean(self):
        # Sélection des prestations
        if self.cleaned_data.get("selection_prestations") == "ACTIVITES":
            try:
                activites = json.loads(self.cleaned_data.get("activites") or "{}").get("ids")
            except (ValueError, AttributeError):
                activites = None
            if not activites:
                self.add_error('activites', "Vous devez cocher au moins une activité")
        # Sélection des familles
        if self.cleaned_data.get("selection_familles") == "FAMILLE" and not self.cleaned_data.get("famille"):
            self.add_error('famille', "Vous devez sélectionner une famille dans la liste")
        return self.cleaned_data
