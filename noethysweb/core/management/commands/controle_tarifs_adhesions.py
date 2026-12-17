# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Liste les tarifs réservés à des adhérents et les prestations non facturées dont l'adhésion n'est pas à jour. Aucune donnée n'est modifiée."

    def add_arguments(self, parser):
        parser.add_argument("--date_debut", type=str, nargs="?", help="Contrôler les prestations à partir de cette date (AAAA-MM-JJ). Par défaut, le premier jour du mois en cours.", default=None)

    def handle(self, *args, **kwargs):
        import datetime
        from core.models import Cotisation, Prestation, Tarif
        date_debut = datetime.date.fromisoformat(kwargs["date_debut"]) if kwargs["date_debut"] else datetime.date.today().replace(day=1)

        tarifs = Tarif.objects.filter(cotisations__isnull=False).distinct().select_related("activite", "nom_tarif", "evenement").prefetch_related("cotisations").order_by("activite__nom", "date_debut")
        if not tarifs:
            self.stdout.write(self.style.SUCCESS("Aucun tarif avec une condition d'adhésion : rien ne change sur cette installation."))
            return

        for tarif in tarifs:
            prestations = list(Prestation.objects.filter(tarif=tarif, facture__isnull=True, date__gte=date_debut).values("famille_id", "individu_id", "date", "montant"))
            dict_cotisations = {}
            for cotisation in Cotisation.objects.filter(type_cotisation__in=tarif.cotisations.all(), famille_id__in={prestation["famille_id"] for prestation in prestations}):
                dict_cotisations.setdefault(cotisation.famille_id, []).append(cotisation)
            anomalies = [prestation for prestation in prestations if not tarif.Verifie_cotisations(
                idindividu=prestation["individu_id"], date=prestation["date"], cotisations=dict_cotisations.get(prestation["famille_id"], []))]

            nom = tarif.nom_tarif.nom if tarif.nom_tarif else (tarif.evenement.nom if tarif.evenement else "")
            self.stdout.write("Tarif ID%d - %s - %s - à partir du %s - Adhésions : %s" % (tarif.pk, tarif.activite.nom, nom, tarif.date_debut.strftime("%d/%m/%Y"), ", ".join([cotisation.nom for cotisation in tarif.cotisations.all()])))
            texte = "    %d prestation(s) non facturée(s) depuis le %s, dont %d sans adhésion à jour (%.2f €, %d famille(s))" % (
                len(prestations), date_debut.strftime("%d/%m/%Y"), len(anomalies), sum([prestation["montant"] for prestation in anomalies]), len({prestation["famille_id"] for prestation in anomalies}))
            self.stdout.write(self.style.WARNING(texte) if anomalies else texte)
