# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging
logger = logging.getLogger(__name__)
from django.http import JsonResponse
from django.views.generic import TemplateView
from core.views.base import CustomView
from individus.forms.inscriptions_changer_groupe import Formulaire_activite
from individus.utils import utils_inscriptions_fusionner as moteur

PERMISSION = "core.inscriptions_fusionner"
ERREUR_PERMISSION = "Vous n'avez pas la permission d'accéder à cette fonctionnalité"


def Verifier_permission(fonction):
    """ Vérifie la permission puis transforme les erreurs du moteur en réponse JSON """
    def _fonction(request, *args, **kwargs):
        if not request.user.has_perm(PERMISSION):
            return JsonResponse({"erreur": ERREUR_PERMISSION}, status=401)
        try:
            return fonction(request, *args, **kwargs)
        except moteur.Erreur as err:
            return JsonResponse({"erreur": str(err)}, status=401)
    return _fonction


# ---------------------------------------- AJAX ----------------------------------------

@Verifier_permission
def Get_liste(request):
    """ Individus de l'activité qui ont des inscriptions successives """
    activite = moteur.Get_activite(request.POST.get("idactivite"), request)
    return JsonResponse(moteur.Get_liste(activite))


@Verifier_permission
def Get_apercu(request):
    """ Contrôles des fusions demandées """
    return JsonResponse(moteur.Get_apercu(request.POST.get("parametres"), request))


@Verifier_permission
def Appliquer(request):
    resultat = moteur.Appliquer_lot(request.POST.get("parametres"), request)
    logger.debug("Fusionner des inscriptions par lot : %d individus traités en %s s." % (resultat["nbre"], resultat["duree"]))
    return JsonResponse(resultat)


# ---------------------------------------- Vue ----------------------------------------

class View(CustomView, TemplateView):
    menu_code = "inscriptions_fusionner"
    template_name = "individus/inscriptions_fusionner.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context["page_titre"] = "Fusionner des inscriptions par lot"
        idactivite = moteur.Get_entier(self.request.GET.get("activite"))
        context["form_activite"] = Formulaire_activite(request=self.request, initial={"activite": idactivite} if idactivite else {})
        return context
