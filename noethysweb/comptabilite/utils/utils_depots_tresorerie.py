# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import decimal, datetime
from django.db import transaction
from django.db.models import Count, Min, Sum
from core.models import ComptaOperation, ComptaVentilation, Depot
from core.utils import utils_parametres, utils_structures
from comptabilite.utils import utils_cloture

CATEGORIE_PARAMETRES = "depots_tresorerie"
NBRE_JOURS_CORRESPONDANCE = 15


def Get_parametres(utilisateur=None):
    """ Derniers paramètres utilisés. date_min vaut None tant que la page de reprise n'a pas été utilisée """
    parametres = utils_parametres.Get_categorie(categorie=CATEGORIE_PARAMETRES, utilisateur=utilisateur, parametres={"date_min": "", "categorie": 0, "analytique": 0})
    parametres["date_min"] = datetime.date.fromisoformat(parametres["date_min"]) if parametres["date_min"] else None
    return parametres


def Set_parametres(utilisateur=None, date_min=None, categorie=None, analytique=None):
    utils_parametres.Set_categorie(categorie=CATEGORIE_PARAMETRES, utilisateur=utilisateur, parametres={
        "date_min": str(date_min), "categorie": categorie.pk if categorie else 0, "analytique": analytique.pk if analytique else 0})


def Get_depots(utilisateur=None, **filtres):
    """ Dépôts accessibles, avec le total réel de leurs règlements """
    depots = Depot.objects.select_related("compte", "operation_tresorerie__releve", "operation_tresorerie__compte").filter(utils_structures.Get_condition(utilisateur, "compte__structure"), **filtres)
    depots = list(depots.annotate(total=Sum("reglement__montant"), nbre=Count("reglement"), nbre_modes=Count("reglement__mode", distinct=True), idmode=Min("reglement__mode")).order_by("date", "pk"))
    for depot in depots:
        depot.total = (depot.total or decimal.Decimal(0)).quantize(decimal.Decimal("0.01"))
    return depots


def Get_a_reprendre(utilisateur=None, date_min=None):
    """ Les dépôts vides ne sont pas proposés """
    return [depot for depot in Get_depots(utilisateur, date__gte=date_min, operation_tresorerie__isnull=True, ignorer_tresorerie=False) if depot.total]


def Get_ecarts(utilisateur=None):
    """ Dépôts dont le montant ou le compte a changé depuis la reprise """
    return [depot for depot in Get_depots(utilisateur, operation_tresorerie__isnull=False)
            if depot.total != depot.operation_tresorerie.montant or depot.compte_id != depot.operation_tresorerie.compte_id]


def Get_operations_possibles(depot=None, montant=None):
    """ Opérations saisies à la main qui peuvent correspondre au dépôt : même compte, même montant, date proche """
    delai = datetime.timedelta(days=NBRE_JOURS_CORRESPONDANCE)
    return ComptaOperation.objects.filter(type="credit", compte_id=depot.compte_id, montant=montant, virement__isnull=True, depot__isnull=True, date__range=(depot.date - delai, depot.date + delai))


def Associer_correspondances(depots=[]):
    """ Ajoute les correspondances à chaque dépôt. Une opération n'est présélectionnée que pour un seul dépôt """
    if not depots:
        return
    # Une seule requête pour tous les dépôts, avec les mêmes critères que Get_operations_possibles
    delai = datetime.timedelta(days=NBRE_JOURS_CORRESPONDANCE)
    dict_operations = {}
    for operation in ComptaOperation.objects.only("libelle", "date", "montant", "compte_id").filter(
            type="credit", compte_id__in={depot.compte_id for depot in depots}, virement__isnull=True, depot__isnull=True,
            date__range=(min(depot.date for depot in depots) - delai, max(depot.date for depot in depots) + delai)).order_by("date", "pk"):
        dict_operations.setdefault((operation.compte_id, operation.montant), []).append(operation)

    dates_cloture, dates_ouverture = utils_cloture.Get_dates(), utils_cloture.Get_dates_ouverture()
    deja_proposees = set()
    for depot in depots:
        depot.clos = depot.compte_id in dates_cloture and depot.date <= dates_cloture[depot.compte_id] or depot.compte_id in dates_ouverture and depot.date < dates_ouverture[depot.compte_id]
        possibles = [operation for operation in dict_operations.get((depot.compte_id, depot.total), []) if abs(operation.date - depot.date) <= delai] if depot.total > 0 else []
        depot.correspondances = sorted(possibles, key=lambda operation: abs((operation.date - depot.date).days))
        depot.correspondance = next((operation.pk for operation in depot.correspondances if operation.pk not in deja_proposees), None)
        deja_proposees.add(depot.correspondance)


@transaction.atomic
def Reprendre(utilisateur=None, iddepot=None, montant=None, idoperation=None, categorie=None, analytique=None):
    """ Crée l'opération du dépôt ou relie le dépôt à une opération existante.
    Renvoie False si le dépôt a changé depuis l'affichage de la page (déjà repris, montant modifié...) """
    Depot.objects.select_for_update().filter(pk=iddepot).first()
    depot = next(iter(Get_depots(utilisateur, pk=iddepot, operation_tresorerie__isnull=True, ignorer_tresorerie=False)), None)
    if not depot or depot.total <= 0 or depot.total != montant:
        return False
    if idoperation:
        return bool(Get_operations_possibles(depot, depot.total).filter(pk=idoperation).update(depot=depot))
    if utils_cloture.Est_clos(depot.compte_id, depot.date):
        return False
    operation = ComptaOperation.objects.create(type="credit", date=depot.date, libelle=depot.nom, mode_id=depot.idmode if depot.nbre_modes == 1 else None, compte_id=depot.compte_id, montant=depot.total, depot=depot)
    ComptaVentilation.objects.create(operation=operation, categorie=categorie, analytique=analytique, montant=depot.total, date_budget=depot.date)
    return True


def Get_blocage(depot=None):
    """ Raison pour laquelle l'opération ne peut pas être mise à jour automatiquement """
    operation = depot.operation_tresorerie
    if operation.releve and operation.releve.verrouille:
        return "L'opération est pointée sur le relevé verrouillé '%s'." % operation.releve.nom
    if utils_cloture.Get_blocage(operation, suppression=True) or utils_cloture.Est_clos(depot.compte_id, operation.date):
        return "L'opération est comprise dans un exercice clos ou antérieure au solde initial du compte."
    if depot.total <= 0:
        return "Le dépôt ne contient plus de règlements : supprimez l'opération si elle n'a plus lieu d'être." if not depot.total else "Le montant du dépôt est négatif."
    if operation.releve and depot.compte_id != operation.compte_id:
        return "L'opération est pointée sur un relevé de l'ancien compte."
    if depot.total != operation.montant and ComptaVentilation.objects.filter(operation=operation).count() > 1:
        return "L'opération a plusieurs lignes de ventilation : modifiez-la à la main."
    return None


@transaction.atomic
def Mettre_a_jour(utilisateur=None, iddepot=None, montant=None):
    """ Reporte le montant et le compte du dépôt sur son opération """
    Depot.objects.select_for_update().filter(pk=iddepot).first()
    depot = next(iter(Get_depots(utilisateur, pk=iddepot, operation_tresorerie__isnull=False)), None)
    if not depot or depot.total != montant or Get_blocage(depot):
        return False
    ComptaOperation.objects.filter(pk=depot.operation_tresorerie.pk).update(montant=depot.total, compte_id=depot.compte_id)
    if depot.total != depot.operation_tresorerie.montant:
        ComptaVentilation.objects.filter(operation=depot.operation_tresorerie).update(montant=depot.total)
    return True
