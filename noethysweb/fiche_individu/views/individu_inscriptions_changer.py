# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Changer de groupe ou de catégorie de tarif une inscription à partir d'une date (fiche individuelle) """

import logging
logger = logging.getLogger(__name__)
from django.contrib import messages
from django.http import JsonResponse, HttpResponseRedirect
from django.urls import reverse
from django.views.generic import TemplateView
from core.utils import utils_dates
from fiche_individu.views.individu_inscriptions import Page
from individus.utils import utils_inscriptions_changer_individu as moteur

PERMISSION = "core.individu_inscriptions_modifier"


def Verifier_permission(fonction):
    def _fonction(request, *args, **kwargs):
        if not request.user.has_perm(PERMISSION):
            return JsonResponse({"erreur": "Vous n'avez pas la permission de modifier les inscriptions"}, status=401)
        try:
            return fonction(request, *args, **kwargs)
        except moteur.Erreur as err:
            return JsonResponse({"erreur": str(err)}, status=401)
    return _fonction


def Get_changement(request):
    inscription = moteur.Get_inscription(request.POST.get("idinscription"), request.POST.get("idindividu"), request.POST.get("idfamille"), request)
    return moteur.Changement(inscription, request.POST.get("mode"), request.POST.get("date_application"), request.POST.get("valeur"))


@Verifier_permission
def Analyser(request):
    return JsonResponse(Get_changement(request).Analyser())


@Verifier_permission
def Appliquer(request):
    changement = Get_changement(request)
    resultat = changement.Appliquer(supprimer_fermees=request.POST.get("supprimer_fermees") == "true", recalculer=request.POST.get("recalculer") == "true", request=request)
    for erreur in resultat["erreurs"]:
        messages.add_message(request, messages.WARNING, erreur["message"])
    resultat["url"] = reverse("individu_inscriptions_liste", kwargs={"idfamille": changement.inscription.famille_id, "idindividu": changement.inscription.individu_id})
    return JsonResponse(resultat)


def Annuler(request, idfamille=None, idindividu=None):
    """ Annulation du dernier changement (formulaire du bandeau de la liste des inscriptions) """
    url = reverse("individu_inscriptions_liste", kwargs={"idfamille": idfamille, "idindividu": idindividu})
    if request.method != "POST" or not request.user.is_authenticated or not request.user.has_perm(PERMISSION):
        return HttpResponseRedirect(url)
    try:
        resultat = moteur.Annuler(request, idindividu, idfamille)
        messages.add_message(request, messages.SUCCESS, "Changement annulé : l'inscription d'origine a été rouverte et %d consommation(s) y ont été remises%s." % (
            resultat["nbre_conso"], " (les consommations supprimées ne sont pas restaurées)" if resultat["nbre_supprimees"] else ""))
        for erreur in resultat["erreurs"]:
            messages.add_message(request, messages.WARNING, erreur["message"])
    except moteur.Erreur as err:
        messages.add_message(request, messages.ERROR, str(err))
    return HttpResponseRedirect(url)


class Changer(Page, TemplateView):
    template_name = "fiche_individu/individu_inscriptions_changer.html"
    verbe_action = "Modifier"

    def dispatch(self, request, *args, **kwargs):
        try:
            self.inscription = moteur.Get_inscription(kwargs.get("pk"), kwargs.get("idindividu"), kwargs.get("idfamille"), request) if request.user.is_authenticated else None
            moteur.Get_mode(kwargs.get("mode"))
        except moteur.Erreur as err:
            messages.add_message(request, messages.ERROR, str(err))
            return HttpResponseRedirect(reverse("individu_inscriptions_liste", kwargs={"idfamille": kwargs.get("idfamille"), "idindividu": kwargs.get("idindividu")}))
        return super(Changer, self).dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super(Changer, self).get_context_data(**kwargs)
        mode = self.kwargs["mode"]
        infos_mode = moteur.MODES[mode]
        inscription = self.inscription
        context["box_titre"] = infos_mode["titre"]
        context["box_conclusion"] = True
        context["mode"] = mode
        context["infos_mode"] = infos_mode
        context["inscription"] = inscription
        context["choix"] = moteur.Get_choix(inscription, mode)
        context["date_proposee"] = str(moteur.Get_date_proposee(inscription))
        context["date_min"] = str(inscription.date_debut + moteur.datetime.timedelta(days=1))
        context["date_max"] = str(inscription.date_fin) if inscription.date_fin else ""
        context["date_debut_fr"] = utils_dates.ConvertDateToFR(inscription.date_debut)
        context["date_fin_fr"] = utils_dates.ConvertDateToFR(inscription.date_fin) if inscription.date_fin else ""
        context["url_liste"] = reverse("individu_inscriptions_liste", kwargs={"idfamille": inscription.famille_id, "idindividu": inscription.individu_id})
        return context
