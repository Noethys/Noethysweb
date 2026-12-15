# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Délais spécifiques par jour de la semaine, stockés à la suite du délai général (séparateur #) :
    jour4=3@09:30   vendredi, toute l'année
    scol4=3@09:30   vendredi, en période scolaire uniquement
    vac4=15@18:00   vendredi, pendant les vacances uniquement
    vac4=-1@        vendredi, aucun délai pendant les vacances """

import re

REGEX_DELAI_JOUR = re.compile(r"^(jour|scol|vac)([0-6])=(-?\d+)@(\d{2}:\d{2})?$")


def Get_delais_jours(delai_limite=None):
    """ Renvoie {(periode, num_jour): (delai, heure)} avec periode = jour, scol ou vac """
    resultats = {}
    for chaine in (delai_limite or "").split("#")[2:]:
        correspondance = REGEX_DELAI_JOUR.match(chaine)
        if correspondance:
            periode, num_jour, delai, heure = correspondance.groups()
            resultats[(periode, int(num_jour))] = (int(delai), heure or "")
    return resultats


def Is_distinction_vacances(delai_limite=None):
    """ True si les délais par jour distinguent les périodes scolaires et les vacances """
    return any(periode in ("scol", "vac") for periode, num_jour in Get_delais_jours(delai_limite))


def Get_delai_applicable(delai_limite=None, num_jour=0, vacances=False):
    """ Renvoie (delai, heure) pour un jour de la semaine donné, ou None si aucun délai ne s'applique """
    if not delai_limite or delai_limite == "-1":
        return None
    delais_jours = Get_delais_jours(delai_limite)
    parametres = delai_limite.split("#")
    general = (int(parametres[0]), parametres[1])
    delai, heure = delais_jours.get(("vac" if vacances else "scol", num_jour)) or delais_jours.get(("jour", num_jour)) or general
    return None if delai == -1 else (delai, heure)
