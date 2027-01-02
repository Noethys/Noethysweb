# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django import forms
from crispy_forms.helper import FormHelper
from core.forms.base import FormulaireBase
from core.models import LotFactures, FactureRegie, PrefixeFacture
from core.widgets import DatePickerWidget, Select_avec_commandes

CHAMPS = ("date_edition", "date_echeance", "date_limite_paiement", "lot", "regie", "prefixe", "observations")
LABELS_CHAMPS = {
    "date_edition": "Date d'émission", "date_echeance": "Date d'échéance", "date_limite_paiement": "Date limite de paiement en ligne",
    "lot": "Lot de factures", "regie": "Régie", "prefixe": "Préfixe de numéro", "observations": "Observations",
}

# Modes de saisie proposés pour chaque champ : le premier est le mode par défaut
MODES = {
    "date_edition": [("VALEUR", "À une date précise")],
    "date_echeance": [("VALEUR", "À une date précise"), ("JOURS", "Un nombre de jours après l'émission"), ("AUCUN", "Aucune échéance")],
    "date_limite_paiement": [("VALEUR", "À une date précise"), ("AUCUN", "Aucune date limite")],
    "lot": [("VALEUR", "Choisir un lot"), ("AUCUN", "Aucun lot")],
    "regie": [("VALEUR", "Choisir une régie"), ("AUCUN", "Aucune régie")],
    "prefixe": [("VALEUR", "Choisir un préfixe"), ("AUCUN", "Aucun préfixe")],
    "observations": [("VALEUR", "Remplacer"), ("AJOUTER", "Ajouter à la suite"), ("AUCUN", "Effacer")],
}


class Formulaire(FormulaireBase, forms.Form):
    date_edition = forms.DateField(label="Nouvelle date d'émission", required=False, widget=DatePickerWidget(attrs={'afficher_fleches': True}))
    date_echeance = forms.DateField(label="Nouvelle date d'échéance", required=False, widget=DatePickerWidget(attrs={'afficher_fleches': True}))
    date_echeance_jours = forms.IntegerField(label="Nombre de jours après la date d'émission", required=False, min_value=0, max_value=3650, initial=30)
    date_limite_paiement = forms.DateField(label="Nouvelle date limite de paiement en ligne", required=False, widget=DatePickerWidget(attrs={'afficher_fleches': True}))
    lot = forms.ModelChoiceField(label="Nouveau lot de factures", queryset=LotFactures.objects.all().order_by("-pk"), required=False, widget=Select_avec_commandes(
                      {"donnees_extra": {}, "url_ajax": "ajax_modifier_lot_factures",
                       "textes": {"champ": "Nom du lot", "ajouter": "Saisir un lot de factures", "modifier": "Modifier un lot de factures"}}))
    regie = forms.ModelChoiceField(label="Nouvelle régie", queryset=FactureRegie.objects.all().order_by("nom"), required=False)
    prefixe = forms.ModelChoiceField(label="Nouveau préfixe", queryset=PrefixeFacture.objects.all(), required=False)
    observations = forms.CharField(label="Nouvelles observations", required=False, widget=forms.Textarea(attrs={"rows": 2}))

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        # Les champs sont placés un par un dans le template
        self.helper = FormHelper()
        self.helper.form_tag = False

        # Pour chaque champ : case "à modifier" et mode de saisie
        for champ in CHAMPS:
            self.fields["modifier_%s" % champ] = forms.BooleanField(required=False)
            self.fields["mode_%s" % champ] = forms.ChoiceField(choices=MODES[champ], required=False)

    def Get_lignes(self):
        """ Lignes à afficher dans le template """
        return [{"code": champ, "label": LABELS_CHAMPS[champ], "modes": MODES[champ], "champ": self[champ], "champ_jours": self["date_echeance_jours"] if champ == "date_echeance" else None} for champ in CHAMPS]

    def Get_champs_modifies(self):
        return [champ for champ in CHAMPS if self.cleaned_data.get("modifier_%s" % champ)]

    def clean(self):
        for champ in self.Get_champs_modifies():
            mode = self.cleaned_data.get("mode_%s" % champ) or "VALEUR"
            self.cleaned_data["mode_%s" % champ] = mode
            if mode in ("VALEUR", "AJOUTER") and not self.cleaned_data.get(champ) and champ not in self.errors:
                self.add_error(champ, "Vous devez renseigner cette information")
            if mode == "JOURS" and self.cleaned_data.get("date_echeance_jours") is None and "date_echeance_jours" not in self.errors:
                self.add_error("date_echeance_jours", "Vous devez saisir un nombre de jours")
        return self.cleaned_data
