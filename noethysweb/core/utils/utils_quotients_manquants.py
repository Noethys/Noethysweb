# -*- coding: utf-8 -*-
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, datetime, hashlib
from decimal import Decimal, InvalidOperation
from django.core.cache import cache
from django.http import JsonResponse
from django.db.models import Q
from core.models import Tarif, Quotient, Prestation, Famille, TypeQuotient, TypeGroupeActivite, Activite
from core.utils import utils_parametres

CATEGORIE = "quotients_manquants"
ETATS = ("aucun", "type", "expire", "a_venir", "trou")
LABELS_ETATS = {"aucun": "Aucun quotient", "type": "Pas du type attendu", "expire": "Quotient expiré", "a_venir": "Quotient à venir", "trou": "Période non couverte"}
TRIS = ("famille", "montant", "nbre", "date")
NB_MAX_LIGNES = 50
DUREE_CACHE_PRESTATIONS = 15 * 60

DEFAUT = {"jours_passes": 40, "jours_futurs": 0, "etats": list(ETATS), "groupes": [], "types": [], "montant_min": "0", "tri": "famille"}


def Nettoyer(brut):
    """ Valide et normalise les critères (ne fait jamais confiance aux données reçues) """
    brut = brut if isinstance(brut, dict) else {}

    def entier(nom, mini, maxi):
        try:
            return min(max(int(brut.get(nom, DEFAUT[nom])), mini), maxi)
        except (TypeError, ValueError):
            return DEFAUT[nom]

    try:
        montant_min = max(Decimal(str(brut.get("montant_min", 0)).replace(",", ".")), Decimal("0"))
    except (InvalidOperation, ValueError):
        montant_min = Decimal("0")
    tri = brut.get("tri")
    return {
        "jours_passes": entier("jours_passes", 0, 730),
        "jours_futurs": entier("jours_futurs", 0, 365),
        "etats": [e for e in brut.get("etats", DEFAUT["etats"]) if e in ETATS],
        "groupes": [int(x) for x in brut.get("groupes", []) if str(x).isdigit()],
        "types": [int(x) for x in brut.get("types", []) if str(x).isdigit()],
        "montant_min": str(montant_min),
        "tri": tri if tri in TRIS else "famille",
    }


def Get_criteres(request):
    valeur = utils_parametres.Get(nom="criteres", categorie=CATEGORIE, utilisateur=request.user, valeur={})
    return Nettoyer({**DEFAUT, **(valeur or {})})


def Set_criteres(request):
    """ Vue AJAX : mémorise les critères de l'utilisateur """
    try:
        criteres = Nettoyer(json.loads(request.POST.get("criteres", "{}")))
    except ValueError:
        return JsonResponse({"resultat": False}, status=400)
    if criteres["jours_passes"] + criteres["jours_futurs"] == 0:
        return JsonResponse({"resultat": False, "erreur": "La période analysée doit comporter au moins un jour."}, status=400)
    utils_parametres.Set(nom="criteres", categorie=CATEGORIE, utilisateur=request.user, valeur=criteres)
    return JsonResponse({"resultat": True})


def Get_groupes(request):
    """ Groupes d'activités des structures de l'utilisateur """
    return TypeGroupeActivite.objects.filter(structure__in=request.user.structures.all()).order_by("nom")


def Get_prestations(tarifs, date_debut, date_fin):
    """ Prestations de la période calculées avec ces tarifs : liste de (famille, date, montant, tarif, nom de l'activité).
    Requête lourde conservée 15 minutes en cache. Les tarifs et les quotients sont toujours relus : un quotient saisi est donc
    pris en compte immédiatement. """
    if not tarifs:
        return []
    cle = "quotients_manquants_%s" % hashlib.md5(("%s;%s;%s" % (sorted(tarifs), date_debut, date_fin)).encode("utf8")).hexdigest()
    prestations = cache.get(cle)
    if prestations is None:
        prestations = list(Prestation.objects.filter(tarif__in=list(tarifs), famille__isnull=False, date__gte=date_debut, date__lte=date_fin).values_list(
            "famille_id", "date", "montant", "tarif_id", "activite__nom"))
        cache.set(cle, prestations, DUREE_CACHE_PRESTATIONS)
    return prestations


def Get_lignes(request, c):
    """ Familles ayant des prestations calculées selon le QF à une date non couverte par un quotient du type attendu """
    today = datetime.date.today()
    date_debut, date_fin = today - datetime.timedelta(days=c["jours_passes"]), today + datetime.timedelta(days=c["jours_futurs"])

    # Tarifs basés sur le QF (activités des structures de l'utilisateur) : méthodes "qf", taux d'effort (calculés sur le QF
    # même sans tranches de QF) et formules utilisant les variables QF ou QF_CONNU
    conditions_qf = Q(methode__icontains="qf") | Q(methode__icontains="taux") | Q(methode="formule", tarifligne__formule__icontains="QF")
    tarifs = Tarif.objects.filter(conditions_qf, (Q(date_fin__isnull=True) | Q(date_fin__gte=date_debut)), date_debut__lte=date_fin,
                                  activite__structure__in=request.user.structures.all()).distinct()
    if c["groupes"]:
        groupes = Get_groupes(request).filter(pk__in=c["groupes"])
        tarifs = tarifs.filter(activite__in=Activite.objects.filter(groupes_activites__in=groupes))
    if c["types"]:
        # Un tarif sans type de QF accepte tous les types : il reste concerné
        tarifs = tarifs.filter(Q(type_quotient__in=c["types"]) | Q(type_quotient__isnull=True))

    # Prestations de la période calculées avec ces tarifs
    types_tarifs = dict(tarifs.values_list("pk", "type_quotient_id"))
    prestations = Get_prestations(types_tarifs, date_debut, date_fin)
    if not prestations:
        return []

    # Quotients des familles concernées
    quotients = {}
    for idfamille, debut, fin, idtype in Quotient.objects.filter(famille_id__in={p[0] for p in prestations}).values_list("famille_id", "date_debut", "date_fin", "type_quotient_id"):
        quotients.setdefault(idfamille, []).append((debut, fin, idtype))

    # Une prestation est couverte si un quotient du type demandé par le tarif couvre sa date (même règle que le calcul des tarifs)
    manquants = {}
    for idfamille, date, montant, idtarif, nom_activite in prestations:
        idtype_requis = types_tarifs[idtarif]
        if any(debut <= date <= fin and (not idtype_requis or idtype == idtype_requis) for debut, fin, idtype in quotients.get(idfamille, [])):
            continue
        dict_famille = manquants.setdefault(idfamille, {"dates": [], "total": Decimal(0), "activites": set(), "types": set()})
        dict_famille["dates"].append(date)
        dict_famille["total"] += montant or 0
        if nom_activite:
            dict_famille["activites"].add(nom_activite)
        dict_famille["types"].add(idtype_requis)
    if not manquants:
        return []

    noms_types = dict(TypeQuotient.objects.values_list("pk", "nom"))
    noms_familles = dict(Famille.objects.filter(pk__in=manquants.keys()).values_list("pk", "nom"))

    lignes = []
    for idfamille, dict_famille in manquants.items():
        premiere_date, derniere_date = min(dict_famille["dates"]), max(dict_famille["dates"])
        types_requis = dict_famille["types"]
        quotients_famille = quotients.get(idfamille, [])
        quotients_utiles = [(debut, fin) for debut, fin, idtype in quotients_famille if None in types_requis or idtype in types_requis]

        # Etat du quotient
        fins_avant = [fin for debut, fin in quotients_utiles if fin < premiere_date]
        debuts_apres = [debut for debut, fin in quotients_utiles if debut > premiere_date]
        if not quotients_famille:
            code_etat, etat = "aucun", "Aucun quotient enregistré"
        elif not quotients_utiles:
            code_etat, etat = "type", "Aucun quotient de type %s" % ", ".join(sorted(noms_types.get(idtype, "?") for idtype in types_requis if idtype))
        elif fins_avant:
            code_etat, etat = "expire", "Quotient expiré le %s" % max(fins_avant).strftime("%d/%m/%Y")
        elif debuts_apres:
            code_etat, etat = "a_venir", "Quotient valable à partir du %s" % min(debuts_apres).strftime("%d/%m/%Y")
        else:
            code_etat, etat = "trou", "Période non couverte par un quotient"

        # Filtres sur l'état et le montant
        if code_etat not in c["etats"] or dict_famille["total"] < Decimal(c["montant_min"]):
            continue

        # Dates non couvertes
        if premiere_date == derniere_date:
            etat += " (prestation du %s)" % premiere_date.strftime("%d/%m/%Y")
        else:
            etat += " (prestations du %s au %s)" % (premiere_date.strftime("%d/%m/%Y"), derniere_date.strftime("%d/%m/%Y"))

        lignes.append({
            "titre": noms_familles.get(idfamille, ""), "idfamille": idfamille, "etat": etat, "code_etat": code_etat,
            "activites": sorted(dict_famille["activites"]), "premiere_date": premiere_date,
            "nbre": len(dict_famille["dates"]), "total": dict_famille["total"],
        })

    # Tri
    if c["tri"] == "montant":
        lignes.sort(key=lambda x: (-x["total"], (x["titre"] or "").lower()))
    elif c["tri"] == "nbre":
        lignes.sort(key=lambda x: (-x["nbre"], (x["titre"] or "").lower()))
    elif c["tri"] == "date":
        lignes.sort(key=lambda x: (x["premiere_date"], (x["titre"] or "").lower()))
    else:
        lignes.sort(key=lambda x: (x["titre"] or "").lower())
    return lignes


def Get_donnees(request):
    c = Get_criteres(request)
    lignes = Get_lignes(request, c)
    if c["jours_futurs"]:
        texte_periode = "du %s au %s" % ((datetime.date.today() - datetime.timedelta(days=c["jours_passes"])).strftime("%d/%m/%Y"), (datetime.date.today() + datetime.timedelta(days=c["jours_futurs"])).strftime("%d/%m/%Y"))
    else:
        texte_periode = "sur les %d derniers jours" % c["jours_passes"]
    return {
        "quotients_manquants": lignes[:NB_MAX_LIGNES],
        "quotients_manquants_nb": len(lignes),
        "quotients_manquants_nb_masquees": max(len(lignes) - NB_MAX_LIGNES, 0),
        "quotients_manquants_total": sum((l["total"] for l in lignes), Decimal("0")),
        "quotients_manquants_periode": texte_periode,
        "quotients_manquants_criteres": c,
        "quotients_manquants_nb_criteres": sum([
            c["jours_passes"] != DEFAUT["jours_passes"], c["jours_futurs"] > 0, set(c["etats"]) != set(ETATS),
            bool(c["groupes"]), bool(c["types"]), Decimal(c["montant_min"]) > 0, c["tri"] != "famille"]),
        "quotients_manquants_groupes": Get_groupes(request),
        "quotients_manquants_types": TypeQuotient.objects.order_by("nom"),
        "quotients_manquants_etats": [(code, LABELS_ETATS[code]) for code in ETATS],
    }
