# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django import template
from django.urls import reverse
from portail.utils import utils_pwa

register = template.Library()


@register.inclusion_tag("portail/pwa/head.html")
def pwa_head():
    """ Balises <head> de l'application installable (vide si l'option est désactivée) """
    if not utils_pwa.Is_actif():
        return {"actif": False}
    organisateur = utils_pwa.Get_organisateur()
    parametres_portail = utils_pwa.Get_parametres_portail()
    nom = (organisateur.nom if organisateur and organisateur.nom else "Portail famille").strip()
    return {
        "actif": True,
        "couleur_theme": utils_pwa.COULEUR_THEME,
        "nom_court": (parametres_portail.get("pwa_nom_court") or nom).strip()[:30],
        "url_icone_apple": "%s?v=%s" % (reverse("portail_pwa_icone_apple"), utils_pwa.Get_version_icones()),
    }


@register.inclusion_tag("portail/pwa/bouton_installation.html")
def pwa_bouton_installation(variante="lien"):
    """ Bouton 'Installer l'application' : variante 'lien' (page de connexion) ou 'carte' (page d'accueil) """
    return {"actif": utils_pwa.Is_actif(), "variante": variante}
