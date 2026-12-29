# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django.db import transaction
from core.models import ComptaRecurrence, ComptaOperation, ComptaVentilation
from core.utils import utils_structures
from comptabilite.utils import utils_cloture


def Get_a_enregistrer(utilisateur=None):
    """ Opérations récurrentes dont une échéance au moins est arrivée à terme """
    return ComptaRecurrence.objects.select_related("compte", "tiers", "mode").filter(
        utils_structures.Get_condition(utilisateur, "compte__structure"), prochaine_echeance__lte=datetime.date.today()).order_by("prochaine_echeance", "libelle")


@transaction.atomic
def Traiter_echeance(idrecurrence=None, echeance=None, enregistrer=True):
    """ Enregistre ou ignore une échéance. Renvoie False si elle a déjà été traitée (double-clic, autre utilisateur) """
    recurrence = ComptaRecurrence.objects.select_for_update().get(pk=idrecurrence)
    if not echeance or recurrence.prochaine_echeance != echeance:
        return False
    if enregistrer:
        if utils_cloture.Est_clos(recurrence.compte_id, echeance):
            return False
        operation = ComptaOperation.objects.create(
            type=recurrence.type, date=echeance, libelle=recurrence.libelle, tiers_id=recurrence.tiers_id, mode_id=recurrence.mode_id,
            compte_id=recurrence.compte_id, montant=recurrence.montant, recurrence=recurrence)
        for ligne in recurrence.ventilations.all():
            ComptaVentilation.objects.create(operation=operation, categorie_id=ligne.categorie_id, analytique_id=ligne.analytique_id, montant=ligne.montant, date_budget=echeance)
    recurrence.derniere_echeance = echeance
    recurrence.save()
    return True
