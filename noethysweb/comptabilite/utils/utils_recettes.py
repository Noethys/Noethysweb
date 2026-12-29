# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Recettes automatiques d'un budget.

Chaque ligne de recette d'un budget a une source :
    operations : opérations de trésorerie et opérations budgétaires saisies (par défaut)
    familles   : prestations ou règlements des familles, selon les associations (Paramétrage > Recettes familles)
    calcul     : estimation selon la fréquentation (utils_calcul_recettes)
Pour ne pas compter deux fois une recette, les opérations saisies dans une catégorie automatique ne sont pas comptées, ni les
opérations créées par la reprise des dépôts de règlements dès qu'une ligne utilise les recettes des familles. """

import decimal
from django.db.models import Count, Q, Sum
from core.models import Activite, CategorieProduit, ComptaAssociationRecette, ComptaCategorieBudget, ComptaOperationBudgetaire, ComptaVentilation, Prestation, Reglement, TypeCotisation, Ventilation
from core.utils import utils_structures
from comptabilite.utils import utils_calcul_recettes, utils_compta

ZERO = decimal.Decimal(0)
MODES = [("facture", "Facturé"), ("encaisse", "Encaissé")]
ORIGINES = [("activite", Activite), ("cotisation", TypeCotisation), ("location", CategorieProduit)]
LABEL_AUTRES = "Autres prestations (sans activité)"


# ---------------------------------------- Origine des recettes ----------------------------------------

def Get_associations():
    """ {(origine, id): association}. Une seule association ("autre", 0) pour les prestations sans activité """
    associations = {}
    for association in ComptaAssociationRecette.objects.select_related("categorie", "analytique").order_by("-pk"):
        associations[Get_origine(association.type_cotisation_id, association.categorie_produit_id, association.activite_id)] = association
    return associations


def Get_origine(idtype_cotisation=None, idcategorie_produit=None, idactivite=None):
    """ Une adhésion ou une location est prioritaire sur l'activité de la prestation """
    if idtype_cotisation:
        return "cotisation", idtype_cotisation
    if idcategorie_produit:
        return "location", idcategorie_produit
    return ("activite", idactivite) if idactivite else ("autre", 0)


def Get_noms(origines=[]):
    noms = {("autre", 0): LABEL_AUTRES}
    for code, modele in ORIGINES:
        for objet in modele.objects.filter(pk__in=[pk for origine, pk in origines if origine == code]):
            noms[(code, objet.pk)] = objet.nom
    return noms


def Totaliser(queryset=None, prefixe=""):
    """ {origine: (montant, nombre)} """
    champs = ["%s%s" % (prefixe, champ) for champ in ("cotisation__type_cotisation", "location__produit__categorie", "activite")]
    resultats = {}
    nombre = Count("reglement", distinct=True) if prefixe else Count("pk")
    for ligne in queryset.order_by().values(*champs).annotate(total=Sum("montant"), nbre=nombre):
        origine = Get_origine(*[ligne[champ] for champ in champs])
        montant, nbre = resultats.get(origine, (ZERO, 0))
        resultats[origine] = (montant + (ligne["total"] or ZERO), nbre + ligne["nbre"])
    return resultats


def Get_facture(date_debut=None, date_fin=None):
    """ Prestations de la période """
    return Totaliser(Prestation.objects.filter(date__range=(date_debut, date_fin)))


def Get_encaisse(date_debut=None, date_fin=None):
    """ Règlements de la période, répartis selon les prestations réglées """
    return Totaliser(Ventilation.objects.filter(reglement__date__range=(date_debut, date_fin)), "prestation__")


def Get_regle(date_debut=None, date_fin=None):
    """ Part déjà réglée des prestations de la période, quelle que soit la date du règlement """
    return Totaliser(Ventilation.objects.filter(prestation__date__range=(date_debut, date_fin)), "prestation__")


def Get_non_ventile(utilisateur=None, date_debut=None, date_fin=None):
    """ Règlements de la période qui ne sont associés à aucune prestation : ils ne peuvent pas être répartis """
    reglements = Reglement.objects.filter(utils_structures.Get_condition(utilisateur, "compte__structure"), date__range=(date_debut, date_fin))
    total = reglements.aggregate(total=Sum("montant"))["total"] or ZERO
    ventile = Ventilation.objects.filter(reglement__in=reglements).aggregate(total=Sum("montant"))["total"] or ZERO
    return (total - ventile).quantize(decimal.Decimal("0.01"))


def Get_totaux_familles(mode="facture", date_debut=None, date_fin=None, analytiques=[]):
    """ Recettes des familles par catégorie : {idcategorie: montant} """
    analytiques, totaux = set(analytiques), {}
    associations = Get_associations()
    for origine, (montant, nbre) in (Get_encaisse if mode == "encaisse" else Get_facture)(date_debut, date_fin).items():
        association = associations.get(origine)
        if association and association.analytique_id in analytiques:
            totaux[association.categorie_id] = totaux.get(association.categorie_id, ZERO) + montant
    return totaux


# ---------------------------------------- Recettes d'un budget ----------------------------------------

class Recettes():
    """ mode : facture ou encaisse, pour remplacer le choix enregistré dans le budget.
    lignes : {idcategorie: {"categorie", "source", "montant", "recu", "reste", "details", "erreur", "date_calcul"}} """
    def __init__(self, budget=None, date_fin=None, mode=None, actualiser=False):
        self.budget, self.mode = budget, mode or budget.recettes_familles
        self.date_debut = budget.date_debut
        self.date_fin = min(budget.date_fin, date_fin) if date_fin else budget.date_fin
        self.lignes = {}
        self.lignes_budget = {}
        for ligne in ComptaCategorieBudget.objects.select_related("categorie").filter(budget=budget, categorie__type="credit").exclude(source="operations").order_by("pk"):
            self.lignes_budget.setdefault(ligne.categorie_id, ligne)
        self.avec_familles = any(ligne.source == "familles" for ligne in self.lignes_budget.values())
        self.non_associes, self.autres_categories = {}, {}
        if not self.lignes_budget:
            return
        self.idanalytiques = set(budget.analytiques.values_list("pk", flat=True))
        if self.avec_familles:
            self.Calculer_familles()
        self.Calculer_estimations(actualiser)

    def Calculer_familles(self):
        periode = (self.date_debut, self.date_fin)
        facture, regle = Get_facture(*periode), Get_regle(*periode)
        compte = facture if self.mode == "facture" else Get_encaisse(*periode)
        associations = Get_associations()
        noms = Get_noms(set(facture) | set(compte))
        for idcategorie, ligne in self.lignes_budget.items():
            if ligne.source == "familles":
                self.lignes[idcategorie] = {"categorie": ligne.categorie, "source": "familles", "montant": ZERO, "recu": ZERO, "reste": ZERO, "details": [], "erreur": None, "date_calcul": None}

        for origine in sorted(set(facture) | set(compte), key=lambda x: noms.get(x, "").lower()):
            montant, nbre = compte.get(origine, (ZERO, 0))
            association = associations.get(origine)
            if not association:
                if montant:
                    self.non_associes[origine] = (noms.get(origine, "?"), montant)
                continue
            if association.analytique_id not in self.idanalytiques:
                continue
            resultat = self.lignes.get(association.categorie_id)
            if not resultat:
                # Recettes associées à une catégorie absente du budget, ou qui a une autre source
                if montant:
                    self.autres_categories[association.categorie.nom] = self.autres_categories.get(association.categorie.nom, ZERO) + montant
                continue
            montant_regle = regle.get(origine, (ZERO, 0))[0]
            resultat["montant"] += montant
            resultat["recu"] += montant_regle if self.mode == "facture" else montant
            resultat["reste"] += facture.get(origine, (ZERO, 0))[0] - montant_regle
            if montant or nbre:
                nom = ("prestation" if self.mode == "facture" else "règlement") + ("s" if nbre > 1 else "")
                resultat["details"].append(("%s (%d %s)" % (noms.get(origine, "?"), nbre, nom), montant))

    def Calculer_estimations(self, actualiser=False):
        """ Une erreur (profil supprimé, activité fermée...) ne doit pas empêcher d'afficher le budget """
        recus = None
        for idcategorie, ligne in self.lignes_budget.items():
            if ligne.source != "calcul":
                continue
            if recus is None:
                recus = self.Get_operations_non_comptees()
            resultat = {"categorie": ligne.categorie, "source": "calcul", "montant": ZERO, "recu": recus.get(idcategorie, (ZERO, 0))[0], "reste": ZERO, "details": [], "erreur": None, "date_calcul": None}
            try:
                quantite, resultat["date_calcul"] = utils_calcul_recettes.Get_quantite(ligne, self.date_debut, self.date_fin, actualiser)
                resultat["montant"], detail = utils_calcul_recettes.Calculer_montant(quantite, utils_calcul_recettes.Lire(ligne.parametres))
                resultat["details"].append(("Calcul : %s" % detail, resultat["montant"]))
            except utils_calcul_recettes.Erreur_calcul as erreur:
                resultat["erreur"] = str(erreur)
            except (KeyError, decimal.InvalidOperation):
                resultat["erreur"] = "Les paramètres du calcul sont incomplets."
            resultat["reste"] = resultat["montant"] - resultat["recu"]
            self.lignes[idcategorie] = resultat

    def Get_non_associes(self, utilisateur=None):
        """ Recettes sans association, limitées aux activités et adhésions accessibles à l'utilisateur : {nom: montant} """
        accessibles = {("activite", pk) for pk in Activite.objects.filter(structure__in=utilisateur.structures.all()).values_list("pk", flat=True)}
        accessibles |= {("cotisation", pk) for pk in TypeCotisation.objects.filter(utils_structures.Get_condition(utilisateur)).values_list("pk", flat=True)}
        return {nom: montant for origine, (nom, montant) in self.non_associes.items() if origine in accessibles or origine[0] in ("location", "autre")}

    def Get_montants(self):
        return {idcategorie: ligne["montant"] for idcategorie, ligne in self.lignes.items()}

    # ------------------------------ Opérations saisies ------------------------------

    def Get_condition_periode(self):
        return Q(analytique__in=self.budget.analytiques.all(), date_budget__range=(self.date_debut, self.date_fin))

    def Filtrer(self, operations=None):
        """ Retire d'un queryset de ComptaVentilation ou de ComptaOperationBudgetaire les opérations à ne pas compter """
        if self.lignes_budget:
            operations = operations.exclude(categorie__in=list(self.lignes_budget))
        if self.avec_familles and operations.model is ComptaVentilation:
            operations = operations.filter(operation__depot__isnull=True)
        return operations

    def Get_operations_non_comptees(self):
        """ Opérations saisies dans les catégories automatiques : {idcategorie: (montant, nombre)} """
        resultats = {}
        for modele in (ComptaVentilation, ComptaOperationBudgetaire):
            for ligne in modele.objects.filter(self.Get_condition_periode(), categorie__in=list(self.lignes_budget)).order_by().values("categorie").annotate(total=Sum("montant"), nbre=Count("pk")):
                montant, nbre = resultats.get(ligne["categorie"], (ZERO, 0))
                resultats[ligne["categorie"]] = (montant + ligne["total"], nbre + ligne["nbre"])
        return resultats

    def Get_depots_non_comptes(self):
        """ Opérations issues de la reprise des dépôts dans les autres catégories du budget : (montant, nombre) """
        if not self.avec_familles:
            return ZERO, 0
        stats = ComptaVentilation.objects.filter(self.Get_condition_periode(), operation__depot__isnull=False).exclude(categorie__in=list(self.lignes_budget)).aggregate(total=Sum("montant"), nbre=Count("operation", distinct=True))
        return stats["total"] or ZERO, stats["nbre"]


def Formater_operations(montant=ZERO, nbre=0):
    return "%s en %d opération%s, non comptée%s" % (utils_compta.Formate(montant), nbre, "s" if nbre > 1 else "", "s" if nbre > 1 else "")
