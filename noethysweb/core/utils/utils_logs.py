# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Masque les mots de passe et les clés enregistrés en clair dans les fichiers debug.log (adresses d'expédition et configurations SMS) """

import glob, logging, os, re
from django.conf import settings

logger = logging.getLogger(__name__)

# Actions concernées : libellé de l'action et libellés des champs. Une valeur peut contenir une virgule : elle s'arrête au libellé suivant
ACTIONS = (
    ("une adresse d'expédition", ("Adresse d'envoi", "Mot de passe", "Hôte", "Port", "SSL", "TLS", "Utilisateur", "Adresse affichée", "Moteur", "Paramètres", "Actif",
                                  "Insérer un lien de désinscription dans les mails groupés")),
    ("une configuration SMS", ("Moteur", "Token", "Nom de l'expéditeur", "Nbre caractères max.", "Montant unitaire", "Solde de SMS", "Nom du compte", "Identifiant", "Mot de passe")),
)
SECRETS = ("Mot de passe", "Paramètres", "Token")


def Get_regex():
    """ Le fichier est en UTF-8 sous Linux et en cp1252 sous Windows : la recherche se fait donc sur les octets, dans les deux encodages """
    resultats = []
    for encodage in ("utf-8", "cp1252"):
        for action, libelles in ACTIONS:
            ligne = re.compile(rb"^\[DEBUG [^\]\r\n]* crud\][^\r\n]* : (?:Ajouter|Modifier) %s \(([^\r\n]*)\)[^)\r\n]*\r?$" % re.escape(action.encode(encodage)), re.MULTILINE)
            secret = re.compile(rb"(?:^|, )(?:%s)=(.+?)(?=$|, (?:%s)=)" % (b"|".join(libelle.encode(encodage) for libelle in SECRETS), b"|".join(re.escape(libelle.encode(encodage)) for libelle in libelles)))
            resultats.append((ligne, secret))
    return resultats


def Get_fichiers():
    """ Fichiers de log de l'application, y compris les anciens (debug.log.1, debug.log.2...) """
    chemins = [handler["filename"] for handler in settings.LOGGING.get("handlers", {}).values() if handler.get("filename")]
    chemins.append(os.path.join(settings.BASE_DIR, "debug.log"))
    fichiers = set()
    for chemin in chemins:
        racine, extension = os.path.splitext(str(chemin))
        fichiers.update(os.path.abspath(fichier) for fichier in glob.glob("%s*%s*" % (glob.escape(racine), glob.escape(extension))) if os.path.isfile(fichier) and not fichier.endswith((".gz", ".zip")))
    return sorted(fichiers)


def Masquer_fichier(chemin):
    """ Remplace chaque secret par le même nombre d'astérisques, à sa place dans le fichier : le reste du fichier n'est pas réécrit,
    l'application peut donc continuer à y ajouter des lignes pendant l'opération. Renvoie le nombre de secrets masqués """
    with open(chemin, "rb") as fichier:
        contenu = fichier.read()
    positions = set()
    for regex_ligne, regex_secret in Get_regex():
        for ligne in regex_ligne.finditer(contenu):
            for secret in regex_secret.finditer(ligne.group(1)):
                if secret.group(1) not in (b"None", b"(masqu\xc3\xa9)", b"(masqu\xe9)") and secret.group(1).strip(b"*"):
                    positions.add((ligne.start(1) + secret.start(1), len(secret.group(1))))
    if positions:
        with open(chemin, "r+b") as fichier:
            for position, longueur in sorted(positions):
                fichier.seek(position)
                fichier.write(b"*" * longueur)
    return len(positions)


def Masquer_secrets():
    """ Renvoie (nombre de secrets masqués, liste des fichiers inaccessibles) """
    nbre, erreurs = 0, []
    for chemin in Get_fichiers():
        try:
            nbre += Masquer_fichier(chemin)
        except OSError as err:
            logger.warning("Nettoyage du fichier de log impossible : %s" % err)
            erreurs.append(chemin)
    return nbre, erreurs
