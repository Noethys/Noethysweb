# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging
logger = logging.getLogger(__name__)
from core.views import accueil_widget
from core.utils import utils_quotients_manquants


class Widget(accueil_widget.Widget):
    code = "quotients_manquants"
    label = "Quotients manquants"

    def init_context_data(self):
        self.context.update(utils_quotients_manquants.Get_donnees(self.request))
