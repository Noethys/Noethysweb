# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging, time, re, datetime, mimetypes, json, os, base64
from urllib.parse import urlparse
logger = logging.getLogger(__name__)
from django.urls import reverse_lazy, reverse
from django.conf import settings
from django.core import signing
from django.core.cache import cache
from django.core.mail import EmailMultiAlternatives
from django.core.validators import validate_email
from django.db.models import Q
from django.contrib import messages
from core.models import Mail, Organisateur, Famille
from core.utils import utils_dates, utils_historique, utils_texte
from outils.utils import utils_adresse_exp
from outils.utils.utils_email_images import EmailAvecImages


def Get_chemin_media_securise(nom_relatif=""):
    """ Renvoie le chemin absolu d'un fichier situé dans MEDIA_ROOT, ou None si le chemin tente de
        sortir de ce répertoire (protection contre les traversées de chemin du type '../'). """
    racine = os.path.normpath(settings.MEDIA_ROOT)
    chemin = os.path.normpath(os.path.join(racine, (nom_relatif or "").lstrip("/\\")))
    if chemin != racine and not chemin.startswith(racine + os.sep):
        return None
    return chemin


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

    # Recherche si envoi par lot activé
    nbre_mails_lot = mail.adresse_exp.Get_parametre("nbre_mails")
    duree_pause = mail.adresse_exp.Get_parametre("duree_pause")

    # Création de la connexion
    connection = utils_adresse_exp.Get_connexion(mail.adresse_exp)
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
        message = EmailAvecImages(subject=objet, body=utils_texte.Textify(html), from_email=mail.adresse_exp.Get_expediteur(), to=[destinataire.adresse], connection=connection, headers=headers)
        message.attach_alternative(html, "text/html")

        # Création des images intégrées (compatible Django < 6 et >= 6)
        for index, (contenu, sous_type) in enumerate(images_integrees):
            message.Ajouter_image(contenu=contenu, cid="image%d" % index, nom_fichier="image%d" % index, sous_type=sous_type)

        # Rattachement des pièces jointes
        for piece in mail.pieces_jointes.all():
            chemin_piece = Get_chemin_media_securise(piece.fichier.name)
            if not chemin_piece:
                logger.error("Pièce jointe ignorée (chemin de fichier non autorisé) : %s", piece.fichier.name)
                continue
            with open(chemin_piece, "rb") as f:
                contenu_fichier = f.read()
            message.attach("%s%s" % (piece.nom, os.path.splitext(piece.fichier.name)[1]), contenu_fichier, mimetypes.guess_type(piece.fichier.name)[0])

        # Rattachement des documents joints
        for document in destinataire.documents.all():
            chemin_document = Get_chemin_media_securise(document.fichier.name)
            if not chemin_document:
                logger.error("Document joint ignoré (chemin de fichier non autorisé) : %s", document.fichier.name)
                continue
            with open(chemin_document, "rb") as f:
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


def Envoyer_mail_test(adresse_exp=None, destination=""):
    """ Pour tester une adresse d'expédition en envoyant un mail de test. Renvoie (succès, message) """
    if settings.MODE_DEMO:
        return False, "Vous ne pouvez pas envoyer d'emails en mode démo."

    logger.debug("Envoi d'un email de test...")
    connection = utils_adresse_exp.Get_connexion(adresse_exp, timeout=15)
    try:
        connection.open()
    except Exception as err:
        logger.debug("Email de test : connexion impossible : %s" % err)
        return False, "Connexion impossible au serveur de messagerie. %s" % utils_adresse_exp.Traduire_erreur(err)

    try:
        message = EmailMultiAlternatives(subject="Test de messagerie", body="Ceci est un message test.", from_email=adresse_exp.Get_expediteur(), to=[destination], connection=connection)
        nbre_envois = message.send()
    except Exception as err:
        logger.debug("Email de test : envoi impossible : %s" % err)
        return False, "L'envoi a échoué. %s" % utils_adresse_exp.Traduire_erreur(err)
    finally:
        connection.close()

    if not nbre_envois:
        return False, "Le message n'a pas été envoyé."
    return True, "Email de test envoyé à %s. Vérifiez sa réception, y compris dans les indésirables." % destination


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
