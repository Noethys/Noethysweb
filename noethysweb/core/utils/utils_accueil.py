# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging, json, os, importlib
logger = logging.getLogger(__name__)
from django.conf import settings
from django.core.cache import cache
from core.utils import utils_parametres


COLONNES_DISPONIBLES = [(12,), (6, 6), (9, 3), (3, 9), (8, 4), (4, 8), (7, 5), (5, 7), (4, 4, 4), (3, 3, 3, 3)]


def Get_widgets_disponibles():
    """ Renvoie le dictionnaire {code: label} des widgets de la page d'accueil """
    dict_items = {}
    for nom_fichier in os.listdir(os.path.join(settings.BASE_DIR, "core/views/accueil_widgets")):
        if not nom_fichier.startswith("__"):
            nom_item = os.path.splitext(os.path.basename(nom_fichier))[0]
            module = importlib.import_module("core.views.accueil_widgets.%s" % nom_item)
            widget = module.Widget()
            dict_items[widget.code] = widget.label
    return dict_items


def Valider_configuration(valeur=""):
    """ Vérifie qu'une disposition est valide et la renvoie sous forme de liste (sinon None) """
    try:
        configuration = json.loads(valeur) if isinstance(valeur, str) else valeur
    except Exception:
        return None
    if not isinstance(configuration, list):
        return None
    for ligne in configuration:
        if not isinstance(ligne, list):
            return None
        for colonne in ligne:
            if not isinstance(colonne, list) or not colonne or not str(colonne[0]).isdigit():
                return None
            if not all(isinstance(item, str) for item in colonne[1:]):
                return None
    return configuration


def Is_personnalisee(options_interface={}):
    """ Indique si l'utilisateur a personnalisé son tableau de bord """
    flag = options_interface.get("configuration_accueil_personnalisee", "")
    if flag in ("oui", "non"):
        return flag == "oui"
    # Comptes antérieurs à la gestion des modèles : personnalisé si différent de la disposition par défaut
    configuration = Valider_configuration(options_interface.get("configuration_accueil", ""))
    return bool(configuration is not None and configuration != settings.CONFIG_ACCUEIL_DEFAUT)


def Get_configuration_accueil(utilisateur=None, options_interface={}):
    """ Renvoie la disposition à afficher : personnalisée > modèle de l'utilisateur > modèle du groupe > défaut """
    if Is_personnalisee(options_interface):
        configuration = Valider_configuration(options_interface.get("configuration_accueil", ""))
        if configuration is not None:
            return configuration
    modele = utilisateur.Get_modele_tableau_bord() if utilisateur else None
    if modele and modele.configuration:
        return modele.Get_configuration()
    return settings.CONFIG_ACCUEIL_DEFAUT


def Set_configuration_utilisateur(utilisateur=None, configuration=None):
    """ Mémorise une disposition personnalisée (ou None pour revenir au modèle attribué) """
    if configuration is None:
        valeur, flag = json.dumps(settings.CONFIG_ACCUEIL_DEFAUT), "non"
    else:
        valeur, flag = json.dumps(configuration), "oui"
    utils_parametres.Set(nom="configuration_accueil", categorie="options_interface", utilisateur=utilisateur, valeur=valeur)
    utils_parametres.Set(nom="configuration_accueil_personnalisee", categorie="options_interface", utilisateur=utilisateur, valeur=flag)
    cache.delete("options_interface_user%d" % utilisateur.pk)
