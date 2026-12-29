# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Export générique des écritures comptables, paramétrable par un profil de configuration.

Trois étapes indépendantes :
    1. Collecte : les factures, avoirs, règlements et dépôts de la période sont convertis en écritures neutres (Ecriture).
    2. Mise en colonnes : chaque écriture devient une ligne selon les colonnes du profil (source, largeur, gabarit...).
    3. Écriture du fichier : texte délimité, largeur fixe ou Excel, avec l'encodage et les séparateurs du profil.
"""

import os, io, csv, re, datetime, decimal, unicodedata
from django.conf import settings
from core.models import Facture, Depot, Reglement, Ventilation
from core.utils import utils_dates, utils_preferences
from facturation.utils.utils_export_ecritures import BaseExporter

DEUX_DECIMALES = decimal.Decimal("0.01")
ZERO = decimal.Decimal("0")

# ---------------------------------------- Catalogue ----------------------------------------

# Données disponibles pour les colonnes : code, libellé, est un montant
SOURCES = [
    ("date", "Date de l'écriture", False),
    ("journal", "Code journal", False),
    ("journal_libelle", "Libellé du journal", False),
    ("compte", "Compte général", False),
    ("compte_ou_tiers", "Compte (compte tiers pour les lignes clients)", False),
    ("compte_libelle", "Libellé du compte", False),
    ("compte_tiers", "Compte tiers (lignes clients)", False),
    ("tiers_nom", "Nom du tiers (lignes clients)", False),
    ("famille_nom", "Nom de la famille", False),
    ("piece", "N° de pièce (n° de facture)", False),
    ("reference", "Référence (facture, n° de chèque, dépôt)", False),
    ("date_piece", "Date de la pièce", False),
    ("date_echeance", "Date d'échéance", False),
    ("libelle", "Libellé de l'écriture", False),
    ("debit", "Débit", True),
    ("credit", "Crédit", True),
    ("montant", "Montant", True),
    ("sens", "Sens (débit ou crédit)", False),
    ("analytique", "Code analytique", False),
    ("mode_reglement", "Mode de règlement", False),
    ("num_ecriture", "N° d'écriture (par pièce)", False),
    ("num_ligne", "N° de ligne", False),
    ("type_piece", "Type de pièce (facture, avoir, règlement, dépôt)", False),
    ("devise", "Code devise", False),
    ("vide", "Colonne vide", False),
    ("constante", "Valeur fixe", False),
    ("gabarit", "Texte personnalisé (gabarit)", False),
]
LABELS_SOURCES = {code: label for code, label, montant in SOURCES}
SOURCES_MONTANTS = {code for code, label, montant in SOURCES if montant}

# Variables utilisables dans les gabarits : {piece} - {famille_nom}...
VARIABLES_GABARIT = [code for code, label, montant in SOURCES if code not in ("vide", "constante", "gabarit")]

CHOIX_FORMATS_DATES = [
    ("%d/%m/%Y", "JJ/MM/AAAA"),
    ("%d/%m/%y", "JJ/MM/AA"),
    ("%d%m%Y", "JJMMAAAA"),
    ("%d%m%y", "JJMMAA"),
    ("%Y%m%d", "AAAAMMJJ"),
    ("%Y-%m-%d", "AAAA-MM-JJ"),
]

SEPARATEURS = {"pointvirgule": ";", "virgule": ",", "tabulation": "\t", "barre": "|"}

ENCODAGES = {"utf-8": "utf-8", "utf-8-sig": "utf-8-sig", "cp1252": "cp1252", "iso-8859-15": "iso-8859-15", "ascii": "ascii"}

TYPES_PIECES = {"facture": "Facture", "avoir": "Avoir", "reglement": "Règlement", "depot": "Dépôt", "operation": "Opération", "virement": "Virement"}


def Colonne(titre="", source="vide", **options):
    """ Colonne d'un profil avec ses options par défaut """
    colonne = {"titre": titre, "source": source, "valeur": "", "largeur": None, "alignement": "", "remplissage": " ", "majuscules": False}
    colonne.update(options)
    return colonne


# ---------------------------------------- Préréglages ----------------------------------------
# Points de départ à adapter : seul le FEC suit une norme (article A47 A-1 du livre des procédures fiscales).

PARAMETRES_DEFAUT = {
    "type_fichier": "csv", "separateur": "pointvirgule", "qualificateur": "auto", "encodage": "utf-8", "fin_ligne": "crlf", "entete": True,
    "extension": "csv", "format_date": "%d/%m/%Y", "mode_montants": "debit_credit", "separateur_decimal": ",", "montants_zero": "zero",
    "lettre_debit": "D", "lettre_credit": "C",
    "journal_ventes": "VT", "journal_banque": "BQ", "compte_clients": "41100000", "compte_produits_defaut": "", "compte_banque_defaut": "",
    "compte_tiers": "code_famille", "inclure_factures": True, "inclure_reglements": True, "inclure_avoirs": False,
    "detail_ventes": "prestation", "contrepartie_banque": "depot",
    "libelle_facture": "Facture {piece}", "libelle_reglement": "Règlement {famille_nom}", "libelle_depot": "{reference}",
}

PRESETS = {
    "ebp": {
        "label": "EBP Compta (CSV)",
        "parametres": {},
        "colonnes": [
            Colonne("Date", "date"), Colonne("Journal", "journal"), Colonne("Compte général", "compte"), Colonne("Compte tiers", "compte_tiers"),
            Colonne("N° facture", "piece"), Colonne("Libellé", "libelle"), Colonne("Débit", "debit"), Colonne("Crédit", "credit"),
            Colonne("Code Analytique", "analytique"), Colonne("Date de pièce", "date_piece"), Colonne("Référence", "reference"),
            Colonne("Mode de règlement", "mode_reglement"), Colonne("Date d'échéance", "date_echeance"),
        ],
    },
    "fec": {
        "label": "FEC - Fichier des écritures comptables",
        "parametres": {"separateur": "barre", "qualificateur": "aucun", "extension": "txt", "format_date": "%Y%m%d", "montants_zero": "zero"},
        "colonnes": [
            Colonne("JournalCode", "journal"), Colonne("JournalLib", "journal_libelle"), Colonne("EcritureNum", "num_ecriture"),
            Colonne("EcritureDate", "date"), Colonne("CompteNum", "compte"), Colonne("CompteLib", "compte_libelle"),
            Colonne("CompAuxNum", "compte_tiers"), Colonne("CompAuxLib", "tiers_nom"), Colonne("PieceRef", "piece"),
            Colonne("PieceDate", "date_piece"), Colonne("EcritureLib", "libelle"), Colonne("Debit", "debit"), Colonne("Credit", "credit"),
            Colonne("EcritureLet", "vide"), Colonne("DateLet", "vide"), Colonne("ValidDate", "date"), Colonne("Montantdevise", "vide"),
            Colonne("Idevise", "vide"),
        ],
    },
    "tabule_sens": {
        "label": "Texte tabulé avec montant et sens (Sage, Ciel...)",
        "parametres": {"separateur": "tabulation", "qualificateur": "aucun", "encodage": "cp1252", "extension": "txt", "format_date": "%d%m%y",
                       "mode_montants": "montant_sens", "entete": False},
        "colonnes": [
            Colonne("Journal", "journal"), Colonne("Date", "date"), Colonne("Compte", "compte_ou_tiers"), Colonne("Pièce", "piece"),
            Colonne("Libellé", "libelle"), Colonne("Sens", "sens"), Colonne("Montant", "montant"), Colonne("Analytique", "analytique"),
        ],
    },
    "largeur_fixe": {
        "label": "Largeur fixe (ASCII)",
        "parametres": {"type_fichier": "fixe", "encodage": "cp1252", "extension": "txt", "format_date": "%d%m%y", "mode_montants": "montant_sens",
                       "separateur_decimal": ".", "entete": False},
        "colonnes": [
            Colonne("Journal", "journal", largeur=2), Colonne("Date", "date", largeur=6), Colonne("Compte", "compte_ou_tiers", largeur=8),
            Colonne("Pièce", "piece", largeur=10), Colonne("Libellé", "libelle", largeur=30), Colonne("Sens", "sens", largeur=1),
            Colonne("Montant", "montant", largeur=13, alignement="droite", remplissage="0"), Colonne("Analytique", "analytique", largeur=10),
        ],
    },
    "excel": {
        "label": "Tableur Excel",
        "parametres": {"type_fichier": "xlsx", "extension": "xlsx"},
        "colonnes": [
            Colonne("Journal", "journal"), Colonne("Date", "date"), Colonne("Pièce", "piece"), Colonne("Compte", "compte"),
            Colonne("Compte tiers", "compte_tiers"), Colonne("Libellé", "libelle"), Colonne("Débit", "debit"), Colonne("Crédit", "credit"),
            Colonne("Analytique", "analytique"), Colonne("Famille", "famille_nom"),
        ],
    },
}


def Get_preset(code="ebp"):
    """ Paramètres complets d'un préréglage (paramètres par défaut + spécificités + colonnes) """
    preset = PRESETS[code]
    parametres = dict(PARAMETRES_DEFAUT)
    parametres.update(preset["parametres"])
    parametres["colonnes"] = [dict(colonne) for colonne in preset["colonnes"]]
    return parametres


# ---------------------------------------- Normalisation des colonnes ----------------------------------------

def Normaliser_colonnes(colonnes=None):
    """ Vérifie et complète les colonnes reçues du navigateur ou d'un profil. Lève ValueError si invalide """
    if not isinstance(colonnes, list):
        raise ValueError("Format des colonnes invalide")
    resultat = []
    for colonne in colonnes:
        if not isinstance(colonne, dict):
            raise ValueError("Format des colonnes invalide")
        source = colonne.get("source")
        if source not in LABELS_SOURCES:
            raise ValueError("Donnée inconnue : %s" % source)
        try:
            largeur = int(colonne.get("largeur")) if colonne.get("largeur") not in (None, "") else None
        except (TypeError, ValueError):
            raise ValueError("Largeur invalide pour la colonne « %s »" % colonne.get("titre", ""))
        if largeur is not None and not (1 <= largeur <= 500):
            raise ValueError("La largeur de la colonne « %s » doit être comprise entre 1 et 500" % colonne.get("titre", ""))
        resultat.append(Colonne(
            titre=str(colonne.get("titre") or "")[:100],
            source=source,
            valeur=str(colonne.get("valeur") or "")[:500],
            largeur=largeur,
            alignement=colonne.get("alignement") if colonne.get("alignement") in ("gauche", "droite") else "",
            remplissage=str(colonne.get("remplissage") or " ")[:1],
            majuscules=bool(colonne.get("majuscules")),
        ))
    if not resultat:
        raise ValueError("Ajoutez au moins une colonne")
    return resultat


# ---------------------------------------- Collecte des écritures ----------------------------------------

class Ecriture(dict):
    """ Ligne d'écriture neutre. Débit et crédit sont toujours positifs (un montant négatif change de sens) """

    def __init__(self, debit=ZERO, credit=ZERO, **kwargs):
        super(Ecriture, self).__init__(**kwargs)
        montant = (decimal.Decimal(debit or 0) - decimal.Decimal(credit or 0)).quantize(DEUX_DECIMALES)
        self["debit"] = montant if montant > 0 else ZERO
        self["credit"] = -montant if montant < 0 else ZERO

    def Get_solde(self):
        return self["debit"] - self["credit"]


def Get_numero_facture(facture=None):
    """ Numéro de facture tel qu'imprimé sur la facture """
    if facture.prefixe_id:
        return "%s%06d" % (facture.prefixe.prefixe, facture.numero)
    return "%06d" % facture.numero


def Formater_gabarit(gabarit="", donnees={}):
    """ Remplace les variables {nom} du gabarit. Les accolades inconnues sont laissées telles quelles """
    return re.sub(r"\{(\w+)\}", lambda m: str(donnees.get(m.group(1), m.group(0)) or ""), gabarit or "")


class Collecteur():
    def __init__(self, parametres={}, date_debut=None, date_fin=None):
        self.parametres = parametres
        self.date_debut = date_debut
        self.date_fin = date_fin
        self.ecritures = []
        self.num_ecriture = 0

    def Get_tiers(self, famille=None):
        mode = self.parametres["compte_tiers"]
        if not famille or mode == "aucun":
            return ""
        if mode == "code_famille" and famille.code_compta:
            return famille.code_compta
        return "FAM%06d" % famille.pk

    def Ajouter_piece(self, lignes=[]):
        """ Ajoute les lignes d'une même pièce (même n° d'écriture) """
        lignes = [ligne for ligne in lignes if ligne["debit"] or ligne["credit"]]
        if not lignes:
            return
        self.num_ecriture += 1
        for ligne in lignes:
            ligne["num_ecriture"] = self.num_ecriture
            self.ecritures.append(ligne)

    def Get_ecritures(self):
        if self.parametres.get("inclure_factures") or self.parametres.get("inclure_avoirs"):
            self.Collecter_factures()
        if self.parametres.get("inclure_reglements"):
            self.Collecter_reglements()
        for index, ecriture in enumerate(self.ecritures, 1):
            ecriture["num_ligne"] = index
        return self.ecritures

    def Collecter_factures(self):
        p = self.parametres
        factures = Facture.objects.select_related("famille", "prefixe").filter(date_edition__gte=self.date_debut, date_edition__lte=self.date_fin, etat__isnull=True)
        # Les avoirs sont les factures dont le total est négatif
        if not p.get("inclure_avoirs"):
            factures = factures.filter(total__gte=0)
        if not p.get("inclure_factures"):
            factures = factures.filter(total__lt=0)
        factures = list(factures.order_by("date_edition", "pk"))
        details_factures = BaseExporter().Get_detail_factures(factures=factures)

        for facture in factures:
            type_piece = "avoir" if facture.total < 0 else "facture"
            commun = {
                "type_piece": type_piece, "journal": p["journal_ventes"], "journal_libelle": "Ventes",
                "date": facture.date_edition, "date_piece": facture.date_edition, "date_echeance": facture.date_echeance,
                "piece": Get_numero_facture(facture), "famille_nom": facture.famille.nom if facture.famille else "",
                "analytique": "", "mode_reglement": "",
            }
            commun["reference"] = commun["piece"]
            tiers = self.Get_tiers(facture.famille)

            # Lignes de produits (crédit)
            lignes_produits = {}
            for detail in details_factures.get(facture, []):
                compte = detail["code_compta"] or p["compte_produits_defaut"] or ""
                cle = (detail["label"], compte, detail["code_analytique"] or "") if p["detail_ventes"] == "prestation" else (None, compte, detail["code_analytique"] or "")
                lignes_produits[cle] = lignes_produits.get(cle, ZERO) + decimal.Decimal(detail["montant"])

            lignes = []
            for (label, compte, analytique), montant in lignes_produits.items():
                donnees = dict(commun, compte=compte, compte_libelle="Produits", analytique=analytique)
                donnees["libelle"] = label if label else Formater_gabarit(p["libelle_facture"], donnees)
                lignes.append(Ecriture(credit=montant, **donnees))

            # Ligne client (débit)
            donnees = dict(commun, compte=p["compte_clients"], compte_libelle="Clients", compte_tiers=tiers, tiers_nom=commun["famille_nom"], est_client=True)
            donnees["libelle"] = Formater_gabarit(p["libelle_facture"], donnees)
            lignes.insert(0, Ecriture(debit=facture.total, **donnees))
            self.Ajouter_piece(lignes)

    def Collecter_reglements(self):
        p = self.parametres
        depots = Depot.objects.filter(date__gte=self.date_debut, date__lte=self.date_fin).order_by("date", "pk")
        reglements = Reglement.objects.select_related("famille", "mode").filter(depot__in=depots).order_by("pk")

        # Facture réglée (pour le lettrage) : la première facture rencontrée dans la ventilation
        dict_factures = {}
        for idreglement, facture in [(ventilation.reglement_id, ventilation.prestation.facture) for ventilation in Ventilation.objects.select_related(
                "prestation__facture__prefixe").filter(reglement__in=reglements, prestation__facture__isnull=False)]:
            dict_factures.setdefault(idreglement, Get_numero_facture(facture))

        dict_reglements = {}
        for reglement in reglements:
            dict_reglements.setdefault(reglement.depot_id, []).append(reglement)

        for depot in depots:
            reglements_depot = dict_reglements.get(depot.pk, [])
            if not reglements_depot:
                continue
            compte_banque = depot.code_compta or p["compte_banque_defaut"] or ""
            lignes = []
            for reglement in reglements_depot:
                mode = reglement.mode
                journal = mode.code_journal or p["journal_banque"]
                famille_nom = reglement.famille.nom if reglement.famille else ""
                commun = {
                    "type_piece": "reglement", "journal": journal, "journal_libelle": "Caisse" if mode.type_comptable == "caisse" else "Banque",
                    "date": depot.date, "date_piece": reglement.date, "date_echeance": None, "piece": dict_factures.get(reglement.pk, ""),
                    "reference": reglement.numero_piece or "", "famille_nom": famille_nom, "mode_reglement": mode.label, "analytique": "",
                }
                donnees = dict(commun, compte=p["compte_clients"], compte_libelle="Clients", compte_tiers=self.Get_tiers(reglement.famille),
                               tiers_nom=famille_nom, est_client=True)
                donnees["libelle"] = Formater_gabarit(p["libelle_reglement"], donnees)
                ligne_client = Ecriture(credit=reglement.montant, **donnees)

                if p["contrepartie_banque"] == "reglement":
                    # Une pièce par règlement : client au crédit, banque au débit
                    donnees_banque = dict(commun, compte=compte_banque, compte_libelle=commun["journal_libelle"], libelle=donnees["libelle"])
                    self.Ajouter_piece([ligne_client, Ecriture(debit=reglement.montant, **donnees_banque)])
                else:
                    lignes.append(ligne_client)

            # Une pièce par dépôt : les règlements puis la banque pour le total du dépôt
            if lignes:
                dernier_mode = reglements_depot[-1].mode
                donnees = {
                    "type_piece": "depot", "journal": lignes[-1]["journal"], "journal_libelle": lignes[-1]["journal_libelle"],
                    "date": depot.date, "date_piece": depot.date, "date_echeance": None, "piece": "", "reference": depot.nom,
                    "famille_nom": "", "mode_reglement": dernier_mode.label if len({r.mode_id for r in reglements_depot}) == 1 else "",
                    "analytique": "", "compte": compte_banque, "compte_libelle": lignes[-1]["journal_libelle"],
                }
                donnees["libelle"] = Formater_gabarit(p["libelle_depot"], donnees)
                total = sum((ligne["credit"] - ligne["debit"] for ligne in lignes), ZERO)
                lignes.append(Ecriture(debit=total, **donnees))
                self.Ajouter_piece(lignes)


def Controler(ecritures=[]):
    """ Totaux et anomalies : pièces déséquilibrées et lignes sans compte """
    total_debit = sum((ecriture["debit"] for ecriture in ecritures), ZERO)
    total_credit = sum((ecriture["credit"] for ecriture in ecritures), ZERO)
    soldes, pieces = {}, {}
    for ecriture in ecritures:
        soldes[ecriture["num_ecriture"]] = soldes.get(ecriture["num_ecriture"], ZERO) + ecriture.Get_solde()
        pieces.setdefault(ecriture["num_ecriture"], ecriture)
    desequilibres = [{"num_ecriture": num, "piece": pieces[num]["piece"] or pieces[num]["reference"], "ecart": solde} for num, solde in soldes.items() if solde]
    sans_compte = [ecriture for ecriture in ecritures if not ecriture.get("compte")]
    return {
        "nbre_lignes": len(ecritures), "nbre_pieces": len(soldes), "total_debit": total_debit, "total_credit": total_credit,
        "desequilibres": desequilibres,
        "sans_compte": [{"piece": e["piece"] or e["reference"], "libelle": e["libelle"], "type_piece": TYPES_PIECES.get(e["type_piece"], "")} for e in sans_compte],
    }


# ---------------------------------------- Mise en colonnes ----------------------------------------

class Formateur():
    def __init__(self, parametres={}):
        self.parametres = parametres
        self.colonnes = parametres["colonnes"]
        self.devise = utils_preferences.Get_code_iso_monnaie()

    def Formater_date(self, valeur=None):
        if not valeur:
            return ""
        return valeur.strftime(self.parametres["format_date"])

    def Formater_montant(self, valeur=ZERO, numerique=False):
        valeur = decimal.Decimal(valeur).quantize(DEUX_DECIMALES)
        if numerique:
            return float(valeur)
        texte = "%.2f" % valeur
        return texte.replace(".", self.parametres["separateur_decimal"])

    def Get_valeurs(self, ecriture=None, numerique=False):
        """ Dictionnaire des valeurs de toutes les sources pour une écriture """
        p = self.parametres
        est_client = ecriture.get("est_client", False)
        solde = ecriture.Get_solde()

        def Montant(valeur, colonne_opposee=False):
            if colonne_opposee and not valeur and p["montants_zero"] == "vide":
                return ""
            return self.Formater_montant(valeur, numerique)

        valeurs = {
            "date": self.Formater_date(ecriture.get("date")),
            "date_piece": self.Formater_date(ecriture.get("date_piece")),
            "date_echeance": self.Formater_date(ecriture.get("date_echeance")),
            "journal": ecriture.get("journal", ""),
            "journal_libelle": ecriture.get("journal_libelle", ""),
            "compte": ecriture.get("compte", ""),
            "compte_ou_tiers": (ecriture.get("compte_tiers") or ecriture.get("compte", "")) if est_client else ecriture.get("compte", ""),
            "compte_libelle": ecriture.get("compte_libelle", ""),
            "compte_tiers": ecriture.get("compte_tiers", "") if est_client else "",
            "tiers_nom": ecriture.get("tiers_nom", "") if est_client else "",
            "famille_nom": ecriture.get("famille_nom", ""),
            "piece": ecriture.get("piece", ""),
            "reference": ecriture.get("reference", ""),
            "libelle": ecriture.get("libelle", ""),
            "debit": Montant(ecriture["debit"], colonne_opposee=not ecriture["debit"]),
            "credit": Montant(ecriture["credit"], colonne_opposee=not ecriture["credit"]),
            "montant": self.Formater_montant(solde if p["mode_montants"] == "montant_signe" else abs(solde), numerique),
            "sens": p["lettre_debit"] if solde > 0 else p["lettre_credit"],
            "analytique": ecriture.get("analytique", ""),
            "mode_reglement": ecriture.get("mode_reglement", ""),
            "num_ecriture": ecriture.get("num_ecriture", ""),
            "num_ligne": ecriture.get("num_ligne", ""),
            "type_piece": TYPES_PIECES.get(ecriture.get("type_piece"), ""),
            "devise": self.devise,
            "vide": "",
        }
        return valeurs

    def Get_valeur_colonne(self, colonne={}, valeurs={}):
        source = colonne["source"]
        if source == "constante":
            valeur = colonne["valeur"]
        elif source == "gabarit":
            valeur = Formater_gabarit(colonne["valeur"], valeurs)
        else:
            valeur = valeurs.get(source, "")
        if isinstance(valeur, float):
            return valeur
        valeur = "" if valeur is None else str(valeur)
        if colonne.get("majuscules"):
            valeur = valeur.upper()
        return valeur

    def Get_lignes(self, ecritures=[], numerique=False):
        """ Liste des lignes (liste de valeurs dans l'ordre des colonnes) """
        lignes = []
        for ecriture in ecritures:
            valeurs = self.Get_valeurs(ecriture, numerique=numerique)
            lignes.append([self.Get_valeur_colonne(colonne, valeurs) for colonne in self.colonnes])
        return lignes

    def Get_entete(self):
        return [colonne["titre"] for colonne in self.colonnes]


# ---------------------------------------- Écriture des fichiers ----------------------------------------

def Supprimer_retours(valeur=""):
    """ Les retours à la ligne cassent les fichiers texte : remplacés par des espaces """
    return re.sub(r"[\r\n]+", " ", valeur) if isinstance(valeur, str) else valeur


def Generer_texte_delimite(parametres={}, entete=[], lignes=[]):
    separateur = SEPARATEURS.get(parametres["separateur"], ";")
    fin_ligne = "\r\n" if parametres["fin_ligne"] == "crlf" else "\n"
    qualificateur = parametres["qualificateur"]
    sortie = io.StringIO()
    if qualificateur == "aucun":
        # Sans guillemets, le séparateur ne doit pas apparaître dans les valeurs
        writer = csv.writer(sortie, delimiter=separateur, quoting=csv.QUOTE_NONE, lineterminator=fin_ligne, escapechar=None, quotechar=None)
        nettoyer = lambda valeur: Supprimer_retours(str(valeur)).replace(separateur, " ")
    else:
        writer = csv.writer(sortie, delimiter=separateur, quoting=csv.QUOTE_ALL if qualificateur == "toujours" else csv.QUOTE_MINIMAL, lineterminator=fin_ligne)
        nettoyer = lambda valeur: Supprimer_retours(str(valeur))
    if parametres.get("entete"):
        writer.writerow([nettoyer(valeur) for valeur in entete])
    for ligne in lignes:
        writer.writerow([nettoyer(valeur) for valeur in ligne])
    return sortie.getvalue()


def Generer_texte_largeur_fixe(parametres={}, colonnes=[], lignes=[]):
    fin_ligne = "\r\n" if parametres["fin_ligne"] == "crlf" else "\n"
    resultat = []
    for ligne in lignes:
        morceaux = []
        for colonne, valeur in zip(colonnes, ligne):
            valeur = Supprimer_retours(str(valeur))
            largeur = colonne.get("largeur") or len(valeur)
            alignement = colonne.get("alignement") or ("droite" if colonne["source"] in SOURCES_MONTANTS else "gauche")
            remplissage = colonne.get("remplissage") or " "
            if alignement == "droite":
                # Les montants trop longs pour leur colonne sont signalés avant l'export par Verifier_largeurs
                morceaux.append(valeur[-largeur:].rjust(largeur, remplissage))
            else:
                morceaux.append(valeur[:largeur].ljust(largeur, remplissage))
        resultat.append("".join(morceaux))
    return fin_ligne.join(resultat) + (fin_ligne if resultat else "")


def Verifier_largeurs(colonnes=[], lignes=[]):
    """ Montants trop longs pour leur colonne en largeur fixe (ils seraient tronqués) """
    erreurs = []
    for index, colonne in enumerate(colonnes):
        if colonne["source"] in SOURCES_MONTANTS and colonne.get("largeur"):
            longueur_max = max([len(str(ligne[index])) for ligne in lignes] or [0])
            if longueur_max > colonne["largeur"]:
                erreurs.append("La colonne « %s » (%d caractères) est trop étroite pour les montants (%d caractères nécessaires)." % (colonne["titre"], colonne["largeur"], longueur_max))
    return erreurs


def Encoder(texte="", encodage="utf-8"):
    """ Encodage du fichier. Les caractères absents de l'encodage sont remplacés par leur équivalent sans accent """
    encodage = ENCODAGES.get(encodage, "utf-8")
    try:
        return texte.encode(encodage)
    except UnicodeEncodeError:
        return "".join([caractere if Peut_encoder(caractere, encodage) else Sans_accent(caractere) for caractere in texte]).encode(encodage, errors="replace")


def Peut_encoder(caractere="", encodage="utf-8"):
    try:
        caractere.encode(encodage)
        return True
    except UnicodeEncodeError:
        return False


def Sans_accent(caractere=""):
    return unicodedata.normalize("NFKD", caractere).encode("ascii", "ignore").decode("ascii") or "?"


# ---------------------------------------- Export ----------------------------------------

class Exporter(BaseExporter):
    """ options : parametres du formulaire (cleaned_data) avec 'periode' et 'colonnes' """

    def __init__(self, *args, **kwargs):
        super(Exporter, self).__init__(*args, **kwargs)
        self.parametres = dict(PARAMETRES_DEFAUT)
        self.parametres.update(self.options or {})
        periode = self.parametres["periode"].split(";")
        self.date_debut, self.date_fin = utils_dates.ConvertDateENGtoDate(periode[0]), utils_dates.ConvertDateENGtoDate(periode[1])
        self.ecritures = None

    def Get_ecritures(self):
        if self.ecritures is None:
            self.ecritures = Collecteur(parametres=self.parametres, date_debut=self.date_debut, date_fin=self.date_fin).Get_ecritures()
        return self.ecritures

    def Get_contenu(self, ecritures=None):
        """ Contenu du fichier en octets """
        ecritures = self.Get_ecritures() if ecritures is None else ecritures
        formateur = Formateur(self.parametres)
        type_fichier = self.parametres["type_fichier"]

        if type_fichier == "xlsx":
            return self.Get_contenu_xlsx(formateur, ecritures)

        lignes = formateur.Get_lignes(ecritures)
        if type_fichier == "fixe":
            self.erreurs.extend(Verifier_largeurs(self.parametres["colonnes"], lignes))
            texte = Generer_texte_largeur_fixe(self.parametres, self.parametres["colonnes"], lignes)
        else:
            texte = Generer_texte_delimite(self.parametres, formateur.Get_entete(), lignes)
        return Encoder(texte, self.parametres["encodage"])

    def Get_contenu_xlsx(self, formateur=None, ecritures=[]):
        import xlsxwriter
        sortie = io.BytesIO()
        classeur = xlsxwriter.Workbook(sortie, {"in_memory": True})
        feuille = classeur.add_worksheet("Ecritures")
        format_entete = classeur.add_format({"bold": True})
        format_montant = classeur.add_format({"num_format": "0.00"})
        ligne_depart = 0
        if self.parametres.get("entete"):
            feuille.write_row(0, 0, formateur.Get_entete(), format_entete)
            ligne_depart = 1
        for num_ligne, ligne in enumerate(formateur.Get_lignes(ecritures, numerique=True), ligne_depart):
            for num_colonne, valeur in enumerate(ligne):
                if isinstance(valeur, float):
                    feuille.write_number(num_ligne, num_colonne, valeur, format_montant)
                else:
                    feuille.write_string(num_ligne, num_colonne, valeur)
        classeur.close()
        return sortie.getvalue()

    def Get_nom_fichier(self, nom_profil=""):
        base = re.sub(r"[^A-Za-z0-9_-]+", "_", Sans_accents(nom_profil or "export_ecritures")).strip("_") or "export_ecritures"
        extension = re.sub(r"[^A-Za-z0-9]", "", self.parametres.get("extension") or "") or ("xlsx" if self.parametres["type_fichier"] == "xlsx" else "csv")
        return "%s_%s.%s" % (base[:60], datetime.date.today().strftime("%Y-%m-%d"), extension)

    def Generer(self, nom_profil=""):
        ecritures = self.Get_ecritures()
        if not ecritures:
            self.erreurs.append("Aucune écriture n'a été trouvée sur cette période.")
            return False
        contenu = self.Get_contenu(ecritures)
        if self.erreurs:
            return False
        nom_rep = "export_ecritures"
        self.Creer_repertoire_sortie(nom_rep=nom_rep)
        nom_fichier = self.Get_nom_fichier(nom_profil)
        with open(os.path.join(self.rep_destination, nom_fichier), "wb") as fichier:
            fichier.write(contenu)
        return os.path.join(settings.MEDIA_URL, self.rep_base, nom_rep, nom_fichier).replace("\\", "/")

    def Get_apercu(self, nbre_lignes=30):
        """ Aperçu des premières lignes et contrôle de l'ensemble """
        ecritures = self.Get_ecritures()
        controle = Controler(ecritures)
        formateur = Formateur(self.parametres)
        extrait = ecritures[:nbre_lignes]
        if self.parametres["type_fichier"] == "xlsx":
            apercu = {"type": "tableau", "entete": formateur.Get_entete() if self.parametres.get("entete") else [],
                      "lignes": [[str(valeur).replace(".", ",") if isinstance(valeur, float) else valeur for valeur in ligne] for ligne in formateur.Get_lignes(extrait, numerique=True)]}
        else:
            lignes = formateur.Get_lignes(extrait)
            if self.parametres["type_fichier"] == "fixe":
                self.erreurs.extend(Verifier_largeurs(self.parametres["colonnes"], formateur.Get_lignes(ecritures)))
                texte = Generer_texte_largeur_fixe(self.parametres, self.parametres["colonnes"], lignes)
            else:
                texte = Generer_texte_delimite(self.parametres, formateur.Get_entete(), lignes)
            apercu = {"type": "texte", "texte": texte.replace("\t", " → ").replace("\r\n", "\n")}
        apercu["tronque"] = len(ecritures) > nbre_lignes
        return {"apercu": apercu, "controle": controle, "erreurs": list(self.erreurs)}


def Sans_accents(texte=""):
    return unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode("ascii")
