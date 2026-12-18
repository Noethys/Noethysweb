# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Modification des locations d'une même série """

import datetime
from types import SimpleNamespace
from core.models import Location, Prestation
from locations.utils.utils_locations import Calcule_reste, Get_occupations
from locations.utils.utils_saisie_location import Format_jour, Format_heure

NBRE_MAX_DATES = 60


def Texte_date(element=None):
    return Format_jour(element["date_debut"], annee=True)


def Prepare_modification(form=None, prestations_modifiees=False):
    """ Calcule les modifications à appliquer, sans rien enregistrer. Seuls les champs modifiés dans le formulaire sont appliqués.
        Renvoie les locations modifiées, indisponibles et facturées """
    donnees, champs = form.cleaned_data, set(form.changed_data) & {"produit", "quantite", "date_debut", "date_fin", "observations"}
    champs |= form.Get_champs_etat()
    if prestations_modifiees and donnees["etat"] != "OPTION":
        champs.add("prestation")
    labels = [("produit", "produit"), ("quantite", "quantité"), ("date", "période"), ("prestation", "prestation"), ("etat", "état"), ("option_limite", "date limite"), ("observations", "observations")]
    plan = {"champs": champs, "textes_champs": [label for code, label in labels if any([champ.startswith(code) for champ in champs])], "modifiees": [], "indisponibles": [], "facturees": [], "erreur": None}

    # Locations concernées (la location du formulaire a déjà reçu les nouvelles valeurs : on relit l'originale)
    originale = Location.objects.get(pk=form.instance.pk)
    locations = Location.objects.select_related("produit", "famille").filter(serie=originale.serie).exclude(etat="ANNULEE").order_by("date_debut", "pk")
    if form.Get_portee() == "SUIVANTES":
        locations = locations.filter(date_debut__gte=originale.date_debut)
    locations = list(locations)
    facturees = set(Prestation.objects.filter(location__in=locations, facture__isnull=False).values_list("location_id", flat=True))

    # Nouvelles valeurs de chaque location
    debut, fin = donnees["date_debut"], donnees["date_fin"]
    decalage = (debut.date() - originale.date_debut.date()).days
    elements = []
    for location in locations:
        element = {"location": location, "produit": donnees["produit"] if "produit" in champs else location.produit, "quantite": donnees["quantite"] if "quantite" in champs else location.quantite,
                   "date_debut": location.date_debut, "date_fin": location.date_fin, "etat": donnees["etat"] if "etat" in champs else location.etat, "option_limite": location.option_limite}
        if champs & {"etat", "option_limite"}:
            element["option_limite"] = donnees["option_limite"]
        if element["etat"] != "OPTION":
            element["option_limite"] = None
        if location.pk in facturees:
            plan["facturees"].append(element)
            continue
        if location.pk == originale.pk:
            element.update({"date_debut": debut, "date_fin": fin})
        else:
            if "date_debut" in champs:
                element["date_debut"] = datetime.datetime.combine(location.date_debut.date() + datetime.timedelta(days=decalage), debut.time())
            if "date_fin" in champs and location.date_fin:
                element["date_fin"] = datetime.datetime.combine(element["date_debut"].date() + datetime.timedelta(days=(fin.date() - debut.date()).days), fin.time())
        # Seules les réservations qui changent sont vérifiées
        element["bloquante"] = Location(etat=element["etat"], option_limite=element["option_limite"]).Est_bloquante()
        element["a_verifier"] = element["bloquante"] and (not location.Est_bloquante() or any([element[nom] != getattr(location, nom) for nom in ("produit", "quantite", "date_debut", "date_fin")]))
        elements.append(element)

    # Sans changement de produit, de période ou de quantité, il n'y a rien à vérifier
    refusees = set()
    if champs & {"produit", "quantite", "date_debut", "date_fin", "etat", "option_limite"}:
        ids = [element["location"].pk for element in elements]
        dates = [element["date_debut"] for element in elements] + [element["location"].date_debut for element in elements]
        autres = Get_occupations(min(dates), None, produits=list({element["produit"].pk: element["produit"] for element in elements}.values()), locations_exclues=ids) if elements else {}
        while True:
            # Une location refusée reste à sa place actuelle et peut donc en gêner une autre : on recommence jusqu'à ce que le résultat soit stable
            occupation = {idproduit: list(liste) for idproduit, liste in autres.items()}
            for element in elements:
                if (element["location"].pk in refusees or not element["a_verifier"]) and element["location"].Est_bloquante():
                    occupation.setdefault(element["location"].produit_id, []).append(element["location"])
            nouvelles = set()
            for element in elements:
                if element["location"].pk in refusees or not element["a_verifier"]:
                    continue
                liste, fin_element = occupation.setdefault(element["produit"].pk, []), element["date_fin"] or datetime.datetime(2999, 1, 1)
                if fin_element <= element["date_debut"] or Calcule_reste(element["produit"].quantite, liste, element["date_debut"], fin_element) < element["quantite"]:
                    nouvelles.add(element["location"].pk)
                else:
                    liste.append(SimpleNamespace(date_debut=element["date_debut"], date_fin=element["date_fin"], quantite=element["quantite"]))
            if not nouvelles:
                break
            refusees |= nouvelles

    for element in elements:
        plan["indisponibles" if element["location"].pk in refusees else "modifiees"].append(element)
    if originale.pk in refusees:
        plan["erreur"] = "Le produit est indisponible pour la location affichée (%s)" % Format_jour(debut, annee=True)
    return plan


def Pluriel(nombre=0, texte=""):
    """ Accorde tous les mots du texte """
    return "%d %s" % (nombre, " ".join([mot + ("s" if nombre > 1 else "") for mot in texte.split(" ")]))


def Texte_resultat(plan={}):
    textes = [Pluriel(len(plan["modifiees"]), "location modifiée")]
    if plan["indisponibles"]:
        textes.append("%s (produit indisponible)" % Pluriel(len(plan["indisponibles"]), "inchangée"))
    if plan["facturees"]:
        textes.append("%s (déjà facturée%s)" % (Pluriel(len(plan["facturees"]), "inchangée"), "s" if len(plan["facturees"]) > 1 else ""))
    return ", ".join(textes)


def Formate_plan(plan={}):
    """ Aperçu affiché dans le formulaire """
    elements = sorted([(element["date_debut"], etat, element) for etat in ("modifiees", "indisponibles", "facturees") for element in plan[etat]], key=lambda item: (item[0], item[2]["location"].pk))
    annees = len(set([date.year for date, etat, element in elements])) > 1
    dates = []
    for date, etat, element in elements[:NBRE_MAX_DATES]:
        horaires = "%s%s" % (Format_heure(date), "-%s" % Format_heure(element["date_fin"]) if element["date_fin"] and element["date_fin"].date() == date.date() else "")
        dates.append({"texte": "%s %s" % (Format_jour(date, annees), horaires), "libre": etat == "modifiees", "facturee": etat == "facturees"})
    return {"etat": "ko" if plan["indisponibles"] else "ok", "serie": True, "champs": plan["textes_champs"], "nbre": len(plan["modifiees"]), "nbre_ignorees": len(plan["indisponibles"]), "nbre_facturees": len(plan["facturees"]),
            "bloquant": plan["erreur"] or "", "autres": max(0, len(elements) - NBRE_MAX_DATES), "dates": dates}
