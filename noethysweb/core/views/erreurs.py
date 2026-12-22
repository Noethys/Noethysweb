# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging, hmac
logger = logging.getLogger(__name__)
from django.shortcuts import render
from django.conf import settings


def erreur_403(request, exception=None):
    return render(request, "core/erreurs/erreur_403.html", status=403)


def erreur_404(request, exception=None):
    return render(request, "core/erreurs/erreur_404.html", status=404)


def erreur_500(request, exception=None):
    return render(request, "core/erreurs/erreur_500.html", status=500)


def erreur_axes(request, exception=None):
    return render(request, "core/erreurs/erreur_axes.html")


def Get_code_deblocage():
    """ Code de la page de déblocage : réglage CODE_DEBLOCAGE, sinon les 10 derniers caractères de URL_GESTION.
    Renvoie None (page désactivée) si le code est trop court ou si URL_GESTION a gardé sa valeur par défaut """
    code = getattr(settings, "CODE_DEBLOCAGE", None)
    if not code:
        url_gestion = settings.URL_GESTION.lower().replace("/", "")
        code = url_gestion[-10:] if url_gestion != "administrateur" else ""
    return code.lower() if len(code) >= 10 else None


def deblocage(request, code=None):
    code_attendu = Get_code_deblocage()
    if code_attendu and hmac.compare_digest(code.lower().encode("utf8"), code_attendu.encode("utf8")):
        logger.debug("Demande de reset axes par code")
        from axes.utils import reset
        reset()
        return render(request, "core/erreurs/deblocage.html")
    return render(request, "core/erreurs/erreur_500.html")
