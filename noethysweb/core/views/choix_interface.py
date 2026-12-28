# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Fenêtre « Choisissez votre interface », affichée une fois à chaque utilisateur sur la page d'accueil.

L'option d'interface « choix-interface » de l'utilisateur contient :
    - une chaîne vide si l'utilisateur n'a pas encore répondu
    - une date (AAAA-MM-JJ) à partir de laquelle la question doit être reposée
    - "fait" si la question ne doit plus être posée
Pour reposer la question à tous les utilisateurs (après l'ajout de nouveaux styles par exemple), il suffit de supprimer
les enregistrements de la table Parametre dont le nom est « choix-interface ».
"""

import datetime
from django.contrib import messages
from django.http import JsonResponse
from django.utils import formats
from core.utils import utils_styles_interface
from core.views.base import Enregistrer_option

OPTION = "choix-interface"
VALEUR_FAIT = "fait"
DELAI_RAPPEL = 7  # Nombre de jours avant de reposer la question
CLE_SESSION_PLUS_TARD = "choix_interface_plus_tard"


def Get_date_rappel(options_interface={}):
    """ Renvoie la date à laquelle la question doit être reposée, ou None """
    try:
        return datetime.date.fromisoformat(options_interface.get(OPTION) or "")
    except ValueError:
        return None


def Get_contexte(request=None, options_interface={}):
    """ Renvoie les données de la fenêtre, ou None si elle ne doit pas être affichée """
    if options_interface.get(OPTION) == VALEUR_FAIT or request.session.get(CLE_SESSION_PLUS_TARD):
        return None
    date_rappel = Get_date_rappel(options_interface)
    if date_rappel and date_rappel > datetime.date.today():
        return None
    return {"rappel": date_rappel is not None}


def Enregistrer(request):
    """ Enregistre la réponse de l'utilisateur. Sans style, la fenêtre a été fermée sans choisir """
    code_style = request.POST.get("style", "")
    redemander = request.POST.get("redemander") == "true"

    if code_style and code_style not in [style["code"] for style in utils_styles_interface.STYLES]:
        return JsonResponse({"erreur": "Ce style d'interface n'existe pas."}, status=400)

    texte_rappel = "La question vous sera reposée à la prochaine connexion."
    if redemander:
        date_rappel = datetime.date.today() + datetime.timedelta(days=DELAI_RAPPEL)
        texte_rappel = "La question vous sera reposée à partir du %s." % formats.date_format(date_rappel, "j F")
        Enregistrer_option(request, nom=OPTION, valeur=date_rappel.isoformat())
    elif code_style:
        texte_rappel = "Vous pouvez en changer dans les options d'affichage."
        Enregistrer_option(request, nom=OPTION, valeur=VALEUR_FAIT)
    else:
        request.session[CLE_SESSION_PLUS_TARD] = True

    if not code_style:
        return JsonResponse({"recharger": False, "message": texte_rappel})

    # La page n'est rechargée que si le style change
    recharger = code_style != request.POST.get("style_actuel")
    Enregistrer_option(request, nom="style-interface", valeur=code_style)
    message = "Interface %s %s. %s" % (utils_styles_interface.Get_style(code_style)["label"], "appliquée" if recharger else "conservée", texte_rappel)
    if recharger:
        messages.add_message(request, messages.SUCCESS, message)
    return JsonResponse({"recharger": recharger, "message": message})
