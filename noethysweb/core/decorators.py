# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.urls import reverse_lazy, reverse
from django.http import HttpResponseRedirect, HttpResponseBadRequest, HttpResponseForbidden, JsonResponse
from django.core.exceptions import PermissionDenied
from django.contrib.auth import REDIRECT_FIELD_NAME
from django.contrib.auth.decorators import user_passes_test
from reglements.utils import utils_ventilation


def Verifie_ventilation(function):
    def _function(request, *args, **kwargs):
        if not request.GET.get("correction_ventilation", None):
            dict_anomalies = utils_ventilation.GetAnomaliesVentilation()
            if dict_anomalies:
                return HttpResponseRedirect(reverse_lazy("corriger_ventilation") + "?next=" + request.path)
        return function(request, *args, **kwargs)
    return _function


SUPERUTILISATEUR = "superutilisateur"


def Permission_accordee(utilisateur, permissions=None):
    """ True si l'utilisateur a au moins l'une des permissions demandées (code ou liste de codes, sans le préfixe "core.") """
    if permissions == SUPERUTILISATEUR:
        return utilisateur.is_superuser
    if isinstance(permissions, str):
        permissions = (permissions,)
    return any(utilisateur.has_perm("core.%s" % permission) for permission in permissions)


def secure_ajax(function, permissions=None):
    """ A associer aux requêtes AJAX de l'espace professionnels.
        permissions : code de la permission requise, ou tuple de codes dont l'un au moins est nécessaire
        (en général les pages qui utilisent cette requête), ou SUPERUTILISATEUR.
        Sans permission, la fonction est accessible à tous les professionnels connectés : à réserver aux préférences
        personnelles, aux widgets de la page d'accueil et aux fonctions qui contrôlent elles-mêmes les droits. """
    def _function(request, *args, **kwargs):
        # Vérifie que c'est une requête AJAX
        if not request.META.get('HTTP_X_REQUESTED_WITH') == 'XMLHttpRequest':
            return HttpResponseBadRequest()
        # Vérifie que l'utilisateur est authentifié
        if not request.user.is_authenticated:
            return HttpResponseForbidden()
        # Vérifie que c'est un user de type utilisateur
        if request.user.categorie != "utilisateur":
            return HttpResponseForbidden()
        # Vérifie que l'utilisateur a la permission requise
        if permissions is not None and not Permission_accordee(request.user, permissions):
            message = "Vous n'avez pas la permission d'utiliser cette fonctionnalité"
            return JsonResponse({"erreur": message, "message": message}, status=403)
        try:
            return function(request, *args, **kwargs)
        except PermissionDenied as err:
            message = str(err) or "Vous n'avez pas la permission d'accéder à ces données"
            return JsonResponse({"erreur": message, "message": message}, status=403)
    _function.secure_ajax = True
    _function.permissions = permissions
    return _function


def secure_ajax_commun(function):
    """ A associer aux requêtes AJAX communes à l'espace professionnels et au portail famille """
    def _function(request, *args, **kwargs):
        if not request.META.get('HTTP_X_REQUESTED_WITH') == 'XMLHttpRequest':
            return HttpResponseBadRequest()
        if not request.user.is_authenticated:
            return HttpResponseForbidden()
        if request.user.categorie not in ("utilisateur", "famille"):
            return HttpResponseForbidden()
        return function(request, *args, **kwargs)
    return _function


def secure_ajax_collaborateur(function):
    """ A associer aux requêtes AJAX de l'espace collaborateur du portail """
    def _function(request, *args, **kwargs):
        if not request.META.get('HTTP_X_REQUESTED_WITH') == 'XMLHttpRequest':
            return HttpResponseBadRequest()
        if not request.user.is_authenticated:
            return HttpResponseForbidden()
        if request.user.categorie != "collaborateur" or not getattr(request.user, "collaborateur", None) or not request.user.collaborateur.internet_actif:
            return HttpResponseForbidden()
        from collaborateurs.utils import utils_espace_collaborateur
        if not utils_espace_collaborateur.Espace_actif():
            return HttpResponseForbidden()
        return function(request, *args, **kwargs)
    return _function


def secure_ajax_portail(function):
    """ A associer aux requêtes AJAX """
    def _function(request, *args, **kwargs):
        # Vérifie que c'est une requête AJAX
        if not request.META.get('HTTP_X_REQUESTED_WITH') == 'XMLHttpRequest':
            return HttpResponseBadRequest()
        # Vérifie que l'utilisateur est authentifié
        if not request.user.is_authenticated:
            return HttpResponseForbidden()
        # Vérifie que c'est un user de type utilisateur
        if request.user.categorie != "famille":
            return HttpResponseForbidden()
        return function(request, *args, **kwargs)
    return _function

