# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from copy import deepcopy
from django.urls import reverse_lazy, reverse
from django.views.generic import TemplateView
from core.views.mydatatableview import MyDatatable, columns, helpers
from core.views import crud
from core.models import Article
from parametrage.forms.articles import Formulaire


class Page(crud.Page):
    model = Article
    url_liste = "articles_liste"
    url_ajouter = "articles_ajouter"
    url_modifier = "articles_modifier"
    url_supprimer = "articles_supprimer"
    url_dupliquer = "articles_dupliquer"
    description_liste = "Les articles sont les actualités publiées sur la page d'accueil du portail famille : ouverture des inscriptions, programme des vacances, informations pratiques... Vous pouvez définir leur période de publication et leur associer une image, un document à télécharger, un album photos ou un formulaire."
    description_saisie = "Saisissez le titre et le texte de l'article, choisissez si besoin une image et sa période de publication puis cliquez sur le bouton Enregistrer."
    objet_singulier = "un article"
    objet_pluriel = "des articles"
    boutons_liste = [
        {"label": "Ajouter", "classe": "btn btn-success", "href": reverse_lazy(url_ajouter), "icone": "fa fa-plus"},
    ]


class Liste(Page, crud.Liste):
    model = Article

    def get_queryset(self):
        return Article.objects.filter(self.Get_filtres("Q"), self.Get_condition_structure())

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)
        context['impression_introduction'] = ""
        context['impression_conclusion'] = ""
        context['afficher_menu_brothers'] = True
        return context

    class datatable_class(MyDatatable):
        filtres = ["idarticle", "titre", "date_debut", "date_fin"]
        apercu = columns.TextColumn("Aperçu", sources=None, processor='Get_apercu')
        actions = columns.TextColumn("Actions", sources=None, processor='Get_actions_speciales')
        statut = columns.TextColumn("Statut", sources=["statut"], processor='Get_statut')

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ["idarticle", "titre", "date_debut", "date_fin", "statut", "apercu", "actions"]
            ordering = ["date_debut"]
            processors = {
                "date_debut": helpers.format_date("%d/%m/%Y %H:%M"),
                "date_fin": helpers.format_date("%d/%m/%Y %H:%M"),
                "statut": "Get_statut",
            }

        def Get_statut(self, instance, *args, **kwargs):
            if instance.statut == "publie":
                return "<small class='badge text-bg-success'>Publié</small>"
            else:
                return "<small class='badge text-bg-danger'>Non publié</small>"

        def Get_apercu(self, instance, *args, **kwargs):
            html = [self.Create_bouton(url=reverse("articles_apercu", args=[instance.pk]), title="Aperçu", icone="fa-search")]
            return self.Create_boutons_actions(html)

        def Get_actions_speciales(self, instance, *args, **kwargs):
            """ Inclut la duplication dans les boutons d'actions """
            html = [
                self.Create_bouton_modifier(url=reverse(kwargs["view"].url_modifier, args=[instance.pk])),
                self.Create_bouton_supprimer(url=reverse(kwargs["view"].url_supprimer, args=[instance.pk])),
                self.Create_bouton_dupliquer(url=reverse(kwargs["view"].url_dupliquer, args=[instance.pk])),
            ]
            return self.Create_boutons_actions(html)


class Ajouter(Page, crud.Ajouter):
    form_class = Formulaire

class Modifier(Page, crud.Modifier):
    form_class = Formulaire

class Supprimer(Page, crud.Supprimer):
    pass

class Dupliquer(Page, crud.Dupliquer):
    def post(self, request, **kwargs):
        # Récupération de l'objet à dupliquer
        article = self.model.objects.get(pk=kwargs.get("pk", None))

        # Duplication de l'objet Activite
        nouvel_article = deepcopy(article)
        nouvel_article.pk = None
        nouvel_article.titre = "Copie de %s" % article.titre
        nouvel_article.save()
        nouvel_article.activites.set(article.activites.all())
        nouvel_article.groupes.set(article.groupes.all())

        # Redirection
        url = reverse(self.url_modifier, args=[nouvel_article.pk,]) if "dupliquer_ouvrir" in request.POST else None
        return self.Redirection(url=url)

class Apercu(Page, TemplateView):
    template_name = "parametrage/apercu_article.html"

    def get_context_data(self, **kwargs):
        context = super(Apercu, self).get_context_data(**kwargs)
        context["box_titre"] = "Aperçu de l'article"
        context["article"] = Article.objects.get(pk=self.kwargs.get("pk", None))
        return context
