# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, datetime
from django.db.models import Q, Exists, OuterRef
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_POST
from django.views.generic import TemplateView
from core.views.base import CustomView
from core.models import ContratCollaborateur, EvenementCollaborateur
from core.utils import utils_dates, utils_miniatures, utils_photo_individu
from collaborateurs.forms.seance_photo import Formulaire
from collaborateurs.utils.utils_affectations import Arbre
from collaborateurs.utils.utils_collaborateur import Condition_contrat_en_cours, Situation_contrat
from collaborateurs.views.planning_individuel import Collaborateurs_accessibles


@require_POST
def Enregistrer_photo(request):
    """ Enregistre une photo prise pendant la séance photo des collaborateurs (requête AJAX) """
    return utils_photo_individu.Enregistrer_photo_collaborateur(request, menu_code="seance_photo_collaborateurs", detail="Photo prise pendant une séance photo")


class View(CustomView, TemplateView):
    menu_code = "seance_photo_collaborateurs"
    template_name = "core/seance_photo/page.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context['page_titre'] = "Séance photo"
        context['box_introduction'] = "Prenez en photo les collaborateurs avec la caméra d'une tablette ou d'un smartphone. Sélectionnez les collaborateurs dans les paramètres, puis cliquez sur Démarrer la séance photo pour les photographier à la suite, ou touchez une vignette pour photographier un seul collaborateur."
        context['form_parametres'] = kwargs.get("form_parametres", Formulaire(request=self.request))
        context['seance_titre'] = "Collaborateurs"
        context['seance_libelle'] = "collaborateur"
        context['personnes'] = kwargs.get("personnes", None)
        if context['personnes'] is not None:
            context['nbre_sans_photo'] = len([personne for personne in context['personnes'] if not personne["url_photo"]])
        context['seance_photo_json'] = mark_safe(json.dumps({
            "url_enregistrer": reverse("ajax_seance_photo_collaborateurs_enregistrer"),
            "champ_id": "idcollaborateur",
            "taille": utils_photo_individu.TAILLE_PHOTO,
        }))
        return context

    def post(self, request, **kwargs):
        form = Formulaire(request.POST, request=self.request)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form_parametres=form))
        return self.render_to_response(self.get_context_data(form_parametres=form, personnes=self.Get_collaborateurs(form.cleaned_data)))

    def Get_collaborateurs(self, parametres={}):
        """ Collaborateurs du périmètre de l'utilisateur correspondant aux paramètres """
        aujourdhui = datetime.date.today()
        collaborateurs = Collaborateurs_accessibles(self.request.user)
        if parametres.get("groupes"):
            collaborateurs = collaborateurs.filter(groupes__in=parametres["groupes"])
        if parametres["situation"] == "en_poste":
            collaborateurs = collaborateurs.filter(Exists(ContratCollaborateur.objects.filter(Condition_contrat_en_cours(date=aujourdhui, prefixe=""), collaborateur=OuterRef("pk"))))
        elif parametres["situation"] == "a_venir":
            collaborateurs = collaborateurs.filter(Exists(ContratCollaborateur.objects.filter(Q(date_fin__isnull=True) | Q(date_fin__gte=aujourdhui), collaborateur=OuterRef("pk"))))

        # Collaborateurs ayant un évènement dans les affectations sélectionnées (sous-affectations incluses) pendant la période
        if parametres.get("affectations"):
            arbre = Arbre()
            ids_affectations = set()
            for idaffectation in parametres["affectations"]:
                ids_affectations.add(idaffectation)
                ids_affectations.update(arbre.Get_descendants(idaffectation))
            date_min = utils_dates.ConvertDateENGtoDate(parametres["periode"].split(";")[0])
            date_max = utils_dates.ConvertDateENGtoDate(parametres["periode"].split(";")[1])
            collaborateurs = collaborateurs.filter(Exists(EvenementCollaborateur.objects.filter(
                collaborateur=OuterRef("pk"), affectation__in=ids_affectations, date_debut__date__lte=date_max, date_fin__date__gte=date_min)))

        collaborateurs = list(collaborateurs.distinct().order_by("nom", "prenom"))

        # Poste occupé, affiché sous le nom
        contrats = {}
        for contrat in ContratCollaborateur.objects.select_related("type_poste").filter(collaborateur__in=collaborateurs):
            contrats.setdefault(contrat.collaborateur_id, []).append(contrat)

        personnes = []
        for collaborateur in collaborateurs:
            url_photo = utils_miniatures.Creer_miniature(fichier=collaborateur.photo, taille=200) if collaborateur.photo else ""
            if parametres["afficher"] == "sans_photo" and url_photo:
                continue
            contrat = Situation_contrat(contrats.get(collaborateur.pk, []), aujourdhui)["contrat"]
            personnes.append({
                "id": collaborateur.pk,
                "nom": collaborateur.nom,
                "prenom": collaborateur.prenom or "",
                "initiales": ((collaborateur.prenom or collaborateur.nom)[:1] + (collaborateur.nom[:1] if collaborateur.prenom else "")).upper(),
                "infos": contrat.type_poste.nom if contrat and contrat.type_poste else "",
                "url_photo": url_photo,
            })
        return personnes
