# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import re, json, datetime
from dateutil.relativedelta import relativedelta
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.urls import reverse_lazy, reverse
from core.views.mydatatableview import MyDatatable, columns, helpers
from core.views import crud
from core.models import ComptaBudget, ComptaCategorieBudget, Unite
from core.utils import utils_structures
from comptabilite.utils import utils_calcul_recettes, utils_compta
from parametrage.forms.budgets import Formulaire
from parametrage.utils import utils_budgets


def Get_realise(request):
    """ Réalisé de l'année précédente, par catégorie """
    try:
        dates = [datetime.datetime.strptime(request.POST.get(champ, ""), "%d/%m/%Y").date() for champ in ("date_debut", "date_fin")]
        analytiques = [int(pk) for pk in request.POST.getlist("analytiques[]")]
        if dates[0] > dates[1]:
            raise ValueError
        # On se limite aux postes analytiques accessibles à l'utilisateur
        analytiques = list(utils_compta.Get_analytiques(request.user).filter(pk__in=analytiques).values_list("pk", flat=True))
        realise = utils_budgets.Get_realise_precedent(request.user, dates[0], dates[1], analytiques) if analytiques else None
    except (ValueError, OverflowError):
        realise = None
    return JsonResponse({"realise": realise})


def Get_montants(request):
    """ Montants prévus d'un autre budget, par catégorie """
    idbudget = int(request.POST.get("idbudget") or 0)
    utils_structures.Verifier(request, ComptaBudget, [idbudget])
    return JsonResponse({"montants": {idcategorie: str(montant) for idcategorie, montant in utils_budgets.Get_montants(idbudget).items()}})


def Get_budget(request):
    """ Budget en cours de modification, ou None pour un nouveau budget """
    idbudget = int(request.POST.get("idbudget") or 0)
    utils_structures.Verifier(request, ComptaBudget, [idbudget])
    return ComptaBudget.objects.filter(pk=idbudget).first()


def Get_unites(request):
    """ Unités de consommation des activités sélectionnées """
    idactivites = [int(pk) for pk in request.POST.getlist("activites[]")]
    activites = utils_calcul_recettes.Get_activites(request.user, Get_budget(request)).filter(pk__in=idactivites)
    unites = Unite.objects.select_related("activite").filter(activite__in=activites).order_by("activite__nom", "activite_id", "ordre")
    return JsonResponse({"unites": [(unite.pk, "%s - %s" % (unite.activite.nom, unite.nom) if len(idactivites) > 1 else unite.nom) for unite in unites]})


def Calculer_recette(request):
    """ Estimation d'une recette sur la période du budget et sur l'année précédente """
    try:
        parametres = utils_calcul_recettes.Normaliser(json.loads(request.POST.get("parametres") or "{}"), request.user, Get_budget(request))
        dates = [datetime.datetime.strptime(request.POST.get(champ, ""), "%d/%m/%Y").date() for champ in ("date_debut", "date_fin")]
    except ValidationError as erreur:
        return JsonResponse({"incomplet": erreur.messages[0]})
    except ValueError:
        return JsonResponse({"incomplet": "Saisissez d'abord les dates de début et de fin du budget."})
    if dates[0] > dates[1]:
        return JsonResponse({"incomplet": "La date de fin du budget doit être postérieure à la date de début."})

    resultats = []
    aujourdhui = datetime.date.today()
    for code, (debut, fin) in (("budget", dates), ("precedent", utils_budgets.Get_periode_precedente(*dates))):
        arret = min(fin, aujourdhui)
        if debut > arret:
            continue
        resultat = {"code": code, "titre": "%s du %s au %s" % ("Estimation" if code == "budget" else "Avec la fréquentation", debut.strftime("%d/%m/%Y"), arret.strftime("%d/%m/%Y"))}
        try:
            montant, detail = utils_calcul_recettes.Calculer_montant(utils_calcul_recettes.Calculer_quantite(parametres, debut, arret), parametres)
            resultat.update({"montant": str(montant), "texte": utils_compta.Formate(montant), "detail": detail})
        except utils_calcul_recettes.Erreur_calcul as erreur:
            resultat["erreur"] = str(erreur)
        resultats.append(resultat)
    return JsonResponse({"resultats": resultats, "resume": utils_calcul_recettes.Get_resume(parametres)})


class Page(crud.Page):
    model = ComptaBudget
    url_liste = "budgets_liste"
    url_ajouter = "budgets_ajouter"
    url_modifier = "budgets_modifier"
    url_supprimer = "budgets_supprimer"
    url_dupliquer = "budgets_dupliquer"
    description_liste = "Les budgets permettent de comparer les dépenses et les recettes prévues avec les opérations réellement enregistrées dans la comptabilité, sur une période donnée et par poste analytique."
    description_saisie = "Saisissez le nom du budget, sa période et les postes analytiques suivis, puis cliquez sur le bouton Enregistrer."
    objet_singulier = "un budget"
    objet_pluriel = "des budgets"
    boutons_liste = [
        {"label": "Ajouter", "classe": "btn btn-success", "href": reverse_lazy(url_ajouter), "icone": "fa fa-plus"},
    ]

    def form_valid(self, form):
        if getattr(self, "verbe_action", None) == "Supprimer":
            return super().form_valid(form)
        with transaction.atomic():
            self.object = form.save()
            utils_budgets.Enregistrer(self.object, form.cleaned_data["previsions"])
            return super().form_valid(form)


class Liste(Page, crud.Liste):
    model = ComptaBudget

    def get_queryset(self):
        return ComptaBudget.objects.filter(self.Get_filtres("Q"), self.Get_condition_structure())

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)
        context['impression_introduction'] = ""
        context['impression_conclusion'] = ""
        context['afficher_menu_brothers'] = True
        return context

    class datatable_class(MyDatatable):
        filtres = ["idbudget", "nom", "observations", "date_debut", "date_fin"]
        actions = columns.TextColumn("Actions", sources=None, processor='Get_actions_speciales')

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ["idbudget", "nom", "date_debut", "date_fin", "observations"]
            ordering = ["nom"]
            processors = {
                "date_debut": helpers.format_date("%d/%m/%Y"),
                "date_fin": helpers.format_date("%d/%m/%Y"),
            }

        def Get_actions_speciales(self, instance, *args, **kwargs):
            view = kwargs["view"]
            return self.Create_boutons_actions([
                self.Create_bouton_modifier(url=reverse(view.url_modifier, args=[instance.pk])),
                self.Create_bouton_dupliquer(url=reverse(view.url_dupliquer, args=[instance.pk])),
                self.Create_bouton_supprimer(url=reverse(view.url_supprimer, args=[instance.pk])),
            ])


class Ajouter(Page, crud.Ajouter):
    form_class = Formulaire


class Modifier(Page, crud.Modifier):
    form_class = Formulaire


class Supprimer(Page, crud.Supprimer):
    pass


class Dupliquer(Page, crud.Dupliquer):
    """ Reconduit un budget sur l'année suivante """
    def post(self, request, **kwargs):
        budget = self.model.objects.get(pk=kwargs["pk"])
        categories, analytiques = list(ComptaCategorieBudget.objects.filter(budget=budget)), list(budget.analytiques.all())

        # Les années présentes dans le nom sont décalées : Budget 2026 devient Budget 2027
        nom = re.sub(r"\b20\d\d\b", lambda annee: str(int(annee.group()) + 1), budget.nom)
        with transaction.atomic():
            budget.pk = None
            budget.nom = nom if nom != budget.nom else ("Copie de %s" % budget.nom)[:200]
            budget.date_debut += relativedelta(years=1)
            budget.date_fin += relativedelta(years=1)
            budget.save()
            budget.analytiques.set(analytiques)
            for categorie in categories:
                categorie.pk, categorie.budget, categorie.calculs = None, budget, None
                categorie.save()

        return self.Redirection(url=reverse(self.url_modifier, args=[budget.pk]) if "dupliquer_ouvrir" in request.POST else None)
