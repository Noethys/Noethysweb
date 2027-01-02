# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging
logger = logging.getLogger(__name__)
from django.db import transaction
from django.db.models import Q, Count
from core.models import Prestation, Consommation, Ventilation
from core.utils import utils_dates
from consommations.utils.utils_grille_virtuelle import Grille_virtuelle
from consommations.views.grille import GrilleObsolete


def Recalculer(request=None, date_debut=None, date_fin=None):
    """ Recalcule toutes les prestations d'une période (commande recalculer_prestations) """
    # Recherche les prestations de la période
    condition = Q(date__gte=date_debut, date__lte=date_fin, categorie="consommation", activite__isnull=False, famille__isnull=False, individu__isnull=False)
    prestations = Prestation.objects.filter(condition).values("famille_id", "individu_id", "activite_id").annotate(nbre_prestations=Count("idprestation"))

    # Recalcul dans la grille virtuelle
    logger.debug("Lancement procédure de recalcul des prestations %s > %s ..." % (date_debut, date_fin))
    for prestation in prestations:
        logger.debug("Recalculer des prestations : famille ID%d | individu ID%d | activite ID%d" % (prestation["famille_id"], prestation["individu_id"], prestation["activite_id"]))
        Recalculer_individu(request, prestation["famille_id"], prestation["individu_id"], prestation["activite_id"], date_debut, date_fin)
    logger.debug("Fin de la procédure de recalcul des prestations.")


def Recalculer_individu(request=None, idfamille=None, idindividu=None, idactivite=None, date_debut=None, date_fin=None):
    grille = Grille_virtuelle(request=request, idfamille=idfamille, idindividu=idindividu, idactivite=idactivite, date_min=date_debut, date_max=date_fin)
    grille.Recalculer_tout()
    grille.Enregistrer()


def Get_consommations(activite=None, date_debut=None, date_fin=None):
    """ Seules les consommations sont recalculées : les prestations saisies manuellement ne sont pas concernées """
    return Consommation.objects.filter(activite=activite, date__gte=date_debut, date__lte=date_fin, inscription__famille__isnull=False, inscription__activite=activite)


def Get_photo(activite=None, idfamille=None):
    """ Etat des prestations et des ventilations d'une famille sur l'activité """
    prestations = {p["pk"]: p for p in Prestation.objects.filter(famille_id=idfamille, activite=activite, individu__isnull=False)
                                                        .values("pk", "individu_id", "date", "label", "montant", "facture_id", "facture__numero").order_by("date", "pk")}
    ventilations = {v["pk"]: v for v in Ventilation.objects.filter(prestation__in=list(prestations)).values("pk", "prestation_id", "montant")}
    return prestations, ventilations


def Comparer(avant={}, apres={}, ventilations_avant={}, ventilations_apres={}, date_debut=None, date_fin=None):
    """ Renvoie {idindividu: infos} à partir de l'état des prestations avant et après le recalcul """
    resultats = {}
    def Get_ligne(idindividu):
        return resultats.setdefault(idindividu, {"nbre": 0, "nbre_facturees": 0, "actuel": 0.0, "ecart": 0.0, "regle": 0.0, "detail": []})

    for prestation in avant.values():
        if date_debut <= prestation["date"] <= date_fin:
            ligne = Get_ligne(prestation["individu_id"])
            ligne["nbre"] += 1
            ligne["nbre_facturees"] += 1 if prestation["facture_id"] else 0
            ligne["actuel"] += float(prestation["montant"])

    # Les prestations supprimées et créées sont rapprochées par date
    modifications = {}
    for pk, prestation in avant.items():
        if pk not in apres:
            modifications.setdefault((prestation["individu_id"], prestation["date"]), ([], []))[0].append(prestation)
        elif (apres[pk]["montant"], apres[pk]["label"]) != (prestation["montant"], prestation["label"]):
            couple = modifications.setdefault((prestation["individu_id"], prestation["date"]), ([], []))
            couple[0].append(prestation)
            couple[1].append(apres[pk])
    for pk, prestation in apres.items():
        if pk not in avant:
            modifications.setdefault((prestation["individu_id"], prestation["date"]), ([], []))[1].append(prestation)

    for (idindividu, date), (anciennes, nouvelles) in sorted(modifications.items(), key=lambda item: (item[0][0], item[0][1])):
        ligne = Get_ligne(idindividu)
        for index in range(max(len(anciennes), len(nouvelles))):
            ancienne = anciennes[index] if index < len(anciennes) else None
            nouvelle = nouvelles[index] if index < len(nouvelles) else None
            ligne["ecart"] += float(nouvelle["montant"] if nouvelle else 0) - float(ancienne["montant"] if ancienne else 0)
            ligne["detail"].append({
                "date": utils_dates.ConvertDateToFR(date),
                "ancien_label": ancienne["label"] if ancienne else None, "ancien_montant": float(ancienne["montant"]) if ancienne else None,
                "label": nouvelle["label"] if nouvelle else None, "montant": float(nouvelle["montant"]) if nouvelle else None,
            })

    # Règlements qui ne sont plus ventilés sur une prestation
    for pk, ventilation in ventilations_avant.items():
        if pk not in ventilations_apres:
            Get_ligne(avant[ventilation["prestation_id"]]["individu_id"])["regle"] += float(ventilation["montant"])

    for ligne in resultats.values():
        for champ in ("actuel", "ecart", "regle"):
            ligne[champ] = round(ligne[champ], 2)
    return resultats


def Traiter_famille(request=None, activite=None, idfamille=None, individus=[], date_debut=None, date_fin=None, simulation=True):
    """ Recalcule les prestations des individus d'une famille et renvoie les différences.
        simulation=True : le vrai recalcul est exécuté dans une transaction qui est ensuite annulée, le résultat est donc exact.
        Les individus d'une même famille sont traités ensemble car certains tarifs dépendent de la fratrie. """
    erreurs = {}
    with transaction.atomic():
        avant, ventilations_avant = Get_photo(activite, idfamille)
        for idindividu in individus:
            try:
                with transaction.atomic():
                    Recalculer_individu(request, idfamille, idindividu, activite.pk, date_debut, date_fin)
            except GrilleObsolete:
                erreurs[idindividu] = "Les prestations ont été modifiées par un autre utilisateur"
            except Exception as err:
                logger.exception("Erreur pendant le recalcul des prestations : famille ID%s, individu ID%s" % (idfamille, idindividu))
                erreurs[idindividu] = "Le calcul a échoué (%s)" % type(err).__name__
        apres, ventilations_apres = Get_photo(activite, idfamille)
        if simulation:
            transaction.set_rollback(True)
    return Comparer(avant, apres, ventilations_avant, ventilations_apres, date_debut, date_fin), erreurs
