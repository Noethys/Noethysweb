# -*- coding: utf-8 -*-
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Délais de réservation du portail par jour de la semaine, avec distinction des périodes scolaires et des vacances.
Les dates sont relatives à aujourd'hui pour que les tests restent valables dans le temps. """

import datetime
from django.test import SimpleTestCase
from core.models import Activite, Ouverture, PortailPeriode, Vacance, Consommation
from consommations.tests.test_double_inscription import Base, Grille
from parametrage.forms.activites_portail_reservations import Formulaire
from portail.templatetags.planning import is_ajout_allowed, is_suppression_allowed, is_annulation_sans_frais
from portail.utils.utils_delais import Get_delai_applicable, Is_distinction_vacances

AUJOURDHUI = datetime.date.today()
# Deux dates du même jour de la semaine, à 10 jours au moins : l'une en période scolaire, l'autre en vacances
D_SCOLAIRE = AUJOURDHUI + datetime.timedelta(days=14)
D_VACANCES = AUJOURDHUI + datetime.timedelta(days=21)
JOUR = D_SCOLAIRE.weekday()


class Lecture_delais(SimpleTestCase):

    def test_01_anciens_formats(self):
        for vacances in (False, True):
            self.assertEqual(Get_delai_applicable("2#09:30", 0, vacances), (2, "09:30"))
            self.assertEqual(Get_delai_applicable("2#09:30#exclure_weekends#exclure_jours26#jour0=3@10:00", 0, vacances), (3, "10:00"))
            self.assertEqual(Get_delai_applicable("2#09:30#exclure_jours26#jour0=3@10:00", 2, vacances), (2, "09:30"))
            self.assertIsNone(Get_delai_applicable("2#09:30#jour0=-1@", 0, vacances))
            self.assertIsNone(Get_delai_applicable(None, 0, vacances))
            self.assertIsNone(Get_delai_applicable("-1", 0, vacances))
        self.assertFalse(Is_distinction_vacances("2#09:30#exclure_jours26#jour0=3@10:00"))

    def test_02_scolaire_et_vacances(self):
        delai = "2#09:30#scol0=1003@10:00#vac0=15@18:00#vac1=-1@"
        self.assertTrue(Is_distinction_vacances(delai))
        self.assertEqual(Get_delai_applicable(delai, 0, False), (1003, "10:00"))
        self.assertEqual(Get_delai_applicable(delai, 0, True), (15, "18:00"))
        self.assertEqual(Get_delai_applicable(delai, 1, False), (2, "09:30"))
        self.assertIsNone(Get_delai_applicable(delai, 1, True))


class Delais_vacances(Base):

    def setUp(self):
        super(Delais_vacances, self).setUp()
        Vacance.objects.all().delete()
        Vacance.objects.create(nom="Noël", annee=D_VACANCES.year, date_debut=D_VACANCES, date_fin=D_VACANCES)
        for date in (D_SCOLAIRE, D_VACANCES):
            for unite in (self.journee, self.repas):
                Ouverture.objects.create(date=date, activite=self.activite, groupe=self.g1, unite=unite)
        self.periode = PortailPeriode.objects.create(activite=self.activite, nom="Période relative", date_debut=AUJOURDHUI, date_fin=AUJOURDHUI + datetime.timedelta(days=60))

    def Parametrer(self, **valeurs):
        Activite.objects.filter(pk=self.activite.pk).update(**valeurs)
        self.activite.refresh_from_db()

    def grille(self, inscriptions=None, mode=None):
        return Grille(self, inscriptions or [self.ins1], mode=mode or "portail", periode=self.periode)

    def data(self):
        return self.grille().Get_vue(self.enfant).Get_data_planning()

    # ---------------- Application ----------------

    def test_10_vacances_bloquees(self):
        self.Parametrer(portail_reservations_limite="2#09:30#scol%d=5@09:30#vac%d=30@18:00" % (JOUR, JOUR))
        self.assertTrue(is_ajout_allowed(D_SCOLAIRE, self.data()))
        self.assertFalse(is_ajout_allowed(D_VACANCES, self.data()))
        self.assertFalse(is_suppression_allowed(D_VACANCES, self.data()))  # Identique au délai d'ajout

    def test_11_vacances_sans_delai(self):
        self.Parametrer(portail_reservations_limite="60#09:30#vac%d=-1@" % JOUR)
        self.assertFalse(is_ajout_allowed(D_SCOLAIRE, self.data()))
        self.assertTrue(is_ajout_allowed(D_VACANCES, self.data()))

    def test_12_ancien_format_inchange(self):
        self.Parametrer(portail_reservations_limite="2#09:30#jour%d=30@18:00" % JOUR)
        self.assertFalse(is_ajout_allowed(D_SCOLAIRE, self.data()))
        self.assertFalse(is_ajout_allowed(D_VACANCES, self.data()))

    def test_13_annulation_tardive(self):
        self.Parametrer(portail_reservations_limite_suppr="2#09:30", portail_reservations_limite_absenti="5#09:30#vac%d=30@18:00" % JOUR)
        self.assertTrue(is_annulation_sans_frais(D_SCOLAIRE, self.data()))
        self.assertFalse(is_annulation_sans_frais(D_VACANCES, self.data()))

    def test_14_controle_serveur(self):
        """ Suppressions envoyées par la famille : libre en période scolaire, bloquée ou tardive en vacances """
        for valeurs, etat_vacances in (
            ({"portail_reservations_limite_suppr": "2#09:30#vac%d=30@18:00" % JOUR}, "reservation"),
            ({"portail_reservations_limite_suppr": "2#09:30", "portail_reservations_limite_absenti": "5#09:30#vac%d=30@18:00" % JOUR}, "absenti")):
            self.Parametrer(**valeurs)
            Consommation.objects.all().delete()
            for date in (D_SCOLAIRE, D_VACANCES):
                self.creer_conso(self.ins1, str(date), self.journee)
            g = self.grille()
            for date in (D_SCOLAIRE, D_VACANCES):
                g.supprimer(self.ins1, str(date), self.journee)
            g.enregistrer()
            self.assertEqual(list(Consommation.objects.values_list("date", "etat")), [(D_VACANCES, etat_vacances)])

    # ---------------- Paramétrage ----------------

    def Get_formulaire(self, **valeurs):
        """ Renvoie le formulaire réaffiché à l'identique puis soumis avec les valeurs modifiées """
        donnees = {}
        form = Formulaire(instance=self.activite)
        for nom, champ in form.fields.items():
            valeur = form.initial.get(nom, champ.initial)
            if valeur is None or valeur is False or valeur == []:
                continue
            donnees[nom] = valeur.strftime("%H:%M") if isinstance(valeur, (datetime.datetime, datetime.time)) else valeur
        donnees.update({"portail_reservations_affichage": "TOUJOURS", "portail_afficher_dates_passees": 0, "validation_type": "AUTOMATIQUE", "reattribution_delai": 2})
        donnees.update(valeurs)
        return Formulaire(data={nom: valeur for nom, valeur in donnees.items() if valeur is not None}, instance=self.activite)

    def test_20_aller_retour(self):
        for delai in ("2#09:30#exclure_weekends#exclure_jours26#jour0=1003@10:00#jour5=-1@",
                      "2#09:30#scol0=1003@10:00#scol4=0@08:00#vac0=15@18:00#vac5=-1@"):
            self.Parametrer(portail_reservations_limite=delai, portail_reservations_limite_suppr=delai)
            form = self.Get_formulaire()
            self.assertTrue(form.is_valid(), form.errors)
            activite = form.save()
            self.assertEqual(activite.portail_reservations_limite, delai)
            self.assertEqual(activite.portail_reservations_limite_suppr, delai)

    def test_21_case_vacances_decochee(self):
        self.Parametrer(portail_reservations_limite="2#09:30#scol0=3@10:00#vac0=15@18:00")
        form = self.Get_formulaire(delais_vacances_ajout=None)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().portail_reservations_limite, "2#09:30#jour0=3@10:00")

    def test_22_heure_manquante(self):
        form = self.Get_formulaire(limite_delai_ajout=2, limite_heure_ajout="09:30", delais_jours_ajout=True, delais_vacances_ajout=True, delai_vac3_ajout=15)
        self.assertFalse(form.is_valid())
        self.assertIn("heure_vac3_ajout", form.errors)

    def test_23_longueur_maximale(self):
        valeurs = {"limite_delai_ajout": 1000, "limite_heure_ajout": "09:30", "exclure_weekends_ajout": True, "exclure_feries_ajout": True,
                   "exclure_jours_ajout": list(range(7)), "delais_jours_ajout": True, "delais_vacances_ajout": True}
        for colonne in ("jour", "vac"):
            for num_jour in range(7):
                valeurs.update({"delai_%s%d_ajout" % (colonne, num_jour): 4010, "heure_%s%d_ajout" % (colonne, num_jour): "18:00"})
        form = self.Get_formulaire(**valeurs)
        self.assertTrue(form.is_valid(), form.errors)
        longueur = len(form.save().portail_reservations_limite)
        self.assertGreater(longueur, 200)
        self.assertLessEqual(longueur, Activite._meta.get_field("portail_reservations_limite").max_length)

    def test_24_coherence_annulation_tardive(self):
        base = {"limite_delai_suppr": 2, "limite_heure_suppr": "09:30", "limite_delai_absenti": 5, "limite_heure_absenti": "09:30"}
        vacances = {"delais_jours_suppr": True, "delais_vacances_suppr": True, "delai_vac0_suppr": 15, "heure_vac0_suppr": "18:00"}
        self.assertTrue(self.Get_formulaire(**base).is_valid())
        form = self.Get_formulaire(**base, **vacances)
        self.assertFalse(form.is_valid())
        self.assertIn("Jours concernés : lundi (vacances)", form.errors["limite_delai_absenti"][0])
        form = self.Get_formulaire(**base, **vacances, delais_jours_absenti=True, delais_vacances_absenti=True, delai_vac0_absenti=20, heure_vac0_absenti="18:00")
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().portail_reservations_limite_absenti, "5#09:30#vac0=20@18:00")

    def test_25_avertissement_calendrier(self):
        self.assertIsNone(Formulaire(instance=self.activite).avertissement_vacances)
        PortailPeriode.objects.filter(pk=self.periode.pk).update(date_fin=AUJOURDHUI + datetime.timedelta(days=200))
        self.assertIn("ne sont enregistrées que jusqu'au", Formulaire(instance=self.activite).avertissement_vacances)
        Vacance.objects.all().delete()
        self.assertIn("Aucune période de vacances", Formulaire(instance=self.activite).avertissement_vacances)
