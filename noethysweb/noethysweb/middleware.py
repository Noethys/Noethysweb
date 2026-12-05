# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.conf import settings
from django.http import HttpResponseRedirect, HttpResponseForbidden
from django.urls import reverse
from portail.utils import utils_secquest


class CustomMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Oblige la famille ou le collaborateur à changer son mot de passe provisoire.
        # Le contrôle est fait AVANT l'exécution de la vue : sinon une action (requête AJAX, envoi de formulaire...)
        # serait exécutée avec le mot de passe provisoire avant que la réponse ne soit remplacée par la redirection.
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and user.categorie in ("famille", "collaborateur") and user.force_reset_password:
            url_change_password = reverse("password_change")
            chemins_autorises = (url_change_password, reverse("portail_deconnexion"), reverse("portail_pwa_manifest"), reverse("portail_pwa_sw"))
            # Les fichiers static et media (image de fond, logo...) ne doivent pas être redirigés
            prefixes_autorises = tuple(prefixe for prefixe in (settings.STATIC_URL, settings.MEDIA_URL) if prefixe and prefixe != "/")
            if request.path not in chemins_autorises and not (prefixes_autorises and request.path.startswith(prefixes_autorises)):
                if request.headers.get("x-requested-with") == "XMLHttpRequest":
                    return HttpResponseForbidden()
                if user.categorie == "famille":
                    utils_secquest.Generation_secquest(famille=user.famille)
                return HttpResponseRedirect(url_change_password)

        # Oblige l'utilisateur à changer son mot de passe quand un changement lui a été imposé (Outils > Changement de mot de passe imposé)
        if user is not None and user.is_authenticated and user.categorie == "utilisateur" and user.force_reset_password:
            url_change_password = reverse("change_password_utilisateur")
            chemins_autorises = (url_change_password, reverse("deconnexion"))
            prefixes_autorises = tuple(prefixe for prefixe in (settings.STATIC_URL, settings.MEDIA_URL) if prefixe and prefixe != "/")
            if request.path not in chemins_autorises and not (prefixes_autorises and request.path.startswith(prefixes_autorises)):
                if request.headers.get("x-requested-with") == "XMLHttpRequest":
                    return HttpResponseForbidden()
                return HttpResponseRedirect(url_change_password)

        # Double authentification des utilisateurs (les comptes familles et collaborateurs ne sont pas concernés)
        if user is not None and user.is_authenticated and user.categorie == "utilisateur":
            reponse = self.Controle_double_authentification(request, user)
            if reponse:
                return reponse

        return self.get_response(request)

    def Controle_double_authentification(self, request, user):
        from core.utils import utils_double_authentification as utils_2fa
        if request.session.get(utils_2fa.CLE_SESSION_VERIFIEE):
            return None
        parametres = utils_2fa.Get_parametres()
        if not utils_2fa.Est_activee(parametres):
            return None

        est_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"
        double_auth = utils_2fa.Get_double_auth(user)

        # Session ouverte sans saisie du code (ex : connexion par une autre page que la page de connexion) : déconnexion
        if utils_2fa.Est_active(double_auth):
            from django.contrib.auth import logout
            logout(request)
            if est_ajax:
                return HttpResponseForbidden()
            return HttpResponseRedirect(reverse("connexion"))

        if not utils_2fa.Est_requise(user, parametres):
            return None

        # Fin de la période de grâce : l'activation est imposée
        if utils_2fa.Periode_grace_terminee(parametres, user):
            url_activation = reverse("double_authentification_profil")
            chemins_autorises = (url_activation, reverse("deconnexion"), reverse("change_password_utilisateur"))
            prefixes_autorises = tuple(prefixe for prefixe in (settings.STATIC_URL, settings.MEDIA_URL) if prefixe and prefixe != "/")
            if request.path not in chemins_autorises and not (prefixes_autorises and request.path.startswith(prefixes_autorises)):
                if est_ajax:
                    return HttpResponseForbidden()
                return HttpResponseRedirect(url_activation)
            return None

        # Période de grâce : rappel une fois par session
        if not est_ajax and not request.session.get(utils_2fa.CLE_SESSION_RAPPEL):
            from django.contrib import messages
            request.session[utils_2fa.CLE_SESSION_RAPPEL] = True
            date_limite = utils_2fa.Get_date_limite(parametres, user)
            messages.add_message(request, messages.WARNING, "La double authentification sera obligatoire à partir du %s. Activez-la dès maintenant depuis votre profil (rubrique Double authentification)." % date_limite.strftime("%d/%m/%Y"))
        return None
