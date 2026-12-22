# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.urls import reverse_lazy, reverse
from django.db.models import Count, Q
from core.views.mydatatableview import MyDatatable, columns, helpers
from core.views import crud
from core.models import ModeleTableauBord
from parametrage.forms.modeles_tableau_bord import Formulaire


class Page(crud.Page):
    model = ModeleTableauBord
    url_liste = "modeles_tableau_bord_liste"
    url_ajouter = "modeles_tableau_bord_ajouter"
    url_modifier = "modeles_tableau_bord_modifier"
    url_supprimer = "modeles_tableau_bord_supprimer"
    url_dupliquer = "modeles_tableau_bord_dupliquer"
    description_liste = "Les modèles de tableau de bord permettent de proposer des dispositions de widgets prêtes à l'emploi. Ils peuvent être sélectionnés par les utilisateurs depuis la page Configurer le tableau de bord ou attribués à un utilisateur ou à un groupe d'utilisateurs depuis l'administration."
    description_saisie = "Saisissez le nom du modèle, puis ajoutez des lignes et faîtes glisser les widgets vers les emplacements de votre choix."
    objet_singulier = "un modèle de tableau de bord"
    objet_pluriel = "des modèles de tableau de bord"
    boutons_liste = [
        {"label": "Ajouter", "classe": "btn btn-success", "href": reverse_lazy(url_ajouter), "icone": "fa fa-plus"},
    ]

    def Get_condition_structure(self):
        """ Modèles associés aux structures de l'utilisateur ou à toutes les structures """
        return Q(structure__in=self.request.user.structures.all()) | Q(structure__isnull=True)


class Liste(Page, crud.Liste):
    model = ModeleTableauBord

    def get_queryset(self):
        return ModeleTableauBord.objects.select_related("structure").prefetch_related("groupes").annotate(nbre_utilisateurs=Count("utilisateur_modele_tableau_bord", distinct=True)).filter(self.Get_filtres("Q"), self.Get_condition_structure())

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)
        context['impression_introduction'] = ""
        context['impression_conclusion'] = ""
        context['afficher_menu_brothers'] = True
        return context

    class datatable_class(MyDatatable):
        filtres = ["idmodele", "nom"]
        structure = columns.TextColumn("Structure", sources=["structure__nom"])
        widgets = columns.TextColumn("Widgets", sources=None, processor="Get_widgets")
        attribution = columns.TextColumn("Attribué à", sources=None, processor="Get_attribution")
        actions = columns.TextColumn("Actions", sources=None, processor="Get_actions_speciales")

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ["idmodele", "nom", "structure", "widgets", "attribution"]
            ordering = ["nom"]

        def Get_widgets(self, instance, *args, **kwargs):
            return str(instance.Get_nbre_widgets())

        def Get_attribution(self, instance, *args, **kwargs):
            textes = ["Groupe '%s'" % groupe.name for groupe in instance.groupes.all()]
            if instance.nbre_utilisateurs:
                textes.append("%d utilisateur%s" % (instance.nbre_utilisateurs, "s" if instance.nbre_utilisateurs > 1 else ""))
            return self.Echapper(", ".join(textes))

        def Get_actions_speciales(self, instance, *args, **kwargs):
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

    def get_queryset(self):
        return ModeleTableauBord.objects.filter(self.Get_condition_structure())


class Supprimer(Page, crud.Supprimer):
    def get_queryset(self):
        return ModeleTableauBord.objects.filter(self.Get_condition_structure())


class Dupliquer(Page, crud.Dupliquer):
    def post(self, request, **kwargs):
        modele = ModeleTableauBord.objects.filter(self.Get_condition_structure()).get(pk=kwargs.get("pk", None))

        # Duplication (sans les attributions)
        nouveau_modele = ModeleTableauBord.objects.create(nom="Copie de %s" % modele.nom, structure=modele.structure, configuration=modele.configuration)

        # Redirection vers l'objet dupliqué
        url = reverse(self.url_modifier, args=[nouveau_modele.pk]) if "dupliquer_ouvrir" in request.POST else None
        return self.Redirection(url=url)
