# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.core.management.base import BaseCommand, CommandError
from core.utils import utils_modele_vocal


class Command(BaseCommand):
    help = "Installe le moteur (vosk-browser) et le modèle de reconnaissance vocale (Vosk, français) utilisés par la recherche vocale de la pointeuse compacte"

    def add_arguments(self, parser):
        parser.add_argument("--source", default=None, help="Archive .zip ou dossier du modèle déjà téléchargé (sinon téléchargement depuis alphacephei.com)")

    def handle(self, *args, **kwargs):
        dernier = {"message": None}

        def Progression(pourcentage, message):
            if message != dernier["message"] and (not message.startswith("Téléchargement :") or pourcentage % 10 == 0):
                self.stdout.write("%3d %% - %s" % (pourcentage, message))
                dernier["message"] = message

        try:
            resultat = utils_modele_vocal.Installer(source=kwargs.get("source"), progression=Progression)
        except Exception as erreur:
            raise CommandError(str(erreur))
        self.stdout.write(self.style.SUCCESS("Modèle vocal installé dans %s (%d mots, %.1f Mo)" % (
            utils_modele_vocal.Get_repertoire(), resultat["mots"], resultat["taille"] / 1e6)))
