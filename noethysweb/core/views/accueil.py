# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging, json, importlib
logger = logging.getLogger(__name__)
from django.views.generic import TemplateView
from django.conf import settings
from core.views.base import CustomView
from core.views import choix_interface
from outils.utils import utils_update
from core.utils import utils_accueil


class Accueil(CustomView, TemplateView):
    template_name = "core/accueil/accueil.html"
    menu_code = "accueil"

    def get_context_data(self, **kwargs):
        context = super(Accueil, self).get_context_data(**kwargs)
        context['page_titre'] = "Accueil"

        # Technique
        context['mode_demo'] = settings.MODE_DEMO
        # Nouvelle version : encart affiché uniquement aux utilisateurs autorisés à lancer la mise à jour
        context['alerte_update'] = None
        if self.request.user.has_perm("core.update"):
            context['alerte_update'] = utils_update.Get_alerte_accueil(request=self.request)

        # Fenêtre « Choisissez votre interface » (une seule fois par utilisateur)
        context['choix_interface'] = choix_interface.Get_contexte(request=self.request, options_interface=context["options_interface"])

        # Configuration accueil
        context['configuration_accueil'] = utils_accueil.Get_configuration_accueil(utilisateur=self.request.user, options_interface=context["options_interface"])
        liste_widgets = []
        for ligne in context['configuration_accueil']:
            for colonne in ligne:
                for item in colonne[1:]:
                    liste_widgets.append(item)

        # Importation des widgets
        for nom_widget in liste_widgets:
            try:
                module = importlib.import_module("core.views.accueil_widgets.%s" % nom_widget)
                widget = module.Widget(request=self.request, context=context)
                widget.init_context_data()
            except:
                pass

        return context
