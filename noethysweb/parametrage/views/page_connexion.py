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
from core.models import ImageFond, Organisateur
from core.utils import utils_page_connexion


MOIS_ABREGES = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def Formate_jour(mois_jour=(1, 1)):
    mois, jour = mois_jour
    return "%s%s %s" % (jour, "er" if jour == 1 else "", MOIS_ABREGES[mois - 1])


@method_decorator(never_cache, name="dispatch")
class View(CustomView, TemplateView):
    """ Paramétrage > Connexion > Page de connexion (réservé aux superutilisateurs) """
    menu_code = "page_connexion"
    template_name = "parametrage/page_connexion.html"
    compatible_demo = False

    def test_func_page(self):
        return self.request.user.is_superuser

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context["page_titre"] = "Page de connexion"
        context["box_titre"] = "Paramétrage de la page de connexion"
        context["box_introduction"] = "Personnalisez la page de connexion de l'espace professionnels et celle du portail famille : affichage du nom de l'organisateur et fond d'écran. Un aperçu vous permet de visualiser le résultat avant d'enregistrer. Les paramètres propres à la page de connexion du portail famille se trouvent dans le menu Paramétrage > Portail > Paramètres généraux."
        context["parametres"] = kwargs.get("parametres", utils_page_connexion.Get_parametres())
        context["erreur"] = kwargs.get("erreur", None)
        context["types_fond"] = utils_page_connexion.TYPES_FOND
        context["fonds_animes"] = utils_page_connexion.Get_fonds_animes()
        context["images"] = [image for image in ImageFond.objects.all().order_by("titre") if image.image]
        context["organisateur"] = Organisateur.objects.filter(pk=1).first()

        # Saisons
        saison_en_cours = utils_page_connexion.Get_saison()
        labels_fonds = {fond["code"]: fond["label"] for fond in context["fonds_animes"]}
        context["saisons"] = [{
            "code": saison["code"],
            "label": saison["label"],
            "periode": "%s → %s" % (Formate_jour(saison["debut"]), Formate_jour(saison["fin"])),
            "fond": saison["fond"] if saison["fond"] in labels_fonds else None,
            "label_fond": labels_fonds.get(saison["fond"]),
            "en_cours": saison_en_cours is not None and saison["code"] == saison_en_cours["code"],
        } for saison in utils_page_connexion.SAISONS]
        context["saison_en_cours"] = saison_en_cours

        # Données de l'aperçu
        context["donnees_apercu"] = {
            "fonds": {fond["code"]: {"label": fond["label"], "couleur_primaire": fond["couleur_primaire"],
                                     "couleur_primaire_survol": fond["couleur_primaire_survol"], "fond_css": fond["fond_css"]} for fond in context["fonds_animes"]},
            "images": {str(image.pk): image.image.url for image in context["images"]},
            "saisons": [{"code": saison["code"], "label": saison["label"], "fond": saison["fond"], "en_cours": saison["en_cours"]} for saison in context["saisons"]],
            "fond_defaut": utils_page_connexion.FOND_ANIME_DEFAUT,
        }
        return context

    def post(self, request, *args, **kwargs):
        type_fond = request.POST.get("type_fond")
        fond_anime = request.POST.get("fond_anime") or utils_page_connexion.FOND_ANIME_DEFAUT
        idimage_fond = request.POST.get("idimage_fond") or "0"
        parametres = {
            "afficher_nom_organisateur": request.POST.get("afficher_nom_organisateur") == "on",
            "type_fond": type_fond,
            "fond_anime": fond_anime,
            "saisonnier": request.POST.get("saisonnier") == "on",
            "idimage_fond": int(idimage_fond) if idimage_fond.isdigit() else 0,
        }

        # Contrôles
        erreur = None
        if type_fond not in dict(utils_page_connexion.TYPES_FOND):
            erreur = "Veuillez sélectionner un type de fond d'écran."
        elif type_fond == "anime" and not utils_page_connexion.Get_fond_anime(fond_anime):
            erreur = "Veuillez sélectionner un fond animé."
        elif type_fond == "image" and not ImageFond.objects.filter(pk=parametres["idimage_fond"]).exists():
            erreur = "Veuillez sélectionner une image dans la banque d'images de fond."
        if erreur:
            return self.render_to_response(self.get_context_data(erreur=erreur, parametres=parametres))

        utils_page_connexion.Set_parametres(parametres)
        logger.debug("Paramétrage de la page de connexion modifié par %s : %s" % (request.user, parametres))
        messages.add_message(request, messages.SUCCESS, "Le paramétrage de la page de connexion a été enregistré")
        return HttpResponseRedirect(reverse("page_connexion"))
