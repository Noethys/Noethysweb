# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime, logging
logger = logging.getLogger(__name__)
from django.conf import settings
from django.contrib import messages
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import TemplateView
from core.views.base import CustomView
from core.models import Utilisateur, DoubleAuthentification
from core.utils import utils_double_authentification as utils_2fa


@method_decorator(never_cache, name="dispatch")
class View(CustomView, TemplateView):
    """ Paramétrage > Double authentification (réservé aux superutilisateurs) """
    menu_code = "double_authentification"
    template_name = "parametrage/double_authentification.html"
    compatible_demo = False

    def test_func_page(self):
        return self.request.user.is_superuser

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        parametres = kwargs.get("parametres", utils_2fa.Get_parametres())
        context["page_titre"] = "Double authentification"
        context["box_titre"] = "Paramétrage de la double authentification"
        context["box_introduction"] = "Définissez la politique de double authentification appliquée aux utilisateurs de l'application. Les comptes du portail (familles et collaborateurs) ne sont pas concernés."
        context["parametres"] = parametres
        context["politiques"] = utils_2fa.POLITIQUES
        context["durees_confiance"] = utils_2fa.DUREES_CONFIANCE
        context["date_limite"] = utils_2fa.Get_date_limite(parametres)
        context["erreur"] = kwargs.get("erreur", None)

        # Etat des comptes utilisateurs
        doubles_auth = {double_auth.utilisateur_id: double_auth for double_auth in DoubleAuthentification.objects.all()}
        comptes = []
        stats = {"active": 0, "attente": 0, "bloquee": 0, "non_requise": 0}
        for utilisateur in Utilisateur.objects.filter(categorie="utilisateur", is_active=True).order_by("last_name", "first_name", "username"):
            double_auth = doubles_auth.get(utilisateur.pk)
            etat = utils_2fa.Get_etat(utilisateur, double_auth, parametres)
            stats[etat] += 1
            comptes.append({
                "utilisateur": utilisateur,
                "double_auth": double_auth,
                "etat": etat,
                "est_active": utils_2fa.Est_active(double_auth),
                "nbre_codes_secours": utils_2fa.Get_nbre_codes_secours(double_auth) if double_auth else 0,
            })
        context["comptes"] = comptes
        context["stats"] = stats
        return context

    def post(self, request, *args, **kwargs):
        action = request.POST.get("action")
        if action == "enregistrer":
            return self.Enregistrer(request)
        if action in ("reinitialiser", "debloquer", "relancer"):
            return self.Action_compte(request, action)
        return HttpResponseRedirect(reverse("double_authentification"))

    def Enregistrer(self, request):
        anciens = utils_2fa.Get_parametres()
        politique = request.POST.get("politique")
        if politique not in dict(utils_2fa.POLITIQUES):
            return self.render_to_response(self.get_context_data(erreur="Veuillez sélectionner une politique."))
        try:
            delai_grace = int(request.POST.get("delai_grace", "0"))
            duree_confiance = int(request.POST.get("duree_confiance", "0"))
        except ValueError:
            return self.render_to_response(self.get_context_data(erreur="La période de grâce doit être un nombre de jours."))
        if not 0 <= delai_grace <= 365:
            return self.render_to_response(self.get_context_data(erreur="La période de grâce doit être comprise entre 0 et 365 jours."))
        if duree_confiance not in dict(utils_2fa.DUREES_CONFIANCE):
            duree_confiance = 0

        parametres = {
            "politique": politique,
            "delai_grace": delai_grace,
            "date_debut_obligation": anciens["date_debut_obligation"],
            "date_debut_superutilisateurs": anciens["date_debut_superutilisateurs"],
            "autoriser_email": request.POST.get("autoriser_email") == "on",
            "duree_confiance": duree_confiance,
        }
        # La période de grâce démarre quand l'obligation est mise en place ou étendue.
        # Les superutilisateurs gardent leur propre date de début : étendre l'obligation à tous les utilisateurs,
        # ou la restreindre aux superutilisateurs, ne leur rouvre pas de période de grâce.
        obligation_avant = anciens["politique"] in ("superutilisateurs", "tous")
        if politique in ("superutilisateurs", "tous"):
            if not obligation_avant or not anciens["date_debut_superutilisateurs"]:
                parametres["date_debut_superutilisateurs"] = anciens["date_debut_obligation"] if obligation_avant and anciens["date_debut_obligation"] else datetime.date.today().isoformat()
            if politique == "tous" and anciens["politique"] != "tous":
                parametres["date_debut_obligation"] = datetime.date.today().isoformat()
            elif politique == "superutilisateurs":
                parametres["date_debut_obligation"] = parametres["date_debut_superutilisateurs"]
        else:
            parametres["date_debut_obligation"] = ""
            parametres["date_debut_superutilisateurs"] = ""
        utils_2fa.Set_parametres(parametres)

        # Les appareils de confiance sont supprimés si l'option est désactivée
        if not duree_confiance:
            from core.models import AppareilConfiance
            AppareilConfiance.objects.all().delete()

        detail = "Politique : %s. Période de grâce : %d jours. Code par email : %s. Appareils de confiance : %s." % (
            dict(utils_2fa.POLITIQUES)[politique], delai_grace, "oui" if parametres["autoriser_email"] else "non", dict(utils_2fa.DUREES_CONFIANCE)[duree_confiance])
        utils_2fa.Historiser(titre="Modification du paramétrage", detail=detail, utilisateur=request.user)
        messages.add_message(request, messages.SUCCESS, "Le paramétrage de la double authentification a été enregistré")
        return HttpResponseRedirect(reverse("double_authentification"))

    def Action_compte(self, request, action):
        utilisateur = Utilisateur.objects.filter(pk=request.POST.get("idutilisateur"), categorie="utilisateur").first()
        if not utilisateur:
            return HttpResponseRedirect(reverse("double_authentification"))
        double_auth = utils_2fa.Get_double_auth(utilisateur)

        if action == "reinitialiser" and double_auth:
            utils_2fa.Reinitialiser(double_auth)
            utils_2fa.Historiser(titre="Réinitialisation", utilisateur=request.user, utilisateur_concerne=utilisateur)
            messages.add_message(request, messages.SUCCESS, "La double authentification de %s a été réinitialisée. Il pourra la configurer de nouveau à sa prochaine connexion." % (utilisateur.get_full_name() or utilisateur.username))

        if action == "debloquer" and double_auth:
            utils_2fa.Debloquer(double_auth)
            utils_2fa.Historiser(titre="Déblocage", utilisateur=request.user, utilisateur_concerne=utilisateur)
            messages.add_message(request, messages.SUCCESS, "Le compte %s a été débloqué" % utilisateur.username)

        if action == "relancer":
            if not utilisateur.email:
                messages.add_message(request, messages.ERROR, "Aucune adresse email n'est renseignée pour le compte %s" % utilisateur.username)
                return HttpResponseRedirect(reverse("double_authentification"))
            resultat = utils_2fa.Envoyer_email(request=request, utilisateur=utilisateur, nom_template="relance", contexte={
                "date_limite": utils_2fa.Get_date_limite(utilisateur=utilisateur), "url": request.build_absolute_uri(reverse("double_authentification_profil"))})
            if resultat == 1:
                double_auth = utils_2fa.Get_double_auth(utilisateur, creer=True)
                double_auth.date_relance = timezone.now()
                double_auth.save(update_fields=["date_relance"])
                utils_2fa.Historiser(titre="Relance", detail="Email envoyé à %s." % utilisateur.email, utilisateur=request.user, utilisateur_concerne=utilisateur)
                messages.add_message(request, messages.SUCCESS, "Une relance a été envoyée à %s" % utilisateur.email)
            else:
                messages.add_message(request, messages.ERROR, "L'envoi de la relance a échoué : %s" % resultat)

        return HttpResponseRedirect(reverse("double_authentification"))
