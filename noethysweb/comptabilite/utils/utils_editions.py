# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Éditions comptables.

Chaque document est d'abord construit sous une forme neutre (Document), puis affiché par l'un des trois rendus :
aperçu HTML (template editions_apercu.html), PDF (utils_impression_editions) ou Excel (Exporter_xlsx).
Pour ajouter une édition : écrire une fonction qui renvoie un Document et la déclarer dans EDITIONS. """

import os, re, uuid, datetime, decimal
from dateutil.relativedelta import relativedelta
from django.conf import settings
from django.db.models import Q
from core.models import ComptaAnalytique, ComptaOperation, ComptaVentilation, ComptaOperationBudgetaire, ComptaCategorie, ComptaCategorieBudget
from core.utils import utils_dates, utils_structures
from comptabilite.utils import utils_compta

ZERO = decimal.Decimal(0)
NOMS_MOIS = ("Janv.", "Févr.", "Mars", "Avr.", "Mai", "Juin", "Juil.", "Août", "Sept.", "Oct.", "Nov.", "Déc.")


class Erreur_edition(Exception):
    pass


class Document():
    """ colonnes : [{"titre", "format": texte, montant, ecart ou pourcentage, "largeur": largeur relative}]
        lignes : [{"type": section, ligne ou total, "valeurs": [...]}] avec des valeurs brutes (Decimal pour les montants) """
    def __init__(self, titre="", sous_titre=""):
        self.titre, self.sous_titre = titre, sous_titre
        self.chiffres, self.colonnes, self.lignes, self.notes = [], [], [], []
        self.observations, self.signature = "", False

    def Ajouter_colonne(self, titre="", format="texte", largeur=1.0):
        self.colonnes.append({"titre": titre, "format": format, "largeur": largeur})

    def Ajouter_ligne(self, valeurs=[], type="ligne", format=None):
        """ format : remplace le format des colonnes de montants (ex : ecart pour afficher le signe) """
        self.lignes.append({"type": type, "format": format, "valeurs": list(valeurs) + [None] * (len(self.colonnes) - len(valeurs))})

    def Get_formats(self, ligne=None):
        return [ligne["format"] if ligne["format"] and colonne["format"] == "montant" else colonne["format"] for colonne in self.colonnes]

    def Get_textes(self, ligne=None):
        return [Formater(valeur, format) for valeur, format in zip(ligne["valeurs"], self.Get_formats(ligne))]


def Formater(valeur=None, format="texte"):
    if valeur is None or valeur == "":
        return ""
    if isinstance(valeur, str):
        return valeur
    if format == "pourcentage":
        return ("%.1f %%" % valeur).replace(".", ",")
    return utils_compta.Formate(valeur, signe=format == "ecart", symbole=False)


def Get_dates(periode=""):
    date_debut, date_fin = periode.split(";")
    return utils_dates.ConvertDateENGtoDate(date_debut), utils_dates.ConvertDateENGtoDate(date_fin)


def Get_texte_periode(date_debut=None, date_fin=None):
    return "Du %s au %s" % (date_debut.strftime("%d/%m/%Y"), date_fin.strftime("%d/%m/%Y"))


def Get_periode_precedente(date_debut=None, date_fin=None):
    """ Même durée juste avant. Une période en mois entiers est décalée du même nombre de mois """
    if date_debut.day == 1 and (date_fin + datetime.timedelta(days=1)).day == 1:
        nbre_mois = (date_fin.year - date_debut.year) * 12 + date_fin.month - date_debut.month + 1
        return date_debut - relativedelta(months=nbre_mois), date_debut - datetime.timedelta(days=1)
    return date_debut - (date_fin - date_debut) - datetime.timedelta(days=1), date_debut - datetime.timedelta(days=1)


def Get_label_periode(date_debut=None, date_fin=None):
    if (date_debut.day, date_debut.month, date_fin.day, date_fin.month) == (1, 1, 31, 12):
        return str(date_debut.year) if date_debut.year == date_fin.year else "%d-%d" % (date_debut.year, date_fin.year)
    return "%s - %s" % (date_debut.strftime("%d/%m/%y"), date_fin.strftime("%d/%m/%y"))


# ---------------------------------------- Journal ----------------------------------------

def Get_journal(parametres={}, utilisateur=None):
    date_debut, date_fin = Get_dates(parametres["periode"])
    compte, regroupement, avec_ventilation = parametres["compte"], parametres["regroupement"], parametres["afficher_ventilation"]
    comptes = [compte] if compte else list(utils_compta.Get_comptes(utilisateur))
    # Le solde progressif n'a de sens que si les opérations restent dans l'ordre des dates
    avec_solde = parametres["afficher_solde"] and regroupement in ("", "mois")

    document = Document("Journal des opérations", "%s. %s" % (compte.nom if compte else "Tous les comptes", Get_texte_periode(date_debut, date_fin)))
    document.Ajouter_colonne("Date", largeur=1.1)
    if not compte:
        document.Ajouter_colonne("Compte", largeur=1.4)
    document.Ajouter_colonne("N° pièce", largeur=0.9)
    document.Ajouter_colonne("Libellé", largeur=2.4)
    document.Ajouter_colonne("Tiers", largeur=1.7)
    if avec_ventilation:
        document.Ajouter_colonne("Catégorie", largeur=2.2)
    nbre_textes = len(document.colonnes)
    document.Ajouter_colonne("Débit", "montant", 1.1)
    document.Ajouter_colonne("Crédit", "montant", 1.1)
    if avec_solde:
        document.Ajouter_colonne("Solde", "montant", 1.2)

    operations = ComptaOperation.objects.filter(compte__in=comptes)
    solde = utils_compta.Get_solde(operations.filter(date__lt=date_debut)) + utils_compta.Get_solde_initial(comptes, date_debut)
    # Soldes initiaux fixés pendant la période : ajoutés au solde à leur date
    soldes_initiaux = sorted([c for c in comptes if c.solde_initial is not None and date_debut < c.date_solde_initial <= date_fin], key=lambda c: c.date_solde_initial)
    if avec_solde:
        document.Ajouter_ligne(["Solde au %s" % date_debut.strftime("%d/%m/%Y")] + [None] * (nbre_textes + 1) + [solde], type="total")

    def Get_textes(operation, ventilations):
        textes = [operation.date.strftime("%d/%m/%Y")]
        if not compte:
            textes.append(operation.compte.nom)
        textes += [operation.num_piece or "", operation.libelle, operation.tiers.nom if operation.tiers else ""]
        if avec_ventilation:
            if operation.virement_id:
                textes.append("Virement interne")
            elif len(ventilations) == 1:
                textes.append(ventilations[0].categorie.nom)
            else:
                textes.append("\n".join(["%s : %s" % (v.categorie.nom, utils_compta.Formate(v.montant, symbole=False)) for v in ventilations]))
        return textes

    def Ajouter_soldes_initiaux(solde, date=None):
        """ Ajoute les soldes initiaux fixés à cette date ou avant et renvoie le nouveau solde """
        while avec_solde and soldes_initiaux and (date is None or soldes_initiaux[0].date_solde_initial <= date):
            c = soldes_initiaux.pop(0)
            solde += c.solde_initial
            document.Ajouter_ligne(["Solde initial de %s au %s" % (c.nom, c.date_solde_initial.strftime("%d/%m/%Y"))] + [None] * (nbre_textes + 1) + [solde], type="total")
        return solde

    # Regroupement : une opération ventilée sur plusieurs catégories ou postes est répartie entre les groupes
    groupes = {}
    operations = operations.select_related("compte", "tiers", "mode").prefetch_related("comptaventilation_set__categorie", "comptaventilation_set__analytique").filter(date__range=(date_debut, date_fin)).order_by("date", "pk")
    for operation in operations:
        ventilations = list(operation.comptaventilation_set.all())
        if regroupement in ("categorie", "analytique"):
            repartition = {}
            for ventilation in ventilations:
                repartition.setdefault(getattr(ventilation, regroupement).nom, []).append(ventilation)
            for nom, lignes in repartition.items():
                groupes.setdefault((0, nom.lower(), nom), []).append((operation, lignes, sum([v.montant for v in lignes])))
            if not ventilations:
                nom = "Virements internes" if operation.virement_id else "Sans ventilation"
                groupes.setdefault((1, nom, nom), []).append((operation, [], operation.montant))
            continue
        if regroupement == "mois":
            cle = (0, operation.date.strftime("%Y%m"), "%s %d" % (NOMS_MOIS[operation.date.month - 1], operation.date.year))
        elif regroupement in ("tiers", "mode"):
            objet = getattr(operation, regroupement)
            nom = (objet.nom if regroupement == "tiers" else objet.label) if objet else None
            cle = (0, nom.lower(), nom) if nom else (1, "", "Sans tiers" if regroupement == "tiers" else "Sans mode de règlement")
        else:
            cle = (0, "", "")
        groupes.setdefault(cle, []).append((operation, ventilations, operation.montant))

    total = {"debit": ZERO, "credit": ZERO}
    for cle in sorted(groupes):
        total_groupe = {"debit": ZERO, "credit": ZERO}
        if regroupement:
            document.Ajouter_ligne([cle[2]], type="section")
        for operation, ventilations, montant in groupes[cle]:
            solde = Ajouter_soldes_initiaux(solde, operation.date)
            total_groupe[operation.type] += montant
            solde += montant if operation.type == "credit" else -montant
            document.Ajouter_ligne(Get_textes(operation, ventilations) + [montant if operation.type == "debit" else None, montant if operation.type == "credit" else None] + ([solde] if avec_solde else []))
        total = {type_operation: total[type_operation] + total_groupe[type_operation] for type_operation in total}
        if regroupement:
            document.Ajouter_ligne(["Total %s" % cle[2]] + [None] * (nbre_textes - 1) + [total_groupe["debit"], total_groupe["credit"]] + ([solde] if avec_solde else []), type="total")
    if not groupes:
        document.notes.append("Aucune opération sur cette période.")
    solde = Ajouter_soldes_initiaux(solde)
    document.Ajouter_ligne(["Total de la période"] + [None] * (nbre_textes - 1) + [total["debit"], total["credit"]] + ([solde] if avec_solde else []), type="total")
    return document


# ---------------------------------------- Compte de résultat et bilan ----------------------------------------

def Get_lignes_budget(utilisateur=None, date_debut=None, date_fin=None, analytiques=[], avec_budgetaires=True, avec_depots=True):
    """ Lignes de ventilation et opérations budgétaires dont la date de budget est dans la période : [(idcategorie, idanalytique, date, montant)].
    avec_depots=False : sans les opérations créées par la reprise des dépôts de règlements """
    condition = utils_structures.Get_condition(utilisateur, "operation__compte__structure")
    condition_budgetaire = utils_structures.Get_condition(utilisateur, "compte__structure")
    filtre = Q(date_budget__range=(date_debut, date_fin))
    if analytiques:
        filtre &= Q(analytique__in=analytiques)
    champs = ("categorie_id", "analytique_id", "date_budget", "montant")
    condition_depots = Q() if avec_depots else Q(operation__depot__isnull=True)
    lignes = list(ComptaVentilation.objects.filter(condition, filtre, condition_depots).values_list(*champs))
    if avec_budgetaires:
        lignes += list(ComptaOperationBudgetaire.objects.filter(condition_budgetaire, filtre).values_list(*champs))
    return lignes


def Get_sources_budget(budget=None):
    """ Catégories automatiques d'un budget : ({catégories Recettes familles}, {catégories Calcul automatique}) """
    sources = {"familles": set(), "calcul": set()}
    for idcategorie, source in ComptaCategorieBudget.objects.filter(budget=budget, categorie__type="credit").exclude(source="operations").values_list("categorie_id", "source"):
        sources[source].add(idcategorie)
    return sources["familles"], sources["calcul"]


def Get_realise_budget(utilisateur=None, budget=None, date_debut=None, date_fin=None, analytiques=[], avec_budgetaires=True):
    """ Réalisé par catégorie, avec les recettes des familles selon les sources du budget : ({idcategorie: montant}, notes).
    Les recettes calculées sont des estimations : seules les opérations saisies sont reprises dans les éditions """
    familles, calculs = Get_sources_budget(budget) if budget else (set(), set())
    realise, notes = {}, []
    for idcategorie, idanalytique, date, montant in Get_lignes_budget(utilisateur, date_debut, date_fin, analytiques, avec_budgetaires, avec_depots=not familles):
        if idcategorie not in familles:
            realise[idcategorie] = realise.get(idcategorie, ZERO) + montant
    if familles:
        from comptabilite.utils import utils_recettes
        for idcategorie, montant in utils_recettes.Get_totaux_familles(budget.recettes_familles, date_debut, date_fin, [getattr(a, "pk", a) for a in analytiques]).items():
            if idcategorie in familles:
                realise[idcategorie] = realise.get(idcategorie, ZERO) + montant
        notes.append("Les recettes des familles correspondent %s." % ("aux prestations de la période" if budget.recettes_familles == "facture" else "aux règlements de la période"))
    if calculs:
        notes.append("Pour les recettes calculées automatiquement (%s), le réalisé correspond aux opérations saisies." % ", ".join(ComptaCategorie.objects.filter(pk__in=calculs).order_by("nom").values_list("nom", flat=True)))
    return realise, notes


def Get_note_sans_ventilation(utilisateur=None, date_debut=None, date_fin=None):
    """ Les opérations sans ventilation ne peuvent pas être classées : on les signale """
    operations = ComptaOperation.objects.filter(utils_structures.Get_condition(utilisateur, "compte__structure"), date__range=(date_debut, date_fin), virement__isnull=True, comptaventilation__isnull=True)
    nbre = operations.count()
    if not nbre:
        return None
    solde = utils_compta.Formate(utils_compta.Get_solde(operations), signe=True)
    return "%d opérations sans ventilation (solde de %s) ne sont pas comptées." % (nbre, solde) if nbre > 1 else "1 opération sans ventilation (%s) n'est pas comptée." % solde


def Get_compte_resultat(parametres={}, utilisateur=None):
    date_debut, date_fin = Get_dates(parametres["periode"])
    analytiques, colonnes = list(parametres["analytiques"]), parametres["colonnes"]
    lignes = Get_lignes_budget(utilisateur, date_debut, date_fin, analytiques, parametres["inclure_budgetaires"])

    # Période précédente
    precedentes, dates_precedentes = [], None
    if parametres["comparer"]:
        dates_precedentes = Get_periode_precedente(date_debut, date_fin)
        precedentes = Get_lignes_budget(utilisateur, dates_precedentes[0], dates_precedentes[1], analytiques, parametres["inclure_budgetaires"])

    # Colonnes : {clé: titre}
    if colonnes == "mois":
        cles_colonnes = []
        mois = date_debut.replace(day=1)
        while mois <= date_fin:
            cles_colonnes.append((mois, "%s %02d" % (NOMS_MOIS[mois.month - 1], mois.year % 100)))
            mois += relativedelta(months=1)
        if len(cles_colonnes) > 12:
            raise Erreur_edition("La présentation par mois est limitée à une période de 12 mois.")
    elif colonnes == "analytique":
        utilises = {ligne[1] for ligne in lignes}
        cles_colonnes = [(a.pk, a.abrege or a.nom) for a in ComptaAnalytique.objects.filter(pk__in=utilises).order_by("nom")]
    else:
        cles_colonnes = []

    # Lignes : catégories ou comptes comptables
    dict_categories = {categorie.pk: categorie for categorie in ComptaCategorie.objects.select_related("compte_comptable")}

    def Get_cle_ligne(idcategorie):
        categorie = dict_categories[idcategorie]
        if parametres["lignes"] == "compte":
            compte = categorie.compte_comptable
            return (categorie.type, 0, compte.numero or "", "%s %s" % (compte.numero or "", compte.nom)) if compte else (categorie.type, 1, "", "Sans compte comptable")
        return categorie.type, 0, categorie.nom.lower(), categorie.nom

    valeurs = {}
    for idcategorie, idanalytique, date, montant in lignes:
        ligne = valeurs.setdefault(Get_cle_ligne(idcategorie), {})
        cle_colonne = date.replace(day=1) if colonnes == "mois" else idanalytique
        for cle in (cle_colonne, "total"):
            ligne[cle] = ligne.get(cle, ZERO) + montant
    for idcategorie, idanalytique, date, montant in precedentes:
        ligne = valeurs.setdefault(Get_cle_ligne(idcategorie), {})
        ligne["precedent"] = ligne.get("precedent", ZERO) + montant

    document = Document("Compte de résultat", Get_texte_periode(date_debut, date_fin))
    if analytiques:
        document.sous_titre += ". Postes : %s" % ", ".join([analytique.nom for analytique in analytiques])
    document.Ajouter_colonne("", largeur=2.6)
    cles = [cle for cle, titre in cles_colonnes] + ["total"]
    for cle, titre in cles_colonnes:
        document.Ajouter_colonne(titre, "montant")
    document.Ajouter_colonne("Total", "montant", 1.1)
    if parametres["comparer"]:
        cles.append("precedent")
        document.Ajouter_colonne(Get_label_periode(*dates_precedentes), "montant", 1.1)

    totaux = {}
    for type_categorie, label, label_total in (("debit", "Dépenses", "Total des dépenses"), ("credit", "Recettes", "Total des recettes")):
        document.Ajouter_ligne([label], type="section")
        total = totaux[type_categorie] = dict.fromkeys(cles, ZERO)
        for cle_ligne in sorted([cle for cle in valeurs if cle[0] == type_categorie]):
            ligne = valeurs[cle_ligne]
            document.Ajouter_ligne([cle_ligne[3].strip()] + [ligne.get(cle) for cle in cles])
            for cle in cles:
                total[cle] += ligne.get(cle, ZERO)
        document.Ajouter_ligne([label_total] + [total[cle] for cle in cles], type="total")
    document.Ajouter_ligne(["Résultat"] + [totaux["credit"][cle] - totaux["debit"][cle] for cle in cles], type="total", format="ecart")

    document.notes.append("Les montants sont classés selon leur date de budget. Les virements entre comptes ne sont pas repris.")
    if not analytiques:
        note = Get_note_sans_ventilation(utilisateur, date_debut, date_fin)
        if note:
            document.notes.append(note)
    return document


def Get_bilan_action(parametres={}, utilisateur=None):
    date_debut, date_fin = Get_dates(parametres["periode"])
    analytique, budget, participants = parametres["analytique"], parametres["budget"], parametres["participants"]
    if not analytique:
        raise Erreur_edition("Sélectionnez un poste analytique.")

    prevu = {}
    realise, notes = Get_realise_budget(utilisateur, budget, date_debut, date_fin, [analytique], parametres["inclure_budgetaires"])
    if budget:
        for ligne in ComptaCategorieBudget.objects.filter(budget=budget):
            prevu[ligne.categorie_id] = prevu.get(ligne.categorie_id, ZERO) + ligne.montant
    categories = sorted(ComptaCategorie.objects.filter(pk__in=set(realise) | set(prevu)), key=lambda x: x.nom.lower())

    document = Document("Bilan financier : %s" % analytique.nom, Get_texte_periode(date_debut, date_fin))
    document.observations, document.signature = parametres["observations"], parametres["signature"]
    document.Ajouter_colonne("", largeur=2.6)
    document.Ajouter_colonne("Réalisé", "montant")
    if budget:
        document.Ajouter_colonne("Prévu", "montant")
        document.Ajouter_colonne("Écart", "ecart")
    document.Ajouter_colonne("Part", "pourcentage", 0.7)

    totaux = {}
    for type_categorie, label, label_total in (("debit", "Dépenses", "Total des dépenses"), ("credit", "Recettes", "Total des recettes")):
        categories_type = [categorie for categorie in categories if categorie.type == type_categorie]
        total_realise, total_prevu = sum([realise.get(c.pk, ZERO) for c in categories_type], ZERO), sum([prevu.get(c.pk, ZERO) for c in categories_type], ZERO)
        totaux[type_categorie] = (total_realise, total_prevu)

        def Get_valeurs(nom, montant, montant_prevu):
            valeurs = [nom, montant]
            if budget:
                # Un écart positif est favorable : dépense moins élevée ou recette plus élevée que prévu
                valeurs += [montant_prevu, montant_prevu - montant if type_categorie == "debit" else montant - montant_prevu]
            return valeurs + [float(montant * 100 / total_realise) if total_realise else None]

        document.Ajouter_ligne([label], type="section")
        for categorie in categories_type:
            document.Ajouter_ligne(Get_valeurs(categorie.nom, realise.get(categorie.pk, ZERO), prevu.get(categorie.pk, ZERO)))
        document.Ajouter_ligne(Get_valeurs(label_total, total_realise, total_prevu), type="total")

    depenses, recettes = totaux["debit"], totaux["credit"]
    resultat, resultat_prevu = recettes[0] - depenses[0], recettes[1] - depenses[1]
    label_resultat = "Résultat : %s" % ("excédent" if resultat > 0 else "déficit" if resultat < 0 else "équilibre")
    document.Ajouter_ligne([label_resultat, resultat] + ([resultat_prevu, resultat - resultat_prevu] if budget else []), type="total", format="ecart")

    def Get_detail(montants):
        return ("%.1f %% du prévu" % (montants[0] * 100 / montants[1])).replace(".", ",") if budget and montants[1] else ""

    document.chiffres = [
        {"label": "Dépenses", "valeur": utils_compta.Formate(depenses[0]), "detail": Get_detail(depenses)},
        {"label": "Recettes", "valeur": utils_compta.Formate(recettes[0]), "detail": Get_detail(recettes)},
        {"label": "Résultat", "valeur": utils_compta.Formate(resultat, signe=True), "detail": "prévu : %s" % utils_compta.Formate(resultat_prevu, signe=True) if budget else "", "etat": "positif" if resultat >= 0 else "negatif"},
    ]
    if participants:
        document.chiffres.append({"label": "Coût par participant", "valeur": utils_compta.Formate((depenses[0] / participants).quantize(decimal.Decimal("0.01"), rounding=decimal.ROUND_HALF_UP)),
                                  "detail": "%d participant%s" % (participants, "s" if participants > 1 else "")})
    document.notes += notes
    if budget:
        if (budget.date_debut, budget.date_fin) != (date_debut, date_fin):
            document.notes.append("Le budget prévu porte sur une autre période : %s." % Get_texte_periode(budget.date_debut, budget.date_fin).lower())
        autres = [a.nom for a in budget.analytiques.exclude(pk=analytique.pk).order_by("nom")]
        if autres:
            document.notes.append("Le budget prévu couvre aussi d'autres postes analytiques : %s." % ", ".join(autres))
    return document


def Get_budget_previsionnel(parametres={}, utilisateur=None):
    budget, comparaison = parametres["budget_edite"], parametres["comparaison_budget"]
    if not budget:
        raise Erreur_edition("Sélectionnez un budget.")

    # Montants par catégorie : {idcategorie: [prévu, comparaison]}
    montants, notes = {}, []

    def Ajouter(idcategorie, index, montant):
        montants.setdefault(idcategorie, [ZERO, ZERO])[index] += montant

    for idcategorie, montant in ComptaCategorieBudget.objects.filter(budget=budget).values_list("categorie_id", "montant"):
        Ajouter(idcategorie, 0, montant)
    titre_comparaison = None
    if comparaison == "realise":
        dates = budget.date_debut - relativedelta(years=1), budget.date_fin - relativedelta(years=1)
        if (budget.date_fin + datetime.timedelta(days=1)).day == 1:
            # Fin de mois : 28 février 2027 devient 29 février pour une année bissextile
            dates = dates[0], budget.date_fin + datetime.timedelta(days=1) - relativedelta(years=1) - datetime.timedelta(days=1)
        titre_comparaison = "Réalisé %s" % Get_label_periode(*dates)
        # -1 : un budget sans poste analytique ne doit pas reprendre tous les postes
        realise, notes = Get_realise_budget(utilisateur, budget, dates[0], dates[1], list(budget.analytiques.values_list("pk", flat=True)) or [-1], parametres["inclure_budgetaires"])
        for idcategorie, montant in realise.items():
            Ajouter(idcategorie, 1, montant)
    elif comparaison == "budget":
        if not parametres["budget_compare"]:
            raise Erreur_edition("Sélectionnez le budget à comparer.")
        titre_comparaison = parametres["budget_compare"].nom
        for idcategorie, montant in ComptaCategorieBudget.objects.filter(budget=parametres["budget_compare"]).values_list("categorie_id", "montant"):
            Ajouter(idcategorie, 1, montant)

    # Lignes de chaque type : [(nom, prévu, comparaison)]
    groupes = {"debit": {}, "credit": {}}
    for categorie in ComptaCategorie.objects.select_related("compte_comptable").filter(pk__in=montants):
        cle = (0, categorie.nom.lower(), categorie.nom)
        if parametres["lignes"] == "compte":
            compte = categorie.compte_comptable
            cle = (0, compte.numero or "", ("%s %s" % (compte.numero or "", compte.nom)).strip()) if compte else (1, "", "Sans compte comptable")
        ligne = groupes[categorie.type].setdefault(cle, [ZERO, ZERO])
        for index in (0, 1):
            ligne[index] += montants[categorie.pk][index]
    lignes = {type_categorie: [(cle[2], *valeurs) for cle, valeurs in sorted(groupe.items()) if any(valeurs)] for type_categorie, groupe in groupes.items()}
    totaux = {type_categorie: [sum([ligne[index] for ligne in lignes[type_categorie]], ZERO) for index in (1, 2)] for type_categorie in lignes}
    resultat, resultat_comparaison = [totaux["credit"][index] - totaux["debit"][index] for index in (0, 1)]
    nbre_valeurs = 2 if titre_comparaison else 1

    # Evite « Budget prévisionnel : Budget 2027 »
    document = Document("Budget prévisionnel : %s" % (re.sub(r"^budget( prévisionnel)?\s+", "", budget.nom, flags=re.IGNORECASE) or budget.nom), Get_texte_periode(budget.date_debut, budget.date_fin))
    noms_analytiques = [analytique.nom for analytique in budget.analytiques.order_by("nom")]
    if noms_analytiques:
        document.sous_titre += ". %s : %s" % ("Postes" if len(noms_analytiques) > 1 else "Poste", ", ".join(noms_analytiques))
    document.observations, document.signature = parametres["observations"], parametres["signature"]
    document.notes += notes

    if parametres["presentation_budget"] == "vis_a_vis":
        for titre in ("Dépenses", "Recettes"):
            document.Ajouter_colonne(titre, largeur=2.2)
            document.Ajouter_colonne("Prévu", "montant", 1.1)
            if titre_comparaison:
                document.Ajouter_colonne(titre_comparaison, "montant", 1.1)
        vide = [""] * (nbre_valeurs + 1)

        def Get_cote(type_categorie, index):
            return list(lignes[type_categorie][index][:nbre_valeurs + 1]) if index < len(lignes[type_categorie]) else vide

        for index in range(max(len(lignes["debit"]), len(lignes["credit"]))):
            document.Ajouter_ligne(Get_cote("debit", index) + Get_cote("credit", index))
        document.Ajouter_ligne(["Total des dépenses"] + totaux["debit"][:nbre_valeurs] + ["Total des recettes"] + totaux["credit"][:nbre_valeurs], type="total")
        # Un excédent est ajouté aux dépenses, un déficit aux recettes, pour que les deux côtés soient égaux
        resultats = [resultat, resultat_comparaison][:nbre_valeurs]
        if any(resultats):
            document.Ajouter_ligne((["Excédent"] + [valeur if valeur > 0 else "" for valeur in resultats] if any(valeur > 0 for valeur in resultats) else vide)
                                   + (["Déficit"] + [-valeur if valeur < 0 else "" for valeur in resultats] if any(valeur < 0 for valeur in resultats) else vide))
            equilibre = [max(totaux["debit"][index], totaux["credit"][index]) for index in range(nbre_valeurs)]
            document.Ajouter_ligne(["Total général"] + equilibre + ["Total général"] + equilibre, type="total")
    else:
        document.Ajouter_colonne("", largeur=2.6)
        document.Ajouter_colonne("Prévu", "montant")
        document.Ajouter_colonne("Part", "pourcentage", 0.7)
        if titre_comparaison:
            document.Ajouter_colonne(titre_comparaison, "montant", 1.1)
            document.Ajouter_colonne("Évolution", "ecart")
        for type_categorie, label, label_total in (("debit", "Dépenses", "Total des dépenses"), ("credit", "Recettes", "Total des recettes")):
            document.Ajouter_ligne([label], type="section")
            total = totaux[type_categorie]
            for nom, prevu, ancien, type_ligne in [(*ligne, "ligne") for ligne in lignes[type_categorie]] + [(label_total, *total, "total")]:
                document.Ajouter_ligne([nom, prevu, float(prevu * 100 / total[0]) if total[0] else None] + ([ancien, prevu - ancien] if titre_comparaison else []), type=type_ligne)
        document.Ajouter_ligne(["Résultat", resultat, None] + ([resultat_comparaison, resultat - resultat_comparaison] if titre_comparaison else []), type="total", format="ecart")

    def Get_detail(montant):
        return "%s : %s" % (titre_comparaison, utils_compta.Formate(montant)) if titre_comparaison else ""

    document.chiffres = [
        {"label": "Dépenses prévues", "valeur": utils_compta.Formate(totaux["debit"][0]), "detail": Get_detail(totaux["debit"][1])},
        {"label": "Recettes prévues", "valeur": utils_compta.Formate(totaux["credit"][0]), "detail": Get_detail(totaux["credit"][1])},
        {"label": "Résultat prévu", "valeur": utils_compta.Formate(resultat, signe=True), "detail": "budget équilibré" if not resultat else "excédent" if resultat > 0 else "déficit", "etat": "positif" if resultat >= 0 else "negatif"},
    ]
    if not montants:
        document.notes.append("Ce budget ne contient aucune catégorie.")
    if comparaison == "budget" and parametres["budget_compare"] == budget:
        document.notes.append("Le budget est comparé à lui-même.")
    return document


def Get_situation_tresorerie(parametres={}, utilisateur=None):
    """ Passage du solde de début au solde de fin de chaque compte. Les opérations sont prises à leur date et non à leur date de budget """
    date_debut, date_fin = Get_dates(parametres["periode"])
    comptes = [parametres["compte"]] if parametres["compte"] else list(utils_compta.Get_comptes(utilisateur))
    if not comptes:
        raise Erreur_edition("Aucun compte bancaire n'est accessible.")
    detail = parametres["detail_situation"]
    cles = [compte.pk for compte in comptes] + (["total"] if len(comptes) > 1 else [])

    def Nouveau():
        return dict.fromkeys([compte.pk for compte in comptes] + ["total"], ZERO)

    def Ajouter(ligne, idcompte, montant):
        for cle in (idcompte, "total"):
            ligne[cle] += montant

    # Solde au début de la première journée, puis soldes initiaux fixés pendant la période
    soldes_debut, soldes_initiaux = Nouveau(), Nouveau()
    for compte in comptes:
        Ajouter(soldes_debut, compte.pk, utils_compta.Get_solde(ComptaOperation.objects.filter(compte=compte, date__lt=date_debut)))
        if compte.solde_initial is not None and compte.date_solde_initial <= date_fin:
            Ajouter(soldes_debut if compte.date_solde_initial <= date_debut else soldes_initiaux, compte.pk, compte.solde_initial)

    # Mouvements de la période
    lignes, totaux, virements, nbre_a_pointer = {"credit": {}, "debit": {}}, {"credit": Nouveau(), "debit": Nouveau()}, Nouveau(), 0
    for operation in ComptaOperation.objects.prefetch_related("comptaventilation_set__%s" % (detail or "categorie")).filter(compte__in=comptes, date__range=(date_debut, date_fin)):
        nbre_a_pointer += operation.releve_id is None
        if operation.virement_id:
            Ajouter(virements, operation.compte_id, operation.montant if operation.type == "credit" else -operation.montant)
            continue
        Ajouter(totaux[operation.type], operation.compte_id, operation.montant)
        reste = operation.montant
        if detail:
            for ventilation in operation.comptaventilation_set.all():
                nom = getattr(ventilation, detail).nom
                Ajouter(lignes[operation.type].setdefault((0, nom.lower(), nom), Nouveau()), operation.compte_id, ventilation.montant)
                reste -= ventilation.montant
            if reste:
                Ajouter(lignes[operation.type].setdefault((1, "", "Sans ventilation"), Nouveau()), operation.compte_id, reste)

    document = Document("Situation de trésorerie", "%s. %s" % (Get_texte_periode(date_debut, date_fin), "Compte : %s" % comptes[0].nom if len(comptes) == 1 else "%d comptes" % len(comptes)))
    document.observations, document.signature = parametres["observations"], parametres["signature"]
    document.Ajouter_colonne("", largeur=2.4)
    for compte in comptes:
        document.Ajouter_colonne(compte.nom, "montant", 1.1)
    if len(comptes) > 1:
        document.Ajouter_colonne("Total", "montant", 1.4)

    def Ajouter_ligne(label, valeurs, type="ligne", format=None):
        document.Ajouter_ligne([label] + [valeurs[cle] for cle in cles], type=type, format=format)

    Ajouter_ligne("Solde au %s" % date_debut.strftime("%d/%m/%Y"), soldes_debut, "total")
    if any(soldes_initiaux.values()):
        Ajouter_ligne("Solde initial des comptes ouverts pendant la période", soldes_initiaux)
    for type_operation, label, label_total in (("credit", "Recettes", "Total des recettes"), ("debit", "Dépenses", "Total des dépenses")):
        if detail:
            document.Ajouter_ligne([label], type="section")
            for cle in sorted(lignes[type_operation]):
                Ajouter_ligne(cle[2], lignes[type_operation][cle])
        Ajouter_ligne(label_total if detail else label, totaux[type_operation], "total" if detail else "ligne")
    if any(virements.values()):
        Ajouter_ligne("Virements internes", virements, format="ecart")
    soldes_fin = {cle: soldes_debut[cle] + soldes_initiaux[cle] + totaux["credit"][cle] - totaux["debit"][cle] + virements[cle] for cle in soldes_debut}
    Ajouter_ligne("Solde au %s" % date_fin.strftime("%d/%m/%Y"), soldes_fin, "total")

    variation = soldes_fin["total"] - soldes_debut["total"]
    document.chiffres = [
        {"label": "Solde de début", "valeur": utils_compta.Formate(soldes_debut["total"]), "detail": date_debut.strftime("%d/%m/%Y")},
        {"label": "Recettes", "valeur": utils_compta.Formate(totaux["credit"]["total"]), "detail": ""},
        {"label": "Dépenses", "valeur": utils_compta.Formate(totaux["debit"]["total"]), "detail": ""},
        {"label": "Solde de fin", "valeur": utils_compta.Formate(soldes_fin["total"]), "detail": "variation : %s" % utils_compta.Formate(variation, signe=True), "etat": "negatif" if soldes_fin["total"] < 0 else None},
    ]
    document.notes.append("Les montants sont classés selon la date des opérations. Le compte de résultat utilise la date de budget : les totaux peuvent donc être différents.")
    if nbre_a_pointer:
        document.notes.append("%d opérations de la période ne sont pas encore pointées sur un relevé bancaire." % nbre_a_pointer if nbre_a_pointer > 1 else "1 opération de la période n'est pas encore pointée sur un relevé bancaire.")
    return document


EDITIONS = {
    "journal": {"label": "Journal des opérations", "fonction": Get_journal, "champs": ["periode", "compte", "regroupement", "afficher_solde", "afficher_ventilation"], "orientation": "paysage"},
    "compte_resultat": {"label": "Compte de résultat", "fonction": Get_compte_resultat, "champs": ["periode", "lignes", "colonnes", "comparer", "analytiques", "inclure_budgetaires"], "orientation": "portrait"},
    "situation_tresorerie": {"label": "Situation de trésorerie", "fonction": Get_situation_tresorerie, "champs": ["periode", "compte", "detail_situation", "observations", "signature"], "orientation": "portrait"},
    "bilan_action": {"label": "Bilan d'une action", "fonction": Get_bilan_action, "champs": ["periode", "analytique", "budget", "participants", "inclure_budgetaires", "observations", "signature"], "orientation": "portrait"},
    "budget_previsionnel": {"label": "Budget prévisionnel", "fonction": Get_budget_previsionnel, "champs": ["budget_edite", "presentation_budget", "lignes", "comparaison_budget", "budget_compare", "inclure_budgetaires", "observations", "signature"], "orientation": "portrait"},
}


def Get_document(parametres={}, utilisateur=None):
    return EDITIONS[parametres["document"]]["fonction"](parametres, utilisateur)


# ---------------------------------------- Excel ----------------------------------------

def Exporter_xlsx(document=None, nom_fichier="edition"):
    """ Les montants sont exportés sous forme de nombres. Renvoie l'adresse du fichier """
    import xlsxwriter
    rep_base = os.path.join("temp", str(uuid.uuid4()))
    os.makedirs(os.path.join(settings.MEDIA_ROOT, rep_base))
    nom_fichier = "%s_%s.xlsx" % (nom_fichier, datetime.date.today().strftime("%Y-%m-%d"))
    classeur = xlsxwriter.Workbook(os.path.join(settings.MEDIA_ROOT, rep_base, nom_fichier), {"strings_to_formulas": False, "strings_to_urls": False})
    feuille = classeur.add_worksheet("Edition")

    styles = {"section": {"bold": True, "bg_color": "#3C8DBC", "font_color": "#FFFFFF"}, "total": {"bold": True, "bg_color": "#F4F6F8"}, "ligne": {}}
    formats_nombres = {"texte": {"text_wrap": True, "valign": "top"}, "montant": {"num_format": "#,##0.00", "valign": "top"}, "ecart": {"num_format": "+#,##0.00;-#,##0.00;0.00", "valign": "top"}, "pourcentage": {"num_format": "0.0%", "valign": "top"}}
    formats = {(type_ligne, code): classeur.add_format({**style, **nombre}) for type_ligne, style in styles.items() for code, nombre in formats_nombres.items()}

    feuille.write_string(0, 0, document.titre, classeur.add_format({"bold": True, "font_size": 14}))
    feuille.write_string(1, 0, document.sous_titre)
    num_ligne = 3
    for index, colonne in enumerate(document.colonnes):
        feuille.write_string(num_ligne, index, colonne["titre"], classeur.add_format({"bold": True, "bottom": 1, "align": "left" if colonne["format"] == "texte" else "right"}))
        feuille.set_column(index, index, 13 * colonne["largeur"])
    feuille.freeze_panes(num_ligne + 1, 0)

    for ligne in document.lignes:
        num_ligne += 1
        for index, (valeur, format_cellule) in enumerate(zip(ligne["valeurs"], document.Get_formats(ligne))):
            style = formats[(ligne["type"], format_cellule)]
            if valeur is None:
                feuille.write_blank(num_ligne, index, None, style)
            elif isinstance(valeur, str):
                feuille.write_string(num_ligne, index, valeur, style)
            else:
                feuille.write_number(num_ligne, index, float(valeur) / (100 if format_cellule == "pourcentage" else 1), style)

    num_ligne += 1
    for texte in [document.observations] + document.notes:
        if texte:
            num_ligne += 1
            feuille.write_string(num_ligne, 0, texte)
    classeur.close()
    return os.path.join(settings.MEDIA_URL, rep_base, nom_fichier).replace("\\", "/")
