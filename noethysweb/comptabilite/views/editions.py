# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json
from django.http import JsonResponse
from django.template.loader import render_to_string
from django.views.generic import TemplateView
from core.views.base import CustomView
from comptabilite.forms.editions import Formulaire
from comptabilite.utils import utils_editions

NBRE_LIGNES_APERCU = 500


def Get_document(request):
    """ Renvoie (document, paramètres) ou une JsonResponse d'erreur """
    form = Formulaire(request.POST, request=request)
    if not form.is_valid():
        erreurs = ["%s : %s" % (form.fields[champ].label, erreur[0].message) for champ, erreur in form.errors.as_data().items() if champ in form.fields]
        return JsonResponse({"erreur": " ".join(erreurs)}, status=401)
    try:
        return utils_editions.Get_document(form.cleaned_data, request.user), form.cleaned_data
    except utils_editions.Erreur_edition as erreur:
        return JsonResponse({"erreur": str(erreur)}, status=401)


def Apercu(request):
    resultat = Get_document(request)
    if isinstance(resultat, JsonResponse):
        return resultat
    document, parametres = resultat
    lignes = [{"type": ligne["type"], "cellules": [{"texte": texte, "nombre": colonne["format"] != "texte"} for texte, colonne in zip(document.Get_textes(ligne), document.colonnes)]}
              for ligne in document.lignes[:NBRE_LIGNES_APERCU]]
    return JsonResponse({"html": render_to_string("comptabilite/editions_apercu.html", {"document": document, "lignes": lignes, "tronque": len(document.lignes) > NBRE_LIGNES_APERCU, "nbre_max": NBRE_LIGNES_APERCU})})


def Generer(request):
    resultat = Get_document(request)
    if isinstance(resultat, JsonResponse):
        return resultat
    document, parametres = resultat

    # Excel
    if request.POST.get("format") == "xlsx":
        return JsonResponse({"nom_fichier": utils_editions.Exporter_xlsx(document, nom_fichier=parametres["document"])})

    # PDF
    from comptabilite.utils import utils_impression_editions
    impression = utils_impression_editions.Impression(titre=document.titre, dict_donnees={"document": document, "orientation": parametres["orientation"]}, request=request)
    return JsonResponse({"nom_fichier": impression.Get_nom_fichier()})


class View(CustomView, TemplateView):
    menu_code = "editions_comptables"
    template_name = "comptabilite/editions.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context["page_titre"] = "Éditions comptables"
        context["box_titre"] = "Éditions comptables"
        context["box_introduction"] = "Choisissez un document et ses paramètres. L'aperçu se met à jour automatiquement et correspond au document qui sera généré."
        # Document et budget transmis par une autre page
        initial = {champ: self.request.GET[champ] for champ in ("document", "budget_edite") if self.request.GET.get(champ)}
        context["form"] = Formulaire(request=self.request, initial=initial)
        context["editions"] = json.dumps({code: {"champs": edition["champs"], "orientation": edition["orientation"]} for code, edition in utils_editions.EDITIONS.items()})
        return context
