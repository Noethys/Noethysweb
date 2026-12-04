# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging, json
logger = logging.getLogger(__name__)
from django.urls import reverse_lazy
from django.views.generic import TemplateView
from django.http import HttpResponseRedirect
from django.utils.safestring import mark_safe
from django.contrib import messages
from django.conf import settings
from core.views.base import CustomView
from core.models import ModeleTableauBord
from core.utils import utils_accueil, utils_historique


class View(CustomView, TemplateView):
    menu_code = "accueil"
    template_name = "core/accueil/accueil_configuration.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context['page_titre'] = "Tableau de bord"
        context['box_titre'] = "Configuration du tableau de bord"
        context['box_introduction'] = "Ajoutez des lignes et faîtes glisser les widgets vers les emplacements de votre choix ou partez d'un modèle existant."

        # Editeur de disposition
        context['colonnes_disponibles'] = utils_accueil.COLONNES_DISPONIBLES
        context['items_disponibles'] = utils_accueil.Get_widgets_disponibles()
        context['config_defaut'] = mark_safe(json.dumps(settings.CONFIG_ACCUEIL_DEFAUT))
        configuration = utils_accueil.Get_configuration_accueil(utilisateur=self.request.user, options_interface=context["options_interface"])
        context['config_actuelle'] = mark_safe(json.dumps(configuration))

        # Modèles
        modeles_possibles = list(self.request.user.Get_modeles_tableau_bord_possibles())
        modele_attribue = self.request.user.Get_modele_tableau_bord()
        if modele_attribue and modele_attribue not in modeles_possibles:
            modeles_possibles.insert(0, modele_attribue)
        context['modeles_possibles'] = modeles_possibles
        context['modele_attribue'] = modele_attribue
        context['personnalisee'] = utils_accueil.Is_personnalisee(context["options_interface"])
        context['configurations_modeles'] = mark_safe(json.dumps({str(modele.pk): modele.Get_configuration() for modele in modeles_possibles}))

        # Création d'un modèle depuis cette page
        context['peut_creer_modele'] = self.request.user.has_perm("core.modeles_tableau_bord_liste")
        context['structures_possibles'] = self.request.user.structures.all().order_by("nom")
        return context

    def post(self, request, **kwargs):
        action = request.POST.get("action", "enregistrer")

        # Revenir au modèle attribué
        if action == "revenir_modele":
            utils_accueil.Set_configuration_utilisateur(utilisateur=request.user, configuration=None)
            messages.add_message(request, messages.SUCCESS, "Le modèle attribué est de nouveau utilisé")
            return HttpResponseRedirect(reverse_lazy("accueil"))

        configuration = utils_accueil.Valider_configuration(request.POST.get("resultats", ""))
        if configuration is None:
            messages.add_message(request, messages.ERROR, "La disposition n'est pas valide")
            return HttpResponseRedirect(reverse_lazy("accueil_configuration"))

        # Enregistrer comme modèle
        if action == "creer_modele":
            if not request.user.has_perm("core.modeles_tableau_bord_liste"):
                messages.add_message(request, messages.ERROR, "Vous n'avez pas l'autorisation de créer un modèle")
                return HttpResponseRedirect(reverse_lazy("accueil_configuration"))
            nom = request.POST.get("nom_modele", "").strip()[:250]
            if not nom:
                messages.add_message(request, messages.ERROR, "Vous devez saisir un nom de modèle")
                return HttpResponseRedirect(reverse_lazy("accueil_configuration"))
            structure = request.user.structures.filter(pk=request.POST.get("structure_modele") or 0).first()
            modele = ModeleTableauBord.objects.create(nom=nom, structure=structure, configuration=json.dumps(configuration))
            utils_historique.Ajouter(titre="Ajouter un modèle de tableau de bord", detail=modele.nom, utilisateur=request.user,
                                     objet="Modèle de tableau de bord", idobjet=modele.pk, classe="ModeleTableauBord")
            messages.add_message(request, messages.SUCCESS, "Le modèle '%s' a été créé" % modele.nom)
            return HttpResponseRedirect(reverse_lazy("accueil_configuration"))

        # Enregistrer la disposition personnalisée
        utils_accueil.Set_configuration_utilisateur(utilisateur=request.user, configuration=configuration)
        return HttpResponseRedirect(reverse_lazy("accueil"))
