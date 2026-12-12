# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging
logger = logging.getLogger(__name__)
from django.contrib.auth.views import LoginView
from django.conf import settings
from django.contrib import messages
from django.http import HttpResponseRedirect
from django.urls import reverse_lazy, reverse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import TemplateView
from django.core.cache import cache
from django.contrib.auth.models import update_last_login
from noethysweb.version import GetVersion
from core.forms.login import FormLoginUtilisateur
from core.models import Organisateur
from core.utils import utils_double_authentification, utils_page_connexion


class ClassCommuneLogin:

    def get_context_data(self, **kwargs):
        context = super(ClassCommuneLogin, self).get_context_data(**kwargs)
        # Type de public
        context['public'] = "utilisateur"

        # Version application
        context['version_application'] = cache.get_or_set('version_application', GetVersion())

        # Organisateur
        organisateur = cache.get('organisateur')
        if not organisateur:
            organisateur = Organisateur.objects.filter(pk=1).first()
            cache.set('organisateur', organisateur)
        context['organisateur'] = organisateur

        # Page de connexion : nom de l'organisateur et fond d'écran (Paramétrage > Connexion > Page de connexion)
        context['page_connexion'] = utils_page_connexion.Get_contexte(public="utilisateur")
        context['url_image_fond'] = context['page_connexion']['url_image_fond']

        return context



class LoginViewUtilisateur(ClassCommuneLogin, LoginView):
    form_class = FormLoginUtilisateur
    template_name = 'core/login.html'
    redirect_field_name = 'accueil'

    def form_valid(self, form):
        utilisateur = form.get_user()
        utils_double_authentification.Supprimer_attente(self.request)

        # Double authentification : le mot de passe est validé mais la connexion n'est effective qu'après la saisie du code
        parametres = utils_double_authentification.Get_parametres()
        if utils_double_authentification.Verification_necessaire(utilisateur, parametres):
            double_auth = utils_double_authentification.Get_double_auth(utilisateur)
            if utils_double_authentification.Est_bloquee(double_auth):
                form.add_error(None, "Ce compte est temporairement bloqué suite à de trop nombreux codes de vérification erronés. Contactez l'administrateur de votre structure.")
                return self.form_invalid(form)
            if not utils_double_authentification.Verifier_appareil_confiance(self.request, utilisateur, parametres):
                utils_double_authentification.Creer_attente(self.request, utilisateur)
                logger.debug("Mot de passe validé pour l'utilisateur %s : vérification du code en attente" % utilisateur)
                return HttpResponseRedirect(reverse("connexion_verification"))

        update_last_login(None, utilisateur)
        # Enregistre la connexion dans le log
        logger.debug("Connexion de l'utilisateur %s" % utilisateur)
        reponse = super(LoginViewUtilisateur, self).form_valid(form)
        if utils_double_authentification.Verification_necessaire(utilisateur, parametres):
            # Connexion depuis un appareil de confiance
            self.request.session[utils_double_authentification.CLE_SESSION_VERIFIEE] = True
        return reponse

    def get_success_url(self):
        return reverse_lazy("accueil")


@method_decorator(never_cache, name="dispatch")
class VerificationViewUtilisateur(ClassCommuneLogin, TemplateView):
    """ Deuxième étape de la connexion : saisie du code de vérification """
    template_name = "core/login_verification.html"

    def dispatch(self, request, *args, **kwargs):
        self.attente, self.utilisateur = utils_double_authentification.Get_attente(request)
        if not self.attente:
            messages.add_message(request, messages.WARNING, "La vérification a expiré. Veuillez vous reconnecter.")
            return HttpResponseRedirect(reverse("connexion"))
        self.parametres = utils_double_authentification.Get_parametres()
        self.double_auth = utils_double_authentification.Get_double_auth(self.utilisateur)
        if not utils_double_authentification.Est_activee(self.parametres) or not utils_double_authentification.Est_active(self.double_auth):
            utils_double_authentification.Supprimer_attente(request)
            return HttpResponseRedirect(reverse("connexion"))
        return super(VerificationViewUtilisateur, self).dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super(VerificationViewUtilisateur, self).get_context_data(**kwargs)
        context["mode_secours"] = self.request.GET.get("mode") == "secours" or kwargs.get("mode_secours", False)
        context["autoriser_email"] = self.parametres["autoriser_email"] and bool(self.utilisateur.email)
        context["email_envoye"] = bool(self.attente.get("code_email"))
        context["email_masque"] = Masquer_email(self.utilisateur.email)
        context["duree_confiance"] = self.parametres["duree_confiance"]
        context["erreur"] = kwargs.get("erreur", None)
        context["info"] = kwargs.get("info", None)
        return context

    def post(self, request, *args, **kwargs):
        # Demande d'un code par email
        if request.POST.get("action") == "envoyer_email":
            if not self.parametres["autoriser_email"]:
                return HttpResponseRedirect(reverse("connexion_verification"))
            erreur = utils_double_authentification.Envoyer_code_email(request, self.utilisateur, self.attente)
            if erreur:
                return self.render_to_response(self.get_context_data(erreur=erreur))
            return self.render_to_response(self.get_context_data(info="Un code vient d'être envoyé à l'adresse %s." % Masquer_email(self.utilisateur.email)))

        # Vérification du code
        if utils_double_authentification.Est_bloquee(self.double_auth):
            utils_double_authentification.Supprimer_attente(request)
            return self.render_to_response(self.get_context_data(erreur="Ce compte est temporairement bloqué. Contactez l'administrateur de votre structure."))

        code = request.POST.get("code", "")
        if not self.parametres["autoriser_email"]:
            self.attente.pop("code_email", None)
        methode = utils_double_authentification.Verifier_code(self.double_auth, code, self.attente)
        if not methode:
            bloque = utils_double_authentification.Enregistrer_echec(self.double_auth)
            if bloque:
                utils_double_authentification.Supprimer_attente(request)
                utils_double_authentification.Historiser(titre="Compte bloqué", detail="Trop de codes de vérification erronés.", utilisateur=self.utilisateur)
                logger.warning("Double authentification : blocage du compte %s" % self.utilisateur)
                return self.render_to_response(self.get_context_data(erreur="Trop de codes erronés : ce compte est bloqué pendant %d heures. Contactez l'administrateur de votre structure." % settings.AXES_COOLOFF_TIME))
            return self.render_to_response(self.get_context_data(erreur="Le code saisi est incorrect ou a expiré.", mode_secours=request.POST.get("mode") == "secours"))

        # Code valide
        utils_double_authentification.Enregistrer_attente(request, self.attente)
        utils_double_authentification.Enregistrer_succes(self.double_auth, methode=methode)
        if methode == "secours":
            nbre_restants = utils_double_authentification.Get_nbre_codes_secours(self.double_auth)
            utils_double_authentification.Historiser(titre="Code de secours utilisé", detail="Codes restants : %d." % nbre_restants, utilisateur=self.utilisateur)
            messages.add_message(request, messages.WARNING, "Vous vous êtes connecté avec un code de secours. Il vous en reste %d. Pensez à en générer de nouveaux depuis votre profil." % nbre_restants)

        utils_double_authentification.Valider_connexion(request, self.utilisateur, backend=self.attente.get("backend"))
        logger.debug("Connexion de l'utilisateur %s (double authentification : %s)" % (self.utilisateur, methode))
        reponse = HttpResponseRedirect(reverse("accueil"))
        if request.POST.get("confiance") == "on":
            utils_double_authentification.Creer_appareil_confiance(request, reponse, self.utilisateur, self.parametres)
        return reponse


def Masquer_email(email=""):
    """ Masque la partie locale de l'adresse email (seuls les 2 premiers caractères restent visibles) """
    if not email or "@" not in email:
        return ""
    nom, domaine = email.split("@", 1)
    return "%s%s@%s" % (nom[:2], "*" * max(len(nom) - 2, 3), domaine)
