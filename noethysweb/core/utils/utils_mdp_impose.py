# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

"""
Changement de mot de passe imposé : l'utilisateur garde son mot de passe actuel pour se connecter,
mais doit en choisir un nouveau avant de pouvoir utiliser l'application ou le portail.
Le contrôle est fait à chaque requête par noethysweb.middleware.CustomMiddleware : les sessions
déjà ouvertes sont donc concernées immédiatement.

Option « invalider » (en cas de fuite avérée) : le mot de passe actuel devient inutilisable et toutes les
sessions ouvertes sont fermées. Les familles et collaborateurs passent par « Mot de passe oublié » sur le portail,
les utilisateurs reçoivent un nouveau mot de passe d'un superutilisateur (administration), à changer à la connexion.
"""

import logging
logger = logging.getLogger(__name__)
from django.db.models import Q
from core.models import Utilisateur
from core.utils import utils_historique

CATEGORIES = [
    ("utilisateur", "Utilisateurs", "fa-user-secret", "Comptes d'accès à l'application"),
    ("famille", "Familles", "fa-users", "Comptes d'accès au portail famille"),
    ("collaborateur", "Collaborateurs", "fa-id-badge", "Comptes d'accès à l'espace collaborateur"),
]


def Get_comptes(categorie=None):
    """ Comptes actifs disposant d'un mot de passe utilisable """
    comptes = Utilisateur.objects.filter(is_active=True).exclude(Q(password="") | Q(password__startswith="!"))
    if categorie:
        comptes = comptes.filter(categorie=categorie)
    if categorie == "famille":
        comptes = comptes.filter(famille__internet_actif=True)
    if categorie == "collaborateur":
        comptes = comptes.filter(collaborateur__internet_actif=True)
    return comptes


def Get_stats():
    """ Nombre de comptes actifs et de changements en attente par catégorie """
    stats = []
    for code, label, icone, description in CATEGORIES:
        comptes = Get_comptes(code)
        invalides = Utilisateur.objects.filter(is_active=True, categorie=code, password__startswith="!")
        stats.append({"code": code, "label": label, "icone": icone, "description": description,
                      "nbre_comptes": comptes.count(), "nbre_en_attente": comptes.filter(force_reset_password=True).count(),
                      "nbre_invalides": invalides.count()})
    return stats


def Imposer(comptes=None, utilisateur=None, invalider=False):
    """ Impose le changement de mot de passe aux comptes donnés. Renvoie le nombre de comptes modifiés.
        invalider=True : le mot de passe actuel devient en plus inutilisable (fuite avérée) """
    if not invalider:
        comptes = comptes.filter(force_reset_password=False)
    titre = "Mot de passe invalidé et changement imposé" if invalider else "Changement de mot de passe imposé"
    historique, nbre_par_categorie, nbre = [], {}, 0
    for compte in comptes.select_related("famille", "collaborateur"):
        famille = getattr(compte, "famille", None) if compte.categorie == "famille" else None
        collaborateur = getattr(compte, "collaborateur", None) if compte.categorie == "collaborateur" else None
        if invalider:
            # Le changement du hash invalide aussi toutes les sessions ouvertes de ce compte
            compte.set_unusable_password()
            compte.force_reset_password = True
            compte.date_expiration_mdp = None
            compte.save(update_fields=["password", "force_reset_password", "date_expiration_mdp"])
            # Le mot de passe provisoire éventuellement affiché dans la fiche n'est plus valable
            for fiche in (famille, collaborateur):
                if fiche and fiche.internet_mdp != "*****":
                    fiche.internet_mdp = "*****"
                    fiche.save(update_fields=["internet_mdp"])
        nbre += 1
        nbre_par_categorie[compte.categorie] = nbre_par_categorie.get(compte.categorie, 0) + 1
        historique.append({"titre": titre, "detail": "Compte %s" % compte.username,
                           "utilisateur": utilisateur, "famille_id": famille.pk if famille else None,
                           "collaborateur_id": collaborateur.pk if collaborateur else None})
    if not invalider:
        nbre = comptes.update(force_reset_password=True)
    if historique:
        # Une ligne par compte (visible dans l'historique de la famille ou du collaborateur) et une ligne de synthèse
        detail = ", ".join("%s : %d" % (label, nbre_par_categorie[code]) for code, label, icone, description in CATEGORIES if code in nbre_par_categorie)
        action = "mot de passe invalidé" if invalider else "changement imposé"
        historique.append({"titre": "Mot de passe : %s pour %d compte%s" % (action, nbre, "s" if nbre > 1 else ""), "detail": detail, "utilisateur": utilisateur})
        utils_historique.Ajouter_plusieurs(historique)
    logger.info("%s pour %d comptes par %s." % (titre, nbre, utilisateur))
    return nbre


def Lever(comptes=None, utilisateur=None):
    """ Lève l'obligation de changement pour les comptes donnés, sauf ceux ayant encore un mot de passe provisoire """
    comptes = comptes.filter(force_reset_password=True)
    # Un mot de passe provisoire (date d'expiration renseignée) doit toujours être personnalisé
    comptes = comptes.filter(date_expiration_mdp__isnull=True)
    nbre = comptes.update(force_reset_password=False)
    utils_historique.Ajouter(titre="Mot de passe : obligation de changement levée pour %d compte%s" % (nbre, "s" if nbre > 1 else ""), utilisateur=utilisateur)
    return nbre
