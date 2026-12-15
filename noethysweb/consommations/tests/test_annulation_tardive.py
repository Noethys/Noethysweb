# -*- coding: utf-8 -*-
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Annulation tardive sur le portail famille : au-delà du délai d'annulation sans frais (et tant que le délai
de suppression n'est pas dépassé), une réservation supprimée par la famille est conservée en absence injustifiée.
Les dates sont relatives à aujourd'hui pour que les tests restent valables dans le temps. """

import datetime
from django.test import TestCase, RequestFactory
from core.models import Activite, Consommation, Prestation, Facture, Historique, Tarif, Ouverture, PortailPeriode
from consommations.tests.test_double_inscription import Base, Grille
from parametrage.forms.activites_portail_reservations import Formulaire as Formulaire_parametres
from portail.templatetags.planning import is_annulation_sans_frais, is_suppression_allowed

AUJOURDHUI = datetime.date.today()
D_LIBRE = str(AUJOURDHUI + datetime.timedelta(days=40))    # Annulation sans frais possible (délai J-20 non atteint)
D_TARDIVE = str(AUJOURDHUI + datetime.timedelta(days=15))  # J-20 dépassé, J-5 non atteint : annulation tardive
D_BLOQUEE = str(AUJOURDHUI + datetime.timedelta(days=3))   # J-5 dépassé : suppression impossible
DELAI_SUPPR, DELAI_ABSENTI = "5#08:00", "20#08:00"


class Annulation_tardive(Base):

    def setUp(self):
        super(Annulation_tardive, self).setUp()
        # Remplace les dates fixes de la classe de base par des dates relatives
        for date in (D_LIBRE, D_TARDIVE, D_BLOQUEE):
            for groupe in (self.g1, self.g2):
                for unite in (self.journee, self.repas):
                    Ouverture.objects.create(date=date, activite=self.activite, groupe=groupe, unite=unite)
        self.periode = PortailPeriode.objects.create(activite=self.activite, nom="Période relative", date_debut=AUJOURDHUI, date_fin=AUJOURDHUI + datetime.timedelta(days=60))
        Activite.objects.filter(pk=self.activite.pk).update(portail_reservations_limite_suppr=DELAI_SUPPR, portail_reservations_limite_absenti=DELAI_ABSENTI)
        self.activite.refresh_from_db()

    def grille(self, inscriptions=None, mode=None):
        return Grille(self, inscriptions or [self.ins1], mode=mode or "portail", periode=self.periode)

    def conso(self, date):
        return Consommation.objects.get(inscription=self.ins1, date=date, unite=self.journee)

    def supprimer(self, date, alterer=None):
        g = self.grille(); g.supprimer(self.ins1, date, self.journee); g.enregistrer(alterer)

    def marquer_absente(self, date):
        """ Chemin du navigateur : la conso reste dans la grille avec l'état absenti """
        g = self.grille()
        for conso in g.cases["%s_%s_%s" % (date, self.ins1.pk, self.journee.pk)]:
            conso.update({"etat": "absenti", "dirty": True})
        g.enregistrer()

    # ---------------- Délais ----------------

    def test_01_filtres_delais(self):
        data = self.grille().Get_vue(self.enfant).Get_data_planning()
        self.assertTrue(is_annulation_sans_frais(datetime.date.fromisoformat(D_LIBRE), data))
        self.assertFalse(is_annulation_sans_frais(datetime.date.fromisoformat(D_TARDIVE), data))
        self.assertTrue(is_suppression_allowed(datetime.date.fromisoformat(D_TARDIVE), data))
        self.assertFalse(is_suppression_allowed(datetime.date.fromisoformat(D_BLOQUEE), data))

    def test_02_filtre_hors_portail(self):
        data = self.grille().Get_vue(self.enfant).Get_data_planning()
        data["mode"] = "individu"
        self.assertTrue(is_annulation_sans_frais(datetime.date.fromisoformat(D_TARDIVE), data))

    # ---------------- Suppressions ----------------

    def test_10_suppression_libre(self):
        self.creer_conso(self.ins1, D_LIBRE, self.journee)
        self.supprimer(D_LIBRE)
        self.assertFalse(Consommation.objects.exists())
        self.assertEqual(self.montants(), [])

    def test_11_suppression_tardive_transformee(self):
        """ Suppression envoyée sans passer par la confirmation (requête forgée ou autre chemin) : transformée par le serveur """
        self.creer_conso(self.ins1, D_TARDIVE, self.journee)
        self.supprimer(D_TARDIVE)
        self.assertEqual(self.conso(D_TARDIVE).etat, "absenti")
        self.assertEqual(self.montants(), [10.0])
        self.assertIsNotNone(self.conso(D_TARDIVE).prestation_id)

    def test_12_absence_envoyee_par_le_navigateur(self):
        self.creer_conso(self.ins1, D_TARDIVE, self.journee)
        self.marquer_absente(D_TARDIVE)
        self.assertEqual(self.conso(D_TARDIVE).etat, "absenti")
        self.assertEqual(self.montants(), [10.0])

    def test_13_suppression_hors_delai_de_suppression(self):
        self.creer_conso(self.ins1, D_BLOQUEE, self.journee)
        self.supprimer(D_BLOQUEE)
        self.assertEqual(self.conso(D_BLOQUEE).etat, "reservation")

    def test_14_absence_forgee_hors_fenetre(self):
        """ Le navigateur ne peut pas pointer une absence en dehors de la période d'annulation tardive """
        for date in (D_LIBRE, D_BLOQUEE):
            self.creer_conso(self.ins1, date, self.journee)
            self.marquer_absente(date)
            self.assertEqual(self.conso(date).etat, "reservation")

    def test_15_absence_forgee_sur_autre_etat(self):
        """ Seule une réservation peut devenir une absence injustifiée (pas une demande, une attente...) """
        self.creer_conso(self.ins1, D_TARDIVE, self.journee, etat="attente")
        self.marquer_absente(D_TARDIVE)
        self.assertEqual(self.conso(D_TARDIVE).etat, "attente")

    def test_16_sans_parametre(self):
        """ Sans délai d'annulation sans frais, le comportement est inchangé """
        Activite.objects.filter(pk=self.activite.pk).update(portail_reservations_limite_absenti=None)
        self.creer_conso(self.ins1, D_TARDIVE, self.journee)
        self.supprimer(D_TARDIVE)
        self.assertFalse(Consommation.objects.exists())
        self.creer_conso(self.ins1, D_TARDIVE, self.journee)
        self.marquer_absente(D_TARDIVE)
        self.assertEqual(self.conso(D_TARDIVE).etat, "reservation")

    def test_17_tarif_sans_absence(self):
        """ Si le tarif ne facture pas les absences injustifiées, la prestation disparaît mais l'absence est conservée """
        Tarif.objects.filter(activite=self.activite).update(etats=["reservation", "present"])
        self.creer_conso(self.ins1, D_TARDIVE, self.journee)
        self.supprimer(D_TARDIVE)
        self.assertEqual(self.conso(D_TARDIVE).etat, "absenti")
        self.assertEqual(self.montants(), [])

    def test_18_prestation_facturee(self):
        self.creer_conso(self.ins1, D_TARDIVE, self.journee)
        facture = Facture.objects.create(famille=self.famille, numero=1, date_edition=AUJOURDHUI, date_debut=AUJOURDHUI, date_fin=AUJOURDHUI + datetime.timedelta(days=60))
        Prestation.objects.filter(famille=self.famille).update(facture=facture)
        self.supprimer(D_TARDIVE)
        self.assertEqual(self.conso(D_TARDIVE).etat, "reservation")
        self.marquer_absente(D_TARDIVE)
        self.assertEqual(self.conso(D_TARDIVE).etat, "reservation")

    def test_19_suppression_et_conso_dans_la_grille(self):
        """ Requête incohérente : la conso est à la fois supprimée et présente dans la grille """
        self.creer_conso(self.ins1, D_TARDIVE, self.journee)
        g = self.grille()
        g.suppressions["consommations"].append(self.conso(D_TARDIVE).pk)
        g.enregistrer()
        self.assertEqual(Consommation.objects.count(), 1)
        self.assertEqual(self.conso(D_TARDIVE).etat, "absenti")

    def test_20_suppression_puis_nouvel_ajout_meme_case(self):
        """ La famille supprime puis recoche la case : pas de doublon, l'absence est conservée """
        self.creer_conso(self.ins1, D_TARDIVE, self.journee)
        g = self.grille(); g.supprimer(self.ins1, D_TARDIVE, self.journee); g.ajouter(self.ins1, D_TARDIVE, self.journee); g.enregistrer()
        self.assertEqual(Consommation.objects.count(), 1)
        self.assertEqual(self.conso(D_TARDIVE).etat, "absenti")

    def test_21_plusieurs_unites(self):
        self.creer_conso(self.ins1, D_TARDIVE, self.journee)
        self.creer_conso(self.ins1, D_TARDIVE, self.repas)
        g = self.grille(); g.supprimer(self.ins1, D_TARDIVE, self.journee); g.supprimer(self.ins1, D_TARDIVE, self.repas); g.enregistrer()
        self.assertEqual(sorted(Consommation.objects.values_list("etat", flat=True)), ["absenti", "absenti"])
        self.assertEqual(self.montants(), [13.0])

    def test_22_historique(self):
        self.creer_conso(self.ins1, D_TARDIVE, self.journee)
        self.supprimer(D_TARDIVE)
        details = list(Historique.objects.filter(famille=self.famille, titre="Modification d'une consommation").values_list("detail", flat=True))
        self.assertTrue(any("Absence injustifiée" in detail for detail in details), details)

    # ---------------- Paramétrage ----------------

    def Get_donnees_formulaire(self, **valeurs):
        form = Formulaire_parametres(instance=self.activite)
        donnees = {}
        for nom, champ in form.fields.items():
            valeur = form.initial.get(nom, champ.initial)
            if valeur in (None, False, []):
                continue
            donnees[nom] = valeur.strftime("%H:%M") if isinstance(valeur, (datetime.datetime, datetime.time)) else valeur
        donnees.update({"portail_inscriptions_affichage": "JAMAIS", "portail_reservations_affichage": "TOUJOURS", "portail_afficher_dates_passees": 0,
                        "validation_type": "AUTOMATIQUE",
                        "reattribution_delai": 2})
        donnees.update(valeurs)
        return {nom: valeur for nom, valeur in donnees.items() if valeur is not None}

    def test_30_formulaire_enregistre_le_delai(self):
        form = Formulaire_parametres(data=self.Get_donnees_formulaire(limite_delai_suppr=5, limite_heure_suppr="08:00", limite_delai_absenti=20, limite_heure_absenti="08:00",
                                                                     exclure_weekends_absenti=True), instance=self.activite)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().portail_reservations_limite_absenti, "20#08:00#exclure_weekends")

    def test_31_formulaire_incoherent(self):
        form = Formulaire_parametres(data=self.Get_donnees_formulaire(limite_delai_suppr=5, limite_heure_suppr="08:00", limite_delai_absenti=3, limite_heure_absenti="08:00"), instance=self.activite)
        self.assertFalse(form.is_valid())
        self.assertIn("limite_delai_absenti", form.errors)

    def test_32_formulaire_sans_delai(self):
        form = Formulaire_parametres(data=self.Get_donnees_formulaire(limite_delai_suppr=5, limite_heure_suppr="08:00", limite_delai_absenti=""), instance=self.activite)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertIsNone(form.save().portail_reservations_limite_absenti)
