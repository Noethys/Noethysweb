# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import io, hashlib, logging
logger = logging.getLogger(__name__)
from django.conf import settings
from django.contrib.staticfiles import finders
from django.core.cache import cache
from django.db import connection
from PIL import Image, ImageOps
from core.models import Organisateur
from core.utils import utils_portail

# Tailles autorisées (liste fermée pour éviter la génération d'images de taille arbitraire)
TAILLES_ICONES = (180, 192, 512)

# Part du carré occupée par le logo selon la variante
MARGES = {"any": 0.80, "maskable": 0.60, "apple": 0.75}

# Icônes Noethysweb utilisées par défaut
ICONES_STATIQUES = {"any": "portail/pwa/icon-512.png", "maskable": "portail/pwa/icon-maskable-512.png", "apple": "portail/pwa/apple-touch-icon.png"}

COULEUR_THEME = "#3c8dbc"

# Au-delà, l'image de l'organisateur n'est pas traitée (protection mémoire) et l'icône par défaut est utilisée
PIXELS_MAX = 25000000


def Get_parametres_portail():
    """ Paramètres du portail (même cache que les vues du portail) """
    parametres_portail = cache.get("parametres_portail")
    if not parametres_portail:
        parametres_portail = utils_portail.Get_dict_parametres()
        cache.set("parametres_portail", parametres_portail, 30)
    return parametres_portail


def Get_organisateur():
    """ Organisateur (même cache que les vues du portail) """
    organisateur = cache.get("organisateur")
    if not organisateur:
        organisateur = Organisateur.objects.filter(pk=1).first()
        cache.set("organisateur", organisateur)
    return organisateur


def Is_actif():
    return bool(Get_parametres_portail().get("pwa_actif", False))


def Get_source_icone(organisateur=None, parametres_portail=None):
    """ Renvoie la source de l'icône : 'icone', 'logo' ou 'noethysweb' """
    if organisateur and getattr(organisateur, "icone_application", None):
        return "icone"
    if organisateur and organisateur.logo and parametres_portail.get("pwa_icone_source", "LOGO") == "LOGO":
        return "logo"
    return "noethysweb"


def Get_version_icones():
    """ Clé de version des icônes : change dès que l'icône, le logo ou le paramétrage change """
    organisateur = Get_organisateur()
    parametres_portail = Get_parametres_portail()
    source = Get_source_icone(organisateur, parametres_portail)
    elements = [source]
    if source == "icone":
        elements.append(organisateur.icone_application.name)
    elif source == "logo":
        elements.append(organisateur.logo.name)
    return hashlib.sha1("|".join(elements).encode("utf-8")).hexdigest()[:10]


def _Ouvrir_image(champ):
    """ Ouvre une image stockée (compatible avec tous les storages) """
    with champ.open("rb") as fichier:
        image = Image.open(fichier)
        if image.width * image.height > PIXELS_MAX:
            raise ValueError("Image trop grande (%dx%d)" % image.size)
        image.draft("RGB", (1024, 1024))
        image = ImageOps.exif_transpose(image).convert("RGBA")
        image.thumbnail((1024, 1024), Image.LANCZOS)
    return image


def _Icone_statique(taille, variante):
    chemin = finders.find(ICONES_STATIQUES[variante])
    with open(chemin, "rb") as fichier:
        image = Image.open(fichier).convert("RGBA")
        image.load()
    return image.resize((taille, taille), Image.LANCZOS)


def _Icone_depuis_logo(logo, taille, variante):
    """ Place le logo au centre d'un carré blanc avec une marge """
    # Supprime les marges transparentes ou blanches autour du logo
    fond = Image.new("RGBA", logo.size, (255, 255, 255, 255))
    fond.alpha_composite(logo)
    bbox = ImageOps.invert(fond.convert("L")).getbbox()
    if bbox:
        logo = logo.crop(bbox)

    cible = int(taille * MARGES[variante])
    logo.thumbnail((cible, cible), Image.LANCZOS)

    icone = Image.new("RGBA", (taille, taille), (255, 255, 255, 255))
    icone.alpha_composite(logo, ((taille - logo.width) // 2, (taille - logo.height) // 2))
    return icone


def _Icone_depuis_icone(image, taille, variante):
    """ Icône carrée chargée par l'organisateur : pleine page, réduite pour la variante maskable """
    image = image.resize((taille, taille), Image.LANCZOS)
    fond = Image.new("RGBA", (taille, taille), (255, 255, 255, 255))
    fond.alpha_composite(image)
    if variante != "maskable":
        return fond

    # Zone de sécurité Android : icône réduite à 80 % sur la couleur du coin de l'image
    couleur_fond = fond.getpixel((0, 0))
    icone = Image.new("RGBA", (taille, taille), couleur_fond)
    cible = int(taille * 0.80)
    reduite = fond.resize((cible, cible), Image.LANCZOS)
    icone.alpha_composite(reduite, ((taille - cible) // 2, (taille - cible) // 2))
    return icone


def Get_icone_png(taille=192, variante="any"):
    """ Renvoie le contenu PNG de l'icône (mis en cache) """
    version = Get_version_icones()
    cle = "pwa_icone:%s:%d:%s:%s" % (connection.settings_dict.get("NAME", ""), taille, variante, version)
    contenu = cache.get(cle)
    if contenu:
        return contenu

    organisateur = Get_organisateur()
    source = Get_source_icone(organisateur, Get_parametres_portail())
    try:
        if source == "icone":
            image = _Icone_depuis_icone(_Ouvrir_image(organisateur.icone_application), taille, variante)
        elif source == "logo":
            image = _Icone_depuis_logo(_Ouvrir_image(organisateur.logo), taille, variante)
        else:
            image = _Icone_statique(taille, variante)
    except Exception as err:
        logger.warning("PWA : impossible de générer l'icône depuis l'image de l'organisateur (%s). Icône par défaut utilisée.", err)
        image = _Icone_statique(taille, variante)

    tampon = io.BytesIO()
    image.convert("RGB").save(tampon, "PNG", optimize=True)
    contenu = tampon.getvalue()
    cache.set(cle, contenu, 60 * 60 * 24 * 30)
    return contenu


def Get_prefixes_exclus():
    """ Préfixes d'URL (après URL_ROOT) que le service worker ne doit jamais intercepter """
    prefixes = [settings.URL_BUREAU, settings.URL_GESTION, "select2/", "summernote/", "captcha/", "i18n/", "locked", "deblocage/", "__debug__/"]
    return [prefixe.strip("/") for prefixe in prefixes if prefixe and prefixe.strip("/")]
