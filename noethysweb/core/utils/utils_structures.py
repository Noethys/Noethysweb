# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Cloisonnement entre structures.

Règle, identique à celle des listes (Get_condition_structure) : un utilisateur accède aux données de ses structures et à celles qui ne sont
associées à aucune structure. Les superutilisateurs ne sont pas concernés.

Pages : le contrôle est fait par CustomView.test_func sur les objets de l'URL (pk, listepk, idstructure).
- Il est automatique pour les modèles qui ont un champ structure.
- Pour les modèles rattachés indirectement, la page doit indiquer chemin_structure (ex : "compte__structure").
- chemin_structure = None désactive le contrôle ; modele_structure permet d'indiquer un autre modèle que celui de la page.
- modele_categorie : modèle de la catégorie transmise dans l'URL (listes avec catégorie).
Requêtes AJAX : utiliser Verifier(). """

from django.core.exceptions import PermissionDenied
from django.db.models import Q

# Modèles dont les objets peuvent être réservés à un utilisateur
MODELES_PRIVES = ("Note", "Tache")


def Get_condition(utilisateur=None, chemin="structure"):
    """ Condition à appliquer à une requête pour se limiter aux données accessibles à l'utilisateur """
    return Q(**{"%s__in" % chemin: utilisateur.structures.all()}) | Q(**{"%s__isnull" % chemin: True})


def Get_chemin_defaut(modele=None):
    champs = {champ.name: champ for champ in modele._meta.fields}
    return "structure" if "structure" in champs and champs["structure"].is_relation else None


def Est_autorise(utilisateur=None, modele=None, listepk=[], chemin="structure"):
    """ Indique si l'utilisateur peut accéder à tous ces objets. Un objet inexistant est géré par la page elle-même """
    if utilisateur.is_superuser or not listepk:
        return True
    condition = Get_condition(utilisateur, chemin)
    if modele.__name__ in MODELES_PRIVES:
        condition &= Q(utilisateur=utilisateur) | Q(utilisateur__isnull=True)
    objets = modele.objects.filter(pk__in=listepk)
    return objets.count() == objets.filter(condition).distinct().count()


def Verifier(request=None, modele=None, listepk=[], chemin="structure"):
    """ A utiliser dans les requêtes AJAX : provoque une erreur 403 si l'un des objets n'est pas accessible """
    if not Est_autorise(request.user, modele, [int(pk) for pk in listepk if pk and pk != "None"], chemin):
        raise PermissionDenied("Ces données sont associées à une autre structure")


def Page_autorisee(page=None):
    """ Contrôle des objets indiqués dans l'URL d'une page """
    utilisateur, kwargs = page.request.user, page.kwargs
    if utilisateur.is_superuser:
        return True

    # Structure
    idstructure = kwargs.get("idstructure")
    if idstructure and not utilisateur.structures.filter(pk=idstructure).exists():
        return False

    # Catégorie
    if getattr(page, "modele_categorie", None) and kwargs.get("categorie"):
        if not Est_autorise(utilisateur, page.modele_categorie, [kwargs["categorie"]]):
            return False

    # Objets
    if not kwargs.get("pk") and not kwargs.get("listepk"):
        return True
    modele = getattr(page, "modele_structure", None) or getattr(page, "model", None)
    if not modele:
        return True
    chemin = page.chemin_structure if hasattr(page, "chemin_structure") else Get_chemin_defaut(modele)
    if not chemin:
        return True
    try:
        listepk = [int(kwargs["pk"])] if kwargs.get("pk") else [int(pk) for pk in str(kwargs["listepk"]).split(";") if pk]
    except ValueError:
        return False
    return Est_autorise(utilisateur, modele, listepk, chemin)
