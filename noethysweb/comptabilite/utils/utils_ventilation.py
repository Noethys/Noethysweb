# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, decimal, datetime
from django.core.exceptions import ValidationError
from core.models import ComptaAnalytique, ComptaCategorie
from core.utils import utils_parametres
from comptabilite.utils import utils_compta


def Preparer_widget(champ=None, request=None, type_operation=None, ventilations=[], avec_dates=True, url_tiers=None):
    """ Prépare le tableau de ventilation. Les catégories et postes déjà utilisés restent proposés même s'ils ne sont plus accessibles """
    ventilations = list(ventilations)
    categories = utils_compta.Get_categories(request.user, type_operation) | ComptaCategorie.objects.filter(pk__in=[v.categorie_id for v in ventilations])
    analytiques = utils_compta.Get_analytiques(request.user) | ComptaAnalytique.objects.filter(pk__in=[v.analytique_id for v in ventilations])
    champ.widget.attrs.update({
        "categories": json.dumps([[c.pk, c.nom] for c in categories.distinct().order_by("nom")]),
        "analytiques": json.dumps([[a.pk, a.nom] for a in analytiques.distinct().order_by("nom")]),
        "analytique_defaut": utils_parametres.Get(utilisateur=request.user, nom="analytique", categorie="ventilation_tresorerie", valeur=None) or "",
        "avec_dates": avec_dates,
        "url_tiers": url_tiers or "",
        "type_operation": type_operation,
    })


def En_json(ventilations=[], avec_id=True):
    return json.dumps([{"idventilation": v.pk if avec_id else "", "date_budget": str(getattr(v, "date_budget", "") or ""), "analytique": v.analytique_id,
                        "categorie": v.categorie_id, "montant": str(v.montant)} for v in ventilations])


def Valider(texte="", request=None, type_operation=None, existantes=[], avec_dates=True):
    """ Contrôle les lignes transmises par le navigateur et renvoie une liste de dictionnaires """
    try:
        lignes = json.loads(texte or "[]")
    except ValueError:
        raise ValidationError("La ventilation n'est pas valide.")
    existantes = list(existantes)
    idcategories = set(utils_compta.Get_categories(request.user, type_operation).values_list("pk", flat=True)) | {v.categorie_id for v in existantes}
    idanalytiques = set(utils_compta.Get_analytiques(request.user).values_list("pk", flat=True)) | {v.analytique_id for v in existantes}
    idventilations = {v.pk for v in existantes}

    resultats = []
    for numero, ligne in enumerate(lignes, start=1):
        prefixe = "Ligne %d de la ventilation : " % numero
        try:
            categorie, analytique = int(ligne.get("categorie") or 0), int(ligne.get("analytique") or 0)
            idventilation = int(ligne.get("idventilation") or 0) or None
        except (ValueError, TypeError, AttributeError):
            raise ValidationError(prefixe + "données non valides.")
        if analytique not in idanalytiques:
            raise ValidationError(prefixe + "sélectionnez un poste analytique.")
        if categorie not in idcategories:
            raise ValidationError(prefixe + "sélectionnez une catégorie.")
        if idventilation and idventilation not in idventilations:
            raise ValidationError(prefixe + "données non valides.")
        try:
            montant = decimal.Decimal(str(ligne.get("montant") or "0").replace(",", ".")).quantize(decimal.Decimal("0.01"))
        except decimal.InvalidOperation:
            raise ValidationError(prefixe + "montant non valide.")
        if not montant or abs(montant) >= 10 ** 8:
            raise ValidationError(prefixe + "saisissez un montant.")
        resultat = {"idventilation": idventilation, "analytique_id": analytique, "categorie_id": categorie, "montant": montant}
        if avec_dates:
            try:
                resultat["date_budget"] = datetime.datetime.strptime(str(ligne.get("date_budget") or ""), "%Y-%m-%d").date()
            except ValueError:
                raise ValidationError(prefixe + "saisissez une date de budget.")
        resultats.append(resultat)
    return resultats


def Verifier_total(form=None):
    """ A appeler dans le clean du formulaire : le total de la ventilation doit être égal au montant """
    ventilation, montant = form.cleaned_data.get("ventilation"), form.cleaned_data.get("montant")
    if ventilation is not None and montant:
        ecart = montant - sum([ligne["montant"] for ligne in ventilation])
        if ecart:
            form.add_error("ventilation", "La ventilation ne correspond pas au montant : il reste %s à ventiler." % utils_compta.Formate(ecart))


def Enregistrer(objets=None, ventilations=[], request=None, **parent):
    """ Enregistre les lignes : objets est le manager du modèle de ventilation, parent l'objet associé (ex : operation=x) """
    conserves = []
    for ligne in ventilations:
        valeurs = {**{cle: valeur for cle, valeur in ligne.items() if cle != "idventilation"}, **parent}
        if ligne["idventilation"]:
            objets.filter(pk=ligne["idventilation"], **parent).update(**valeurs)
            conserves.append(ligne["idventilation"])
        else:
            conserves.append(objets.create(**valeurs).pk)
    objets.filter(**parent).exclude(pk__in=conserves).delete()
    if ventilations and request:
        utils_parametres.Set(nom="analytique", categorie="ventilation_tresorerie", utilisateur=request.user, valeur=ventilations[-1]["analytique_id"])
