# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, logging
logger = logging.getLogger(__name__)
from django.conf import settings
from django.contrib import messages
from django.http import JsonResponse, HttpResponseForbidden, HttpResponseNotAllowed
from django.urls import reverse
from django.views.generic import TemplateView
from core.views.base import CustomView
from core.models import Historique, Utilisateur
from core.utils import utils_mdp_impose


def secure_superutilisateur(function):
    """ Réservé aux superutilisateurs, en POST uniquement """
    def _function(request, *args, **kwargs):
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        if not request.user.is_superuser or settings.MODE_DEMO:
            return HttpResponseForbidden()
        return function(request, *args, **kwargs)
    return _function


def Get_comptes_post(request):
    """ Comptes correspondant aux catégories cochées """
    try:
        categories = [code for code in json.loads(request.POST.get("categories", "[]")) if code in dict((c[0], c) for c in utils_mdp_impose.CATEGORIES)]
    except ValueError:
        categories = []
    if not categories:
        return None, "Veuillez cocher au moins une catégorie de comptes"
    pks = set()
    for categorie in categories:
        pks.update(utils_mdp_impose.Get_comptes(categorie).values_list("pk", flat=True))
    comptes = Utilisateur.objects.filter(pk__in=pks)
    if request.POST.get("exclure_moi") == "true":
        comptes = comptes.exclude(pk=request.user.pk)
    return comptes, None


@secure_superutilisateur
def Imposer(request):
    comptes, erreur = Get_comptes_post(request)
    if erreur:
        return JsonResponse({"erreur": erreur}, status=401)
    invalider = request.POST.get("invalider") == "true"
    if invalider:
        # On ne peut pas invalider son propre mot de passe (perte d'accès immédiate)
        comptes = comptes.exclude(pk=request.user.pk)
    nbre = utils_mdp_impose.Imposer(comptes=comptes, utilisateur=request.user, invalider=invalider)
    if invalider:
        messages.add_message(request, messages.SUCCESS, "Le mot de passe de %d comptes a été invalidé. Les sessions ouvertes ont été fermées." % nbre)
    else:
        messages.add_message(request, messages.SUCCESS, "Le changement de mot de passe a été imposé à %d comptes" % nbre)
    return JsonResponse({"url": reverse("mdp_impose")})


@secure_superutilisateur
def Lever(request):
    comptes, erreur = Get_comptes_post(request)
    if erreur:
        return JsonResponse({"erreur": erreur}, status=401)
    nbre = utils_mdp_impose.Lever(comptes=comptes, utilisateur=request.user)
    messages.add_message(request, messages.SUCCESS, "L'obligation de changement de mot de passe a été levée pour %d comptes" % nbre)
    return JsonResponse({"url": reverse("mdp_impose")})


class View(CustomView, TemplateView):
    template_name = "outils/mdp_impose.html"
    menu_code = "mdp_impose"
    compatible_demo = False

    def test_func_page(self):
        return self.request.user.is_superuser

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context["page_titre"] = "Changement de mot de passe imposé"
        context["box_titre"] = "Changement de mot de passe imposé"
        stats = utils_mdp_impose.Get_stats()
        for stat in stats:
            stat["pourcentage"] = int(round(100.0 * stat["nbre_en_attente"] / stat["nbre_comptes"])) if stat["nbre_comptes"] else 0
        context["stats"] = stats
        context["dernieres_actions"] = Historique.objects.filter(titre__startswith="Mot de passe :").select_related("utilisateur").order_by("-horodatage")[:5]
        return context
