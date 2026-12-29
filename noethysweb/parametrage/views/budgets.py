# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import re
from dateutil.relativedelta import relativedelta
from django.db import transaction
from django.urls import reverse_lazy, reverse
from core.views.mydatatableview import MyDatatable, columns, helpers
from core.views import crud
from core.models import ComptaBudget, ComptaCategorieBudget
from parametrage.forms.budgets import Formulaire, FORMSET_CATEGORIES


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

    def get_context_data(self, **kwargs):
        context = super(Page, self).get_context_data(**kwargs)
        if hasattr(self, "object"):
            form_kwargs={"request": self.request}
            context["formset_categories"] = FORMSET_CATEGORIES(self.request.POST, instance=self.object, form_kwargs={"request": self.request}) if self.request.POST else FORMSET_CATEGORIES(instance=self.object, form_kwargs={"request": self.request})
        return context

    def form_valid(self, form):
        if getattr(self, "verbe_action", None) == "Supprimer":
            return super().form_valid(form)

        formset_categories = FORMSET_CATEGORIES(self.request.POST, instance=self.object, form_kwargs={"request": self.request})
        if not formset_categories.is_valid():
            return self.render_to_response(self.get_context_data(form=form))

        # Sauvegarde
        self.object = form.save()

        # Sauvegarde des catégories
        if formset_categories.is_valid():
            for formline in formset_categories.forms:
                if formline.cleaned_data.get('DELETE') and form.instance.pk and formline.instance.pk:
                    formline.instance.delete()
                if formline.cleaned_data and not formline.cleaned_data.get('DELETE'):
                    instance = formline.save(commit=False)
                    instance.budget = self.object
                    instance.save()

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
                categorie.pk, categorie.budget = None, budget
                categorie.save()

        return self.Redirection(url=reverse(self.url_modifier, args=[budget.pk]) if "dupliquer_ouvrir" in request.POST else None)
