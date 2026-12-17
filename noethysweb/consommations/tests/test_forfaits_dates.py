# -*- coding: utf-8 -*-
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Période de validité des forfaits datés appliqués automatiquement à l'inscription """

import datetime, io
from django.contrib.messages.storage.fallback import FallbackStorage
from django.core.management import call_command
from django.test import RequestFactory
from core.models import Activite, CombiTarif, Consommation, Inscription, Ouverture, Prestation, Tarif
from consommations.tests.test_fonctions_avancees import Base
from individus.utils.utils_forfaits import Forfaits

d = datetime.date


class Forfaits_dates(Base):
    MODE = "gestion"

    def Creer(self, nom, debut, fin=None, dates=None, calendrier=False, auto=True):
        tarif = self.tarif(nom, [], 100, type_tarif="FORFAIT", forfait_saisie_auto=auto, forfait_saisie_manuelle=not auto, options="calendrier" if calendrier else None)
        CombiTarif.objects.filter(tarif=tarif).delete()
        for date in dates or []:
            CombiTarif.objects.create(tarif=tarif, type="FORFAIT", date=date).unites.add(self.journee)
        Tarif.objects.filter(pk=tarif.pk).update(date_debut=debut, date_fin=fin)
        return tarif

    def Inscrire(self, date, debut_activite=d(2020, 1, 1), **kwargs):
        """ Renvoie les forfaits appliqués pour une inscription débutant à cette date et les messages """
        Consommation.objects.all().delete()
        Prestation.objects.all().delete()
        Activite.objects.filter(pk=self.activite.pk).update(date_debut=debut_activite)
        Inscription.objects.update(date_debut=date)
        request = RequestFactory().get("/")
        request.user, request.session = self.utilisateur, {}
        request._messages = FallbackStorage(request)
        tarif = kwargs.get("tarif")
        forfaits = Forfaits(request=request, famille=self.famille.pk, activites=[self.activite.pk], individus=[self.enfant.pk], saisie_manuelle=bool(tarif), saisie_auto=not tarif)
        forfaits.Applique_forfait(mode_inscription=not tarif, selection_activite=self.activite.pk, selection_tarif=tarif.pk if tarif else None)
        self.messages = " ".join([str(message) for message in request._messages])
        return sorted(Prestation.objects.values_list("label", flat=True))

    def test_sans_consommations(self):
        self.Creer("2024", d(2023, 9, 1), d(2024, 8, 31))
        self.Creer("2026", d(2026, 9, 1), d(2027, 8, 31))
        self.Creer("2027", d(2027, 9, 1))
        for date, attendu in ((d(2026, 9, 1), "2026"), (d(2026, 12, 17), "2026"), (d(2027, 8, 31), "2026"), (d(2027, 9, 1), "2027"), (d(2024, 1, 1), "2024")):
            self.assertEqual(self.Inscrire(date), [attendu], date)
            self.assertNotIn("Aucun forfait", self.messages)

    def test_aucun_forfait(self):
        """ L'utilisateur est averti si aucun forfait ne correspond """
        self.Creer("2024", d(2023, 9, 1), d(2024, 8, 31))
        self.Creer("2027", d(2027, 9, 1))
        self.assertEqual(self.Inscrire(d(2026, 12, 17)), [])
        self.assertIn("'2024' du 01/09/2023 au 31/08/2024, '2027' à partir du 01/09/2027", self.messages)

    def test_inscription_anticipee(self):
        """ Yoga à l'année ou séjour sans consommations : inscription avant le début de l'activité """
        self.Creer("Yoga", d(2027, 9, 1))
        self.assertEqual(self.Inscrire(d(2027, 6, 15), debut_activite=d(2027, 9, 1)), ["Yoga"])
        self.assertEqual(self.Inscrire(d(2027, 6, 15), debut_activite=None), [])

    def test_dates_choisies(self):
        """ Séjour de février dans une activité permanente, inscription en décembre ou après coup """
        self.Creer("Séjour", d(2027, 2, 15), d(2027, 2, 20), dates=[d(2027, 2, 15), d(2027, 2, 16)])
        self.Creer("Ancien séjour", d(2026, 2, 15), d(2026, 2, 20), dates=[d(2027, 2, 15)])
        for date in (d(2026, 12, 17), d(2027, 2, 16), d(2027, 3, 1)):
            self.assertEqual(self.Inscrire(date), ["Séjour"], date)
            self.assertEqual(Consommation.objects.count(), 2)
        # Tarif créé après la première date du forfait
        Tarif.objects.filter(nom_tarif__nom="Séjour").update(date_debut=d(2027, 2, 16))
        self.assertEqual(self.Inscrire(d(2026, 12, 17)), ["Séjour"])

    def test_calendrier(self):
        """ Les ouvertures d'une activité permanente couvrent plusieurs années """
        Ouverture.objects.all().delete()
        for date in (d(2024, 10, 1), d(2027, 2, 15), d(2027, 2, 16)):
            Ouverture.objects.create(date=date, activite=self.activite, groupe=self.g1, unite=self.journee)
        self.Creer("2024", d(2024, 9, 1), d(2025, 8, 31), calendrier=True)
        self.Creer("2026", d(2026, 9, 1), calendrier=True)
        self.assertEqual(self.Inscrire(d(2026, 12, 17)), ["2026"])
        self.assertEqual(self.Inscrire(d(2028, 1, 1)), ["2026"])
        # Séjour : inscription anticipée
        Ouverture.objects.filter(date__lt=d(2027, 1, 1)).delete()
        Tarif.objects.filter(nom_tarif__nom="2026").update(date_debut=d(2027, 2, 15))
        self.assertEqual(self.Inscrire(d(2026, 12, 17)), ["2026"])

    def test_saisie_manuelle(self):
        """ Un forfait choisi par l'utilisateur est toujours appliqué """
        tarif = self.Creer("Manuel", d(2023, 9, 1), d(2024, 8, 31), auto=False)
        self.assertEqual(self.Inscrire(d(2026, 12, 17), tarif=tarif), ["Manuel"])

    def test_commande(self):
        def Controler(**kwargs):
            sortie = io.StringIO()
            call_command("controle_forfaits_dates", date="2026-12-17", stdout=sortie)
            return sortie.getvalue()
        self.assertIn("Aucun forfait daté automatique", Controler())
        self.Creer("2024", d(2023, 9, 1), d(2024, 8, 31))
        self.Creer("2026", d(2026, 9, 1))
        self.Creer("Séjour", d(2027, 2, 15), d(2027, 2, 20), dates=[d(2027, 2, 15)])
        texte = Controler()
        for attendu in ("2024 - du 01/09/2023 au 31/08/2024 : NON APPLIQUÉ", "2026 - à partir du 01/09/2026 : appliqué", "Séjour - du 15/02/2027 au 20/02/2027 : appliqué"):
            self.assertIn(attendu, texte)
