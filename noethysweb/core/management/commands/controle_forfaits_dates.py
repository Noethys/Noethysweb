# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Liste les forfaits datés automatiques des activités en cours et indique s'ils s'appliquent à une inscription débutant à une date donnée. Aucune donnée n'est modifiée."

    def add_arguments(self, parser):
        parser.add_argument("--date", type=str, nargs="?", help="Date de début de l'inscription (AAAA-MM-JJ). Par défaut, la date du jour.", default=None)

    def handle(self, *args, **kwargs):
        import datetime
        from django.db.models import Max, Min, Q
        from core.models import Activite, CombiTarif, Ouverture, Tarif
        date = datetime.date.fromisoformat(kwargs["date"]) if kwargs["date"] else datetime.date.today()

        # Mêmes forfaits que ceux recherchés à l'inscription
        tarifs = Tarif.objects.select_related("nom_tarif").filter(type="FORFAIT", forfait_saisie_auto=True, forfait_saisie_manuelle=False).order_by("date_debut", "pk")
        activites = Activite.objects.filter(Q(date_fin__isnull=True) | Q(date_fin__gte=date), pk__in=tarifs.order_by().values("activite")).order_by("nom")
        if not activites:
            self.stdout.write(self.style.SUCCESS("Aucun forfait daté automatique dans les activités en cours : rien ne change sur cette installation."))
            return

        for activite in activites:
            self.stdout.write("%s (ID%d)" % (activite.nom, activite.pk))
            for tarif in tarifs.filter(activite=activite):
                # Dates des consommations créées par le forfait
                calendrier = bool(tarif.options and "calendrier" in tarif.options)
                dates = CombiTarif.objects.filter(tarif=tarif).aggregate(debut=Min("date"), fin=Max("date"))
                if calendrier:
                    dates_ouvertures = Ouverture.objects.filter(activite=activite).aggregate(debut=Min("date"), fin=Max("date"))
                    dates = dates_ouvertures if dates_ouvertures["debut"] else dates
                valide = tarif.Verifie_dates_forfait(dates_consommations=(dates["debut"], dates["fin"]) if dates["debut"] else None, calendrier=calendrier, date_inscription=date, date_debut_activite=activite.date_debut)
                periode = "à partir du %s" % tarif.date_debut.strftime("%d/%m/%Y")
                if tarif.date_fin:
                    periode = "du %s au %s" % (tarif.date_debut.strftime("%d/%m/%Y"), tarif.date_fin.strftime("%d/%m/%Y"))
                texte = "    Tarif ID%d - %s - %s : %s" % (tarif.pk, tarif.nom_tarif.nom if tarif.nom_tarif else "", periode, "appliqué" if valide else "NON APPLIQUÉ (hors période)")
                self.stdout.write(texte if valide else self.style.WARNING(texte))
