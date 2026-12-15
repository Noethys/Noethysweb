# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from dateutil.relativedelta import relativedelta
from core.models import Quotient, TypeQuotient


def Get_periode_defaut(date_situation=None):
    """ Propose une période de validité qui couvre toujours la date de situation.
    On reprend les dates du dernier quotient saisi, décalées si besoin d'une ou plusieurs années (ex : 01/09/2025 > 31/08/2026
    devient 01/09/2026 > 31/08/2027). A défaut, on propose l'année civile. """
    date_situation = date_situation or datetime.date.today()
    dernier_quotient = Quotient.objects.order_by("pk").last()
    if dernier_quotient:
        ecart = date_situation.year - dernier_quotient.date_debut.year
        for nbre_annees in (0, ecart, ecart - 1):
            try:
                date_debut = dernier_quotient.date_debut + relativedelta(years=nbre_annees)
                date_fin = dernier_quotient.date_fin + relativedelta(years=nbre_annees)
            except (ValueError, OverflowError):
                continue
            # Un 28/02 doit rester la fin du mois lors d'une année bissextile
            if (dernier_quotient.date_fin + datetime.timedelta(days=1)).day == 1:
                date_fin += relativedelta(day=31)
            if date_debut <= date_situation <= date_fin:
                return date_debut, date_fin
    return datetime.date(date_situation.year, 1, 1), datetime.date(date_situation.year, 12, 31)


def Get_type_quotient_defaut(fournisseur="CNAF"):
    """ Recherche le type de quotient correspondant au fournisseur de l'API (CNAF ou MSA) """
    types_quotients = list(TypeQuotient.objects.order_by("pk"))
    mot_cle = "MSA" if fournisseur == "MSA" else "CAF"
    for type_quotient in types_quotients:
        if mot_cle in type_quotient.nom.upper():
            return type_quotient
    # S'il n'existe qu'un seul type, c'est forcément celui-ci
    return types_quotients[0] if len(types_quotients) == 1 else None
