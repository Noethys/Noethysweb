# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Données du widget Locations de la page d'accueil """

import datetime, re
from django.db.models import F, Q, Exists, OuterRef
from core.models import IndisponibiliteProduit, Location, Prestation, Produit
from core.utils import utils_parametres
from locations.utils import utils_locations, utils_planning_locations

CATEGORIE_PARAMETRES = "accueil_locations"
NBRE_SALLES_MAX = 8             # Au-delà, les produits libres ce jour-là sont repliés
NBRE_LIGNES_MAX = 8             # Nombre de lignes affichées dans chaque rubrique de l'onglet A traiter


def Lire_date(texte=None):
    """ Date AAAA-MM-JJ envoyée par le widget, aujourd'hui par défaut ou si invalide """
    try:
        return datetime.datetime.strptime(texte, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return datetime.date.today()


def Get_signaler_prestations(utilisateur=None):
    return utils_parametres.Get(nom="signaler_sans_prestation", categorie=CATEGORIE_PARAMETRES, utilisateur=utilisateur, valeur=True)


def Set_signaler_prestations(utilisateur=None, valeur=True):
    utils_parametres.Set(nom="signaler_sans_prestation", categorie=CATEGORIE_PARAMETRES, utilisateur=utilisateur, valeur=valeur)


def Format_heure(date=None):
    return "%dh%s" % (date.hour, "%02d" % date.minute if date.minute else "")


def Couleur(valeur=None):
    return valeur if re.match(r"^#[0-9a-fA-F]{3,8}$", valeur or "") else "#3c8dbc"


def Format_horaires(debut=None, fin=None, jour=None):
    """ Horaires du jour affiché et, si besoin, dates d'une location sur plusieurs jours """
    lendemain = jour + datetime.timedelta(days=1)
    commence_avant = debut.date() < jour
    if not fin:
        return {"debut": "Journée" if commence_avant else Format_heure(debut), "fin": "", "dates": "Depuis le %s" % debut.strftime("%d/%m/%Y") if commence_avant else "Sans fin"}
    # Une location terminée à minuit n'occupe pas le lendemain
    termine_apres = fin > datetime.datetime.combine(lendemain, datetime.time())
    if not commence_avant:
        return {"debut": Format_heure(debut), "fin": Format_heure(fin), "dates": "Fin le %s" % fin.strftime("%d/%m") if termine_apres else ""}
    if termine_apres:
        return {"debut": "Journée", "fin": "", "dates": "%s au %s" % (debut.strftime("%d/%m"), fin.strftime("%d/%m"))}
    return {"debut": "Jusqu'à %s" % Format_heure(fin), "fin": "", "dates": "Depuis le %s" % debut.strftime("%d/%m")}


# ------------------------------------------------- Onglet Journée -------------------------------------------------

def Get_heures(locations=[], jour=None, utilisateur=None):
    """ Plage horaire du planning, élargie si une location commencée ce jour-là n'y serait pas visible """
    parametres = utils_planning_locations.Get_parametres(utilisateur)
    heure_min, heure_max = parametres["heure_min"], parametres["heure_max"]
    minuit = datetime.datetime.combine(jour, datetime.time())
    for location in locations:
        if location.date_debut >= minuit:
            debut = (location.date_debut - minuit).total_seconds() / 3600
            fin = (location.date_fin - minuit).total_seconds() / 3600 if location.date_fin else 24
            if fin <= heure_min:
                heure_min = int(debut)
            if debut >= heure_max:
                heure_max = min(24, max(int(debut) + 1, int(-(-fin // 1))))
    return heure_min, heure_max


def Range_couloirs(barres=[]):
    """ Place sur des lignes différentes les barres qui se chevauchent et renvoie le nombre de lignes """
    fins = []
    for barre in sorted(barres, key=lambda barre: barre["debut"]):
        couloir = next((index for index, fin in enumerate(fins) if fin <= barre["debut"]), len(fins))
        fins[couloir:couloir + 1] = [barre["fin"]]
        barre["couloir"] = couloir
    return max(1, len(fins))


def Get_journee(date=None, utilisateur=None):
    """ Locations, options et indisponibilités d'une journée """
    maintenant, jour = datetime.datetime.now(), date or datetime.date.today()
    debut_jour = datetime.datetime.combine(jour, datetime.time())
    fin_jour = debut_jour + datetime.timedelta(days=1)
    condition = utils_planning_locations.Condition_periode(debut_jour, fin_jour)
    locations = list(Location.objects.select_related("famille", "produit").filter(condition).exclude(etat="ANNULEE").order_by("date_debut", "produit__nom", "pk"))
    indisponibilites = [(indisponibilite, produit) for indisponibilite in IndisponibiliteProduit.objects.prefetch_related("produits").filter(condition).order_by("date_debut") for produit in indisponibilite.produits.all()]

    # Frise
    heure_min, heure_max = Get_heures(locations, jour, utilisateur)
    debut, fin = debut_jour + datetime.timedelta(hours=heure_min), debut_jour + datetime.timedelta(hours=heure_max)
    duree = (fin - debut).total_seconds()

    def Position(instant):
        return max(0, min(100, (instant - debut).total_seconds() / duree * 100))

    def Cree_barre(objet, **kwargs):
        gauche, droite = Position(objet.date_debut), Position(objet.date_fin) if objet.date_fin else 100
        return dict(kwargs, debut=gauche, fin=droite, gauche="%.2f" % gauche, largeur="%.2f" % max(1, droite - gauche)) if droite > gauche else None

    lignes, barres, materiel = [], {}, {}
    for location in locations:
        horaires = Format_horaires(location.date_debut, location.date_fin, jour)
        if location.etat == "OPTION":
            statut = "expiree" if location.Est_expiree() else "option"
        elif location.date_fin and location.date_fin <= maintenant:
            statut = "terminee"
        else:
            statut = "encours" if location.date_debut <= maintenant else "avenir"
        unique = location.produit.quantite <= 1
        ligne = {"location": location, "horaires": horaires, "statut": statut, "couleur": Couleur(location.produit.couleur), "unique": unique}
        lignes.append(ligne)
        if unique:
            texte_horaires = " ".join([texte for texte in (horaires["debut"] + (" - " + horaires["fin"] if horaires["fin"] else ""), "(%s)" % horaires["dates"] if horaires["dates"] else "") if texte])
            barre = Cree_barre(location, location=location, statut=statut, texte=str(location.famille), horaires=texte_horaires)
            if barre:
                barres.setdefault(location.produit_id, []).append(barre)
        elif location.Est_bloquante():
            materiel.setdefault(location.produit_id, []).append(utils_locations.Occupation(location=location))

    liste_indisponibilites = []
    for indisponibilite, produit in indisponibilites:
        horaires = Format_horaires(indisponibilite.date_debut, indisponibilite.date_fin, jour)
        if horaires["debut"] == "Journée":
            dates = "du " + horaires["dates"] if indisponibilite.date_fin else horaires["dates"].lower()
        elif not horaires["fin"]:
            dates = " ".join([texte.lower() for texte in (horaires["debut"], horaires["dates"]) if texte])
        else:
            dates = "de %s à %s%s" % (horaires["debut"], horaires["fin"], " (%s)" % horaires["dates"].lower() if horaires["dates"] else "")
        liste_indisponibilites.append({"produit": produit, "motif": indisponibilite.motif, "dates": dates, "quantite": utils_locations.Quantite_indisponible(indisponibilite, produit) if produit.quantite > 1 else None})
        if produit.quantite <= 1:
            barre = Cree_barre(indisponibilite, statut="indisponible", texte=indisponibilite.motif, horaires=dates)
            if barre:
                barres.setdefault(produit.pk, []).append(barre)

    salles, stocks = [], []
    for produit in Produit.objects.select_related("categorie").order_by("categorie__nom", "nom"):
        if produit.quantite <= 1:
            elements = barres.get(produit.pk, [])
            salles.append({"produit": produit, "couleur": Couleur(produit.couleur), "barres": elements, "nbre_couloirs": Range_couloirs(elements)})
        elif produit.pk in materiel:
            # Quantité maximale louée au même moment
            quantite = produit.quantite - utils_locations.Calcule_reste(produit.quantite, materiel[produit.pk], debut_jour, fin_jour)
            stocks.append({"produit": produit, "couleur": Couleur(produit.couleur), "quantite": quantite, "taux": min(100, round(quantite * 100 / produit.quantite))})
    nbre_libres = len([salle for salle in salles if not salle["barres"]])
    pas = 2 if heure_max - heure_min > 8 else 1
    return {
        "date": jour, "lignes": lignes, "indisponibilites": liste_indisponibilites, "salles": salles, "stocks": stocks,
        "heure_min": heure_min, "heure_max": heure_max,
        "nbre_repliees": nbre_libres if len(salles) > NBRE_SALLES_MAX else 0,
        "graduations": [{"label": "%dh" % heure, "position": "%.2f" % ((heure - heure_min) / (heure_max - heure_min) * 100)} for heure in range(heure_min, heure_max, pas)],
        "maintenant": "%.2f" % Position(maintenant) if debut <= maintenant < fin else None,
    }


# ------------------------------------------------- Onglet A traiter -------------------------------------------------

def Regroupe_series(locations=[]):
    """ Une série n'apparaît qu'une fois, à la place de sa première location """
    groupes = {}
    for location in locations:
        groupe = groupes.setdefault(location.serie or "location%d" % location.pk, {"location": location, "nbre": 0, "couleur": Couleur(location.produit.couleur)})
        groupe["nbre"] += 1
    return list(groupes.values())


def Get_a_traiter(utilisateur=None):
    """ Options à confirmer et, si l'utilisateur le souhaite, locations à venir sans prestation """
    aujourdhui = datetime.date.today()
    locations = Location.objects.select_related("famille", "produit")
    options = Regroupe_series(locations.filter(etat="OPTION").order_by(F("option_limite").asc(nulls_last=True), "date_debut", "pk"))
    for option in options:
        limite = option["location"].option_limite
        jours = (limite - aujourdhui).days if limite else None
        if jours is None:
            option["delai"], option["classe"] = "Sans limite", "light"
        elif jours < 0:
            option["delai"], option["classe"] = "Expirée", "danger"
        else:
            option["delai"], option["classe"] = {0: "Aujourd'hui", 1: "Demain"}.get(jours, "Dans %d j" % jours), "warning" if jours <= 1 else "light"

    signaler, sans_prestation = Get_signaler_prestations(utilisateur), []
    if signaler:
        conditions = Q(date_fin__isnull=True) | Q(date_fin__gt=datetime.datetime.now())
        sans_prestation = Regroupe_series(locations.filter(conditions, ~Exists(Prestation.objects.filter(location=OuterRef("pk"))), etat="CONFIRMEE", date_debut__isnull=False).order_by("date_debut", "pk"))
    return {
        "total": len(options) + len(sans_prestation), "signaler": signaler,
        "options": options[:NBRE_LIGNES_MAX], "nbre_options_masquees": max(0, len(options) - NBRE_LIGNES_MAX),
        "sans_prestation": sans_prestation[:NBRE_LIGNES_MAX], "nbre_sans_prestation_masquees": max(0, len(sans_prestation) - NBRE_LIGNES_MAX),
    }
