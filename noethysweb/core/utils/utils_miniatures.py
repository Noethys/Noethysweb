# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import io, os, logging
logger = logging.getLogger(__name__)

# Répertoire des miniatures (dans le stockage du fichier d'origine)
REPERTOIRE_MINIATURES = "miniatures"


def Get_nom_miniature(nom_fichier="", taille=104):
    """ Renvoie le nom de la miniature d'un fichier. Les noms des photos étant des uuid,
    une nouvelle photo a toujours un nouveau nom : la miniature ne peut pas être périmée. """
    racine = os.path.splitext(nom_fichier)[0]
    return "%s/%d/%s.jpg" % (REPERTOIRE_MINIATURES, taille, racine.replace("\\", "/"))


def Creer_miniature(fichier=None, taille=104, qualite=75):
    """ Renvoie l'URL d'une miniature carrée JPEG du fichier image (créée au premier appel).
    En cas de problème (fichier absent ou illisible), renvoie une chaîne vide. """
    if not fichier:
        return ""
    storage = fichier.storage
    nom_miniature = Get_nom_miniature(fichier.name, taille)
    try:
        if not storage.exists(nom_miniature):
            from PIL import Image, ImageOps
            with storage.open(fichier.name, "rb") as f:
                img = Image.open(f)
                img = ImageOps.exif_transpose(img)
                # Transparence éventuelle (PNG...) : fond blanc
                if img.mode in ("RGBA", "LA", "P"):
                    img = img.convert("RGBA")
                    fond = Image.new("RGB", img.size, (255, 255, 255))
                    fond.paste(img, mask=img.split()[-1])
                    img = fond
                elif img.mode != "RGB":
                    img = img.convert("RGB")
                img = ImageOps.fit(img, (taille, taille), Image.LANCZOS)
                tampon = io.BytesIO()
                img.save(tampon, format="JPEG", quality=qualite, optimize=True)
            from django.core.files.base import ContentFile
            nom_enregistre = storage.save(nom_miniature, ContentFile(tampon.getvalue()))
            # Enregistrement concurrent : le stockage a pu renommer le fichier, on garde le premier
            if nom_enregistre != nom_miniature:
                storage.delete(nom_enregistre)
        return storage.url(nom_miniature)
    except Exception as err:
        logger.warning("Miniature impossible pour %s : %s", fichier.name, err)
        # Fichier d'origine absent, vide ou illisible : pas d'URL (le template affiche alors les initiales)
        return ""
