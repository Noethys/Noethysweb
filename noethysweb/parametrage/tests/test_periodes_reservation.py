# -*- coding: utf-8 -*-
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Périodes de réservation du portail : état sur le portail, validation du formulaire, liste et formulaire """

import datetime
from django.test import TestCase
from django.urls import reverse
from core.models import Activite, Historique, PortailPeriode, Structure, Unite, Utilisateur, Vacance
from core.widgets import DateHeureWidget
from parametrage.forms.activites_portail_periodes import Formulaire
from parametrage.views.activites_portail_periodes import Formate_dates

MAINTENANT = datetime.datetime.now()
AUJOURDHUI = MAINTENANT.date()
JOUR = datetime.timedelta(days=1)


class Periodes_reservation(TestCase):

    def setUp(self):
        self.structure = Structure.objects.create(nom="Structure")
        self.activite = Activite.objects.create(nom="Activité", abrege="ACT", structure=self.structure, portail_reservations_affichage="TOUJOURS")
        self.utilisateur = Utilisateur.objects.create_superuser(username="test", password="Motdepasse-123!", email="test@test.fr")
        self.utilisateur.structures.add(self.structure)
        self.client.force_login(self.utilisateur, backend="django.contrib.auth.backends.ModelBackend")

    def Creer(self, **kwargs):
        valeurs = dict(activite=self.activite, nom="Période", date_debut=AUJOURDHUI, date_fin=AUJOURDHUI + 10 * JOUR)
        valeurs.update(kwargs)
        return PortailPeriode.objects.create(**valeurs)

    def Get_donnees(self, **kwargs):
        donnees = {"activite": self.activite.pk, "nom": "Période", "periode": "13/02/2027 - 28/02/2027", "type_date": "TOUTES", "affichage": "TOUJOURS",
                   "mode_consultation_choix": "NON", "types_categories": "TOUTES", "types_villes": "TOUTES"}
        donnees.update(kwargs)
        return donnees

    def test_01_etats(self):
        def Etat(**kwargs):
            periode = self.Creer(**kwargs)
            return periode.Get_etat(), periode.Is_active_today()
        visible = dict(affichage="PERIODE", affichage_date_debut=MAINTENANT - JOUR, affichage_date_fin=MAINTENANT + JOUR)
        self.assertEqual(Etat(), ("OUVERTE", True))
        self.assertEqual(Etat(**visible), ("OUVERTE", True))
        self.assertEqual(Etat(affichage="JAMAIS"), ("MASQUEE", False))
        self.assertEqual(Etat(affichage="PERIODE"), ("MASQUEE", False))
        self.assertEqual(Etat(affichage="PERIODE", affichage_date_debut=MAINTENANT + JOUR, affichage_date_fin=MAINTENANT + 2 * JOUR), ("AVENIR", False))
        self.assertEqual(Etat(affichage="PERIODE", affichage_date_debut=MAINTENANT - 2 * JOUR, affichage_date_fin=MAINTENANT - JOUR), ("TERMINEE", False))
        self.assertEqual(Etat(mode_consultation=True), ("CONSULTATION", True))
        self.assertEqual(Etat(mode_consultation=True, mode_consultation_date=MAINTENANT - JOUR), ("CONSULTATION", True))
        self.assertEqual(Etat(mode_consultation=True, mode_consultation_date=MAINTENANT + JOUR), ("OUVERTE", True))
        self.assertEqual(Etat(date_debut=AUJOURDHUI - 9 * JOUR, date_fin=AUJOURDHUI - JOUR), ("PASSEE", True))

    def test_02_dates_invalides(self):
        for periode in ("", "13/02/2027", "31/02/2027 - 01/03/2027", "13/02/2027 - ", "abc - def", "28/02/2027 - 13/02/2027"):
            form = Formulaire(self.Get_donnees(periode=periode), idactivite=self.activite.pk)
            self.assertFalse(form.is_valid(), periode)
            self.assertEqual(list(form.errors), ["periode"])
            response = self.client.post(reverse("activites_portail_periodes_ajouter", args=[self.activite.pk]), self.Get_donnees(periode=periode))
            self.assertEqual(response.status_code, 200)
        self.assertEqual(PortailPeriode.objects.count(), 0)

    def test_03_formate_dates(self):
        d = datetime.date
        self.assertEqual(Formate_dates(d(2027, 2, 13), d(2027, 2, 28)), "13 → 28 févr. 2027")
        self.assertEqual(Formate_dates(d(2026, 10, 17), d(2026, 11, 1)), "17 oct. → 1er nov. 2026")
        self.assertEqual(Formate_dates(d(2026, 12, 19), d(2027, 1, 3)), "19 déc. 2026 → 3 janv. 2027")
        self.assertEqual(Formate_dates(d(2027, 2, 13), d(2027, 2, 13)), "13 févr. 2027")

    def test_04_liste(self):
        Vacance.objects.create(nom="Eté", annee=2027, date_debut=datetime.date(2027, 7, 3), date_fin=datetime.date(2027, 8, 31))
        periode = self.Creer(nom="<script>alert(1)</script>", villes="<b>BREST</b>", types_villes="SELECTION", introduction='" onmouseover="x')
        periode.unites.add(Unite.objects.create(activite=self.activite, ordre=1, nom="<i>Unité", abrege="U"))
        self.Creer(affichage="JAMAIS")
        url = reverse("activites_portail_periodes_liste", args=[self.activite.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([p["etat"] for p in response.context["donnees_periodes"]["periodes"]], ["OUVERTE", "MASQUEE"])
        self.assertEqual(response.context["donnees_periodes"]["vacances"][0]["nom"], "Vacances d'été 2027")
        self.assertNotIn("<script>alert(1)", response.content.decode())
        self.assertNotIn("alerte_periodes", response.context)
        # Données de la liste
        contenu = str(self.client.get(url, {"draw": 1, "start": 0, "length": 25}, HTTP_X_REQUESTED_WITH="XMLHttpRequest").json()["data"])
        self.assertIn("Ouverte", contenu)
        for code in ("<script>alert", "<b>BREST", "<i>Unité", '" onmouseover="'):
            self.assertNotIn(code, contenu)
        # Réservations non autorisées sur l'activité
        self.activite.portail_reservations_affichage = "JAMAIS"
        self.activite.save()
        self.assertContains(self.client.get(url), "Les réservations ne sont pas autorisées")

    def test_05_saisie(self):
        self.assertEqual(self.client.get(reverse("activites_portail_periodes_ajouter", args=[self.activite.pk])).status_code, 200)
        self.client.post(reverse("activites_portail_periodes_ajouter", args=[self.activite.pk]),
                         self.Get_donnees(affichage="PERIODE", affichage_date_debut="11/01/2027", affichage_date_debut_heure="8h", affichage_date_fin="05/02/2027", affichage_date_fin_heure="23:59", mode_consultation_choix="DATE", mode_consultation_date="01/02/2027"))
        periode = PortailPeriode.objects.get()
        self.assertEqual((periode.date_debut, periode.date_fin), (datetime.date(2027, 2, 13), datetime.date(2027, 2, 28)))
        self.assertEqual(periode.affichage_date_debut, datetime.datetime(2027, 1, 11, 8, 0))
        self.assertEqual(periode.affichage_date_fin, datetime.datetime(2027, 2, 5, 23, 59))
        self.assertEqual(periode.mode_consultation_date, datetime.datetime(2027, 2, 1, 0, 0))
        self.assertTrue(periode.mode_consultation)
        url = reverse("activites_portail_periodes_modifier", args=[self.activite.pk, periode.pk])
        self.assertContains(self.client.get(url), 'value="13/02/2027 - 28/02/2027"')
        # Une période non modifiée n'est pas signalée dans l'historique
        self.assertNotIn("date_debut", Formulaire(self.Get_donnees(), instance=periode, idactivite=self.activite.pk).changed_data)
        self.client.post(url, self.Get_donnees(affichage="JAMAIS", periode="14/02/2027 - 20/02/2027"))
        periode.refresh_from_db()
        self.assertIn("Date de début=2027-02-14, Date de fin=2027-02-20", Historique.objects.latest("pk").detail)
        self.assertEqual((periode.date_debut, periode.date_fin), (datetime.date(2027, 2, 14), datetime.date(2027, 2, 20)))
        self.assertEqual((periode.affichage, periode.affichage_date_debut, periode.mode_consultation), ("JAMAIS", None, False))

    def test_06_date_heure(self):
        for texte, resultat in (("8", (8, 0)), ("8h", (8, 0)), ("8h15", (8, 15)), ("08:15", (8, 15)), ("815", (8, 15)), ("1730", (17, 30)), ("23", (23, 0)), ("23:59:59", (23, 59)), ("24h", None), ("8h75", None), ("abc", None), ("", None)):
            self.assertEqual(DateHeureWidget.Convertir_heure(texte), datetime.time(*resultat) if resultat else None, texte)
        # Saisies invalides ou incomplètes : erreur sur le champ et page réaffichée
        url = reverse("activites_portail_periodes_ajouter", args=[self.activite.pk])
        for date, heure in (("31/02/2027", "08:00"), ("11/01/2027", "25h"), ("", "08:00"), ("abc", "")):
            donnees = self.Get_donnees(affichage="PERIODE", affichage_date_debut=date, affichage_date_debut_heure=heure, affichage_date_fin="05/02/2027", affichage_date_fin_heure="23:59")
            response = self.client.post(url, donnees)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(list(response.context["form"].errors), ["affichage_date_debut"], (date, heure))
        self.assertEqual(PortailPeriode.objects.count(), 0)
        # Heure vide : heure par défaut du champ
        self.client.post(url, self.Get_donnees(affichage="PERIODE", affichage_date_debut="11/01/2027", affichage_date_fin="05/02/2027"))
        periode = PortailPeriode.objects.get()
        self.assertEqual((periode.affichage_date_debut, periode.affichage_date_fin), (datetime.datetime(2027, 1, 11, 8, 0), datetime.datetime(2027, 2, 5, 23, 59)))
