# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json
from django.utils.safestring import mark_safe
from core.utils import utils_parametres
from consommations.views import pointeuse
from consommations.forms.pointeuse_compacte_options import Formulaire as form_options_compacte

# Options propres à la pointeuse compacte (mémorisées avec les options de la pointeuse, par utilisateur)
OPTIONS_DEFAUT_COMPACTE = {"pointage_horaires": "arrivee_depart", "afficher_photos": "oui"}


class View(pointeuse.View):
    """ Pointeuse compacte : affichage en liste adapté aux smartphones et tablettes.
    Le moteur reste celui de la pointeuse classique (mode de grille "pointeuse") : mêmes contrôles,
    même facturation et même enregistrement immédiat. Seul l'affichage change. """
    menu_code = "pointeuse_compacte"
    template_name = "consommations/pointeuse_compacte.html"

    def Get_data_grille(self, kwargs={}):
        data = super(View, self).Get_data_grille(kwargs=kwargs)
        if self.request.POST:
            # Les options envoyées par le formulaire sont déjà enregistrées par le gestionnaire
            for nom, valeur in OPTIONS_DEFAUT_COMPACTE.items():
                if not data["options"].get(nom):
                    data["options"][nom] = valeur
        else:
            data["options"].update(utils_parametres.Get_categorie(categorie="gestionnaire_%s" % self.mode_grille, utilisateur=self.request.user, parametres=OPTIONS_DEFAUT_COMPACTE))
        data["options_json"] = mark_safe(json.dumps(data["options"]))
        return data

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context['page_titre'] = "Pointeuse compacte"
        context['form_options'] = form_options_compacte(initial=context["data"]["options"])
        context['tri_prenom'] = context["data"]["options"].get("tri", "nom") == "prenom"
        context['afficher_photos'] = context["data"]["options"].get("afficher_photos", "oui") == "oui"
        context['pc_date_url'] = context["data"]["date_min"].strftime("%Y-%m-%d")
        return context
