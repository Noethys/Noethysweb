# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Traitements des opérations de trésorerie lancés depuis la liste """

import os
from django.db import transaction
from core.models import ComptaOperation, ComptaOperationBudgetaire, ComptaVentilation
from core.utils import utils_historique
from comptabilite.utils import utils_cloture

EXTENSIONS_JUSTIFICATIF = ("pdf", "jpg", "jpeg", "png", "webp", "heic", "doc", "docx", "odt", "xls", "xlsx", "ods")
TAILLE_MAX_JUSTIFICATIF = 10 * 1024 * 1024


def Get_protection(operation=None):
    """ Raison pour laquelle l'opération n'est plus modifiable """
    if operation.releve and operation.releve.verrouille:
        return "relevé verrouillé"
    if utils_cloture.Get_blocage(operation, suppression=True):
        return "exercice clos"
    return None


@transaction.atomic
def Modifier_lot(operations=[], utilisateur=None, categorie=None, analytique=None, tiers=None):
    """ Applique les valeurs renseignées à chaque opération. Une opération est modifiée entièrement ou pas du tout.
    Renvoie (nombre d'opérations modifiées, {raison: nombre d'opérations ignorées}) """
    nbre, ignorees = 0, {}
    for operation in operations:
        ventilations = list(operation.comptaventilation_set.all())
        raison = "virement" if operation.virement_id else Get_protection(operation)
        if not raison and categorie:
            if categorie.type != operation.type:
                raison = "catégorie réservée aux %s" % ("dépenses" if categorie.type == "debit" else "recettes")
            elif len(ventilations) > 1:
                raison = "plusieurs lignes de ventilation"
        if not raison and not ventilations and bool(categorie) != bool(analytique):
            raison = "sans ventilation : choisissez la catégorie et le poste analytique"
        if raison:
            ignorees[raison] = ignorees.get(raison, 0) + 1
            continue

        if categorie or analytique:
            valeurs = {**({"categorie": categorie} if categorie else {}), **({"analytique": analytique} if analytique else {})}
            if ventilations:
                ComptaVentilation.objects.filter(operation=operation).update(**valeurs)
            else:
                ComptaVentilation.objects.create(operation=operation, montant=operation.montant, date_budget=operation.date, **valeurs)
        if tiers:
            ComptaOperation.objects.filter(pk=operation.pk).update(tiers=tiers)
        nbre += 1
    if nbre:
        details = ["%s=%s" % (label, valeur) for label, valeur in (("Catégorie", categorie), ("Poste analytique", analytique), ("Tiers", tiers)) if valeur]
        utils_historique.Ajouter(titre="Modification par lot d'opérations de trésorerie", detail="%d opérations : %s" % (nbre, ", ".join(details)), utilisateur=utilisateur)
    return nbre, ignorees


@transaction.atomic
def Modifier_lot_budgetaires(operations=[], utilisateur=None, categorie=None, analytique=None):
    """ Même principe que Modifier_lot pour les opérations budgétaires """
    dates_cloture = utils_cloture.Get_dates()
    idoperations, ignorees = [], {}
    for operation in operations:
        raison = None
        if operation.compte_id in dates_cloture and operation.date_budget <= dates_cloture[operation.compte_id]:
            raison = "exercice clos"
        elif categorie and categorie.type != operation.type:
            raison = "catégorie réservée aux %s" % ("dépenses" if categorie.type == "debit" else "recettes")
        if raison:
            ignorees[raison] = ignorees.get(raison, 0) + 1
        else:
            idoperations.append(operation.pk)
    if idoperations:
        ComptaOperationBudgetaire.objects.filter(pk__in=idoperations).update(**{**({"categorie": categorie} if categorie else {}), **({"analytique": analytique} if analytique else {})})
        details = ["%s=%s" % (label, valeur) for label, valeur in (("Catégorie", categorie), ("Poste analytique", analytique)) if valeur]
        utils_historique.Ajouter(titre="Modification par lot d'opérations budgétaires", detail="%d opérations : %s" % (len(idoperations), ", ".join(details)), utilisateur=utilisateur)
    return len(idoperations), ignorees


def Get_bilan_lot(nbre=0, ignorees={}):
    """ Messages à afficher après une modification par lot """
    nbre_ignorees = sum(ignorees.values())
    return {
        "nbre": nbre,
        "message": "%d opérations modifiées" % nbre if nbre > 1 else ("1 opération modifiée" if nbre else "Aucune opération modifiée"),
        "ignorees": "%s (%s)" % ("%d opérations ignorées" % nbre_ignorees if nbre_ignorees > 1 else "1 opération ignorée", ", ".join(["%s : %d" % item for item in ignorees.items()])) if ignorees else "",
    }


def Ajouter_justificatif(operation=None, fichier=None, remplacer=False, utilisateur=None):
    """ Renvoie un message d'erreur ou None. L'ajout est toujours possible, le remplacement seulement si l'opération est modifiable """
    if not fichier:
        return "Aucun fichier n'a été transmis."
    if os.path.splitext(fichier.name)[1].lower().lstrip(".") not in EXTENSIONS_JUSTIFICATIF:
        return "Ce type de fichier n'est pas accepté. Formats possibles : %s." % ", ".join(EXTENSIONS_JUSTIFICATIF)
    if fichier.size > TAILLE_MAX_JUSTIFICATIF:
        return "Le fichier dépasse la taille maximale de 10 Mo."
    if operation.document:
        if not remplacer:
            return "Cette opération a déjà un justificatif. Actualisez la page."
        protection = Get_protection(operation)
        if protection:
            return "Le justificatif ne peut pas être remplacé : %s." % protection
        operation.document.delete(save=False)
    operation.document.save(fichier.name, fichier, save=False)
    operation.save(update_fields=["document"])
    utils_historique.Ajouter(titre="Ajout d'un justificatif", detail=operation.libelle, utilisateur=utilisateur, objet="Opération de trésorerie", idobjet=operation.pk, classe="ComptaOperation")
    return None
