# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import re
from django import forms
from django.conf import settings
from django.forms import ModelForm
from core.forms.base import FormulaireBase
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, HTML
from core.utils.utils_commandes import Commandes
from core.models import AdresseMail


MOTEURS = [
    {"code": "smtp", "label": "SMTP", "icone": "fa-server", "aide": "Boîte mail classique : OVH, Orange, Gmail..."},
    {"code": "microsoft365", "label": "Microsoft 365", "icone": "fa-windows", "aide": "Messagerie Outlook professionnelle"},
    {"code": "brevo", "label": "Brevo", "icone": "fa-cloud", "aide": "Service d'envoi en nombre"},
    {"code": "mailjet", "label": "Mailjet", "icone": "fa-cloud", "aide": "Service d'envoi en nombre"},
    {"code": "console", "label": "Console", "icone": "fa-terminal", "aide": "Aucun envoi : réservé au développement"},
]

# Réglages des messageries courantes. Le premier hôte est celui qui est proposé, les suivants servent à reconnaître la messagerie
MESSAGERIES = [
    {"label": "OVH", "hotes": ["smtp.mail.ovh.net", "ssl0.ovh.net"], "port": 465, "securite": "ssl"},
    {"label": "Orange", "hotes": ["smtp.orange.fr"], "port": 465, "securite": "ssl"},
    {"label": "Gmail", "hotes": ["smtp.gmail.com"], "port": 587, "securite": "starttls", "aide": "Gmail demande un mot de passe d'application, à créer dans votre compte Google : votre mot de passe habituel sera refusé."},
    {"label": "Ionos", "hotes": ["smtp.ionos.fr"], "port": 465, "securite": "ssl"},
]

# Champs secrets : (moteur, champ, paramètre dans lequel la valeur est enregistrée ou None pour le champ motdepasse)
SECRETS = [("smtp", "motdepasse", None), ("microsoft365", "client_secret", None), ("brevo", "cle_api", "api_key"), ("mailjet", "cle_api", "api_key"), ("mailjet", "cle_secrete", "api_secret")]

REGEX_GUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"


def Champ_secret(label="", help_text=""):
    return forms.CharField(label=label, required=False, strip=False, help_text=help_text, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))


class Formulaire(FormulaireBase, ModelForm):
    securite = forms.ChoiceField(label="Sécurité", choices=[("aucune", "Aucune"), ("starttls", "STARTTLS (587)"), ("ssl", "SSL/TLS (465)")], initial="ssl", required=False)
    motdepasse = Champ_secret(label="Mot de passe")
    cle_api = Champ_secret(label="Clé API")
    cle_secrete = Champ_secret(label="Clé secrète")
    tenant_id = forms.CharField(label="ID de l'annuaire", required=False)
    client_id = forms.CharField(label="ID d'application", required=False)
    client_secret = Champ_secret(label="Secret client", help_text="Saisissez la valeur du secret et non son ID. Pensez à le renouveler avant son expiration.")
    envoi_lot = forms.ChoiceField(label="Limiter l'envoi", choices=[("non", "Non"), ("oui", "Oui")], initial="non", required=False)
    nbre_mails = forms.IntegerField(label="Nombre de mails par lot", initial=50, min_value=1, required=False)
    duree_pause = forms.IntegerField(label="Durée de la pause (secondes)", initial=60, min_value=1, required=False)

    class Meta:
        model = AdresseMail
        fields = ["moteur", "adresse", "nom_adresse", "hote", "port", "utilisateur", "motdepasse", "lien_desinscription", "actif"]

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = 'adresses_mail_form'
        self.helper.form_method = 'post'
        self.helper.attrs = {"class": "co-app", "autocomplete": "off"}

        # Valeurs initiales
        parametres = self.instance.Get_parametres()
        for nom in ("tenant_id", "client_id"):
            self.fields[nom].initial = parametres.get(nom, "")
        if self.instance.pk:
            self.fields["securite"].initial = "starttls" if self.instance.use_tls else "ssl" if self.instance.use_ssl else "aucune"
        else:
            self.initial["moteur"] = "smtp"
        if "nbre_mails" in parametres:
            self.fields["envoi_lot"].initial = "oui"
            self.fields["nbre_mails"].initial = parametres["nbre_mails"]
            self.fields["duree_pause"].initial = parametres.get("duree_pause", 60)

        # Secrets déjà enregistrés : ils ne sont jamais renvoyés au navigateur
        self.secrets = {}
        for moteur, champ, parametre in SECRETS:
            valeur = parametres.get(parametre) if parametre else self.instance.motdepasse
            if self.instance.pk and moteur == self.instance.moteur and valeur:
                self.secrets[champ] = valeur
        self.initial.pop("motdepasse", None)
        self.hote_initial, self.moteur_initial = self.instance.hote, self.instance.moteur

        # Apparence
        for nom, champ in self.fields.items():
            if nom in ("lien_desinscription", "actif"):
                champ.widget.attrs["class"] = "form-check-input"
            elif nom not in ("moteur", "securite", "envoi_lot"):
                champ.widget.attrs["class"] = "form-control"
        self.fields["hote"].widget.attrs["placeholder"] = "smtp.exemple.fr"
        self.fields["tenant_id"].widget.attrs["placeholder"] = "0a1b2c3d-... ou mairie.onmicrosoft.com"
        self.fields["client_id"].widget.attrs["placeholder"] = "0a1b2c3d-0a1b-0a1b-0a1b-0a1b2c3d4e5f"

        # Affichage
        self.moteurs = [moteur for moteur in MOTEURS if moteur["code"] != "console" or settings.DEBUG or self.instance.moteur == "console"]
        self.messageries = MESSAGERIES
        self.helper.layout = Layout(
            Commandes(annuler_url="{% url 'adresses_mail_liste' %}"),
            HTML("{% include 'parametrage/adresse_mail_champs.html' %}"),
        )

    def Get_secret(self, champ):
        """ Valeur saisie, ou valeur enregistrée si le champ n'a pas été envoyé (bouton Modifier non utilisé) """
        if self.add_prefix(champ) not in self.data:
            return self.secrets.get(champ, "") if self.cleaned_data.get("moteur") == self.moteur_initial else ""
        return self.cleaned_data.get(champ) or ""

    def Verifier(self, champ, condition, message):
        """ Ajoute une erreur si la condition n'est pas remplie et si le champ n'en a pas déjà une """
        if not condition and champ not in self.errors:
            self.add_error(champ, message)

    def clean(self):
        donnees = self.cleaned_data
        moteur = donnees.get("moteur")
        parametres, motdepasse = {}, ""

        if moteur == "smtp":
            hote, port, securite = (donnees.get("hote") or "").strip(), donnees.get("port"), donnees.get("securite") or "aucune"
            motdepasse = self.Get_secret("motdepasse")
            donnees["hote"] = hote
            self.Verifier("hote", hote, "Vous devez renseigner le serveur")
            self.Verifier("port", port, "Vous devez renseigner le port")
            self.Verifier("port", not (port == 465 and securite != "ssl"), "Le port 465 nécessite la sécurité SSL/TLS")
            self.Verifier("port", not (port == 587 and securite == "ssl"), "Le port 587 nécessite la sécurité STARTTLS")
            self.Verifier("motdepasse", motdepasse or not donnees.get("utilisateur"), "Vous devez renseigner le mot de passe")
            # Le mot de passe enregistré n'est jamais envoyé à un autre serveur sans avoir été ressaisi
            if self.secrets.get("motdepasse") and "motdepasse" not in self.data and hote.lower() != (self.hote_initial or "").strip().lower():
                self.Verifier("motdepasse", False, "Le serveur a changé : cliquez sur Modifier et ressaisissez le mot de passe")
            self.instance.use_tls, self.instance.use_ssl = securite == "starttls", securite == "ssl"

        if moteur == "microsoft365":
            tenant_id, client_id = [(donnees.get(nom) or "").strip() for nom in ("tenant_id", "client_id")]
            motdepasse = self.Get_secret("client_secret").strip()
            self.Verifier("tenant_id", re.fullmatch(r"%s|[A-Za-z0-9.-]+\.[A-Za-z]{2,}" % REGEX_GUID, tenant_id), "Vous devez renseigner un ID d'annuaire valide (GUID ou domaine du tenant)")
            self.Verifier("client_id", re.fullmatch(REGEX_GUID, client_id), "Vous devez renseigner un ID d'application valide (format GUID)")
            self.Verifier("client_secret", motdepasse, "Vous devez renseigner le secret client")
            parametres.update({"tenant_id": tenant_id, "client_id": client_id})

        if moteur in ("brevo", "mailjet"):
            parametres["api_key"] = self.Get_secret("cle_api").strip()
            self.Verifier("cle_api", parametres["api_key"], "Vous devez renseigner la clé API")
        if moteur == "mailjet":
            parametres["api_secret"] = self.Get_secret("cle_secrete").strip()
            self.Verifier("cle_secrete", parametres["api_secret"], "Vous devez renseigner la clé secrète")

        if moteur in ("smtp", "microsoft365") and donnees.get("envoi_lot") == "oui":
            self.Verifier("nbre_mails", donnees.get("nbre_mails"), "Vous devez renseigner le nombre de mails par lot")
            self.Verifier("duree_pause", donnees.get("duree_pause"), "Vous devez renseigner la durée de la pause")
            parametres.update({"nbre_mails": donnees.get("nbre_mails"), "duree_pause": donnees.get("duree_pause")})

        if moteur != "smtp":
            donnees.update({"hote": None, "port": None, "utilisateur": None})
            self.instance.use_tls, self.instance.use_ssl = False, False

        # Le secret client de Microsoft 365 est enregistré dans le champ chiffré motdepasse
        donnees["motdepasse"] = motdepasse or None
        self.instance.parametres = "##".join("%s==%s" % parametre for parametre in parametres.items())
        return donnees
