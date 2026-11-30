# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Fusionner les inscriptions successives d'un individu à une activité (fiche individuelle) """

import logging
logger = logging.getLogger(__name__)
from django.contrib import messages
from django.http import JsonResponse, HttpResponseRedirect
from django.urls import reverse
from django.views.generic import TemplateView
from core.models import Groupe
from fiche_individu.views.individu_inscriptions import Page
from individus.utils import utils_inscriptions_changer_individu
from individus.utils import utils_inscriptions_fusionner as moteur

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


def Get_fusion(request):
    inscriptions = moteur.Get_inscriptions_individu(request.POST.getlist("ids[]"), request.POST.get("idindividu"), request.POST.get("idfamille"), request)
    return moteur.Fusion(inscriptions, request.POST.get("idgroupe"))


@Verifier_permission
def Analyser(request):
    return JsonResponse(Get_fusion(request).Analyser())


@Verifier_permission
def Appliquer(request):
    fusion = Get_fusion(request)
    resultats, erreurs = moteur.Fusionner([fusion], supprimer_fermees=request.POST.get("supprimer_fermees") == "true", recalculer=request.POST.get("recalculer") == "true", request=request)
    resultat = resultats[0]
    messages.add_message(request, messages.SUCCESS, "%d inscriptions fusionnées dans le groupe %s : %d consommation(s) rattachée(s)%s." % (
        resultat["nbre_inscriptions"], fusion.groupe.nom, resultat["nbre_conso"],
        ", %d supprimée(s) sur des dates fermées" % resultat["nbre_supprimees"] if resultat["nbre_supprimees"] else ""))
    for erreur in erreurs:
        messages.add_message(request, messages.WARNING, erreur["message"])
    return JsonResponse({"url": reverse("individu_inscriptions_liste", kwargs={"idfamille": fusion.conservee.famille_id, "idindividu": fusion.conservee.individu_id})})


class Fusionner(Page, TemplateView):
    template_name = "fiche_individu/individu_inscriptions_fusionner.html"
    verbe_action = "Modifier"

    def dispatch(self, request, *args, **kwargs):
        url_liste = reverse("individu_inscriptions_liste", kwargs={"idfamille": kwargs.get("idfamille"), "idindividu": kwargs.get("idindividu")})
        try:
            inscription = utils_inscriptions_changer_individu.Get_inscription(kwargs.get("pk"), kwargs.get("idindividu"), kwargs.get("idfamille"), request) if request.user.is_authenticated else None
        except moteur.Erreur as err:
            messages.add_message(request, messages.ERROR, str(err))
            return HttpResponseRedirect(url_liste)
        self.inscription, self.chaine = inscription, moteur.Get_chaine(inscription) if inscription else None
        if inscription and not self.chaine:
            messages.add_message(request, messages.ERROR, "Cette inscription n'a pas d'inscription successive à fusionner")
            return HttpResponseRedirect(url_liste)
        return super(Fusionner, self).dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super(Fusionner, self).get_context_data(**kwargs)
        inscription = self.inscription
        context["box_titre"] = "Fusionner des inscriptions"
        context["box_conclusion"] = True
        context["inscription"] = inscription
        context["chaine"] = moteur.Decrire_chaine(self.chaine)
        context["groupes"] = Groupe.objects.filter(activite=inscription.activite).order_by("ordre", "nom")
        context["groupe_propose"] = self.chaine[0].groupe_id
        context["url_liste"] = reverse("individu_inscriptions_liste", kwargs={"idfamille": inscription.famille_id, "idindividu": inscription.individu_id})
        return context
