# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Styles d'interface de l'espace professionnels, au choix de chaque utilisateur (panneau « Options d'affichage »). """


# ------------------------------------------------------------------------------------------------------------
# STYLES D'INTERFACE
# Pour ajouter un style :
#   1. Créer le fichier core/static/css/styles_interface/<code>.css (prendre moderne.css comme modèle)
#   2. Ajouter une entrée dans la liste ci-dessous avec le même code
#   3. Facultatif : ajouter une capture d'écran (1120 x 700) pour la fenêtre « Choisissez votre interface » dans
#      core/static/images/styles_interface/<code>.webp, et <code>-menu.webp avec le menu ouvert si le style n'a pas de
#      menu latéral. Sans capture, la fenêtre affiche la miniature du style.
# Aucune migration ni modification des gabarits n'est nécessaire.
#
# Principe : _socle.css applique des variables CSS (--si-...) aux composants de Noethysweb. Un style se contente
# de donner une valeur à ces variables, puis d'ajouter ses éventuelles règles particulières.
#
# Clés :
#   code        : identifiant du style (lettres minuscules, sans accent), qui donne la classe CSS « style-<code> »
#   label       : nom affiché dans les options d'affichage
#   description : texte affiché en info-bulle et dans la fenêtre « Choisissez votre interface » (55 caractères maximum environ,
#                 pour tenir sur deux lignes)
#   css         : False si le style n'a pas de fichier CSS (uniquement le style classique). Par défaut : True
#   menu        : "lateral" (menu habituel), "haut" (bouton Menu dans la barre supérieure), "coulisses" (bouton Menu
#                 qui écarte la page pour montrer le menu placé derrière) ou "aube" (bouton Menu qui fait descendre la page
#                 pour montrer le menu au-dessus). Par défaut : "lateral"
#   menu_clair  : True si le style accepte l'option « Menu clair ». Par défaut : False
#   theme       : "sombre" ou "clair" pour imposer un thème, None pour laisser le choix. Par défaut : None
#   palette     : True si le style a ses propres couleurs (l'option « Couleur principale » est alors masquée). Par défaut : False
#   miniature   : aperçu du style dans les options d'affichage. Fonds CSS de la page, du menu, de la barre
#                 et des cadres, et arrondi des cadres
# ------------------------------------------------------------------------------------------------------------
STYLES = [
    {
        "code": "classique",
        "label": "Classique",
        "description": "L'interface habituelle de Noethysweb",
        "css": False,
        "menu_clair": True,
        "miniature": {"page": "#f4f6f9", "menu": "#343a40", "barre": "var(--couleur-principale)", "cadre": "#ffffff", "arrondi": "1px"},
    },
    {
        "code": "moderne",
        "label": "Moderne",
        "description": "Cadres arrondis, ombres douces et icônes pastel",
        "menu_clair": True,
        "miniature": {"page": "#eef2f7", "menu": "color-mix(in srgb, var(--couleur-principale) 38%, #0e1826)", "barre": "transparent", "cadre": "#ffffff", "arrondi": "5px"},
    },
    {
        "code": "horizon",
        "label": "Horizon",
        "description": "Bandeau de couleur, menu dans un bouton en haut",
        "menu": "haut",
        "miniature": {"page": "linear-gradient(color-mix(in srgb, var(--couleur-principale) 62%, #071521) 45%, #f3f3f1 45%)", "menu": "transparent", "barre": "transparent", "cadre": "#ffffff", "arrondi": "3px"},
    },
    {
        "code": "verre",
        "label": "Verre",
        "description": "Panneaux translucides sur un fond coloré (thème sombre)",
        "theme": "sombre",
        "miniature": {"page": "linear-gradient(135deg, #3f4fb0, #7a3a86 55%, #e58a62)", "menu": "rgba(30, 14, 48, .5)", "barre": "transparent", "cadre": "rgba(40, 18, 58, .5)", "arrondi": "5px"},
    },
    {
        "code": "aurore",
        "label": "Aurore",
        "description": "Dégradé pastel, menu au-dessus de la page (thème clair)",
        "menu": "aube",
        "theme": "clair",
        "palette": True,
        "miniature": {"page": "linear-gradient(135deg, #a9c4ff, #e3d3fb 45%, #ffb3d1 75%, #ffc2a8)", "menu": "transparent", "barre": "transparent", "cadre": "rgba(255, 255, 255, .8)", "arrondi": "5px"},
    },
    {
        "code": "bonbon",
        "label": "Bonbon",
        "description": "Couleurs pastel, menu derrière la page (thème clair)",
        "menu": "coulisses",
        "theme": "clair",
        "palette": True,
        "miniature": {"page": "linear-gradient(90deg, #ffd6e8, #d6e9ff)", "menu": "transparent", "barre": "transparent", "cadre": "#ffffff", "arrondi": "6px"},
    },
]

STYLE_DEFAUT = "classique"
VALEURS_DEFAUT = {"description": "", "css": True, "menu": "lateral", "menu_clair": False, "theme": None, "palette": False}


def Get_styles():
    """ Renvoie la liste des styles d'interface, complétés par les valeurs par défaut """
    styles = []
    for style in STYLES:
        style = dict(VALEURS_DEFAUT, fichier_css="css/styles_interface/%s.css" % style["code"], **style)
        style["capture"] = "images/styles_interface/%s.webp" % style["code"]
        style["capture_menu"] = "images/styles_interface/%s-menu.webp" % style["code"] if style["menu"] != "lateral" else None
        styles.append(style)
    return styles


def Get_style(code=None):
    """ Renvoie la définition d'un style (le style par défaut si le code est inconnu, par exemple après la suppression d'un style) """
    styles = {style["code"]: style for style in Get_styles()}
    return styles.get(code) or styles[STYLE_DEFAUT]
