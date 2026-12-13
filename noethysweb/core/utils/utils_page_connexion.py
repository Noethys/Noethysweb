# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Page de connexion commune à l'espace professionnels et au portail famille :
affichage du nom de l'organisateur, fond d'écran (image de la banque d'images de fond ou fond animé)
et fonds saisonniers. Paramétrage : Paramétrage > Connexion > Page de connexion. """

import datetime
from django.core.cache import cache
from django.templatetags.static import static


# ------------------------------------------------------------------------------------------------------------
# FONDS ANIMES
# Pour ajouter un fond animé :
#   1. Créer le fichier core/static/fonds_animes/<code>.js (prendre courant.js comme modèle)
#   2. Ajouter une entrée dans la liste ci-dessous avec le même code
# Clés :
#   code                    : identifiant du fond (identique à celui déclaré dans le fichier JS)
#   label                   : nom affiché dans le paramétrage
#   couleur_primaire        : couleur PRIMARY de la page (boutons, liens, focus) harmonisée avec le fond.
#                             Contraste d'au moins 4,5:1 avec le blanc (texte des boutons, liens sur la carte blanche)
#   couleur_primaire_survol : couleur des boutons au survol (plus foncée)
#   couleur_primaire_claire : couleur des liens en thème sombre (contraste d'au moins 4,5:1 avec #212529)
#   fond_css                : fond CSS affiché avant le démarrage de l'animation ou si JavaScript est indisponible
#   interactif              : True si le fond réagit à la souris (affiche l'indication en bas à gauche de la page)
#   fond_clair              : True pour un fond clair (le pied de page passe alors en texte sombre avec le logo en couleur)
# ------------------------------------------------------------------------------------------------------------
FONDS_ANIMES = [
    {
        "code": "courant",
        "label": "Courant animé",
        "couleur_primaire": "#17708f",
        "couleur_primaire_survol": "#13607d",
        "couleur_primaire_claire": "#6cc3c4",
        "fond_css": "linear-gradient(135deg, #185FA5, #1D9E75)",
        "interactif": True,
    },
    {
        "code": "paillettes_dorees",
        "label": "Paillettes dorées",
        "couleur_primaire": "#A32D2D",
        "couleur_primaire_survol": "#8a2424",
        "couleur_primaire_claire": "#ff9b9b",
        "fond_css": "radial-gradient(circle at 50% 50%, #9B1C1F, #3D0709)",
        "interactif": True,
    },
    {
        "code": "formes_ludiques",
        "label": "Formes ludiques",
        "couleur_primaire": "#534AB7",
        "couleur_primaire_survol": "#3C3489",
        "couleur_primaire_claire": "#AFA9EC",
        "fond_css": "#FFF8EC",
        "interactif": True,
        "fond_clair": True,
    },
    {
        "code": "ballons",
        "label": "Ballons",
        "couleur_primaire": "#185FA5",
        "couleur_primaire_survol": "#0C447C",
        "couleur_primaire_claire": "#85B7EB",
        "fond_css": "linear-gradient(to bottom, #B5D4F4, #E6F1FB)",
        "interactif": True,
        "fond_clair": True,
    },
    {
        "code": "neige_soufflee",
        "label": "Neige soufflée",
        "couleur_primaire": "#24548a",
        "couleur_primaire_survol": "#0C447C",
        "couleur_primaire_claire": "#85B7EB",
        "fond_css": "linear-gradient(to bottom, #0b1a3c, #1d4f7c)",
        "interactif": True,
    },
    {
        "code": "feu_artifice_dore",
        "label": "Feu d'artifice doré",
        "couleur_primaire": "#854F0B",
        "couleur_primaire_survol": "#633806",
        "couleur_primaire_claire": "#FAC775",
        "fond_css": "#14020A",
        "interactif": True,
    },
    {
        "code": "feuilles_automne",
        "label": "Feuilles d'automne",
        "couleur_primaire": "#A3431A",
        "couleur_primaire_survol": "#84350F",
        "couleur_primaire_claire": "#F4A261",
        "fond_css": "linear-gradient(to bottom, #2B1B33, #5A2A24 55%, #8A4A1C)",
        "interactif": True,
    },
    {
        "code": "cerfs_volants",
        "label": "Cerfs-volants",
        "couleur_primaire": "#2F6F7F",
        "couleur_primaire_survol": "#235663",
        "couleur_primaire_claire": "#8FCFD8",
        "fond_css": "linear-gradient(to bottom, #A9D1E6, #F6E3C6 65%, #F1C894)",
        "interactif": True,
        "fond_clair": True,
    },
    {
        "code": "plage_ete",
        "label": "Plage",
        "couleur_primaire": "#0B6E8C",
        "couleur_primaire_survol": "#085870",
        "couleur_primaire_claire": "#7FD3EA",
        "fond_css": "linear-gradient(to bottom, #6EC1E4, #D6F1F8 55%, #2BA3C4 65%, #F4DDB0)",
        "interactif": True,
        "fond_clair": True,
    },
    {
        "code": "fonds_marins",
        "label": "Fonds marins",
        "couleur_primaire": "#0A6A86",
        "couleur_primaire_survol": "#08556C",
        "couleur_primaire_claire": "#6FD0E8",
        "fond_css": "linear-gradient(to bottom, #1BA3C6, #0B6F95 50%, #053A5A)",
        "interactif": True,
    },
    {
        "code": "cerisier_fleurs",
        "label": "Cerisier en fleurs",
        "couleur_primaire": "#B0306A",
        "couleur_primaire_survol": "#8E2455",
        "couleur_primaire_claire": "#F49AB8",
        "fond_css": "linear-gradient(to bottom, #CFE8F7, #FBE6EE 70%, #A9D48A)",
        "interactif": True,
        "fond_clair": True,
    },
    {
        "code": "fantomes",
        "label": "Petits fantômes",
        "couleur_primaire": "#5A4A9C",
        "couleur_primaire_survol": "#47397D",
        "couleur_primaire_claire": "#B8AEF0",
        "fond_css": "linear-gradient(to bottom, #16102E, #36265A 65%, #1E1532)",
        "interactif": True,
    },
    {
        "code": "fruits_rebondissants",
        "label": "Fruits bondissants",
        "couleur_primaire": "#B8302A",
        "couleur_primaire_survol": "#952620",
        "couleur_primaire_claire": "#FF9C8F",
        "fond_css": "linear-gradient(to bottom, #FFF4DC, #FCE3C0 94%, #7A4A26 94%)",
        "interactif": True,
    },
    {
        "code": "ballons_sport",
        "label": "Ballons de sport",
        "couleur_primaire": "#B04A12",
        "couleur_primaire_survol": "#8C3B0E",
        "couleur_primaire_claire": "#FFA36B",
        "fond_css": "linear-gradient(to bottom, #DCE8F2, #F2EBDD 94%, #8A5428 94%)",
        "interactif": True,
    },
    {
        "code": "terrain_foot",
        "label": "Terrain de foot",
        "couleur_primaire": "#2E7D32",
        "couleur_primaire_survol": "#24622A",
        "couleur_primaire_claire": "#8EE08A",
        "fond_css": "linear-gradient(to bottom, #4FA84A 95%, #1E4A26 95%)",
        "interactif": True,
    },
    {
        "code": "notes_volantes",
        "label": "Notes volantes",
        "couleur_primaire": "#6A3FA0",
        "couleur_primaire_survol": "#532F80",
        "couleur_primaire_claire": "#C4A8F0",
        "fond_css": "linear-gradient(to bottom, #1E1440, #4A2A78 60%, #5A2F7A)",
        "interactif": True,
    },
    {
        "code": "graffitis",
        "label": "Graffitis",
        "couleur_primaire": "#B8320A",
        "couleur_primaire_survol": "#932808",
        "couleur_primaire_claire": "#FF9A6B",
        "fond_css": "linear-gradient(to bottom, #4A4A54 95%, #24242C 95%)",
        "interactif": True,
    },
    {
        "code": "connexions",
        "label": "Connexions",
        "couleur_primaire": "#1565C0",
        "couleur_primaire_survol": "#10509A",
        "couleur_primaire_claire": "#82B1FF",
        "fond_css": "radial-gradient(circle at 50% 40%, #14204A, #060A1E)",
        "interactif": True,
    },
    {
        "code": "reactions_live",
        "label": "Réactions live",
        "couleur_primaire": "#C2185B",
        "couleur_primaire_survol": "#9C1349",
        "couleur_primaire_claire": "#FF8AB4",
        "fond_css": "linear-gradient(135deg, #12002A, #3B0A57 60%, #6A1050)",
        "interactif": True,
    },
    {
        "code": "fournitures_scolaires",
        "label": "Fournitures scolaires",
        "couleur_primaire": "#2E5FB8",
        "couleur_primaire_survol": "#244B92",
        "couleur_primaire_claire": "#9CC0F5",
        "fond_css": "#FFFEF7",
        "interactif": True,
        "fond_clair": True,
    },
    {
        "code": "feu_de_camp",
        "label": "Feu de camp",
        "couleur_primaire": "#B5470B",
        "couleur_primaire_survol": "#923A09",
        "couleur_primaire_claire": "#FFA45C",
        "fond_css": "linear-gradient(to bottom, #050A1A, #13223F 65%, #1A140F)",
        "interactif": True,
    },
    {
        "code": "montagne_marmottes",
        "label": "Montagne",
        "couleur_primaire": "#3E6B2A",
        "couleur_primaire_survol": "#305421",
        "couleur_primaire_claire": "#A8D88E",
        "fond_css": "linear-gradient(to bottom, #5DA9E0, #D8ECF7 45%, #86B868 80%, #4E7A3A)",
        "interactif": True,
    },
]

# Fond animé appliqué par défaut
FOND_ANIME_DEFAUT = "courant"


# ------------------------------------------------------------------------------------------------------------
# SAISONS
# Quand l'option « Saisonnier » est cochée, le fond de la période en cours remplace le fond choisi.
# En dehors de toute période, ou pour une période sans fond (fond = None), le fond choisi s'applique.
# Pour ajouter ou modifier une période, il suffit de modifier cette liste :
#   debut et fin : (mois, jour) inclus. Une période peut chevaucher deux années (exemple : Noël).
#   fond : code d'un fond de FONDS_ANIMES, ou None pour garder le fond choisi.
# Les périodes sont testées dans l'ordre : en cas de chevauchement (exemple : une période Halloween
# placée avant l'automne), c'est la première de la liste qui s'applique.
# ------------------------------------------------------------------------------------------------------------
SAISONS = [
    {"code": "jour_an", "label": "Jour de l'an", "debut": (12, 29), "fin": (1, 10), "fond": "feu_artifice_dore"},
    {"code": "hiver", "label": "Hiver", "debut": (1, 20), "fin": (3, 1), "fond": "neige_soufflee"},
    {"code": "printemps", "label": "Printemps", "debut": (3, 20), "fin": (4, 10), "fond": "cerisier_fleurs"},
    {"code": "juillet", "label": "Juillet", "debut": (6, 10), "fin": (7, 31), "fond": "plage_ete"},
    {"code": "aout", "label": "Août", "debut": (8, 1), "fin": (8, 31), "fond": "fonds_marins"},
    {"code": "rentree", "label": "Rentrée", "debut": (9, 1), "fin": (9, 15), "fond": "fournitures_scolaires"},
    {"code": "automne", "label": "Automne", "debut": (9, 23), "fin": (10, 15), "fond": "feuilles_automne"},
    {"code": "halloween", "label": "Halloween", "debut": (10, 20), "fin": (11, 2), "fond": "fantomes"},
    {"code": "noel", "label": "Noël", "debut": (12, 5), "fin": (12, 28), "fond": "paillettes_dorees"},
]


# ------------------------------------------------------------------------------------------------------------
# PARAMETRES (table Parametre, catégorie dédiée)
# ------------------------------------------------------------------------------------------------------------
CATEGORIE_PARAMETRES = "page_connexion"
CLE_CACHE_PARAMETRES = "parametres_page_connexion"
TYPES_FOND = [("anime", "Fond animé"), ("image", "Image de la banque d'images de fond")]
PARAMETRES_DEFAUT = {
    "afficher_nom_organisateur": True,
    "type_fond": "anime",
    "fond_anime": FOND_ANIME_DEFAUT,
    "saisonnier": True,
    "idimage_fond": 0,
}

def Get_fond_anime(code=None):
    """ Renvoie la définition d'un fond animé (avec l'url de son fichier JS) ou None """
    for fond in FONDS_ANIMES:
        if fond["code"] == code:
            fond = dict(fond)
            fond["url_js"] = static("fonds_animes/%s.js" % fond["code"])
            fond["couleur_primaire_rgb"] = Hex_to_rgb(fond["couleur_primaire"])
            return fond
    return None


def Get_fonds_animes():
    return [Get_fond_anime(fond["code"]) for fond in FONDS_ANIMES]


def Hex_to_rgb(couleur="#000000"):
    couleur = couleur.lstrip("#")
    return ", ".join(str(int(couleur[i:i + 2], 16)) for i in (0, 2, 4))


def Est_dans_periode(date=None, debut=(1, 1), fin=(12, 31)):
    jour = (date.month, date.day)
    if tuple(debut) <= tuple(fin):
        return tuple(debut) <= jour <= tuple(fin)
    return jour >= tuple(debut) or jour <= tuple(fin)


def Get_saison(date=None):
    """ Renvoie la saison en cours (première période de SAISONS qui contient la date) ou None """
    date = date or datetime.date.today()
    for saison in SAISONS:
        if Est_dans_periode(date, saison["debut"], saison["fin"]):
            return saison
    return None


def Get_valeurs_initiales():
    """ Valeurs initiales reprises des anciens paramètres du portail (image de fond et nom de l'organisateur).
    Le fond animé saisonnier s'applique à toutes les instances : l'ancienne image reste seulement présélectionnée
    si l'utilisateur choisit ensuite le type Image. """
    from core.models import PortailParametre, ImageFond
    valeurs = dict(PARAMETRES_DEFAUT)
    anciens = {parametre.code: parametre.valeur for parametre in PortailParametre.objects.filter(code__in=["connexion_image_fond", "connexion_afficher_nom_organisateur"])}
    idimage = anciens.get("connexion_image_fond")
    if idimage and str(idimage).isdigit() and ImageFond.objects.filter(pk=int(idimage)).exists():
        valeurs["idimage_fond"] = int(idimage)
    if anciens.get("connexion_afficher_nom_organisateur") == "False":
        valeurs["afficher_nom_organisateur"] = False
    return valeurs


def Get_parametres():
    parametres = cache.get(CLE_CACHE_PARAMETRES)
    if parametres is None:
        from core.models import Parametre
        from core.utils import utils_parametres
        # Première utilisation : reprise des anciens paramètres du portail
        if Parametre.objects.filter(categorie=CATEGORIE_PARAMETRES).exists():
            valeurs_defaut = dict(PARAMETRES_DEFAUT)
        else:
            valeurs_defaut = Get_valeurs_initiales()
        parametres = dict(valeurs_defaut)
        parametres.update(utils_parametres.Get_categorie(categorie=CATEGORIE_PARAMETRES, parametres=valeurs_defaut))
        # Valeurs vides en base (False, 0...) : retour aux types attendus
        parametres["afficher_nom_organisateur"] = bool(parametres.get("afficher_nom_organisateur"))
        parametres["saisonnier"] = bool(parametres.get("saisonnier"))
        parametres["idimage_fond"] = int(parametres.get("idimage_fond") or 0)
        if parametres.get("type_fond") not in dict(TYPES_FOND):
            parametres["type_fond"] = "anime"
        if not Get_fond_anime(parametres.get("fond_anime")):
            parametres["fond_anime"] = FOND_ANIME_DEFAUT
        cache.set(CLE_CACHE_PARAMETRES, parametres, 300)
    return parametres


def Set_parametres(parametres={}):
    from core.utils import utils_parametres
    utils_parametres.Set_categorie(categorie=CATEGORIE_PARAMETRES, parametres=parametres)
    cache.delete(CLE_CACHE_PARAMETRES)


def Get_url_image(idimage=None):
    """ Url d'une image de la banque d'images de fond, ou None si l'image ou son fichier n'existe plus """
    from core.models import ImageFond
    image = ImageFond.objects.filter(pk=idimage).first() if idimage else None
    if image and image.image and image.image.storage.exists(image.image.name):
        return image.image.url
    return None


def Get_contexte(public="utilisateur", date=None, parametres=None):
    """ Contexte des templates de connexion (core/base_login.html et portail/base_login.html).
    public : "utilisateur" ou "famille" (réservé pour des différences futures entre les deux pages). """
    parametres = parametres or Get_parametres()
    contexte = {
        "afficher_nom_organisateur": parametres["afficher_nom_organisateur"],
        "url_image_fond": None,
        "fond_anime": None,
        "saison": None,
    }

    # Image de la banque d'images de fond
    if parametres["type_fond"] == "image":
        contexte["url_image_fond"] = Get_url_image(parametres["idimage_fond"])
        if contexte["url_image_fond"]:
            return contexte
        # Image introuvable : le fond animé paramétré s'applique à la place

    # Fond animé (éventuellement remplacé par celui de la saison en cours)
    code = parametres["fond_anime"]
    if parametres["saisonnier"]:
        saison = Get_saison(date)
        if saison and saison["fond"] and Get_fond_anime(saison["fond"]):
            code = saison["fond"]
            contexte["saison"] = saison
    contexte["fond_anime"] = Get_fond_anime(code) or Get_fond_anime(FOND_ANIME_DEFAUT)
    return contexte


def Image_utilisee(idimage=None):
    """ L'image de la banque d'images de fond est-elle utilisée par la page de connexion ? """
    parametres = Get_parametres()
    return parametres["type_fond"] == "image" and parametres["idimage_fond"] == idimage
