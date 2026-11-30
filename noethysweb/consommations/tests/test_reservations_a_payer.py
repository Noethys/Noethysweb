# -*- coding: utf-8 -*-
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Tests des réservations à payer (validation à réception du règlement) """

import datetime, decimal
from django.contrib.messages.storage.fallback import FallbackStorage
from core.models import Activite, Consommation, Prestation, Reglement, Ventilation, ModeReglement, Payeur, CompteBancaire, Mandat
from consommations.utils import utils_reservations_a_payer
from consommations.tests.test_double_inscription import Base, D1, D2, D3

AUJOURDHUI = datetime.date.today()


class ReservationsAPayer(Base):
    MODE = "portail"

    def setUp(self):
        super().setUp()
        Activite.objects.filter(pk=self.activite.pk).update(validation_type="PAIEMENT", paiement_delai=2)
        self.activite.refresh_from_db()
        self.mode = ModeReglement.objects.create(label="Chèque")
        self.compte = CompteBancaire.objects.create(nom="Compte")
        self.payeur = Payeur.objects.create(famille=self.famille, nom="Payeur")

    def reserver(self, date=D2, unite=None):
        g = self.grille([self.ins1]); g.ajouter(self.ins1, date, unite or self.journee, etat="reservation")
        # Les messages (avertissement après enregistrement) nécessitent un stockage
        original = g.Get_request
        def Get_request(*args, **kwargs):
            request = original(*args, **kwargs)
            setattr(request, "_messages", FallbackStorage(request))
            return request
        g.Get_request = Get_request
        g.enregistrer()

    def regler(self, montant):
        reglement = Reglement.objects.create(famille=self.famille, date=AUJOURDHUI, mode=self.mode, montant=decimal.Decimal(montant), payeur=self.payeur, compte=self.compte)
        for prestation in Prestation.objects.filter(famille=self.famille):
            Ventilation.objects.create(famille=self.famille, reglement=reglement, prestation=prestation, montant=min(decimal.Decimal(montant), prestation.montant))
        return reglement

    def test_01_reservation_a_payer_avec_prestation(self):
        self.reserver(D3)
        conso = Consommation.objects.get()
        self.assertEqual(conso.etat, "apayer")
        self.assertIsNotNone(conso.prestation_id)
        self.assertEqual(self.montants(), [10.0])
        self.assertEqual(conso.expiration, min(AUJOURDHUI + datetime.timedelta(days=2), datetime.date.fromisoformat(D3) - datetime.timedelta(days=1)))

    def test_02_echeance_plafonnee_a_la_veille(self):
        Activite.objects.filter(pk=self.activite.pk).update(paiement_delai=30)
        self.activite.refresh_from_db()
        self.reserver(D1)
        conso = Consommation.objects.get()
        self.assertEqual(conso.expiration, max(datetime.date.fromisoformat(D1) - datetime.timedelta(days=1), AUJOURDHUI))

    def test_03_confirmation_apres_reglement(self):
        self.reserver(D3)
        self.assertEqual(utils_reservations_a_payer.Confirmer(idfamilles=[self.famille.pk]), 0)
        self.regler(10)
        self.assertEqual(utils_reservations_a_payer.Confirmer(idfamilles=[self.famille.pk]), 1)
        conso = Consommation.objects.get()
        self.assertEqual(conso.etat, "reservation")
        self.assertIsNone(conso.expiration)

    def test_04_reglement_partiel_non_confirme(self):
        self.reserver(D3)
        self.regler(4)
        self.assertEqual(utils_reservations_a_payer.Confirmer(), 0)
        self.assertEqual(Consommation.objects.get().etat, "apayer")

    def test_05_expiration_suppression(self):
        self.reserver(D3)
        Consommation.objects.update(expiration=AUJOURDHUI - datetime.timedelta(days=1))
        self.assertEqual(utils_reservations_a_payer.Expirer(), 1)
        self.assertEqual(Consommation.objects.count(), 0)
        self.assertEqual(Prestation.objects.filter(famille=self.famille).count(), 0)

    def test_06_expiration_liste_attente(self):
        Activite.objects.filter(pk=self.activite.pk).update(paiement_action="ATTENTE")
        self.reserver(D3)
        Consommation.objects.update(expiration=AUJOURDHUI - datetime.timedelta(days=1))
        utils_reservations_a_payer.Expirer()
        conso = Consommation.objects.get()
        self.assertEqual(conso.etat, "attente")
        self.assertIsNone(conso.prestation_id)
        self.assertIsNone(conso.expiration)
        self.assertEqual(Prestation.objects.filter(famille=self.famille).count(), 0)

    def test_07_echeance_non_atteinte_conservee(self):
        self.reserver(D3)
        self.assertEqual(utils_reservations_a_payer.Expirer(), 0)
        self.assertEqual(Consommation.objects.get().etat, "apayer")

    def test_08_traitement_nuit_ventile_et_confirme(self):
        """ Règlement saisi sans ventilation : la tâche de nuit ventile puis confirme au lieu de supprimer """
        self.reserver(D3)
        Consommation.objects.update(expiration=AUJOURDHUI - datetime.timedelta(days=1))
        Reglement.objects.create(famille=self.famille, date=AUJOURDHUI, mode=self.mode, montant=decimal.Decimal(10), payeur=self.payeur, compte=self.compte)
        utils_reservations_a_payer.Traitement_nuit()
        self.assertEqual(Consommation.objects.get().etat, "reservation")

    def test_09_prolongation(self):
        self.reserver(D3)
        echeance = utils_reservations_a_payer.Prolonger(idfamille=self.famille.pk, idactivite=self.activite.pk, nbre_jours=3)
        conso = Consommation.objects.get()
        self.assertEqual(conso.expiration, echeance)
        self.assertLessEqual(conso.expiration, datetime.date.fromisoformat(D3) - datetime.timedelta(days=1))

    def test_10_gratuit_confirme_immediatement(self):
        self.reserver(D3, unite=self.repas)
        Prestation.objects.filter(famille=self.famille).update(montant=0)
        utils_reservations_a_payer.Confirmer()
        self.assertEqual(Consommation.objects.get().etat, "reservation")

    def test_11_etat_apayer_refuse_hors_activite_paiement(self):
        Activite.objects.filter(pk=self.activite.pk).update(validation_type="AUTOMATIQUE")
        self.activite.refresh_from_db()
        g = self.grille([self.ins1]); g.ajouter(self.ins1, D3, self.journee, etat="apayer"); g.enregistrer()
        self.assertEqual(Consommation.objects.get().etat, "reservation")

    def test_12_gestion_confirme_manuellement(self):
        """ Le personnel passe une réservation à payer en réservation dans la grille : l'échéance est effacée """
        self.reserver(D3)
        g = self.grille_gestion([self.ins1])
        for liste in g.cases.values():
            for conso in liste:
                conso["etat"] = "reservation"
                conso["dirty"] = True
        g.enregistrer()
        conso = Consommation.objects.get()
        self.assertEqual(conso.etat, "reservation")
        self.assertIsNone(conso.expiration)
        self.assertEqual(self.montants(), [10.0])

    def test_13_infos_famille(self):
        self.reserver(D3)
        infos = utils_reservations_a_payer.Get_infos_famille(famille=self.famille)
        self.assertEqual(infos["nbre"], 1)
        self.assertEqual(infos["montant"], decimal.Decimal(10))

    def test_14_gestion_saisie_etat_a_payer(self):
        """ Le personnel saisit une réservation à payer dans la grille : l'échéance est calculée selon le délai de l'activité """
        self.creer_conso(self.ins1, D3, self.journee, etat="apayer")
        conso = Consommation.objects.get()
        self.assertEqual(conso.etat, "apayer")
        self.assertEqual(self.montants(), [10.0])
        self.assertEqual(conso.expiration, utils_reservations_a_payer.Calculer_echeance(activite=self.activite, dates=[datetime.date.fromisoformat(D3)]))

    def test_15_gestion_passage_a_payer(self):
        """ Le personnel passe une réservation existante à l'état À payer """
        self.creer_conso(self.ins1, D3, self.journee)
        g = self.grille_gestion([self.ins1])
        for liste in g.cases.values():
            for conso in liste:
                conso["etat"] = "apayer"
                conso["dirty"] = True
        g.enregistrer()
        conso = Consommation.objects.get()
        self.assertEqual(conso.etat, "apayer")
        self.assertIsNotNone(conso.expiration)

    def test_16_heure_traitement_et_date_limite(self):
        from django.test import override_settings
        date_conso = datetime.date(2026, 12, 16)
        with override_settings(CRONJOBS=[("25 23 * * *", "noethysweb.cron.Vider_rep_temp", ">> log")]):
            self.assertEqual(utils_reservations_a_payer.Get_heure_traitement(), 23)
            self.assertEqual(utils_reservations_a_payer.Get_date_limite(date_conso), datetime.date(2026, 12, 14))
        with override_settings(CRONJOBS=[("10 0 * * *", "noethysweb.cron.Vider_rep_temp", ">> log")]):
            self.assertEqual(utils_reservations_a_payer.Get_date_limite(date_conso), datetime.date(2026, 12, 15))
        with override_settings(CRONJOBS=[]):
            self.assertEqual(utils_reservations_a_payer.Get_heure_traitement(), 0)

    def test_17_echeance_jour_meme_non_expiree(self):
        """ L'échéance est incluse : le traitement du soir du jour de l'échéance ne supprime pas (consommation lointaine) """
        self.reserver(D3)
        Consommation.objects.update(expiration=AUJOURDHUI)
        self.assertEqual(utils_reservations_a_payer.Expirer(aujourdhui=AUJOURDHUI, anticiper=True), 0)
        self.assertEqual(utils_reservations_a_payer.Expirer(aujourdhui=AUJOURDHUI + datetime.timedelta(days=1)), 1)

    def test_18_anticipation_derniere_minute(self):
        """ Traitement du soir : réservation de demain dont l'échéance est aujourd'hui, traitée tout de suite """
        self.reserver(D3)
        date_conso = datetime.date.fromisoformat(D3)
        veille = date_conso - datetime.timedelta(days=1)
        Consommation.objects.update(expiration=veille)
        self.assertEqual(utils_reservations_a_payer.Expirer(aujourdhui=veille, anticiper=False), 0)
        self.assertEqual(utils_reservations_a_payer.Expirer(aujourdhui=veille, anticiper=True), 1)

    def test_19_rappel_selon_heure(self):
        """ Traitement du soir : rappel pour l'échéance du lendemain. Traitement du matin : rappel pour l'échéance du jour """
        from unittest import mock
        self.reserver(D3)
        demain = AUJOURDHUI + datetime.timedelta(days=1)
        Consommation.objects.update(expiration=demain)
        appels = []
        with mock.patch.object(utils_reservations_a_payer, "Envoyer_rappels", side_effect=lambda **kw: appels.append(kw)), \
             mock.patch.object(utils_reservations_a_payer, "datetime", wraps=datetime) as mock_dt:
            mock_dt.datetime = mock.Mock(wraps=datetime.datetime)
            mock_dt.datetime.now.return_value = datetime.datetime.combine(AUJOURDHUI, datetime.time(23, 25))
            utils_reservations_a_payer.Traitement_nuit()
            self.assertEqual(len(appels), 1)
            mock_dt.datetime.now.return_value = datetime.datetime.combine(AUJOURDHUI, datetime.time(0, 10))
            utils_reservations_a_payer.Traitement_nuit()
            self.assertEqual(len(appels), 1)
