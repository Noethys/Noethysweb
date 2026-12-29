# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json
from django.contrib import messages
from django.http import JsonResponse, QueryDict
from django.template.loader import render_to_string
from django.views.generic import TemplateView
from core.views import profil_configuration
from core.views.base import CustomView
from facturation.utils import utils_export_generique as moteur
from comptabilite.forms.export_ecritures_tresorerie import Formulaire, CATEGORIE_PROFIL, CHAMPS_FORMAT
from comptabilite.utils import utils_export_tresorerie


def Get_erreurs(form=None):
    return ["%s : %s" % (form.fields[champ].label or "Colonnes", erreur[0].message) for champ, erreur in form.errors.as_data().items() if champ in form.fields]


def get_data_profil(donnees=None, request=None):
    """ Données à mémoriser dans le profil de configuration (appelée par le widget Profil_configuration) """
    form = Formulaire(QueryDict(donnees), request=request)
    if not form.is_valid():
        return JsonResponse({"erreur": Get_erreurs(form)}, status=401)
    # La période et le profil ne font pas partie du profil
    data = {champ: valeur for champ, valeur in form.cleaned_data.items() if champ not in ("profil", "periode")}
    data["colonnes"] = json.dumps(data["colonnes"])
    for champ in ("comptes", "categories_exclues"):
        data[champ] = [objet.pk for objet in data[champ]]
    return data


def Get_exporter(request):
    """ Renvoie (exporter, nom du profil) ou une JsonResponse d'erreur """
    form = Formulaire(request.POST, request=request)
    if not form.is_valid():
        return JsonResponse({"erreur": " ".join(Get_erreurs(form))}, status=401)
    profil = form.cleaned_data.get("profil")
    return utils_export_tresorerie.Exporter(request=request, options=form.cleaned_data), profil.nom if profil else "ecritures_tresorerie"


def Apercu(request):
    resultat = Get_exporter(request)
    if isinstance(resultat, JsonResponse):
        return resultat
    exporter, nom_profil = resultat
    controle = exporter.Get_controle()
    fichier = exporter.Get_apercu(nbre_lignes=20) if controle["nbre_lignes"] else None
    return JsonResponse({"html": render_to_string("comptabilite/export_ecritures_tresorerie_apercu.html", {"controle": controle, "fichier": fichier, "erreurs": exporter.erreurs}, request=request)})


def Exporter(request):
    """ Génère le fichier. S'il manque des comptes comptables, une confirmation est demandée """
    resultat = Get_exporter(request)
    if isinstance(resultat, JsonResponse):
        return resultat
    exporter, nom_profil = resultat
    if request.POST.get("confirmation") != "1":
        nbre = exporter.Get_controle()["nbre_sans_compte"]
        if nbre:
            return JsonResponse({"confirmation": "%d ligne%s sans compte comptable. Le fichier risque d'être refusé par votre logiciel de comptabilité. Souhaitez-vous quand même l'exporter ?" % (nbre, "s sont" if nbre > 1 else " est")})
    nom_fichier = exporter.Generer(nom_profil=nom_profil)
    if not nom_fichier:
        return JsonResponse({"erreur": " ".join(exporter.erreurs)}, status=401)
    return JsonResponse({"nom_fichier": nom_fichier})


class View(CustomView, TemplateView):
    menu_code = "export_ecritures_tresorerie"
    template_name = "comptabilite/export_ecritures_tresorerie.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context["page_titre"] = "Exporter les écritures"
        context["box_titre"] = "Exporter les écritures de trésorerie"
        context["box_introduction"] = "Chaque opération devient une écriture équilibrée : le compte de la banque d'un côté, le compte de chaque catégorie de l'autre."
        context["presets"] = json.dumps([{"code": code, "label": preset["label"], "parametres": moteur.Get_preset(code)} for code, preset in moteur.PRESETS.items()])
        context["champs_format"] = json.dumps(CHAMPS_FORMAT)
        if "form" not in context:
            context["form"] = Formulaire(request=self.request)
        return context

    def post(self, request, **kwargs):
        """ Le formulaire n'est envoyé en POST classique que pour appliquer un profil. La période en cours est conservée """
        profil = profil_configuration.Get_profil(request, CATEGORIE_PROFIL, request.POST.get("profil")) if request.POST.get("profil") else None
        if not profil:
            return self.render_to_response(self.get_context_data())
        try:
            donnees = json.loads(profil.parametre or "{}")
        except ValueError:
            donnees = {}
        if not isinstance(donnees, dict) or not donnees:
            donnees = {}
            messages.add_message(request, messages.WARNING, "Le profil « %s » ne contient aucun paramètre enregistré. Réglez les paramètres puis choisissez « Enregistrer les modifications » dans le menu du profil." % profil.nom)
        donnees["profil"] = profil.pk
        periode = Formulaire.base_fields["periode"].widget.value_from_datadict(request.POST, {}, "periode")
        if periode:
            donnees["periode"] = periode
        return self.render_to_response(self.get_context_data(form=Formulaire(initial=donnees, request=request)))
