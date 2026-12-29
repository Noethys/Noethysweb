# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Prévisions d'un budget : lignes par catégorie et réalisé de l'année précédente """

import json, decimal, datetime
from dateutil.relativedelta import relativedelta
from django.core.exceptions import ValidationError
from core.models import ComptaCategorie, ComptaCategorieBudget
from comptabilite.utils import utils_calcul_recettes, utils_compta, utils_editions, utils_recettes


def Get_categories(utilisateur=None, budget=None):
    """ Catégories accessibles à l'utilisateur et catégories déjà utilisées dans le budget """
    categories = utils_compta.Get_categories(utilisateur)
    if budget and budget.pk:
        categories = (categories | ComptaCategorie.objects.filter(pk__in=ComptaCategorieBudget.objects.filter(budget=budget).values("categorie_id"))).distinct()
    return categories.order_by("nom")


def Get_montants(budget=None):
    """ {idcategorie: montant prévu}, par nom de catégorie. Les lignes d'une même catégorie sont regroupées """
    montants = {}
    for idcategorie, montant in ComptaCategorieBudget.objects.filter(budget=budget).order_by("categorie__nom", "pk").values_list("categorie_id", "montant"):
        montants[idcategorie] = montants.get(idcategorie, decimal.Decimal(0)) + montant
    return montants


def Get_lignes(budget=None):
    """ Lignes transmises au navigateur. Les lignes d'une même catégorie sont regroupées """
    lignes = [{"categorie": idcategorie, "montant": str(montant), "source": "operations", "parametres": None} for idcategorie, montant in Get_montants(budget).items()]
    sources = {}
    for ligne in ComptaCategorieBudget.objects.filter(budget=budget).exclude(source="operations").order_by("pk"):
        sources.setdefault(ligne.categorie_id, ligne)
    for ligne in lignes:
        if ligne["categorie"] in sources:
            ligne["source"] = sources[ligne["categorie"]].source
            if ligne["source"] == "calcul":
                ligne["parametres"] = utils_calcul_recettes.Lire(sources[ligne["categorie"]].parametres)
                ligne["resume"] = utils_calcul_recettes.Get_resume(ligne["parametres"])
    return lignes


def Get_periode_precedente(date_debut=None, date_fin=None):
    """ Même période un an plus tôt """
    lendemain = date_fin + datetime.timedelta(days=1)
    if lendemain.day == 1:
        # Fin de mois : le 28 février 2029 correspond au 29 février 2028
        return date_debut - relativedelta(years=1), lendemain - relativedelta(years=1) - datetime.timedelta(days=1)
    return date_debut - relativedelta(years=1), date_fin - relativedelta(years=1)


def Get_realise_precedent(utilisateur=None, date_debut=None, date_fin=None, analytiques=[]):
    """ Réalisé de la même période un an plus tôt, arrêté à la date du jour, avec les opérations budgétaires.
    Mêmes données que la comparaison de l'édition Budget prévisionnel """
    debut, fin = Get_periode_precedente(date_debut, date_fin)
    aujourdhui = datetime.date.today()
    partiel = fin > aujourdhui
    date_arret = min(fin, aujourdhui)

    if (debut.day, debut.month, fin.day, fin.month) == (1, 1, 31, 12) and debut.year == fin.year:
        label = "Réalisé %d" % debut.year
    elif debut.year != fin.year:
        label = "Réalisé %d-%d" % (debut.year, fin.year)
    else:
        label = "Réalisé %s-%s" % (debut.strftime("%d/%m"), fin.strftime("%d/%m/%Y"))
    if partiel:
        label += " au %s" % aujourdhui.strftime("%d/%m" if aujourdhui.year == debut.year == fin.year else "%d/%m/%Y")

    if debut > aujourdhui:
        return None

    def Formater(montants):
        return {idcategorie: str(montant) for idcategorie, montant in montants.items() if montant}

    montants, montants_hors_depots = {}, {}
    if analytiques:
        for resultat, avec_depots in ((montants, True), (montants_hors_depots, False)):
            for idcategorie, idanalytique, date, montant in utils_editions.Get_lignes_budget(utilisateur, debut, date_arret, analytiques, avec_depots=avec_depots):
                resultat[idcategorie] = resultat.get(idcategorie, decimal.Decimal(0)) + montant
    # Le navigateur choisit le montant de chaque ligne selon sa source
    return {
        "label": label, "partiel": partiel, "detail": "Du %s au %s" % (debut.strftime("%d/%m/%Y"), fin.strftime("%d/%m/%Y")),
        "montants": Formater(montants), "montants_hors_depots": Formater(montants_hors_depots),
        "familles": {mode: Formater(utils_recettes.Get_totaux_familles(mode, debut, date_arret, analytiques)) for mode, label_mode in utils_recettes.MODES},
    }


def Valider(texte="", categories=None, utilisateur=None, budget=None):
    """ Contrôle les lignes transmises par le navigateur et renvoie {idcategorie: {"montant", "source", "parametres"}} """
    try:
        lignes = json.loads(texte or "[]")
        lignes = [(int(ligne["categorie"] or 0), str(ligne["montant"] or "").strip(), ligne.get("source") or "operations", ligne.get("parametres")) for ligne in lignes]
    except (ValueError, TypeError, KeyError, AttributeError):
        raise ValidationError("Les prévisions ne sont pas valides.")
    dict_categories = {categorie.pk: categorie for categorie in categories}
    resultats = {}
    for idcategorie, texte_montant, source, parametres in lignes:
        if not idcategorie and not texte_montant:
            continue
        if not idcategorie:
            raise ValidationError("Sélectionnez une catégorie pour le montant %s." % texte_montant)
        categorie = dict_categories.get(idcategorie)
        if not categorie:
            raise ValidationError("Une catégorie n'est plus disponible. Sélectionnez-en une autre.")
        if idcategorie in resultats:
            raise ValidationError("La catégorie '%s' est présente plusieurs fois." % categorie.nom)
        try:
            montant = decimal.Decimal("".join(texte_montant.split()).replace(",", ".") or "0").quantize(decimal.Decimal("0.01"))
            valide = abs(montant) < 10 ** 8
        except decimal.InvalidOperation:
            valide = False
        if not valide:
            raise ValidationError("Le montant de la catégorie '%s' n'est pas valide." % categorie.nom)
        # Source : uniquement pour les recettes
        if source not in dict(ComptaCategorieBudget._meta.get_field("source").choices) or categorie.type != "credit":
            source = "operations"
        if source == "calcul":
            try:
                parametres = json.dumps(utils_calcul_recettes.Normaliser(parametres, utilisateur, budget))
            except ValidationError as erreur:
                raise ValidationError("Calcul de la catégorie '%s' : %s" % (categorie.nom, erreur.messages[0]))
        resultats[idcategorie] = {"montant": montant, "source": source, "parametres": parametres if source == "calcul" else None}
    return resultats


def Enregistrer(budget=None, lignes={}):
    """ Enregistre une seule ligne par catégorie """
    existantes = {}
    for ligne in ComptaCategorieBudget.objects.filter(budget=budget).order_by("pk"):
        if ligne.categorie_id not in lignes or ligne.categorie_id in existantes:
            ligne.delete()
        else:
            existantes[ligne.categorie_id] = ligne
    for idcategorie, valeurs in lignes.items():
        ligne = existantes.get(idcategorie)
        if not ligne:
            ComptaCategorieBudget.objects.create(budget=budget, categorie_id=idcategorie, **valeurs)
        elif any(getattr(ligne, champ) != valeur for champ, valeur in valeurs.items()):
            for champ, valeur in valeurs.items():
                setattr(ligne, champ, valeur)
            ligne.save()
