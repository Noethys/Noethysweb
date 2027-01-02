# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging
logger = logging.getLogger(__name__)
import datetime
from django.db.models import Q, Sum, Min, Max
from core.models import Prestation, Ventilation, Famille, Rappel, Facture, ModeleRappel
from decimal import Decimal
from core.utils import utils_dates, utils_conversion, utils_impression, utils_infos_individus, utils_texte
from facturation.utils import utils_impression_rappel

# Prestations à prendre en compte dans les impayés
CHOIX_IMPAYES = [
    ("ECHEANCE", "Factures dont l'échéance est dépassée"),
    ("FACTUREES", "Toutes les prestations facturées"),
    ("TOUTES", "Toutes les prestations"),
]
TAILLE_PAQUET = 500


def Paquets(liste):
    """ Découpe une liste d'ID pour ne pas dépasser le nombre de variables SQL autorisé """
    liste = list(liste)
    return [liste[i:i + TAILLE_PAQUET] for i in range(0, len(liste), TAILLE_PAQUET)]


def Get_modeles_rappels():
    """ Renvoie les modèles de lettres dans l'ordre d'envoi (nombre minimal de jours de retard) """
    return sorted(ModeleRappel.objects.all(), key=lambda modele: (modele.retard_min or 0, modele.pk))


def Get_modele_suivant(modeles=[], dernier_rappel=None):
    """ Renvoie la lettre à envoyer : la première, puis la suivante à chaque relance, sans jamais sauter d'étape.
        Les modèles qui ont le même nombre minimal de jours de retard sont considérés comme une même étape. """
    if not modeles:
        return None
    if not dernier_rappel:
        return modeles[0]
    retard_precedent = dernier_rappel.modele.retard_min or 0
    suivants = [modele for modele in modeles if (modele.retard_min or 0) > retard_precedent]
    return suivants[0] if suivants else dernier_rappel.modele


class Facturation():
    def RemplaceMotsCles(self, texte="", dictValeurs={}):
        if texte == None :
            texte = ""
        for key, valeur, in dictValeurs.items():
            if key in texte and key.startswith("{"):
                texte = texte.replace(key, str(valeur))
        return texte

    def Get_conditions(self, liste_activites=[], date_reference=None, categories_prestations=[], impayes="ECHEANCE", prefixe=""):
        """ Conditions de sélection des prestations. Le préfixe permet d'appliquer les mêmes conditions aux ventilations. """
        def C(**conditions):
            return Q(**{prefixe + champ: valeur for champ, valeur in conditions.items()})

        conditions = (C(activite__in=liste_activites) | C(activite__isnull=True)) & C(categorie__in=categories_prestations, famille__isnull=False)
        if impayes in ("ECHEANCE", "FACTUREES"):
            conditions &= C(facture__isnull=False) & ~C(facture__etat="annulation")
        if impayes == "ECHEANCE":
            # Sans date d'échéance, c'est la date de la facture qui compte
            conditions &= C(facture__date_echeance__lt=date_reference) | (C(facture__date_echeance__isnull=True) & C(facture__date_edition__lt=date_reference))
        else:
            conditions &= C(date__lte=date_reference)
        return conditions

    def Get_familles_exclues(self, selection_familles=None):
        """ Renvoie les ID des familles à ignorer selon le filtre choisi """
        if selection_familles and selection_familles["filtre"] == "SANS_PRESTATION":
            return set(Prestation.objects.filter(date__gte=selection_familles["date_debut"], date__lte=selection_familles["date_fin"]).values_list("famille_id", flat=True).distinct())
        if selection_familles and selection_familles["filtre"] == "ABSENT_LOT_FACTURES":
            return set(Facture.objects.filter(lot=selection_familles["lot_factures"]).values_list("famille_id", flat=True).distinct())
        return set()

    def Get_impayes(self, liste_activites=[], date_reference=None, date_emission=None, categories_prestations=["consommation", "cotisation", "location", "autre"],
                    selection_familles=None, impayes="ECHEANCE"):
        """ Recherche les familles à relancer. Renvoie une liste de dictionnaires triée par nom de famille. """
        logger.debug("Recherche les impayés...")
        parametres = {"liste_activites": liste_activites, "date_reference": date_reference, "categories_prestations": categories_prestations, "impayes": impayes}
        conditions, conditions_ventilation = self.Get_conditions(**parametres), self.Get_conditions(**parametres, prefixe="prestation__")
        if selection_familles and selection_familles["filtre"] == "FAMILLE":
            conditions &= Q(famille=selection_familles["famille"])
            conditions_ventilation &= Q(prestation__famille=selection_familles["famille"])
        familles_exclues = self.Get_familles_exclues(selection_familles)

        # Total et règlements par famille et par facture (les prestations non facturées sont regroupées sous None)
        groupes = {}
        for ligne in Prestation.objects.filter(conditions).order_by().values("famille_id", "facture_id").annotate(total=Sum("montant"), date_min=Min("date"), date_max=Max("date")):
            if ligne["famille_id"] not in familles_exclues:
                groupes.setdefault(ligne["famille_id"], {})[ligne["facture_id"]] = {"total": ligne["total"] or Decimal(0), "regle": Decimal(0), "date_min": ligne["date_min"], "date_max": ligne["date_max"]}
        for ligne in Ventilation.objects.filter(conditions_ventilation).order_by().values("prestation__famille_id", "prestation__facture_id").annotate(total=Sum("montant")):
            groupe = groupes.get(ligne["prestation__famille_id"], {}).get(ligne["prestation__facture_id"])
            if groupe:
                groupe["regle"] = ligne["total"] or Decimal(0)

        # On ne garde que les familles qui doivent quelque chose
        resultats = {}
        for idfamille, factures in groupes.items():
            solde = Decimal(0)
            for groupe in factures.values():
                groupe["reste"] = (groupe["total"] - groupe["regle"]).quantize(Decimal("0.01"))
                solde += groupe["reste"]
            if solde > 0:
                resultats[idfamille] = {"solde": solde, "groupes": {idfacture: groupe for idfacture, groupe in factures.items() if groupe["reste"]}}
        if not resultats:
            return []

        # Importation des familles, des factures et du détail des prestations non facturées
        familles, factures = {}, {}
        for paquet in Paquets(resultats):
            familles.update({famille.pk: famille for famille in Famille.objects.filter(pk__in=paquet)})
        for paquet in Paquets({idfacture for resultat in resultats.values() for idfacture in resultat["groupes"] if idfacture}):
            factures.update({facture.pk: facture for facture in Facture.objects.select_related("prefixe").filter(pk__in=paquet)})
        for paquet in Paquets([idfamille for idfamille, resultat in resultats.items() if None in resultat["groupes"]]):
            reglements = dict(Ventilation.objects.filter(conditions_ventilation, prestation__famille__in=paquet, prestation__facture=None).order_by().values_list("prestation_id").annotate(total=Sum("montant")))
            dates = {}
            for idprestation, idfamille, date, montant in Prestation.objects.filter(conditions, famille__in=paquet, facture=None).values_list("pk", "famille_id", "date", "montant"):
                if montant > reglements.get(idprestation, Decimal(0)):
                    dates.setdefault(idfamille, []).append(date)
            for idfamille, liste_dates in dates.items():
                resultats[idfamille]["groupes"][None].update({"date_min": min(liste_dates), "date_max": max(liste_dates)})

        # Retard : depuis l'échéance de la plus ancienne facture impayée, ou la date de la prestation si elle n'est pas facturée
        date_calcul = date_emission or datetime.date.today()
        liste_resultats = []
        for idfamille, resultat in resultats.items():
            detail = []
            for idfacture, groupe in resultat["groupes"].items():
                facture = factures.get(idfacture)
                date_due = (facture.date_echeance or facture.date_edition) if facture else groupe["date_min"]
                detail.append({"facture": facture, "date_debut": facture.date_debut if facture else groupe["date_min"], "date_fin": facture.date_fin if facture else groupe["date_max"],
                               "date_due": date_due, "retard": max((date_calcul - date_due).days, 0), "date_min": groupe["date_min"], "date_max": groupe["date_max"],
                               "total": groupe["total"], "reste": groupe["reste"]})
            detail.sort(key=lambda ligne: ligne["date_due"])
            impayees = [ligne for ligne in detail if ligne["reste"] > 0]
            liste_resultats.append({
                "idfamille": idfamille, "famille": familles[idfamille], "solde": resultat["solde"], "detail": detail,
                "retard": impayees[0]["retard"], "date_due": impayees[0]["date_due"],
                "date_min": min(ligne["date_min"] for ligne in impayees), "date_max": max(ligne["date_max"] for ligne in impayees),
            })

        self.Ajouter_rappels_precedents(liste_resultats)
        return sorted(liste_resultats, key=lambda resultat: resultat["famille"].nom or "")

    def Ajouter_rappels_precedents(self, liste_resultats=[]):
        """ Ajoute le dernier rappel envoyé et le modèle de lettre à proposer """
        rappels = {}
        for paquet in Paquets([resultat["idfamille"] for resultat in liste_resultats]):
            for rappel in Rappel.objects.select_related("modele").filter(famille__in=paquet).order_by("date_edition", "pk"):
                rappels.setdefault(rappel.famille_id, []).append(rappel)
        modeles = Get_modeles_rappels()
        for resultat in liste_resultats:
            # Les rappels antérieurs aux impayés actuels concernent une dette déjà réglée : on repart de la première lettre
            precedents = [rappel for rappel in rappels.get(resultat["idfamille"], []) if rappel.date_edition >= resultat["date_due"]]
            resultat["dernier_rappel"] = precedents[-1] if precedents else None
            resultat["nbre_rappels"] = len(precedents)
            resultat["modele"] = Get_modele_suivant(modeles, resultat["dernier_rappel"])

    def GetDonneesImpression(self, liste_rappels=[], dict_options=None, rappels=None):
        """ Impression des rappels. Le paramètre rappels permet de fournir des rappels non enregistrés (aperçu avant génération). """
        if rappels is None:
            rappels = Rappel.objects.select_related('famille', 'lot', 'modele').filter(pk__in=liste_rappels)
        if not rappels:
            return False

        # Recherche la liste des familles concernées
        liste_idfamille = [rappel.famille_id for rappel in rappels]

        # Récupération des infos de base familles
        logger.debug("Recherche toutes les infos utils_infos_individus...")
        infosIndividus = utils_infos_individus.Informations(liste_familles=liste_idfamille)

        # Récupération des mots-clés par défaut
        dict_motscles_defaut = utils_impression.Get_motscles_defaut()

        dictRappels = {}
        dictChampsFusion = {}
        for rappel in rappels:
            dictRappel = {
                "nom_famille": rappel.famille.nom,
                "nomSansCivilite": rappel.famille.nom,
                "{NOM_AVEC_CIVILITE}": rappel.famille.nom,
                "{NOM_SANS_CIVILITE}": rappel.famille.nom,
                "{FAMILLE_NOM}": rappel.famille.nom,
                "IDfamille": rappel.famille_id,
                "{IDFAMILLE}": rappel.famille_id,
                "{FAMILLE_RUE}": rappel.famille.rue_resid,
                "{FAMILLE_CP}": rappel.famille.cp_resid,
                "{FAMILLE_VILLE}": rappel.famille.ville_resid,
                "num_rappel": rappel.numero,
                "{NUM_RAPPEL}": u"%06d" % rappel.numero,
                "{NOM_LOT}": rappel.lot if rappel.lot else "",
                "solde_num": -rappel.solde,
                "jours_retard": (datetime.date.today() - rappel.date_max).days,
                "solde": utils_texte.Formate_montant(-rappel.solde),
                "{SOLDE}": utils_texte.Formate_montant(-rappel.solde),
                "{SOLDE_CHIFFRES}": utils_texte.Formate_montant(-rappel.solde),
                "solde_lettres": utils_conversion.trad(-rappel.solde).strip().capitalize(),
                "{SOLDE_LETTRES}": utils_conversion.trad(-rappel.solde).strip().capitalize(),
                "select": True,
                "num_codeBarre": "%07d" % rappel.numero,
                "numero": "Rappel n°%07d" % rappel.numero,
                "{CODEBARRES_NUM_RAPPEL}": "F%06d" % rappel.numero,
                "date_min": rappel.date_min,
                "date_max": rappel.date_max,
                "date_reference": rappel.date_reference,
                "{DATE_MIN}": utils_dates.ConvertDateToFR(rappel.date_min),
                "{DATE_MAX}": utils_dates.ConvertDateToFR(rappel.date_max),
                "{DATE_EDITION_LONG}": utils_dates.DateComplete(rappel.date_edition),
                "{DATE_EDITION_COURT}": utils_dates.ConvertDateToFR(rappel.date_edition),
            }

            # Ajoute les informations de base famille
            dictRappel.update(infosIndividus.GetDictValeurs(mode="famille", ID=rappel.famille_id, formatChamp=True))

            dictRappel["texte"] = self.RemplaceMotsCles(rappel.modele.html, dictRappel)
            dictRappel["titre"] = rappel.modele.titre

            # Champs de fusion pour Email
            dictChampsFusion[rappel.pk] = {}
            dictChampsFusion[rappel.pk]["{NUMERO_RAPPEL}"] = dictRappel["{NUM_RAPPEL}"]
            dictChampsFusion[rappel.pk]["{DATE_MIN}"] = utils_dates.ConvertDateToFR(rappel.date_min)
            dictChampsFusion[rappel.pk]["{DATE_MAX}"] = utils_dates.ConvertDateToFR(rappel.date_max)
            dictChampsFusion[rappel.pk]["{DATE_EDITION_RAPPEL}"] = utils_dates.ConvertDateToFR(rappel.date_edition)
            dictChampsFusion[rappel.pk]["{DATE_REFERENCE}"] = utils_dates.ConvertDateToFR(rappel.date_reference)
            dictChampsFusion[rappel.pk]["{SOLDE_CHIFFRES}"] = dictRappel["solde"]
            dictChampsFusion[rappel.pk]["{SOLDE_LETTRES}"] = dictRappel["{SOLDE_LETTRES}"]

            # Ajout les mots-clés par défaut
            dictRappel.update(dict_motscles_defaut)

            # Mémorisation du rappel
            dictRappels[rappel.pk] = dictRappel

        if not dictRappels:
            return False
           
        return dictRappels, dictChampsFusion


    def Impression(self, liste_rappels=[], dict_options=None, mode_email=False, rappels=None):
        """ Impression des rappels """
        logger.debug("Recherche des données d'impression...")
        resultat = self.GetDonneesImpression(liste_rappels, dict_options, rappels=rappels)
        if resultat == False :
            return False
        dictRappels, dictChampsFusion = resultat
        
        # Envoi par email
        noms_fichiers = {}
        if mode_email:
            logger.debug("Création des PDF des rappels à l'unité...")
            impression = utils_impression_rappel.Impression(dict_options=dict_options, IDmodele=dict_options["modele"].pk, generation_auto=False)
            for IDrappel, dictRappel in dictRappels.items():
                logger.debug("Création du PDF du rappel ID%d..." % IDrappel)
                impression.Generation_document(dict_donnees={IDrappel: dictRappel})
                noms_fichiers[IDrappel] = {"nom_fichier": impression.Get_nom_fichier(), "valeurs": impression.Get_champs_fusion_pour_email("rappel", IDrappel)}

        # Fabrication du PDF global
        nom_fichier = None
        if not mode_email:
            impression = utils_impression_rappel.Impression(dict_donnees=dictRappels, dict_options=dict_options, IDmodele=dict_options["modele"].pk)
            nom_fichier = impression.Get_nom_fichier()

        logger.debug("Création des PDF terminée.")
        return {"champs": dictChampsFusion, "nom_fichier": nom_fichier, "noms_fichiers": noms_fichiers}
