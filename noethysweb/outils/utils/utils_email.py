# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging, time, re, datetime, mimetypes, json, os, base64
from urllib.parse import urlparse
logger = logging.getLogger(__name__)
from django.urls import reverse_lazy, reverse
from django.conf import settings
from django.core import mail as djangomail
from django.core import signing
from django.core.cache import cache
from django.core.mail import EmailMultiAlternatives
from django.core.validators import validate_email
from django.db.models import Q
from django.contrib import messages
from email.mime.image import MIMEImage
from core.models import Mail, Organisateur, Famille
from core.utils import utils_dates, utils_historique, utils_texte


class Validation_adresse():
    """ Validation d'une adresse mail """
    def Check(self, adresse=""):
        try:
            validate_email(adresse)
        except:
            return False
        return True


def Envoyer_model_mail(idmail=None, request=None):
    # Stoppe l'envoi si mode démo activé
    if settings.MODE_DEMO:
        messages.add_message(request, messages.ERROR, "Vous ne pouvez pas envoyer d'emails en mode démo.")
        return False

    # Importation de l'email
    mail = Mail.objects.prefetch_related('destinataires', 'pieces_jointes').select_related("adresse_exp").get(pk=idmail)

    # Backend CONSOLE (Par défaut)
    backend = 'django.core.mail.backends.console.EmailBackend'
    backend_kwargs = {}

    # Backend SMTP
    if mail.adresse_exp.moteur == "smtp":
        backend = 'django.core.mail.backends.smtp.EmailBackend'
        backend_kwargs = {
            "host": mail.adresse_exp.hote, "port": mail.adresse_exp.port, "username": mail.adresse_exp.utilisateur,
            "password": mail.adresse_exp.motdepasse,
            "use_tls": mail.adresse_exp.use_tls, #"use_ssl": mail.adresse_exp.use_ssl,
        }

    # Backend MAILJET
    if mail.adresse_exp.moteur == "mailjet":
        backend = 'anymail.backends.mailjet.EmailBackend'
        backend_kwargs = {
            "api_key": mail.adresse_exp.Get_parametre("api_key"),
            "secret_key": mail.adresse_exp.Get_parametre("api_secret"),
        }

    # Backend BREVO
    if mail.adresse_exp.moteur == "brevo":
        backend = 'anymail.backends.sendinblue.EmailBackend'
        backend_kwargs = {
            "api_key": mail.adresse_exp.Get_parametre("api_key"),
        }

    # Backend MICROSOFT 365 (API Graph + OAuth2)
    if mail.adresse_exp.moteur == "microsoft365":
        backend = 'outils.utils.backend_microsoft365.EmailBackend'
        backend_kwargs = {
            "tenant_id": mail.adresse_exp.Get_parametre("tenant_id"),
            "client_id": mail.adresse_exp.Get_parametre("client_id"),
            "client_secret": mail.adresse_exp.motdepasse,
        }

    # Recherche si envoi par lot activé
    nbre_mails_lot = mail.adresse_exp.Get_parametre("nbre_mails")
    duree_pause = mail.adresse_exp.Get_parametre("duree_pause")

    # Création de la connexion
    connection = djangomail.get_connection(backend=backend, fail_silently=False, **backend_kwargs)
    try:
        connection.open()
    except Exception as err:
        messages.add_message(request, messages.ERROR, "Connexion impossible au serveur de messagerie : %s" % err)
        return False

    # Chargement de la signature de l'utilisateur
    signature = ""
    if "{UTILISATEUR_SIGNATURE}" in mail.html:
        if request.user.signature:
            signature = request.user.signature.html
        else:
            messages.add_message(request, messages.ERROR, "Vous avez demandé à intéger une signature d'emails alors que votre profil utilisateur n'est associé à aucune signature.")
            return False

    # Récupération de l'organisateur
    organisateur = cache.get('organisateur', None)
    if not organisateur:
        organisateur = cache.get_or_set('organisateur', Organisateur.objects.filter(pk=1).first())

    # Récupération de l'URL du portail
    try:
        url_portail = request.build_absolute_uri(reverse("portail_accueil")) if request else settings.ALLOWED_HOSTS[1]
    except:
        url_portail = ""

    # Valeurs de fusion par défaut
    valeurs_defaut = {
        "{ORGANISATEUR_NOM}": organisateur.nom,
        "{ORGANISATEUR_RUE}": organisateur.rue,
        "{ORGANISATEUR_CP}": organisateur.cp,
        "{ORGANISATEUR_VILLE}": organisateur.ville,
        "{ORGANISATEUR_TEL}": organisateur.tel,
        "{ORGANISATEUR_MAIL}": organisateur.mail,
        "{ORGANISATEUR_SITE}": organisateur.site,
        "{URL_PORTAIL}": url_portail,
        "{UTILISATEUR_NOM_COMPLET}": request.user.get_full_name() if request else "",
        "{UTILISATEUR_NOM}": request.user.last_name if request else "",
        "{UTILISATEUR_PRENOM}": request.user.first_name if request else "",
        "{UTILISATEUR_SIGNATURE}": signature,
        "{DATE_LONGUE}": utils_dates.DateComplete(datetime.date.today()),
        "{DATE_COURTE}": utils_dates.ConvertDateToFR(datetime.date.today()),
    }

    # Récupère la liste des destinataires
    condition = ~Q(resultat_envoi="ok") if "NON_ENVOYE" in mail.selection else Q()
    destinataires = mail.destinataires.filter(condition)

    # Sélection d'une quantité de mails à envoyer
    if mail.selection.startswith("NON_ENVOYE_"):
        destinataires = destinataires[:int(mail.selection.replace("NON_ENVOYE_", ""))]

    # Envoi de chaque mail
    index_lot = 1
    liste_envois_succes = []
    for destinataire in destinataires:
        html = mail.html
        objet = mail.objet
        if objet == None:
            objet = ""

        # Remplacement des mots-clés
        try:
            valeurs = json.loads(destinataire.valeurs)
        except:
            valeurs = {}
        valeurs.update(valeurs_defaut)
        for motcle, valeur in valeurs.items():
            if isinstance(valeur, float) or isinstance(valeur, int):
                valeur = str(valeur)
            html = html.replace(motcle, valeur or "")
            objet = objet.replace(motcle, valeur or "")

        # Recherche et remplacement des images intégrées
        images_integrees = []  # Liste de (contenu_binaire, sous_type)

        def Remplacer_image(match):
            balise, src = match.group(0), match.group(1)
            contenu, sous_type = None, None
            try:
                if src.startswith("data:"):
                    # Image en base64 (collage direct)
                    m = re.match(r"data:image/([\w.+-]+);base64,(.+)", src, re.S)
                    if m:
                        sous_type, contenu = m.group(1), base64.b64decode(m.group(2))
                else:
                    chemin = urlparse(src).path
                    if chemin.startswith(settings.MEDIA_URL):
                        # Image hébergée sur le serveur (upload Summernote)
                        racine = os.path.normpath(settings.MEDIA_ROOT)
                        chemin_local = os.path.normpath(os.path.join(racine, chemin[len(settings.MEDIA_URL):]))
                        if chemin_local.startswith(racine + os.sep) and os.path.isfile(chemin_local):
                            with open(chemin_local, "rb") as fp:
                                contenu = fp.read()
            except Exception as err:
                logger.error("Erreur sur l'insertion d'une image intégrée dans un email : %s" % err)
            if not contenu:
                # Image externe ou illisible : on conserve le lien d'origine
                return balise
            images_integrees.append((contenu, sous_type))
            return balise.replace('src="%s"' % src, 'src="cid:image%d"' % (len(images_integrees) - 1))

        html = re.sub(r'<img\b[^>]*?\ssrc="([^"]+)"', Remplacer_image, html)

        # Ajout du lien de désinscription
        headers = {}
        if mail.adresse_exp.lien_desinscription and destinataire.famille_id and len(destinataires) > 1 and request:
            url_desinscription = Generation_lien_desinscription(request=request, idfamille=destinataire.famille_id, adresse=destinataire.adresse)
            html += "<br><hr><p style='font-size: 12px;'>Si vous ne souhaitez plus recevoir nos mails groupés, cliquez sur le lien suivant : <a href='%s'>Désinscription</a></p>" % url_desinscription
            headers = {"List-Unsubscribe-Post": "List-Unsubscribe=One-Click", "List-Unsubscribe": url_desinscription}

        # Création du message
        message = EmailMultiAlternatives(subject=objet, body=utils_texte.Textify(html), from_email=mail.adresse_exp.adresse, to=[destinataire.adresse], connection=connection, headers=headers)
        message.mixed_subtype = 'related'
        message.attach_alternative(html, "text/html")

        # Création des images intégrées
        for index, (contenu, sous_type) in enumerate(images_integrees):
            msg_img = MIMEImage(contenu, _subtype=sous_type) if sous_type else MIMEImage(contenu)
            msg_img.add_header("Content-ID", "<image%d>" % index)
            msg_img.add_header("Content-Disposition", "inline", filename="image%d" % index)
            message.attach(msg_img)

        # Rattachement des pièces jointes
        for piece in mail.pieces_jointes.all():
            with open(settings.MEDIA_ROOT + "/" + piece.fichier.name, "rb") as f:
                contenu_fichier = f.read()
            message.attach("%s%s" % (piece.nom, os.path.splitext(piece.fichier.name)[1]), contenu_fichier, mimetypes.guess_type(piece.fichier.name)[0])

        # Rattachement des documents joints
        for document in destinataire.documents.all():
            with open(settings.MEDIA_ROOT + "/" + document.fichier.name, "rb") as f:
                contenu_fichier = f.read()
            message.attach("%s%s" % (document.nom, os.path.splitext(document.fichier.name)[1]), contenu_fichier, mimetypes.guess_type(document.fichier.name)[0])

        # Envoie le mail
        try:
            resultat = message.send()
        except Exception as err:
            resultat = err
            logger.error(str(err))

        # Mémorise le résultat de l'envoi dans la DB
        destinataire.date_envoi = datetime.datetime.now()
        destinataire.resultat_envoi = "ok" if resultat == 1 else str(resultat)[:300]
        destinataire.save()

        if resultat == 1:
            liste_envois_succes.append(destinataire)

            # Mémorise l'envoi dans l'historique
            utils_historique.Ajouter(titre="Envoi d'un email", detail=objet, utilisateur=request.user if request else None, famille=destinataire.famille_id,
                                     individu=destinataire.individu_id, collaborateur=destinataire.collaborateur_id, objet="Email", idobjet=mail.pk, classe="Mail")

        # Pause si envoi par lot activé
        if nbre_mails_lot and len(destinataires) > 1:
            if index_lot >= int(nbre_mails_lot):
                time.sleep(int(duree_pause))
                index_lot = 0
            index_lot += 1

    connection.close()
    return liste_envois_succes


def Envoyer_mail_test(request=None, dict_options={}):
    """ Pour tester une adresse d'expédition en envoyant un mail de test """
    logger.debug("Envoi d'un email de test...")

    # Backend CONSOLE (Par défaut)
    backend = 'django.core.mail.backends.console.EmailBackend'
    backend_kwargs = {}

    # Backend SMTP
    if dict_options["moteur"] == "smtp":
        backend = 'django.core.mail.backends.smtp.EmailBackend'
        backend_kwargs = {"host": dict_options["hote"], "port": dict_options["port"], "username": dict_options["utilisateur"], "password": dict_options["motdepasse"], "use_tls": dict_options["use_tls"]}

    # Backend MAILJET
    if dict_options["moteur"] == "mailjet":
        backend = 'anymail.backends.mailjet.EmailBackend'
        backend_kwargs = {"api_key": dict_options["cle_api"], "secret_key": dict_options["cle_secrete"],}

    # Backend BREVO
    if dict_options["moteur"] == "brevo":
        backend = 'anymail.backends.sendinblue.EmailBackend'
        backend_kwargs = {"api_key": dict_options["cle_api"]}

    # Backend MICROSOFT 365 (API Graph + OAuth2)
    if dict_options["moteur"] == "microsoft365":
        backend = 'outils.utils.backend_microsoft365.EmailBackend'
        backend_kwargs = {"tenant_id": dict_options["tenant_id"], "client_id": dict_options["client_id"], "client_secret": dict_options["client_secret"]}

    # Création de la connexion
    connection = djangomail.get_connection(backend=backend, fail_silently=False, **backend_kwargs)
    try:
        connection.open()
        logger.debug("Connexion au serveur de messagerie réussi...")
    except Exception as err:
        return "Connexion impossible au serveur de messagerie : %s" % err

    # Création du message
    message = EmailMultiAlternatives(subject="Test de messagerie", body="Ceci est un message test.", from_email=dict_options["adresse"], to=[dict_options["adresse_destination"]], connection=connection)

    # Envoie le mail
    try:
        resultat = message.send()
        logger.debug("Email envoyé...")
    except Exception as err:
        resultat = err

    connection.close()
    return "Message envoyé avec succès." if resultat else resultat


def Generation_lien_desinscription(request=None, idfamille=None, adresse=None):
    """ Génère un lien de désinscription aux mails groupés pour les emails """
    valeur = signing.dumps({"pk": str(idfamille), "mail": adresse})
    url = request.build_absolute_uri(reverse("desinscription", args=[valeur]))
    return url


def Verifie_signature_desinscription(valeur=None):
    """ Décrypte la valeur de l'URL pour désinscrire la famille des mails groupés"""
    try:
        data = signing.loads(valeur)
        famille = Famille.objects.get(pk=int(data["pk"]))
        if famille.mail == data["mail"] and not famille.email_blocage:
            return True
    except:
        pass
    return False


def Desinscription(valeur=None):
    """ Confirmation désinscription de la famille aux mails groupés"""
    try:
        data = signing.loads(valeur)
        famille = Famille.objects.get(pk=int(data["pk"]))
        if famille.mail == data["mail"]:
            famille.email_blocage = True
            famille.save()
            return True
    except:
        pass
    return False
