# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import os
from functools import lru_cache
from django.conf import settings
from django.contrib.staticfiles import finders
from django.contrib.staticfiles.storage import StaticFilesStorage
from noethysweb.version import GetVersion


@lru_cache(maxsize=1)
def Get_cle_version():
    """ Numéro de version utilisé comme clé de cache des fichiers statiques """
    try:
        return GetVersion() or "0"
    except Exception:
        return "0"


def Get_date_fichier(chemin):
    """ Date de modification d'un fichier, en hexadécimal (texte vide si le fichier est introuvable) """
    try:
        return "%x" % int(os.path.getmtime(chemin))
    except (OSError, TypeError, ValueError):
        return ""


class StaticFilesVersionnes(StaticFilesStorage):
    """ Ajoute ?v=<version>-<date du fichier> aux URL des fichiers statiques pour forcer leur rechargement après une mise à jour,
    ou dès que le fichier est modifié (par exemple avec un correctif qui ne change pas le numéro de version) """
    def Get_date(self, name):
        # En mode DEBUG, les fichiers sont servis depuis les applications et non depuis STATIC_ROOT
        try:
            chemin = finders.find(name) if settings.DEBUG else self.path(name)
        except Exception:
            return ""
        return Get_date_fichier(chemin)

    def url(self, name):
        url = super().url(name)
        if not name or "?" in url:
            return url
        date_fichier = self.Get_date(name)
        return "%s?v=%s%s" % (url, Get_cle_version(), "-%s" % date_fichier if date_fichier else "")
