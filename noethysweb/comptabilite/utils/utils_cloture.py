# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Clôture d'exercice : les opérations dont la date est antérieure ou égale à la date de clôture de leur compte ne sont plus modifiables.
Le pointage sur un relevé et l'ajout d'un justificatif restent possibles car ils ne changent pas les comptes. """

from django.db.models import Max
from core.models import ComptaCloture, ComptaOperation, ComptaVirement, CompteBancaire


def Get_dates():
    """ {idcompte: date de clôture} """
    return dict(ComptaCloture.objects.order_by().values_list("compte_id").annotate(derniere=Max("date")))


def Get_date(idcompte=None):
    return ComptaCloture.objects.filter(compte_id=idcompte).aggregate(date=Max("date"))["date"]


def Get_dates_ouverture():
    """ {idcompte: date du solde initial}. Aucune opération de trésorerie ne peut être antérieure à cette date """
    return dict(CompteBancaire.objects.filter(date_solde_initial__isnull=False).values_list("pk", "date_solde_initial"))


def Est_clos(idcompte=None, date=None):
    """ Indique si une opération de trésorerie ne peut pas être créée à cette date : exercice clos ou date antérieure au solde initial """
    if not date:
        return False
    date_cloture, date_ouverture = Get_date(idcompte), Get_dates_ouverture().get(idcompte)
    return bool((date_cloture and date <= date_cloture) or (date_ouverture and date < date_ouverture))


def Get_message(compte=None, date_cloture=None):
    return "l'exercice du compte '%s' est clos jusqu'au %s." % (compte.nom, date_cloture.strftime("%d/%m/%Y"))


def Get_blocage(objet=None, suppression=False):
    """ Renvoie un message si l'objet enregistré (opération, virement, opération budgétaire) appartient à un exercice clos.
    suppression : contrôle aussi les lignes de ventilation imputées sur le budget de l'exercice clos """
    if isinstance(objet, ComptaVirement):
        comptes, dates = [objet.compte_debit, objet.compte_credit], [objet.date]
    elif hasattr(objet, "compte") and (hasattr(objet, "date") or hasattr(objet, "date_budget")):
        comptes, dates = [objet.compte], [getattr(objet, "date", None) or getattr(objet, "date_budget", None)]
        if suppression and isinstance(objet, ComptaOperation):
            dates += list(objet.comptaventilation_set.values_list("date_budget", flat=True))
    else:
        return None
    for compte in [compte for compte in comptes if compte]:
        date_cloture = Get_date(compte.pk)
        if date_cloture and min(dates) <= date_cloture:
            return Get_message(compte, date_cloture)
    return None


def Verifier_formulaire(form=None, compte=None, champ="date", ventilations=None):
    """ A appeler dans le clean du formulaire. ventilations : lignes déjà enregistrées. Renvoie True si une erreur a été ajoutée """
    # Date antérieure au solde initial : ne concerne pas les opérations budgétaires, sans effet sur la trésorerie
    if compte and champ == "date" and compte.date_solde_initial and form.cleaned_data.get(champ) and form.cleaned_data[champ] < compte.date_solde_initial:
        form.add_error(champ, "Date non autorisée : le solde initial du compte '%s' est fixé au %s." % (compte.nom, compte.date_solde_initial.strftime("%d/%m/%Y")))
        return True

    date_cloture = Get_date(compte.pk) if compte else None
    if not date_cloture:
        return False
    if form.cleaned_data.get(champ) and form.cleaned_data[champ] <= date_cloture:
        form.add_error(champ, "Date non autorisée : %s" % Get_message(compte, date_cloture))
        return True

    # Les lignes imputées sur le budget de l'exercice clos ne peuvent être ni ajoutées, ni modifiées, ni supprimées
    if ventilations is not None and form.cleaned_data.get("ventilation") is not None:
        avant = sorted((v.date_budget, v.categorie_id, v.analytique_id, v.montant) for v in ventilations if v.date_budget <= date_cloture)
        apres = sorted((v["date_budget"], v["categorie_id"], v["analytique_id"], v["montant"]) for v in form.cleaned_data["ventilation"] if v["date_budget"] <= date_cloture)
        if avant != apres:
            form.add_error("ventilation", "Date de budget non autorisée : %s" % Get_message(compte, date_cloture))
            return True
    return False
