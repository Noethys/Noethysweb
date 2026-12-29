# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django.db.models import Max
from django.forms import ModelForm
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Fieldset
from crispy_forms.bootstrap import Field, PrependedText
from core.forms.base import FormulaireBase
from core.utils import utils_preferences
from core.utils.utils_commandes import Commandes
from core.models import CompteBancaire, ComptaCloture, ComptaOperation
from core.widgets import DatePickerWidget


class Formulaire(FormulaireBase, ModelForm):
    class Meta:
        model = CompteBancaire
        fields = ["nom", "numero", "defaut", "raison", "code_etab", "code_guichet",
                  "cle_rib", "cle_iban", "iban", "bic", "code_ics", "dft_titulaire",
                  "dft_iban", "structure", "adresse_service", "adresse_rue", "adresse_numero",
                  "adresse_batiment", "adresse_etage", "adresse_boite", "adresse_cp",
                  "adresse_ville", "adresse_pays", "code_compta", "code_journal", "solde_initial", "date_solde_initial"]
        widgets = {
            "date_solde_initial": DatePickerWidget(),
        }
        labels = {
            "numero" : "Numéro de compte",
        }
        help_texts = {
            "code_ics": "Le Identifiant Créancier SEPA qui vous a été communiqué par votre banque ou votre trésorerie. Exemple : FR12Z99123456.",
            "raison": "Nom du créancier. Exemple : Ville de Brest.",
            "adresse_service": "Identité du destinataire ou du service. Exemple : Service comptabilité.",
            "adresse_rue": "Libellé de la voie sans le numéro. Exemple : Rue des alouettes.",
            "adresse_numero": "Numéro de la voie. Exemple : 14.",
            "adresse_batiment": "Nom de l'immeuble, du bâtiment ou de la résidence, etc... Exemple : Résidence les acacias.",
            "adresse_etage": "Numéro de l'étage, de l'annexe, etc... Exemple : Etage 4.",
            "adresse_boite": "Boîte postale, tri service arrivée, etc... Exemple : BP64.",
            "adresse_cp": "Code postal. Exemple : 29200.",
            "adresse_ville": "Nom de la ville. Exemple : BREST.",
            "adresse_pays": "Code du pays. Exemple : FR.",
            "nom": "Saisissez le nom du compte bancaire. Exemples : Compte principal, Régie cantine...",
            "numero": "Saisissez le numéro de compte (11 caractères du RIB).",
            "defaut": "Cochez cette case pour que ce compte soit proposé par défaut.",
            "code_etab": "Saisissez le code établissement (code banque à 5 chiffres du RIB).",
            "code_guichet": "Saisissez le code guichet (5 chiffres du RIB).",
            "cle_rib": "Saisissez la clé RIB (2 chiffres).",
            "cle_iban": "Saisissez la clé IBAN (les 2 chiffres qui suivent 'FR' au début de l'IBAN).",
            "iban": "Saisissez l'IBAN complet sans espaces. Exemple : FR7630001007941234567890185. Il est indispensable pour les prélèvements.",
            "bic": "Saisissez le code BIC de la banque. Exemple : BDFEFRPPCCT. Il est indispensable pour les prélèvements.",
            "dft_titulaire": "Uniquement pour les prélèvements au format 'Secteur public DFT' : saisissez le nom du titulaire du compte de dépôt de fonds au Trésor (DFT). Exemple : Régie cantine Ville de Brest.",
            "dft_iban": "Uniquement pour les prélèvements au format 'Secteur public DFT' : saisissez l'IBAN du compte de dépôt de fonds au Trésor (DFT).",
            "code_compta": "Compte utilisé pour l'export des écritures de trésorerie. Exemple : 512000.",
            "code_journal": "Journal utilisé pour l'export des écritures de trésorerie. Exemple : BQ.",
            "solde_initial": "Solde du compte avant la première opération saisie dans la comptabilité. Il est compris dans les soldes, mais pas dans les recettes ni dans le résultat.",
            "date_solde_initial": "Le solde initial est celui du début de cette journée. Aucune opération de trésorerie ne pourra être saisie à une date antérieure.",
            "structure": "Sélectionnez la structure associée à ce compte. Laissez 'Toutes les structures' pour que ce compte soit disponible dans toutes les structures.",
        }

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = "comptes_bancaires_form"
        self.helper.form_method = "post"

        self.helper.form_class = "form-horizontal"
        self.helper.label_class = "col-md-2"
        self.helper.field_class = "col-md-10"

        # Définir comme valeur par défaut
        self.fields["defaut"].label = "Définir comme compte par défaut"
        if len(CompteBancaire.objects.all()) == 0 or self.instance.defaut == True:
            self.fields["defaut"].initial = True
            self.fields["defaut"].disabled = True

        # Affichage
        self.helper.layout = Layout(
            Commandes(annuler_url="{% url 'comptes_bancaires_liste' %}"),
            Fieldset("Généralités",
                Field("nom"),
                Field("defaut"),
            ),
            Fieldset("Coordonnées bancaires",
                Field("numero"),
                Field("code_etab"),
                Field("code_guichet"),
                Field("cle_rib"),
                Field("cle_iban"),
                Field("iban"),
                Field("bic"),
            ),
            Fieldset("Identification du créancier pour les prélèvements",
                Field("code_ics"),
                Field("raison"),
                Field("adresse_service"),
                Field("adresse_numero"),
                Field("adresse_rue"),
                Field("adresse_batiment"),
                Field("adresse_etage"),
                Field("adresse_boite"),
                Field("adresse_cp"),
                Field("adresse_ville"),
                Field("adresse_pays"),
                Field("dft_titulaire"),
                Field("dft_iban"),
            ),
            Fieldset("Comptabilité",
                PrependedText("solde_initial", utils_preferences.Get_symbole_monnaie()),
                Field("date_solde_initial"),
                Field("code_compta"),
                Field("code_journal"),
            ),
            Fieldset("Structure associée",
                Field("structure"),
            ),
        )

    def clean(self):
        solde, date = self.cleaned_data.get("solde_initial"), self.cleaned_data.get("date_solde_initial")
        if "solde_initial" in self.errors or "date_solde_initial" in self.errors:
            return self.cleaned_data
        if solde is not None and not date:
            self.add_error("date_solde_initial", "Indiquez la date du solde initial.")
        elif date and solde is None:
            self.add_error("solde_initial", "Indiquez le solde initial. Saisissez 0 si le compte était vide.")
        elif date and date > datetime.date.today():
            self.add_error("date_solde_initial", "Cette date ne peut pas être postérieure à la date du jour.")

        if self.instance.pk and not self.errors:
            # Les opérations antérieures seraient comptées deux fois
            nbre = ComptaOperation.objects.filter(compte_id=self.instance.pk, date__lt=date).count() if date else 0
            if nbre:
                self.add_error("date_solde_initial", "Ce compte a %s avant cette date. Choisissez une date antérieure." % ("%d opérations" % nbre if nbre > 1 else "une opération"))
            # Un exercice clos ne doit plus changer
            ancien = CompteBancaire.objects.filter(pk=self.instance.pk).values_list("solde_initial", "date_solde_initial").first()
            cloture = ComptaCloture.objects.filter(compte_id=self.instance.pk).aggregate(date=Max("date"))["date"]
            if cloture and ancien != (solde, date) and any(d and d <= cloture for d in (date, ancien[1])):
                self.add_error("solde_initial", "Le solde initial ne peut plus être modifié : l'exercice est clos jusqu'au %s." % cloture.strftime("%d/%m/%Y"))
        return self.cleaned_data
