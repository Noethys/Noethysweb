# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

"""
Importe un fichier NWD de modèles de documents sans passer par l'interface.

Exemples :
    python manage.py import_modeles_documents modeles.nwd --liste
    python manage.py import_modeles_documents modeles.nwd
    python manage.py import_modeles_documents modeles.nwd --modeles 12 3 --structure 2
    python manage.py import_modeles_documents modeles.nwd --dry-run

La logique d'import (contrôles de sécurité, gestion des calques de fond, renommage des doublons,
modèle par défaut) est celle de parametrage.views.modeles_documents_import_export.
"""

import os, json
from types import SimpleNamespace
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


class AnnulationDryRun(Exception):
    pass


class Command(BaseCommand):
    help = "Importe des modèles de documents à partir d'un fichier NWD"

    def add_arguments(self, parser):
        parser.add_argument("fichier", type=str, help="Chemin du fichier NWD à importer")
        parser.add_argument("--modeles", nargs="+", default=None, help="Réfs des modèles à importer (par défaut : tous)")
        parser.add_argument("--structure", type=int, default=None, help="ID de la structure associée (par défaut : toutes les structures)")
        parser.add_argument("--liste", action="store_true", help="Affiche le contenu du fichier sans rien importer")
        parser.add_argument("--dry-run", action="store_true", help="Simule l'import puis annule toutes les modifications")

    def handle(self, *args, **options):
        from core.models import Structure
        from parametrage.views.modeles_documents_import_export import Lire_fichier, Importer, ErreurImport, DICT_LABELS_CATEGORIES

        chemin = options["fichier"]
        if not os.path.isfile(chemin):
            raise CommandError("Le fichier '%s' est introuvable." % chemin)

        # Lecture et validation du fichier
        try:
            with open(chemin, "rb") as f:
                dict_modeles = Lire_fichier(File(f))
        except ErreurImport as erreur:
            raise CommandError(str(erreur))
        if not dict_modeles:
            raise CommandError("Le fichier ne contient aucun modèle.")

        # Affichage du contenu
        if options["liste"]:
            self.stdout.write("Modèles contenus dans le fichier :")
            for ref, modele in sorted(dict_modeles.items(), key=lambda x: (x[1]["categorie"] == "fond", x[1]["nom"])):
                fond = " [fond : %s]" % modele["fond"] if modele.get("fond") is not None else ""
                self.stdout.write("  - réf %s : %s (%s)%s" % (ref, modele["nom"], DICT_LABELS_CATEGORIES[modele["categorie"]], fond))
            return

        # Sélection des modèles
        selection = [str(ref) for ref in options["modeles"]] if options["modeles"] else list(dict_modeles.keys())
        inconnus = [ref for ref in selection if ref not in dict_modeles]
        if inconnus:
            raise CommandError("Réf(s) absente(s) du fichier : %s. Utilisez --liste pour voir le contenu." % ", ".join(inconnus))

        # Structure associée
        structure = None
        if options["structure"] is not None:
            structure = Structure.objects.filter(pk=options["structure"]).first()
            if not structure:
                raise CommandError("La structure ID %s n'existe pas." % options["structure"])

        # Requête simulée : en ligne de commande, toutes les structures sont accessibles
        request = SimpleNamespace(user=type("UtilisateurCLI", (), {"structures": Structure.objects, "__str__": lambda self: "manage.py"})())

        try:
            with transaction.atomic():
                with open(chemin, "rb") as f:
                    resultat = Importer(request, {"fichier": File(f), "selection_modeles_importables": json.dumps(selection),
                                                  "selection_structure": structure})
                if options["dry_run"]:
                    raise AnnulationDryRun(resultat["nbre_modeles"])
        except AnnulationDryRun as resultat_simulation:
            self.stdout.write(self.style.WARNING("Simulation : %s modèle(s) auraient été créés. Aucune modification enregistrée." % resultat_simulation.args[0]))
            return
        except ErreurImport as erreur:
            raise CommandError(str(erreur))

        self.stdout.write(self.style.SUCCESS("Import terminé : %s modèle(s) créé(s)." % resultat["nbre_modeles"]))
