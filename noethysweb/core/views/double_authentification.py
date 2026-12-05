# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging
logger = logging.getLogger(__name__)
from django.contrib import messages
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import TemplateView
from core.views.base import CustomView
from core.utils import utils_double_authentification as utils_2fa


@method_decorator(never_cache, name="dispatch")
class View(CustomView, TemplateView):
    """ Profil > Double authentification : activation par l'utilisateur """
    menu_code = "accueil"
    template_name = "core/double_authentification.html"
    compatible_demo = False

    def test_func_page(self):
        return self.request.user.categorie == "utilisateur"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        utilisateur = self.request.user
        parametres = utils_2fa.Get_parametres()
        double_auth = utils_2fa.Get_double_auth(utilisateur)
        est_active = utils_2fa.Est_active(double_auth)

        context["page_titre"] = "Profil"
        context["box_titre"] = "Double authentification"
        context["box_introduction"] = "En plus de votre mot de passe, un code à usage unique vous est demandé à chaque connexion. Même si votre mot de passe est dérobé, personne ne peut accéder à votre compte sans votre téléphone."
        context["fonction_activee"] = utils_2fa.Est_activee(parametres)
        context["est_requise"] = utils_2fa.Est_requise(utilisateur, parametres)
        context["date_limite"] = utils_2fa.Get_date_limite(parametres, utilisateur) if context["est_requise"] else None
        context["grace_terminee"] = context["est_requise"] and utils_2fa.Periode_grace_terminee(parametres, utilisateur)
        context["est_active"] = est_active
        context["double_auth"] = double_auth
        context["codes_secours"] = kwargs.get("codes_secours", None)
        context["vient_activer"] = kwargs.get("vient_activer", False)
        context["erreur"] = kwargs.get("erreur", None)
        context["autoriser_email"] = parametres["autoriser_email"]

        if est_active:
            context["nbre_codes_secours"] = utils_2fa.Get_nbre_codes_secours(double_auth)
            context["nbre_appareils"] = utilisateur.appareils_confiance.filter(date_expiration__gt=utils_2fa.timezone.now()).count()
        elif context["fonction_activee"]:
            # Le secret n'est enregistré qu'après la saisie d'un premier code valide
            secret = self.request.session.get(utils_2fa.CLE_SESSION_SECRET_ENROLEMENT)
            if not secret:
                secret = utils_2fa.Generer_secret()
                self.request.session[utils_2fa.CLE_SESSION_SECRET_ENROLEMENT] = secret
            context["secret"] = utils_2fa.Formater_secret(secret)
            context["qrcode"] = utils_2fa.Get_qrcode(utils_2fa.Get_uri(secret, utilisateur))
        return context

    def post(self, request, *args, **kwargs):
        utilisateur = request.user
        parametres = utils_2fa.Get_parametres()
        if not utils_2fa.Est_activee(parametres):
            return HttpResponseRedirect(reverse("double_authentification_profil"))
        action = request.POST.get("action")
        code = request.POST.get("code", "")
        double_auth = utils_2fa.Get_double_auth(utilisateur)

        # Activation
        if action == "activer":
            if utils_2fa.Est_active(double_auth):
                return HttpResponseRedirect(reverse("double_authentification_profil"))
            # Le mot de passe est redemandé : une session laissée ouverte ou dérobée ne doit pas permettre
            # d'associer une autre application d'authentification au compte
            if utils_2fa.Est_bloquee(double_auth):
                return self.render_to_response(self.get_context_data(erreur="Ce compte est temporairement bloqué. Contactez l'administrateur de votre structure."))
            if not utilisateur.check_password(request.POST.get("mot_de_passe", "")):
                if utils_2fa.Enregistrer_echec(utils_2fa.Get_double_auth(utilisateur, creer=True)):
                    utils_2fa.Historiser(titre="Compte bloqué", detail="Trop de mots de passe erronés lors de l'activation.", utilisateur=utilisateur)
                return self.render_to_response(self.get_context_data(erreur="Le mot de passe saisi est incorrect."))
            secret = request.session.get(utils_2fa.CLE_SESSION_SECRET_ENROLEMENT)
            pas = utils_2fa.Verifier_totp(secret, code)
            if pas is None:
                return self.render_to_response(self.get_context_data(erreur="Le code saisi est incorrect. Vérifiez que l'heure de votre téléphone est à jour puis saisissez le nouveau code affiché."))
            double_auth = utils_2fa.Get_double_auth(utilisateur, creer=True)
            codes = utils_2fa.Activer(double_auth, secret=secret, pas=pas)
            request.session.pop(utils_2fa.CLE_SESSION_SECRET_ENROLEMENT, None)
            request.session[utils_2fa.CLE_SESSION_VERIFIEE] = True
            utils_2fa.Historiser(titre="Activation", utilisateur=utilisateur)
            return self.render_to_response(self.get_context_data(codes_secours=codes, vient_activer=True))

        # Les autres actions nécessitent la double authentification active et un code valide
        if not utils_2fa.Est_active(double_auth):
            return HttpResponseRedirect(reverse("double_authentification_profil"))
        if utils_2fa.Est_bloquee(double_auth):
            return self.render_to_response(self.get_context_data(erreur="Ce compte est temporairement bloqué. Contactez l'administrateur de votre structure."))
        methode = utils_2fa.Verifier_code(double_auth, code)
        if not methode:
            if utils_2fa.Enregistrer_echec(double_auth):
                utils_2fa.Historiser(titre="Compte bloqué", detail="Trop de codes de vérification erronés.", utilisateur=utilisateur)
            return self.render_to_response(self.get_context_data(erreur="Le code saisi est incorrect ou a déjà été utilisé."))
        utils_2fa.Enregistrer_succes(double_auth, methode=methode)

        # Nouveaux codes de secours
        if action == "regenerer_codes":
            codes = utils_2fa.Generer_codes_secours(double_auth)
            utils_2fa.Historiser(titre="Nouveaux codes de secours", utilisateur=utilisateur)
            return self.render_to_response(self.get_context_data(codes_secours=codes))

        # Révocation des appareils de confiance
        if action == "revoquer_appareils":
            utilisateur.appareils_confiance.all().delete()
            utils_2fa.Historiser(titre="Révocation des appareils de confiance", utilisateur=utilisateur)
            messages.add_message(request, messages.SUCCESS, "Les appareils de confiance ont été révoqués : le code sera demandé à la prochaine connexion sur chacun d'eux.")

        # Désactivation (impossible si elle est obligatoire)
        if action == "desactiver":
            if utils_2fa.Est_requise(utilisateur, parametres):
                messages.add_message(request, messages.ERROR, "La double authentification est obligatoire : elle ne peut pas être désactivée.")
            else:
                utils_2fa.Reinitialiser(double_auth)
                request.session.pop(utils_2fa.CLE_SESSION_VERIFIEE, None)
                utils_2fa.Historiser(titre="Désactivation", utilisateur=utilisateur)
                messages.add_message(request, messages.SUCCESS, "La double authentification a été désactivée.")

        return HttpResponseRedirect(reverse("double_authentification_profil"))
