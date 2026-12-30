# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import urllib.request, urllib.parse, datetime, json, logging, zoneinfo
from collections import Counter
import dateutil.parser
from django.core.cache import cache
from core.utils import utils_parametres

logger = logging.getLogger(__name__)

ZONES = ("A", "B", "C")
FUSEAU = zoneinfo.ZoneInfo("Europe/Paris")
NOMS_VACANCES = (("Hiver", "Février"), ("Printemps", "Pâques"), ("Été", "Eté"), ("Toussaint", "Toussaint"), ("Noël", "Noël"))

# Adresses essayées l'une après l'autre : la première qui répond est utilisée
URLS_CALENDRIER_SCOLAIRE = (
    "https://www.data.gouv.fr/fr/datasets/r/000ae493-9fa8-4088-9f53-76d375204036",
    "https://data.education.gouv.fr/api/explore/v2.1/catalog/datasets/fr-en-calendrier-scolaire/exports/json?" + urllib.parse.urlencode({"where": 'zones in ("Zone A", "Zone B", "Zone C")'}),
)
TIMEOUT = 10  # Par adresse : le total doit rester sous le timeout des workers Gunicorn (30 s par défaut)
CLE_CACHE = "calendrier_vacances_scolaires_v2"
DUREE_CACHE = 60 * 60 * 24  # 24 heures


def Get_date_paris(valeur):
    """ Convertit une date du calendrier en date française. Les dates sont publiées en heure universelle :
    2026-11-01T23:00:00+00:00 correspond au 2 novembre à minuit """
    if not valeur:
        return None
    date = dateutil.parser.isoparse(valeur)
    return (date.astimezone(FUSEAU) if date.tzinfo else date).date()


def Extraire_periodes(data):
    """ Renvoie les périodes de chaque zone : {"A": [[annee, nom, date_debut, date_fin], ...], ...} avec les dates au format ISO """
    compteurs = {zone: {} for zone in ZONES}
    for item in data:
        zone = str(item.get("zones") or "").replace("Zone ", "")
        nom = next((nom for mot, nom in NOMS_VACANCES if mot in (item.get("description") or "")), None)
        if zone not in ZONES or not nom or "Enseignants" in (item.get("population") or ""):
            continue
        try:
            date_debut, date_reprise = Get_date_paris(item.get("start_date")), Get_date_paris(item.get("end_date"))
        except (ValueError, TypeError):
            continue
        if not date_debut or not date_reprise:
            continue
        # Le départ a lieu après la classe : les vacances commencent le lendemain, sauf si la date indiquée est déjà le samedi
        if date_debut.weekday() != 5:
            date_debut += datetime.timedelta(days=1)
        date_fin = date_reprise - datetime.timedelta(days=1)
        if date_fin > date_debut:
            compteurs[zone].setdefault((date_debut.year, nom), Counter())[(date_debut.isoformat(), date_fin.isoformat())] += 1

    # Chaque période est publiée une fois par académie : les dates les plus fréquentes sont retenues
    return {zone: sorted([[annee, nom, *dates.most_common(1)[0][0]] for (annee, nom), dates in periodes.items()], key=lambda periode: periode[2]) for zone, periodes in compteurs.items()}


class Calendrier():
    """ Calendrier officiel des vacances scolaires.
    - erreur : message si aucune donnée n'est disponible
    - date_copie : date de la dernière copie enregistrée si elle est utilisée parce que le téléchargement a échoué
    - telecharger=False : utilise la dernière copie sans nouveau téléchargement (validation d'une page déjà affichée) """
    def __init__(self, telecharger=True):
        self.erreur = None
        self.date_copie = None
        self.periodes = cache.get(CLE_CACHE) or (self.Charger() if telecharger else self.Lire_copie())

    def Charger(self):
        """ Télécharge le calendrier. En cas d'échec, la dernière copie enregistrée dans la base est utilisée """
        for url in URLS_CALENDRIER_SCOLAIRE:
            try:
                periodes = self.Telecharger(url)
            except Exception as err:
                logger.warning("Téléchargement du calendrier scolaire impossible (%s) : %s", urllib.parse.urlsplit(url).netloc, err)
                self.erreur = str(err) or type(err).__name__
                continue
            self.erreur = None
            cache.set(CLE_CACHE, periodes, DUREE_CACHE)
            utils_parametres.Set(nom="calendrier_scolaire", categorie="vacances", valeur={"date": datetime.date.today().isoformat(), "periodes": periodes})
            return periodes

        periodes = self.Lire_copie()
        if periodes:
            self.erreur = None
        return periodes

    def Lire_copie(self):
        copie = utils_parametres.Get(nom="calendrier_scolaire", categorie="vacances", valeur={})
        if not copie:
            return {}
        self.date_copie = datetime.date.fromisoformat(copie["date"])
        return copie["periodes"]

    def Telecharger(self, url):
        requete = urllib.request.Request(url, headers={"User-Agent": "Noethysweb", "Accept": "application/json"})
        with urllib.request.urlopen(requete, timeout=TIMEOUT) as fichier:
            data = json.load(fichier)
        periodes = Extraire_periodes(data if isinstance(data, list) else [])
        if not all(periodes.values()):
            raise ValueError("Le fichier téléchargé ne contient aucune donnée exploitable")
        return periodes

    def GetVacances(self, zone):
        return [{"annee": annee, "nom": nom, "date_debut": datetime.date.fromisoformat(debut), "date_fin": datetime.date.fromisoformat(fin)}
                for annee, nom, debut, fin in self.periodes.get(zone, [])]
