# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging, datetime
logger = logging.getLogger(__name__)
from django.db.models import Q
from core.utils import utils_infos_individus, utils_questionnaires
from core.models import Location, Prestation, IndisponibiliteProduit, TarifProduit
from locations.utils import utils_impression_location


class Locations():
    def __init__(self):
        """ Récupération de toutes les données de base """
        # Récupération des questionnaires
        logger.debug("Recherche tous les questionnaires...")
        self.questionnaires_familles = utils_questionnaires.ChampsEtReponses(categorie="famille")
        self.questionnaires_locations = utils_questionnaires.ChampsEtReponses(categorie="location")
        self.questionnaires_produits = utils_questionnaires.ChampsEtReponses(categorie="produit")

    def GetDonneesImpression(self, liste_locations=[]):
        """ Impression des locations """
        # Recherche les locations
        locations = Location.objects.select_related("famille", "produit", "produit__categorie").filter(pk__in=liste_locations)

        # Recherche les familles concernées
        liste_idfamille = [location.famille_id for location in locations]

        # Récupération des infos de base individus et familles
        logger.debug("Recherche des données utils_infos_individus...")
        self.infosIndividus = utils_infos_individus.Informations(liste_familles=liste_idfamille)

        dictDonnees = {}
        dictChampsFusion = {}
        for location in locations:
            dictDonnee = {
                "select": True,
                "{IDLOCATION}": str(location.pk),
                "{IDPRODUIT}": str(location.produit_id),
                "{DATE_DEBUT}": datetime.datetime.strftime(location.date_debut, "%d/%m/%Y"),
                "{DATE_FIN}": datetime.datetime.strftime(location.date_fin, "%d/%m/%Y") if location.date_fin else "",
                "{HEURE_DEBUT}": datetime.datetime.strftime(location.date_debut, "%Hh%M"),
                "{HEURE_FIN}": datetime.datetime.strftime(location.date_fin, "%Hh%M") if location.date_fin else "",
                "{NOM_PRODUIT}": location.produit.nom,
                "{NOM_CATEGORIE}": location.produit.categorie.nom,
                "{NOTES}": location.observations,
                "{IDFAMILLE}": str(location.famille_id),
                "{FAMILLE_NOM}": location.famille.nom,
                "{FAMILLE_RUE}": location.famille.rue_resid or "",
                "{FAMILLE_CP}": location.famille.cp_resid or "",
                "{FAMILLE_VILLE}": location.famille.ville_resid or "",
            }
            
            # Ajoute les informations de base individus et familles
            dictDonnee.update(self.infosIndividus.GetDictValeurs(mode="famille", ID=location.famille_id, formatChamp=True))
            
            # Ajoute les réponses des questionnaires
            questionnaires = [
                (self.questionnaires_familles, location.famille_id),
                (self.questionnaires_locations, location.pk),
                (self.questionnaires_produits, location.produit_id),
            ]
            for questionnaire, donnee in questionnaires:
                for dictReponse in questionnaire.GetDonnees(donnee):
                    dictDonnee[dictReponse["champ"]] = dictReponse["reponse"]
                    if dictReponse["controle"] == "codebarres":
                        dictDonnee["{CODEBARRES_QUESTION_%d}" % dictReponse["IDquestion"]] = dictReponse["reponse"]

            dictDonnees[location.pk] = dictDonnee
            
            # Champs de fusion pour Email
            dictChampsFusion[location.pk] = {}
            for key, valeur in dictDonnee.items():
                if key.startswith("{"):
                    dictChampsFusion[location.pk][key] = valeur

        return dictDonnees, dictChampsFusion


    def Impression(self, liste_locations=[], dict_options=None, mode_email=False):
        """ Impression des locations """
        # Récupération des données à partir des IDlocation
        logger.debug("Recherche des données d'impression...")
        resultat = self.GetDonneesImpression(liste_locations)
        if resultat == False :
            return False
        dict_locations, dictChampsFusion = resultat

        # Envoi par email
        noms_fichiers = {}
        if mode_email:
            logger.debug("Création des PDF des factures à l'unité...")
            impression = utils_impression_location.Impression(dict_options=dict_options, IDmodele=dict_options["modele"].pk, generation_auto=False)
            for IDlocation, dictLocation in dict_locations.items():
                logger.debug("Création du PDF de la location ID%d..." % IDlocation)
                impression.Generation_document(dict_donnees={IDlocation: dictLocation})
                noms_fichiers[IDlocation] = {"nom_fichier": impression.Get_nom_fichier(), "valeurs": impression.Get_champs_fusion_pour_email("location", IDlocation)}

        # Fabrication du PDF global
        nom_fichier = None
        if not mode_email:
            impression = utils_impression_location.Impression(dict_donnees=dict_locations, dict_options=dict_options, IDmodele=dict_options["modele"].pk)
            nom_fichier = impression.Get_nom_fichier()

        logger.debug("Création des PDF terminée.")
        return {"champs": dictChampsFusion, "nom_fichier": nom_fichier, "noms_fichiers": noms_fichiers}


def Get_tarifs_produit(produit=None, date_debut=None, quantite=1):
    """ Tarifs prédéfinis applicables à un produit pour une date donnée """
    if produit.montant:
        # Si tarif simple
        return [{"id": 0, "label": produit.nom, "montant": produit.montant, "tva": 0.0, "description": ""}]
    # Si tarifs avancés
    tarifs = []
    for tarif in TarifProduit.objects.filter(produit=produit).order_by("date_debut"):
        if tarif.date_debut <= date_debut and (not tarif.date_fin or tarif.date_fin >= date_debut):
            montant = tarif.montant if tarif.methode == "produit_montant_unique" else (tarif.montant or 0) * quantite
            tarifs.append({"id": tarif.pk, "label": produit.nom, "montant": montant or 0, "tva": tarif.tva or 0.0, "description": tarif.description or ""})
    return tarifs


class Occupation():
    """ Période pendant laquelle une partie du stock d'un produit n'est pas disponible : location, option ou indisponibilité """
    def __init__(self, location=None, indisponibilite=None, produit=None):
        objet = location or indisponibilite
        self.location, self.indisponibilite = location, indisponibilite
        self.date_debut, self.date_fin = objet.date_debut, objet.date_fin
        self.quantite = (location.quantite or 1) if location else Quantite_indisponible(indisponibilite, produit)

    def __str__(self):
        return str(self.location.famille) if self.location else self.indisponibilite.motif


def Quantite_indisponible(indisponibilite=None, produit=None):
    return max(1, produit.quantite or 1) if indisponibilite.quantite is None else indisponibilite.quantite


def Q_bloquantes():
    """ Locations qui réservent le produit : locations confirmées et options dont la date limite n'est pas dépassée """
    return Q(etat="CONFIRMEE") | (Q(etat="OPTION") & (Q(option_limite__isnull=True) | Q(option_limite__gte=datetime.date.today())))


def Get_occupations(date_debut=None, date_fin=None, produits=None, locations_exclues=[], indisponibilite_exclue=None):
    """ Occupations de chaque produit sur une période : {idproduit: [Occupation, ...]}. Tous les produits si produits est vide. """
    conditions = Q(date_fin__isnull=True) | Q(date_fin__gt=date_debut)
    if date_fin:
        conditions &= Q(date_debut__lt=date_fin)
    locations = Location.objects.select_related("famille").filter(conditions, Q_bloquantes(), date_debut__isnull=False)
    indisponibilites = IndisponibiliteProduit.objects.prefetch_related("produits").filter(conditions)
    if produits is not None:
        locations = locations.filter(produit__in=produits)
        indisponibilites = indisponibilites.filter(produits__in=produits).distinct()
    if locations_exclues:
        locations = locations.exclude(pk__in=locations_exclues)
    if indisponibilite_exclue:
        indisponibilites = indisponibilites.exclude(pk=indisponibilite_exclue)
    occupations = {}
    for location in locations.order_by("date_debut"):
        occupations.setdefault(location.produit_id, []).append(Occupation(location=location))
    ids = None if produits is None else {produit.pk for produit in produits}
    for indisponibilite in indisponibilites:
        for produit in indisponibilite.produits.all():
            if ids is None or produit.pk in ids:
                occupations.setdefault(produit.pk, []).append(Occupation(indisponibilite=indisponibilite, produit=produit))
    for liste in occupations.values():
        liste.sort(key=lambda occupation: occupation.date_debut)
    return occupations


def Get_stock_disponible(produit=None, date_debut=None, date_fin=None, location_exclue=None):
    """ Recherche si un produit est disponible sur une période donnée """
    if not date_debut:
        date_debut = datetime.datetime(1900, 1, 1)
    if not date_fin:
        date_fin = datetime.datetime(2999, 1, 1)

    # Recherche les locations, les options et les indisponibilités du produit sur la période
    liste_dates = [date_debut, date_fin]
    liste_locations = Get_occupations(date_debut, date_fin, produits=[produit], locations_exclues=[location_exclue.pk] if location_exclue else []).get(produit.pk, [])
    for location in liste_locations:
        if location.date_debut not in liste_dates and location.date_debut > date_debut:
            liste_dates.append(location.date_debut)
        if location.date_fin not in liste_dates and location.date_fin and location.date_fin < date_fin :
            liste_dates.append(location.date_fin)

    # Analyse des périodes de disponibilités
    liste_dates.sort()
    dict_periodes = {}
    for index in range(0, len(liste_dates)-1) :
        debut, fin = (liste_dates[index], liste_dates[index+1])
        disponible = produit.quantite
        loue = 0
        for location in liste_locations :
            if location.date_debut < fin and (not location.date_fin or location.date_fin > debut) :
                disponible -= location.quantite
                loue += location.quantite

        dict_periodes[(debut, fin)] = {"loue": loue, "disponible" : disponible}

    return dict_periodes

def Calcule_reste(quantite=1, locations=[], date_debut=None, date_fin=None):
    """ Quantité disponible pendant toute la période, à partir d'une liste de locations déjà importées """
    concernees = [location for location in locations if location.date_debut < date_fin and (not location.date_fin or location.date_fin > date_debut)]
    maximum = 0
    for instant in [date_debut] + [location.date_debut for location in concernees if location.date_debut > date_debut]:
        maximum = max(maximum, sum([location.quantite or 1 for location in concernees if location.date_debut <= instant and (not location.date_fin or location.date_fin > instant)]))
    return quantite - maximum


def Verifie_dispo_produit(produit=None, date_debut=None, date_fin=None, location_exclue=None, quantite=1):
    """ Vérifie que la quantité demandée d'un produit est disponible """
    liste_anomalies = []
    dictPeriodes = Get_stock_disponible(produit=produit, date_debut=date_debut, date_fin=date_fin, location_exclue=location_exclue)
    liste_periode_non_dispo = []
    for periode, valeurs in dictPeriodes.items():
        if valeurs["disponible"] < (quantite or 1):
            debut = datetime.datetime.strftime(periode[0], "%d/%m/%Y-%Hh%M")
            fin = "Illimité" if periode[1].year == 2999 else datetime.datetime.strftime(periode[1], "%d/%m/%Y-%Hh%M")
            liste_periode_non_dispo.append("Stock disponible du %s au %s : %d sur %d" % (debut, fin, max(0, valeurs["disponible"]), produit.quantite))
    if liste_periode_non_dispo:
        periode_str = "%s - %s" % (date_debut.strftime("%d/%m/%Y %H:%M"), date_fin.strftime("%d/%m/%Y %H:%M") if (date_fin and date_fin.year != 2999) else "Illimitée")
        liste_anomalies.append("Location du %s : Produit indisponible. %s." % (periode_str, ", ".join(liste_periode_non_dispo)))

    return liste_anomalies


def Est_facturee(location=None):
    """ Une location est verrouillée dès qu'une de ses prestations figure sur une facture """
    return Prestation.objects.filter(location=location, facture__isnull=False).exists()


def Texte_location(location=None):
    fin = location.date_fin.strftime("%d/%m/%Y %H:%M") if location.date_fin else "sans fin"
    return "%s (quantité : %d) du %s au %s" % (location.produit.nom, location.quantite or 1, location.date_debut.strftime("%d/%m/%Y %H:%M"), fin)


def Verifie_occurences(produit=None, occurences=[], quantite=1):
    """ Sépare les occurences disponibles et indisponibles (une seule requête pour toute la série) """
    if not occurences:
        return [], []
    debut, fin = min([occurence["date_debut"] for occurence in occurences]), max([occurence["date_fin"] for occurence in occurences])
    locations = Get_occupations(debut, fin, produits=[produit]).get(produit.pk, [])
    disponibles, indisponibles = [], []
    for occurence in occurences:
        reste = Calcule_reste(produit.quantite, locations, occurence["date_debut"], occurence["date_fin"])
        (disponibles if reste >= quantite else indisponibles).append(occurence)
    return disponibles, indisponibles


def Get_jours_indisponibles(date_debut=None, date_fin=None):
    """ Quantité indisponible par produit et par jour : {idproduit: {date: quantite}}. Un jour compte s'il est indisponible au moins 12 heures. """
    debut, fin = datetime.datetime.combine(date_debut, datetime.time()), datetime.datetime.combine(date_fin, datetime.time()) + datetime.timedelta(days=1)
    resultats = {}
    for indisponibilite in IndisponibiliteProduit.objects.prefetch_related("produits").filter(Q(date_fin__isnull=True) | Q(date_fin__gt=debut), date_debut__lt=fin):
        jour = max(debut, datetime.datetime.combine(indisponibilite.date_debut.date(), datetime.time()))
        while jour < min(fin, indisponibilite.date_fin or fin):
            lendemain = jour + datetime.timedelta(days=1)
            if min(lendemain, indisponibilite.date_fin or lendemain) - max(jour, indisponibilite.date_debut) >= datetime.timedelta(hours=12):
                for produit in indisponibilite.produits.all():
                    jours = resultats.setdefault(produit.pk, {})
                    jours[jour.date()] = jours.get(jour.date(), 0) + Quantite_indisponible(indisponibilite, produit)
            jour = lendemain
    return resultats


def Formate_etat(location=None):
    """ Etat d'une location dans les listes """
    if location.etat == "ANNULEE":
        return "<small class='badge text-bg-secondary'>Annulée</small>"
    if location.Est_expiree():
        return "<small class='badge text-bg-danger'>Option expirée</small>"
    if location.etat == "OPTION":
        return "<small class='badge text-bg-warning'>Option%s</small>" % (" jusqu'au %s" % location.option_limite.strftime("%d/%m/%Y") if location.option_limite else "")
    return "<small class='badge text-bg-success'>Confirmée</small>"
