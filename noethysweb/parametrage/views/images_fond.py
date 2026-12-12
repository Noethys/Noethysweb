# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.urls import reverse_lazy
from core.views.mydatatableview import MyDatatable, columns, helpers
from core.views import crud
from core.models import ImageFond
from core.utils import utils_page_connexion
from parametrage.forms.images_fond import Formulaire


class Page(crud.Page):
    model = ImageFond
    url_liste = "images_fond_liste"
    url_ajouter = "images_fond_ajouter"
    url_modifier = "images_fond_modifier"
    url_supprimer = "images_fond_supprimer"
    description_liste = "Les images de fond peuvent être affichées en arrière-plan de la page de connexion de l'espace professionnels et du portail famille. L'image utilisée se choisit depuis le menu Paramétrage > Connexion > Page de connexion."
    description_saisie = "Saisissez un titre et sélectionnez l'image puis cliquez sur le bouton Enregistrer. Privilégiez une image de grande taille et peu chargée, pour que le formulaire de connexion reste lisible."
    objet_singulier = "une image de fond"
    objet_pluriel = "des images de fond"
    boutons_liste = [
        {"label": "Ajouter", "classe": "btn btn-success", "href": reverse_lazy(url_ajouter), "icone": "fa fa-plus"},
    ]


class Liste(Page, crud.Liste):
    model = ImageFond

    def get_queryset(self):
        return ImageFond.objects.filter(self.Get_filtres("Q"))

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)
        context['afficher_menu_brothers'] = True
        return context

    class datatable_class(MyDatatable):
        filtres = ["idimage", "titre"]
        actions = columns.TextColumn("Actions", sources=None, processor='Get_actions_standard')
        image = columns.DisplayColumn("Image", sources="image", processor='Get_image')

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ["idimage", "titre", "image"]
            ordering = ["titre"]

        def Get_image(self, instance, **kwargs):
            if instance.image:
                return """<img class='img-fluid img-thumbnail' style='max-height: 80px;' src='%s'>""" % instance.image.url
            return ""


class Ajouter(Page, crud.Ajouter):
    form_class = Formulaire

class Modifier(Page, crud.Modifier):
    form_class = Formulaire

class Supprimer(Page, crud.Supprimer):
    def Check_protections(self, objet=None):
        protections = []
        if utils_page_connexion.Image_utilisee(objet.pk):
            protections.append("Cette image est utilisée comme fond de la page de connexion. Sélectionnez un autre fond dans le menu Paramétrage > Connexion > Page de connexion avant de la supprimer")
        return protections
