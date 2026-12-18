# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging
logger = logging.getLogger(__name__)
from core.views import accueil_widget
from collaborateurs.utils.utils_accueil import Selecteur_date
from locations.utils import utils_accueil, utils_planning_locations


class Widget(accueil_widget.Widget):
    code = "locations"
    label = "Locations"

    def init_context_data(self):
        # Le widget n'est pas affiché si l'utilisateur n'a pas accès au planning des locations
        if not self.request.user.has_perm(utils_planning_locations.PERMISSION):
            return
        self.context["accueil_locations_journee"] = utils_accueil.Get_journee(utilisateur=self.request.user)
        self.context["accueil_locations_a_traiter"] = utils_accueil.Get_a_traiter(utilisateur=self.request.user)
        self.context["accueil_locations_selecteur"] = Selecteur_date(context=self.context, code_widget=self.code, id_champ="accueil_locations_date")
