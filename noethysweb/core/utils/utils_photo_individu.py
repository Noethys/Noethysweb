# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import io, logging
logger = logging.getLogger(__name__)
from django.core.files.base import ContentFile
from django.http import JsonResponse
from core.models import Inscription
from core.utils import utils_historique, utils_miniatures

# Photo prise avec la caméra de l'appareil (pointeuse compacte, séances photo des individus et des collaborateurs) : portrait carré
TAILLE_PHOTO = 200
TAILLE_MAX_ENVOI = 5 * 1024 * 1024


def Preparer_photo(fichier=None):
    """ Relit et réencode entièrement l'image reçue : renvoie un JPEG carré propre, ou None si l'image est invalide """
    if not fichier or fichier.size > TAILLE_MAX_ENVOI:
        return None
    try:
        from PIL import Image, ImageOps
        img = Image.open(fichier)
        img.load()
        img = ImageOps.exif_transpose(img).convert("RGB")
        img = ImageOps.fit(img, (TAILLE_PHOTO, TAILLE_PHOTO), method=Image.LANCZOS)
        tampon = io.BytesIO()
        img.save(tampon, format="JPEG", quality=88, optimize=True)
    except Exception as err:
        logger.warning("Photo illisible : %s" % err)
        return None
    return ContentFile(tampon.getvalue())


def Get_id(request, nom=""):
    try:
        return int(request.POST.get(nom, 0))
    except (TypeError, ValueError):
        return 0


def Reponse_photo(objet=None):
    """ Réponse renvoyée au navigateur : URL des miniatures de la nouvelle photo """
    return JsonResponse({"url": utils_miniatures.Creer_miniature(fichier=objet.photo, taille=104),
                         "url_grande": utils_miniatures.Creer_miniature(fichier=objet.photo, taille=200)})


def Enregistrer_photo(request, menu_code="", detail=""):
    """ Enregistre la photo envoyée (requête AJAX) dans la fiche de l'individu et renvoie l'URL de sa miniature """
    if not request.user.has_perm("core.%s" % menu_code):
        return JsonResponse({"erreur": "Vous n'avez pas l'autorisation d'enregistrer une photo."}, status=403)

    # L'individu doit être inscrit à une activité d'une structure de l'utilisateur
    inscription = Inscription.objects.select_related("individu").filter(individu_id=Get_id(request, "idindividu"), activite__structure__in=request.user.structures.all()).first()
    if not inscription:
        return JsonResponse({"erreur": "Individu introuvable."}, status=404)
    individu = inscription.individu

    photo = Preparer_photo(request.FILES.get("photo"))
    if not photo:
        return JsonResponse({"erreur": "La photo reçue n'est pas valide."}, status=400)

    # L'ancien fichier est supprimé par django-cleanup lors de l'enregistrement
    individu.photo.save("photo.jpg", photo, save=False)
    individu.save()

    utils_historique.Ajouter(titre="Modification de la photo", detail=detail, utilisateur=request.user,
                             famille=inscription.famille_id, individu=individu.pk, objet="Individu", idobjet=individu.pk, classe="Individu")
    return Reponse_photo(individu)


def Enregistrer_photo_collaborateur(request, menu_code="", detail=""):
    """ Enregistre la photo envoyée (requête AJAX) dans la fiche du collaborateur et renvoie l'URL de sa miniature """
    from collaborateurs.views.planning_individuel import Collaborateurs_accessibles
    if not request.user.has_perm("core.%s" % menu_code):
        return JsonResponse({"erreur": "Vous n'avez pas l'autorisation d'enregistrer une photo."}, status=403)

    # Le collaborateur doit faire partie du périmètre de l'utilisateur
    collaborateur = Collaborateurs_accessibles(request.user).filter(pk=Get_id(request, "idcollaborateur")).first()
    if not collaborateur:
        return JsonResponse({"erreur": "Collaborateur introuvable."}, status=404)

    photo = Preparer_photo(request.FILES.get("photo"))
    if not photo:
        return JsonResponse({"erreur": "La photo reçue n'est pas valide."}, status=400)

    collaborateur.photo.save("photo.jpg", photo, save=False)
    collaborateur.save()

    utils_historique.Ajouter(titre="Modification de la photo", detail=detail, utilisateur=request.user,
                             collaborateur=collaborateur.pk, objet="Collaborateur", idobjet=collaborateur.pk, classe="Collaborateur")
    return Reponse_photo(collaborateur)
