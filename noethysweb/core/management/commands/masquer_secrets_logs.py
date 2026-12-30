# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.core.management.base import BaseCommand
from core.utils import utils_logs


class Command(BaseCommand):
    help = "Masque les mots de passe et les clés enregistrés dans les fichiers debug.log"

    def handle(self, *args, **kwargs):
        nbre, erreurs = utils_logs.Masquer_secrets()
        self.stdout.write("%d mot(s) de passe ou clé(s) masqué(s) dans les fichiers de log" % nbre)
        for chemin in erreurs:
            self.stdout.write(self.style.ERROR("Fichier inaccessible : %s" % chemin))
