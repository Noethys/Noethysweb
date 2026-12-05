# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging, time
logger = logging.getLogger(__name__)
from django.urls import reverse_lazy
from django.http import JsonResponse
from django.views.generic import TemplateView
from django.contrib import messages
from core.views.base import CustomView


def Purger_filtres_listes(request):
    """ Supprime tous les filtres de listes de l'utilisateur """
    time.sleep(2)
    from core.models import FiltreListe
    FiltreListe.objects.filter(utilisateur=request.user).delete()
    messages.add_message(request, messages.SUCCESS, "Tous les filtres de listes de l'utilisateur ont été supprimés")
    return JsonResponse({"url": reverse_lazy("profil_utilisateur")})


class View(CustomView, TemplateView):
    menu_code = "accueil"
    template_name = "core/profil.html"
    compatible_demo = False

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context['page_titre'] = "Profil"
        context['box_titre'] = "Profil de l'utilisateur"
        context['box_introduction'] = ""
        from core.utils import utils_double_authentification
        context['double_authentification_disponible'] = utils_double_authentification.Est_activee()
        context['double_authentification_active'] = utils_double_authentification.Est_active(utils_double_authentification.Get_double_auth(self.request.user))
        context['double_authentification_requise'] = utils_double_authentification.Est_requise(self.request.user)

        # Données de l'en-tête
        from django.utils import timezone
        from core.models import Structure
        utilisateur = self.request.user
        context['initiales'] = "".join([texte[0] for texte in (utilisateur.first_name, utilisateur.last_name) if texte]).upper() or utilisateur.username[:2].upper()
        context['structures'] = utilisateur.structures.all().order_by("nom")
        context['nbre_structures_total'] = Structure.objects.count()
        context['groupes'] = utilisateur.groups.all().order_by("name")
        context['adresse_exp'] = utilisateur.Get_adresse_exp_defaut()
        context['modele_tableau_bord'] = utilisateur.Get_modele_tableau_bord()

        # Etat du mot de passe
        if utilisateur.force_reset_password:
            context['etat_mdp'] = {"texte": "Changement demandé", "classe": "attention"}
        elif utilisateur.date_expiration_mdp:
            jours = (utilisateur.date_expiration_mdp - timezone.now()).days
            if jours < 0:
                context['etat_mdp'] = {"texte": "Expiré", "classe": "attention"}
            else:
                context['etat_mdp'] = {"texte": "Expire dans %d jour%s" % (jours, "s" if jours > 1 else ""), "classe": "attention" if jours <= 15 else ""}
        else:
            context['etat_mdp'] = {"texte": "À jour", "classe": "positif"}
        return context
