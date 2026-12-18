# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Requêtes AJAX du widget Locations de la page d'accueil """

from django.http import JsonResponse
from django.template.loader import render_to_string
from locations.utils import utils_accueil
from locations.views.planning_locations import Verifie_permission


@Verifie_permission
def Get_contenu(request):
    """ Contenu des deux onglets pour la date demandée """
    if request.POST.get("signaler") in ("0", "1"):
        utils_accueil.Set_signaler_prestations(request.user, request.POST["signaler"] == "1")
    journee = utils_accueil.Get_journee(date=utils_accueil.Lire_date(request.POST.get("date")), utilisateur=request.user)
    a_traiter = utils_accueil.Get_a_traiter(utilisateur=request.user)
    return JsonResponse({
        "journee": render_to_string("locations/accueil/journee.html", {"journee": journee}, request=request),
        "a_traiter": render_to_string("locations/accueil/a_traiter.html", {"a_traiter": a_traiter}, request=request),
        "total": a_traiter["total"],
    })
