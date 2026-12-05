# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Réinitialise la double authentification d'un utilisateur (téléphone et codes de secours perdus, aucun superutilisateur disponible)."

    def add_arguments(self, parser):
        parser.add_argument("nom", type=str, help="Nom d'utilisateur")

    def handle(self, *args, **kwargs):
        from core.models import Utilisateur
        from core.utils import utils_double_authentification as utils_2fa
        utilisateur = Utilisateur.objects.filter(username=kwargs["nom"], categorie="utilisateur").first()
        if not utilisateur:
            raise CommandError("Utilisateur '%s' introuvable" % kwargs["nom"])
        utils_2fa.Reinitialiser(utils_2fa.Get_double_auth(utilisateur))
        utils_2fa.Historiser(titre="Réinitialisation en ligne de commande", utilisateur=None, utilisateur_concerne=utilisateur)
        self.stdout.write(self.style.SUCCESS("La double authentification de '%s' a été réinitialisée." % utilisateur.username))
