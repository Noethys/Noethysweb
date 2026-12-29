# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import decimal
from django.db.models import Q, Sum
from core.models import ComptaOperation, CompteBancaire, ComptaCategorie, ComptaAnalytique
from core.utils import utils_preferences, utils_structures


def Formate(montant=None, signe=False, symbole=True):
    """ Formate un montant : 1 234,50 € """
    montant = decimal.Decimal(montant or 0)
    texte = "{:,.2f}".format(abs(montant)).replace(",", "\u202f").replace(".", ",")
    if montant < 0:
        texte = "- " + texte
    elif signe and montant > 0:
        texte = "+ " + texte
    return "%s %s" % (texte, utils_preferences.Get_symbole_monnaie()) if symbole else texte


def Get_solde(operations):
    """ Renvoie le total crédit - débit d'un queryset d'opérations """
    totaux = operations.order_by().aggregate(credit=Sum("montant", filter=Q(type="credit")), debit=Sum("montant", filter=Q(type="debit")))
    return ((totaux["credit"] or decimal.Decimal(0)) - (totaux["debit"] or decimal.Decimal(0))).quantize(decimal.Decimal("0.01"))


def Get_solde_initial(comptes, date=None):
    """ Total des soldes initiaux des comptes, limité à ceux fixés à cette date ou avant """
    comptes = CompteBancaire.objects.filter(pk__in=[getattr(compte, "pk", compte) for compte in comptes], solde_initial__isnull=False)
    if date:
        comptes = comptes.filter(date_solde_initial__lte=date)
    return (comptes.aggregate(total=Sum("solde_initial"))["total"] or decimal.Decimal(0)).quantize(decimal.Decimal("0.01"))


def Get_solde_comptes(comptes, date=None, pointe=False):
    """ Solde de comptes : solde initial et opérations. date : en fin de journée ; pointe : uniquement les opérations pointées """
    idcomptes = [getattr(compte, "pk", compte) for compte in comptes]
    operations = ComptaOperation.objects.filter(compte_id__in=idcomptes)
    if date:
        operations = operations.filter(date__lte=date)
    if pointe:
        operations = operations.filter(releve__isnull=False)
    return Get_solde_initial(idcomptes, date) + Get_solde(operations)


def Get_comptes(utilisateur):
    return CompteBancaire.objects.filter(utils_structures.Get_condition(utilisateur)).order_by("nom")


def Get_categories(utilisateur, type_operation=None):
    categories = ComptaCategorie.objects.filter(utils_structures.Get_condition(utilisateur)).order_by("nom")
    return categories.filter(type=type_operation) if type_operation else categories


def Get_analytiques(utilisateur):
    return ComptaAnalytique.objects.filter(utils_structures.Get_condition(utilisateur)).order_by("nom")
