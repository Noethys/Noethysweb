# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Informations affichées pendant la saisie d'une location : disponibilité, frise, dates d'une récurrence et tarifs """

import datetime
from django.db.models import Q
from core.models import Location
from core.utils import utils_preferences
from locations.utils.utils_locations import Calcule_reste

JOURS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
INFINI = datetime.datetime(2999, 1, 1)
NBRE_MAX_DATES = 60


def Format_heure(date=None):
    return "%dh%s" % (date.hour, "%02d" % date.minute if date.minute else "")


def Format_jour(date=None, annee=False):
    return "%s %d %s%s" % (JOURS[date.weekday()], date.day, MOIS[date.month - 1], " %d" % date.year if annee else "")


def Format_montant(montant=0):
    return ("%.2f %s" % (montant, utils_preferences.Get_symbole_monnaie())).replace(".", ",", 1)


def Formate_tarifs(tarifs=[]):
    return [{"label": tarif["label"], "montant": "%.2f" % tarif["montant"], "tva": "%.2f" % float(tarif["tva"]), "texte": "%s : %s" % (tarif["description"] or tarif["label"], Format_montant(tarif["montant"]))} for tarif in tarifs]


def Formate_occurences(occurences=[], ignorees=[]):
    """ Dates d'une récurrence. Les dates indisponibles sont signalées. """
    toutes = sorted([(occurence["date_debut"], True) for occurence in occurences] + [(occurence["date_debut"], False) for occurence in ignorees])
    annees = len(set([date.year for date, libre in toutes])) > 1
    return {"etat": "ok" if occurences and not ignorees else "ko", "nbre": len(occurences), "nbre_ignorees": len(ignorees), "autres": max(0, len(toutes) - NBRE_MAX_DATES),
            "dates": [{"texte": Format_jour(date, annees), "libre": libre} for date, libre in toutes[:NBRE_MAX_DATES]]}


def Texte_occupation(location=None, meme_jour=False):
    """ Exemple : Théâtre du Bourg de 14h à 23h """
    if not location.date_fin:
        return "%s à partir du %s sans date de fin" % (location.famille, Format_jour(location.date_debut))
    if location.date_debut.date() == location.date_fin.date():
        return "%s %sde %s à %s" % (location.famille, "" if meme_jour else "le %s " % Format_jour(location.date_debut), Format_heure(location.date_debut), Format_heure(location.date_fin))
    return "%s du %s %s au %s %s" % (location.famille, Format_jour(location.date_debut), Format_heure(location.date_debut), Format_jour(location.date_fin), Format_heure(location.date_fin))


def Analyse_periode(produit=None, date_debut=None, date_fin=None, quantite=1, location_exclue=None):
    """ Disponibilité d'un produit sur une période et frise de la journée ou des jours concernés """
    fin = date_fin or INFINI

    # Plage affichée par la frise : la journée, ou les jours de la location (31 au maximum)
    dernier_jour = (fin - datetime.timedelta(minutes=1)).date()
    nbre_jours = (dernier_jour - date_debut.date()).days + 1
    minuit, axe, frise_debut, frise_fin = datetime.datetime.combine(date_debut.date(), datetime.time()), [], None, None
    if nbre_jours == 1:
        heure_debut = min(7, date_debut.hour)
        frise_debut, frise_fin = minuit + datetime.timedelta(hours=heure_debut), minuit + datetime.timedelta(days=1)
        axe = [(minuit + datetime.timedelta(hours=heure), "%dh" % heure) for heure in range(heure_debut + 1, 24) if heure % 2 == 0]
    elif nbre_jours <= 31:
        frise_debut, frise_fin = minuit, minuit + datetime.timedelta(days=nbre_jours)
        pas = nbre_jours // 8 + 1
        axe = [(minuit + datetime.timedelta(days=jour, hours=12), Format_jour(minuit + datetime.timedelta(days=jour)) if pas == 1 else (minuit + datetime.timedelta(days=jour)).strftime("%d/%m")) for jour in range(0, nbre_jours, pas)]

    # Autres locations du produit
    limite_debut, limite_fin = frise_debut or date_debut, frise_fin or fin
    conditions = Q(produit=produit, date_debut__lt=limite_fin) & (Q(date_fin__isnull=True) | Q(date_fin__gt=limite_debut))
    if location_exclue:
        conditions &= ~Q(pk=location_exclue.pk)
    locations = list(Location.objects.select_related("famille").filter(conditions).order_by("date_debut"))
    en_conflit = [location for location in locations if location.date_debut < fin and (not location.date_fin or location.date_fin > date_debut)]
    reste = Calcule_reste(produit.quantite, locations, date_debut, fin)
    disponible = reste >= quantite

    # Message
    precisions = []
    if produit.quantite > 1:
        titre = "%d disponible%s sur %d" % (max(0, reste), "s" if reste > 1 else "", produit.quantite)
        precisions.append("pendant toute la période." if disponible else ": quantité insuffisante pour cette période.")
    elif disponible:
        titre = "Disponible"
    else:
        titre = "Déjà réservé" if en_conflit else "Indisponible"
        textes = [Texte_occupation(location, meme_jour=nbre_jours == 1) for location in en_conflit[:3]]
        if len(en_conflit) > 3:
            textes.append("%d autre%s" % (len(en_conflit) - 3, "s" if len(en_conflit) > 4 else ""))
        if textes:
            precisions.append("par %s." % ", ".join(textes))
        if nbre_jours == 1 and en_conflit:
            libres, curseur = [], frise_debut
            for location in locations:
                if location.date_debut - curseur >= datetime.timedelta(hours=1):
                    libres.append((curseur, location.date_debut))
                curseur = max(curseur, location.date_fin or frise_fin)
            if frise_fin - curseur >= datetime.timedelta(hours=1):
                libres.append((curseur, frise_fin))
            if libres:
                precisions.append("Libre %s." % ", ".join(["de %s à %s" % (Format_heure(debut), "minuit" if fin_libre == frise_fin else Format_heure(fin_libre)) for debut, fin_libre in libres]))
    resultat = {"etat": "ok" if disponible else "ko", "titre": titre, "message": " ".join(precisions)}

    # Frise
    if frise_debut:
        def Position(date):
            return round(max(0, min(1, (date - frise_debut).total_seconds() / (frise_fin - frise_debut).total_seconds())) * 100, 3)

        def Segment(debut, fin_segment, **kwargs):
            return dict({"x0": Position(debut), "x1": Position(fin_segment)}, **kwargs)

        frise = {"location": Segment(date_debut, fin), "axe": [{"x": Position(date), "texte": texte} for date, texte in axe]}
        if produit.quantite > 1:
            # Quantité restante heure par heure, hors location en cours de saisie
            bornes = sorted(set([frise_debut, frise_fin, max(frise_debut, date_debut), min(frise_fin, fin)] + [date for location in locations for date in (location.date_debut, location.date_fin) if date and frise_debut < date < frise_fin]))
            frise["restes"] = []
            for debut_tranche, fin_tranche in zip(bornes, bornes[1:]):
                reste_tranche = Calcule_reste(produit.quantite, locations, debut_tranche, fin_tranche)
                insuffisant = reste_tranche < quantite and debut_tranche < fin and fin_tranche > date_debut
                if frise["restes"] and (frise["restes"][-1]["reste"], frise["restes"][-1]["ko"]) == (reste_tranche, insuffisant):
                    frise["restes"][-1]["x1"] = Position(fin_tranche)
                else:
                    frise["restes"].append(Segment(debut_tranche, fin_tranche, reste=reste_tranche, ko=insuffisant))
        else:
            frise["autres"] = [Segment(location.date_debut, location.date_fin or frise_fin, texte=str(location.famille)) for location in locations]
            frise["conflits"] = [Segment(max(location.date_debut, date_debut), min(location.date_fin or INFINI, fin)) for location in en_conflit]
        resultat["frise"] = frise
    return resultat
