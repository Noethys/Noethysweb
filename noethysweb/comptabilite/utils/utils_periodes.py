# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Période affichée dans les listes d'opérations de trésorerie et d'opérations budgétaires. Un code (ex : mois) est mémorisé pour que la période suive la date du jour """

import datetime
from dateutil.relativedelta import relativedelta
from core.models import ComptaBudget
from core.utils import utils_parametres, utils_structures

NOMS_MOIS = ("Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre")
PERIODE_DEFAUT = "12mois"
NBRE_ANNEES = 6


def Get_choix():
    """ [(code, label, date de début, date de fin)] """
    aujourdhui = datetime.date.today()
    mois = aujourdhui.replace(day=1)
    mois_precedent = mois - relativedelta(months=1)
    trimestre = mois.replace(month=(mois.month - 1) // 3 * 3 + 1)
    choix = [
        (PERIODE_DEFAUT, "12 derniers mois et à venir", mois - relativedelta(months=11), None),
        ("mois", "%s %d" % (NOMS_MOIS[mois.month - 1], mois.year), mois, mois + relativedelta(months=1, days=-1)),
        ("mois_precedent", "%s %d" % (NOMS_MOIS[mois_precedent.month - 1], mois_precedent.year), mois_precedent, mois - relativedelta(days=1)),
        ("trimestre", "Trimestre en cours", trimestre, trimestre + relativedelta(months=3, days=-1)),
    ]
    choix += [(str(annee), "Année %d" % annee, datetime.date(annee, 1, 1), datetime.date(annee, 12, 31)) for annee in range(aujourdhui.year, aujourdhui.year - NBRE_ANNEES, -1)]
    return choix + [("tout", "Toutes les dates", None, None)]


def Get_choix_budgets(utilisateur=None):
    """ Un budget limite la liste à ses dates et à ses postes analytiques : [(code, label)] """
    return [("budget_%d" % budget.pk, budget.nom) for budget in ComptaBudget.objects.filter(utils_structures.Get_condition(utilisateur)).order_by("-date_debut", "nom")]


def Get_periode(code="", utilisateur=None):
    """ Renvoie {"code", "label", "debut", "fin", "perso", "budget", "analytiques"} ou None si le code n'est pas valide.
    Dates au choix : 2026-01-01_2026-03-31. Les budgets (budget_ID) ne sont acceptés que si l'utilisateur est indiqué """
    code = str(code)
    periode = {"code": code, "perso": False, "budget": None, "analytiques": None}
    for code_choix, label, debut, fin in Get_choix():
        if code == code_choix:
            return {**periode, "label": label, "debut": debut, "fin": fin}
    if utilisateur and code.startswith("budget_") and code[7:].isdecimal():
        budget = ComptaBudget.objects.filter(utils_structures.Get_condition(utilisateur), pk=int(code[7:])).first()
        return {**periode, "label": budget.nom, "debut": budget.date_debut, "fin": budget.date_fin, "budget": budget, "analytiques": set(budget.analytiques.values_list("pk", flat=True))} if budget else None
    try:
        debut, fin = [datetime.date.fromisoformat(date) for date in code.split("_")]
    except ValueError:
        return None
    if debut > fin:
        return None
    return {**periode, "code": "%s_%s" % (debut, fin), "label": "Du %s au %s" % (debut.strftime("%d/%m/%Y"), fin.strftime("%d/%m/%Y")), "debut": debut, "fin": fin, "perso": True}


def Get_periode_memorisee(utilisateur=None, liste="operations_tresorerie", avec_budgets=False):
    """ liste : catégorie sous laquelle est mémorisée la période de la liste """
    code = utils_parametres.Get(nom="periode", categorie=liste, utilisateur=utilisateur, valeur=PERIODE_DEFAUT)
    return Get_periode(code, utilisateur if avec_budgets else None) or Get_periode(PERIODE_DEFAUT)


def Memoriser_periode(utilisateur=None, periode=None, liste="operations_tresorerie"):
    utils_parametres.Set(nom="periode", categorie=liste, utilisateur=utilisateur, valeur=periode["code"])


def Contient(periode=None, date=None, idanalytique=None):
    if periode["analytiques"] is not None and idanalytique not in periode["analytiques"]:
        return False
    return (not periode["debut"] or date >= periode["debut"]) and (not periode["fin"] or date <= periode["fin"])
