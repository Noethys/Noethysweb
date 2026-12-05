# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json
from django.conf import settings
from django.http import HttpResponse, JsonResponse, Http404
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import cache_control, never_cache
from portail.utils import utils_pwa
from noethysweb.version import GetVersion


@cache_control(max_age=3600)
def manifest(request):
    """ Manifest de l'application installable """
    parametres_portail = utils_pwa.Get_parametres_portail()
    if not parametres_portail.get("pwa_actif", False):
        raise Http404

    organisateur = utils_pwa.Get_organisateur()
    nom = (organisateur.nom if organisateur and organisateur.nom else "Portail famille").strip()
    nom_court = (parametres_portail.get("pwa_nom_court") or nom).strip()[:30]
    url_portail = reverse("portail_accueil")
    version = utils_pwa.Get_version_icones()

    donnees = {
        "id": url_portail,
        "name": nom,
        "short_name": nom_court,
        "description": "Portail famille %s" % nom,
        "lang": "fr",
        "dir": "ltr",
        "start_url": url_portail,
        "scope": url_portail,
        "display": "standalone",
        "background_color": "#ffffff",
        "theme_color": utils_pwa.COULEUR_THEME,
        "icons": [
            {"src": "%s?v=%s" % (reverse("portail_pwa_icone", args=[192]), version), "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": "%s?v=%s" % (reverse("portail_pwa_icone", args=[512]), version), "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": "%s?v=%s" % (reverse("portail_pwa_icone_maskable", args=[512]), version), "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }
    return JsonResponse(donnees, content_type="application/manifest+json", json_dumps_params={"ensure_ascii": False})


@never_cache
def service_worker(request):
    """ Service worker du portail. Si l'application est désactivée, renvoie un service worker qui se désinstalle """
    url_portail = reverse("portail_accueil")
    racine = "/" + settings.URL_ROOT.strip("/") + "/" if settings.URL_ROOT.strip("/") else "/"
    context = {
        "actif": utils_pwa.Is_actif(),
        "version": GetVersion(),
        "url_portail": url_portail,
        "url_hors_ligne": reverse("portail_pwa_hors_ligne"),
        "url_static": settings.STATIC_URL,
        "prefixes_exclus": json.dumps([racine + prefixe for prefixe in utils_pwa.Get_prefixes_exclus()]),
    }
    return render(request, "portail/pwa/sw.js", context, content_type="application/javascript; charset=utf-8")


@cache_control(max_age=86400)
def hors_ligne(request):
    """ Page affichée par le service worker en l'absence de réseau """
    organisateur = utils_pwa.Get_organisateur()
    return render(request, "portail/pwa/hors_ligne.html", {"organisateur": organisateur})


@cache_control(public=True, max_age=86400)
def icone(request, taille=192, variante="any"):
    """ Icône de l'application générée à partir de l'icône ou du logo de l'organisateur """
    if taille not in utils_pwa.TAILLES_ICONES or variante not in utils_pwa.MARGES or not utils_pwa.Is_actif():
        raise Http404
    return HttpResponse(utils_pwa.Get_icone_png(taille=taille, variante=variante), content_type="image/png")
