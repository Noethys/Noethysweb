# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2027 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Propositions de noms de lots de factures, de rappels et d'attestations fiscales (menu Facturation) """

import re, datetime, calendar
from django.db.models import Max
from core.models import LotFactures, LotRappels, LotAttestationsFiscales, Facture, Vacance
from core.utils.utils_dates import LISTE_MOIS

NBRE_MAX_PROPOSITIONS = 3
NBRE_LOTS_ANALYSES = 30
LONGUEUR_MAX_NOM = 200
ECART_MAX_VACANCES = 3
NOMS_VACANCES = {"Février": "de Février", "Pâques": "de Pâques", "Eté": "d'Été", "Été": "d'Été", "Toussaint": "de la Toussaint", "Noël": "de Noël"}

REGEX_MOIS = re.compile(r"\b(janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[ûu]t|septembre|octobre|novembre|d[ée]cembre)\b", re.IGNORECASE)
REGEX_ANNEE = re.compile(r"\b20\d\d\b")
REGEX_MOIS_ANNEE = re.compile(r"(?<![\d/-])(0?[1-9]|1[0-2])([/-])(20\d\d)(?![\d/-])")
REGEX_ANNEE_MOIS = re.compile(r"(?<![\d/-])(20\d\d)([/-])(0?[1-9]|1[0-2])(?![\d/-])")


def Nom_mois(date):
    return LISTE_MOIS[date.month - 1].capitalize()


def Est_debut_mois(date):
    return date.day == 1


def Est_fin_mois(date):
    return date.day == calendar.monthrange(date.year, date.month)[1]


def Est_un_mois(date_debut, date_fin):
    """ True si la période correspond exactement à un mois complet """
    return Est_debut_mois(date_debut) and Est_fin_mois(date_fin) and (date_debut.year, date_debut.month) == (date_fin.year, date_fin.month)


def Get_nom_periode(date_debut, date_fin):
    """ Renvoie un nom adapté à la période. Ex : Décembre 2026, 4e trimestre 2026, Vacances de Noël 2026, Du 05/12 au 18/12/2026 """
    if Est_debut_mois(date_debut) and Est_fin_mois(date_fin):
        nbre_mois = (date_fin.year - date_debut.year) * 12 + date_fin.month - date_debut.month + 1
        if nbre_mois == 1:
            return "%s %d" % (Nom_mois(date_debut), date_debut.year)
        if nbre_mois == 12 and date_debut.month == 1:
            return "Année %d" % date_debut.year
        if nbre_mois == 3 and date_debut.month in (1, 4, 7, 10):
            numero = (date_debut.month + 2) // 3
            return "%d%s trimestre %d" % (numero, "er" if numero == 1 else "e", date_debut.year)
        annee_debut = "" if date_debut.year == date_fin.year else " %d" % date_debut.year
        return "%s%s %s %s %d" % (Nom_mois(date_debut), annee_debut, "-" if nbre_mois == 2 else "à", Nom_mois(date_fin), date_fin.year)

    # Périodes de vacances (avec une tolérance de quelques jours, pour les week-ends)
    ecart = datetime.timedelta(days=ECART_MAX_VACANCES)
    vacance = Vacance.objects.filter(date_debut__range=(date_debut - ecart, date_debut + ecart), date_fin__range=(date_fin - ecart, date_fin + ecart)).first()
    if vacance:
        return "Vacances %s %d" % (NOMS_VACANCES.get(vacance.nom, vacance.nom), vacance.annee)

    if date_debut == date_fin:
        return "Le %s" % date_debut.strftime("%d/%m/%Y")
    return "Du %s au %s" % (date_debut.strftime("%d/%m" if date_debut.year == date_fin.year else "%d/%m/%Y"), date_fin.strftime("%d/%m/%Y"))


def Transposer_nom(nom, date):
    """ Remplace le mois et l'année dans le nom d'un lot. Ex : Cantine - Novembre 2026 -> Cantine - Décembre 2026
        Renvoie None si le nom ne contient pas un mois et un seul. """
    # Formats numériques : 11/2026 ou 2026-11
    for regex, modele in ((REGEX_MOIS_ANNEE, "{mois}{sep}{annee}"), (REGEX_ANNEE_MOIS, "{annee}{sep}{mois}")):
        trouves = list(regex.finditer(nom))
        if len(trouves) == 1:
            ancien_mois = trouves[0].group(1 if regex is REGEX_MOIS_ANNEE else 3)
            mois = "%02d" % date.month if len(ancien_mois) == 2 else str(date.month)
            return nom[:trouves[0].start()] + modele.format(mois=mois, sep=trouves[0].group(2), annee=date.year) + nom[trouves[0].end():]

    # Mois en toutes lettres, en conservant la casse
    trouves = list(REGEX_MOIS.finditer(nom))
    annees = REGEX_ANNEE.findall(nom)
    if len(trouves) != 1 or len(annees) > 1:
        return None
    ancien_mois, mois = trouves[0].group(0), LISTE_MOIS[date.month - 1]
    if ancien_mois.isupper():
        mois = mois.upper()
    elif ancien_mois[0].isupper():
        mois = mois.capitalize()
    return REGEX_ANNEE.sub(str(date.year), nom[:trouves[0].start()] + mois + nom[trouves[0].end():])


def Est_date_seule(nom):
    """ True si le nom du lot ne contient rien d'autre qu'un mois et une année """
    for regex in (REGEX_MOIS_ANNEE, REGEX_ANNEE_MOIS, REGEX_MOIS, REGEX_ANNEE):
        nom = regex.sub("", nom)
    return not re.search(r"\w", nom)


def Memes_activites(activites_facture, activites):
    """ Compare les activités mémorisées dans une facture (Ex : "3;8;12", tronqué à 200 caractères) avec la sélection """
    if len(activites_facture) >= 200:
        return activites_facture == ";".join([str(idactivite) for idactivite in activites])[:200]
    return set(activites_facture.split(";")) == {str(idactivite) for idactivite in activites}


def Get_propositions(date_debut, date_fin, activites=[], nom_selection=None):
    """ Renvoie les noms de lots à proposer.
        activites : liste des ID des activités sélectionnées
        nom_selection : nom de l'activité ou du groupe d'activités si un seul est coché """
    # Derniers lots utilisés, du plus récent au plus ancien
    lots = list(LotFactures.objects.annotate(derniere_facture=Max("facture__pk")).filter(derniere_facture__isnull=False).order_by("-derniere_facture")[:NBRE_LOTS_ANALYSES])
    dict_activites = dict(Facture.objects.filter(pk__in=[lot.derniere_facture for lot in lots]).values_list("pk", "activites"))

    # 1. Nom du dernier lot utilisé avec les mêmes activités, transposé au nouveau mois. A défaut, on ne reprend
    #    la présentation du dernier lot que s'il n'évoque pas d'autres activités (Ex : 11/2026).
    nom_habituel = None
    if Est_un_mois(date_debut, date_fin) and lots:
        lot_modele = next((lot for lot in lots if Memes_activites(dict_activites.get(lot.derniere_facture) or "", activites)), None)
        if not lot_modele and Est_date_seule(lots[0].nom):
            lot_modele = lots[0]
        if lot_modele:
            nom_habituel = Transposer_nom(lot_modele.nom, date_debut)
    nom_periode = Get_nom_periode(date_debut, date_fin)
    propositions = [{"nom": nom_habituel or nom_periode, "type": "periode"}]

    # 2. Période et activité, sauf si le nom habituel contient déjà une précision
    if nom_selection and (not nom_habituel or Est_date_seule(nom_habituel)):
        propositions.append({"nom": "%s - %s" % (propositions[0]["nom"], nom_selection), "type": "activite"})

    # 3. Dernier lot utilisé
    if lots:
        propositions.append({"nom": lots[0].nom, "type": "dernier", "id": lots[0].pk})

    return Supprimer_doublons(propositions)


def Get_propositions_rappels(date_emission):
    """ Renvoie les noms de lots de rappels à proposer pour le mois d'émission des lettres """
    dernier_lot = LotRappels.objects.annotate(dernier_rappel=Max("rappel__pk")).filter(dernier_rappel__isnull=False).order_by("-dernier_rappel").first()
    nom_habituel = Transposer_nom(dernier_lot.nom, date_emission) if dernier_lot else None
    propositions = [{"nom": nom_habituel or "Rappels %s %d" % (LISTE_MOIS[date_emission.month - 1], date_emission.year), "type": "periode"}]
    if dernier_lot:
        propositions.append({"nom": dernier_lot.nom, "type": "dernier", "id": dernier_lot.pk})
    return Supprimer_doublons(propositions)


def Get_propositions_attestations(date_debut, date_fin):
    """ Renvoie les noms de lots d'attestations fiscales à proposer pour la période """
    dernier_lot = LotAttestationsFiscales.objects.annotate(derniere_attestation=Max("attestationfiscale__pk")).filter(derniere_attestation__isnull=False).order_by("-derniere_attestation").first()
    if date_debut.year == date_fin.year and Est_debut_mois(date_debut) and date_debut.month == 1 and Est_fin_mois(date_fin) and date_fin.month == 12:
        # Nom du dernier lot utilisé, transposé à la nouvelle année. Ex : Crédit d'impôt 2025 -> Crédit d'impôt 2026
        habituel = dernier_lot and len(REGEX_ANNEE.findall(dernier_lot.nom)) == 1 and not REGEX_MOIS.search(dernier_lot.nom)
        nom = REGEX_ANNEE.sub(str(date_debut.year), dernier_lot.nom) if habituel else "Attestations fiscales %d" % date_debut.year
    else:
        nom = "Attestations fiscales - %s" % Get_nom_periode(date_debut, date_fin)
    propositions = [{"nom": nom, "type": "periode"}]
    if dernier_lot:
        propositions.append({"nom": dernier_lot.nom, "type": "dernier", "id": dernier_lot.pk})
    return Supprimer_doublons(propositions)


def Supprimer_doublons(propositions=[]):
    resultats, noms = [], set()
    for proposition in propositions:
        proposition["nom"] = proposition["nom"].strip()[:LONGUEUR_MAX_NOM]
        if proposition["nom"].casefold() not in noms:
            noms.add(proposition["nom"].casefold())
            resultats.append(proposition)
    return resultats[:NBRE_MAX_PROPOSITIONS]
