# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime, logging
logger = logging.getLogger(__name__)
from django.http import JsonResponse, HttpResponseRedirect
from django.urls import reverse
from django.views.generic import TemplateView
from core.views.base import CustomView
from individus.forms.inscriptions_changer_groupe import Formulaire_activite
from individus.utils import utils_inscriptions_changer_groupe as moteur

PERMISSION = "core.inscriptions_changer_groupe"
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
def Get_infos_activite(request):
    """ Groupes de l'activité et nombre d'inscriptions à la date d'application """
    activite = moteur.Get_activite(request.POST.get("idactivite"), request)
    date = moteur.Get_date(request.POST.get("date_application")) or datetime.date.today()
    return JsonResponse({"activite": moteur.Get_infos_activite(activite, date)})


@Verifier_permission
def Get_apercu(request):
    """ Inscriptions des groupes d'origine avec les contrôles """
    return JsonResponse(moteur.Get_apercu(request.POST.get("parametres"), request))


@Verifier_permission
def Appliquer(request):
    resultat = moteur.Appliquer(request.POST.get("parametres"), request.POST.get("lignes"), request)
    logger.debug("Changer de groupe par lot : %d inscriptions modifiées en %s s." % (resultat["nbre"], resultat["duree"]))
    return JsonResponse(resultat)


@Verifier_permission
def Annuler(request):
    return JsonResponse(moteur.Annuler_lot(request))


# ---------------------------------------- Vues ----------------------------------------

class View(CustomView, TemplateView):
    menu_code = "inscriptions_changer_groupe"
    template_name = "individus/inscriptions_changer_groupe.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context["page_titre"] = moteur.LIBELLE_FONCTION
        idactivite = moteur.Get_entier(self.request.GET.get("activite"))
        context["form_activite"] = Formulaire_activite(request=self.request, initial={"activite": idactivite} if idactivite else {})
        context["date_jour"] = str(datetime.date.today())
        lot = self.request.session.get(moteur.CLE_SESSION)
        context["lot_precedent"] = bool(lot and lot.get("lignes"))
        return context


def Ancienne_liste(request, idactivite=None):
    """ Compatibilité avec l'ancienne adresse de la liste des inscriptions """
    return HttpResponseRedirect("%s?activite=%d" % (reverse("inscriptions_changer_groupe"), idactivite))
