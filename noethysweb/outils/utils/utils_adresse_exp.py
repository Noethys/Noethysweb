# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Connexion à la messagerie d'une adresse d'expédition : utilisée par tous les envois d'emails et par l'email de test """

import smtplib, socket, ssl
from django.core import mail as djangomail


def Get_connexion(adresse_exp=None, timeout=None):
    """ Renvoie la connexion (non ouverte) correspondant au moteur de l'adresse d'expédition """
    # Backend CONSOLE (Par défaut)
    backend, parametres = "django.core.mail.backends.console.EmailBackend", {}

    if adresse_exp.moteur == "smtp":
        backend = "django.core.mail.backends.smtp.EmailBackend"
        parametres = {
            "host": adresse_exp.hote, "port": adresse_exp.port, "username": adresse_exp.utilisateur, "password": adresse_exp.motdepasse,
            # STARTTLS et SSL sont incompatibles entre eux
            "use_tls": adresse_exp.use_tls, "use_ssl": adresse_exp.use_ssl and not adresse_exp.use_tls,
        }
        if timeout:
            parametres["timeout"] = timeout

    if adresse_exp.moteur == "mailjet":
        backend = "anymail.backends.mailjet.EmailBackend"
        parametres = {"api_key": adresse_exp.Get_parametre("api_key"), "secret_key": adresse_exp.Get_parametre("api_secret")}

    if adresse_exp.moteur == "brevo":
        backend = "anymail.backends.sendinblue.EmailBackend"
        parametres = {"api_key": adresse_exp.Get_parametre("api_key")}

    # API Graph + OAuth2
    if adresse_exp.moteur == "microsoft365":
        backend = "outils.utils.backend_microsoft365.EmailBackend"
        parametres = {"tenant_id": adresse_exp.Get_parametre("tenant_id"), "client_id": adresse_exp.Get_parametre("client_id"), "client_secret": adresse_exp.motdepasse}

    return djangomail.get_connection(backend=backend, fail_silently=False, **parametres)


def Traduire_erreur(err):
    """ Renvoie un message compréhensible à partir d'une erreur de messagerie """
    if isinstance(err, smtplib.SMTPAuthenticationError):
        texte = "Identifiants refusés par le serveur. Vérifiez l'utilisateur et le mot de passe."
    elif isinstance(err, smtplib.SMTPNotSupportedError):
        texte = "Le serveur ne propose pas ce type de connexion. Vérifiez la sécurité et le port."
    elif isinstance(err, smtplib.SMTPSenderRefused):
        texte = "Le serveur refuse cette adresse d'envoi."
    elif isinstance(err, smtplib.SMTPRecipientsRefused):
        texte = "Le serveur refuse l'adresse de destination."
    elif isinstance(err, ssl.SSLCertVerificationError):
        texte = "Le certificat du serveur n'est pas valide. Vérifiez le nom du serveur."
    elif isinstance(err, (ssl.SSLError, smtplib.SMTPServerDisconnected)):
        texte = "La connexion sécurisée a échoué. Vérifiez que la sécurité choisie correspond au port."
    elif isinstance(err, socket.gaierror):
        texte = "Serveur introuvable. Vérifiez le nom du serveur."
    elif isinstance(err, TimeoutError):
        texte = "Le serveur ne répond pas. Vérifiez le nom du serveur, la sécurité et le port."
    elif isinstance(err, ConnectionRefusedError):
        texte = "Le serveur refuse la connexion sur ce port."
    else:
        return str(err) or type(err).__name__
    return "%s (%s)" % (texte, err)
