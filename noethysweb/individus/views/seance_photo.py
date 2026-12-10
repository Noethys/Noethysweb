# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, datetime
from django.db.models import Q
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_POST
from django.views.generic import TemplateView
from core.views.base import CustomView
from core.models import Inscription
from core.utils import utils_dates, utils_miniatures, utils_photo_individu
from individus.forms.seance_photo import Formulaire


@require_POST
def Enregistrer_photo(request):
    """ Enregistre une photo prise pendant la séance photo (requête AJAX) """
    return utils_photo_individu.Enregistrer_photo(request, menu_code="seance_photo", detail="Photo prise pendant une séance photo")


class View(CustomView, TemplateView):
    menu_code = "seance_photo"
    template_name = "core/seance_photo/page.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context['page_titre'] = "Séance photo"
        context['box_introduction'] = "Prenez en photo les individus avec la caméra d'une tablette ou d'un smartphone. Sélectionnez des activités ou des groupes, puis cliquez sur Démarrer la séance photo pour photographier les individus à la suite, ou touchez une vignette pour photographier un seul individu."
        context['form_parametres'] = kwargs.get("form_parametres", Formulaire(request=self.request))
        context['seance_titre'] = "Individus"
        context['seance_libelle'] = "individu"
        context['personnes'] = kwargs.get("personnes", None)
        if context['personnes'] is not None:
            context['nbre_sans_photo'] = len([personne for personne in context['personnes'] if not personne["url_photo"]])
        context['seance_photo_json'] = mark_safe(json.dumps({
            "url_enregistrer": reverse("ajax_seance_photo_enregistrer"),
            "champ_id": "idindividu",
            "taille": utils_photo_individu.TAILLE_PHOTO,
        }))
        return context

    def post(self, request, **kwargs):
        form = Formulaire(request.POST, request=self.request)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form_parametres=form))
        return self.render_to_response(self.get_context_data(form_parametres=form, personnes=self.Get_individus(form.cleaned_data)))

    def Get_individus(self, parametres={}):
        """ Individus inscrits aux activités ou groupes sélectionnés (inscriptions en cours) """
        aujourdhui = datetime.date.today()
        conditions = Q(activite__structure__in=self.request.user.structures.all(), individu__deces=False, date_debut__lte=aujourdhui) & (Q(date_fin__isnull=True) | Q(date_fin__gte=aujourdhui))

        param_activites = json.loads(parametres["activites"])
        if param_activites["type"] == "groupes_activites":
            conditions &= Q(activite__groupes_activites__in=param_activites["ids"])
        elif param_activites["type"] == "activites":
            conditions &= Q(activite__in=param_activites["ids"])
        elif param_activites["type"] == "groupes":
            conditions &= Q(groupe__in=param_activites["ids"])

        if parametres["presents"]:
            date_min = utils_dates.ConvertDateENGtoDate(parametres["presents"].split(";")[0])
            date_max = utils_dates.ConvertDateENGtoDate(parametres["presents"].split(";")[1])
            conditions &= Q(consommation__date__gte=date_min, consommation__date__lte=date_max)

        individus = {}
        for inscription in Inscription.objects.select_related("individu", "groupe").filter(conditions).distinct().order_by("individu__nom", "individu__prenom"):
            individu = inscription.individu
            if individu.pk in individus:
                continue
            url_photo = utils_miniatures.Creer_miniature(fichier=individu.photo, taille=200) if individu.photo else ""
            if parametres["afficher"] == "sans_photo" and url_photo:
                continue
            individus[individu.pk] = {
                "id": individu.pk,
                "nom": individu.nom,
                "prenom": individu.prenom or "",
                "initiales": ((individu.prenom or individu.nom)[:1] + (individu.nom[:1] if individu.prenom else "")).upper(),
                "infos": inscription.groupe.nom,
                "url_photo": url_photo,
            }
        return list(individus.values())
