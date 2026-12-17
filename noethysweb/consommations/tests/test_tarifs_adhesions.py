# -*- coding: utf-8 -*-
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Condition d'adhésion des tarifs """

import datetime, io
from django.contrib.messages.storage.fallback import FallbackStorage
from django.core.management import call_command
from django.test import RequestFactory
from core.models import Caisse, CombiTarif, Cotisation, Facture, Famille, Individu, Prestation, Regime, TypeCotisation, UniteCotisation
from consommations.tests.test_fonctions_avancees import Base, D1, D2
from individus.utils.utils_forfaits import Forfaits


class Scenarios:
    def setUp(self):
        super().setUp()
        self.types = {type_cotisation: TypeCotisation.objects.create(nom="Adhésion %s" % type_cotisation, type=type_cotisation, structure=self.structure) for type_cotisation in ("famille", "individu")}

    def Adherer(self, type_cotisation, debut="2026-01-01", fin="2026-12-31", individu=None, famille=None):
        unite = UniteCotisation.objects.create(type_cotisation=self.types[type_cotisation], nom="2026", date_debut=debut, date_fin=fin)
        return Cotisation.objects.create(famille=famille or self.famille, individu=individu, type_cotisation=self.types[type_cotisation], unite_cotisation=unite, date_debut=debut, date_fin=fin)

    def Tarifs(self, *types):
        """ Un tarif général et un tarif réservé aux adhérents, sur la même unité """
        self.tarif("Général", [self.journee], 8)
        tarif = self.tarif("Adhérent", [self.journee], 5)
        tarif.cotisations.set([self.types[type_cotisation] for type_cotisation in types])
        return tarif

    def Saisir(self, *dates):
        g = self.grille()
        for date in dates or (D1,):
            g.ajouter(self.ins1, date, self.journee)
        g.enregistrer()

    def Get_labels(self):
        return [prestation.label for prestation in Prestation.objects.order_by("date")]

    def test_sans_adhesion(self):
        self.Tarifs("famille")
        self.Saisir()
        self.assertEqual(self.Get_labels(), ["Général"])
        self.assertStable()

    def test_adhesion_familiale(self):
        """ L'adhésion doit être valable à la date de la consommation """
        self.Tarifs("famille")
        self.Adherer("famille", fin=D1)
        self.Saisir(D1, D2)
        self.assertEqual(self.Get_labels(), ["Adhérent", "Général"])
        self.assertStable()

    def test_adhesion_individuelle(self):
        self.Tarifs("individu")
        autre = Individu.objects.create(civilite=4, nom="TEST", prenom="Cadet")
        self.Adherer("individu", individu=autre)
        self.Saisir()
        self.assertEqual(self.Get_labels(), ["Général"])
        self.Adherer("individu", individu=self.enfant)
        self.grille().enregistrer()
        self.assertEqual(self.Get_labels(), ["Adhérent"])

    def test_autre_famille(self):
        self.Tarifs("famille")
        self.Adherer("famille", famille=Famille.objects.create())
        self.Saisir()
        self.assertEqual(self.Get_labels(), ["Général"])

    def test_une_adhesion_parmi_plusieurs(self):
        self.Tarifs("famille", "individu")
        self.Adherer("individu", individu=self.enfant)
        self.Saisir()
        self.assertEqual(self.Get_labels(), ["Adhérent"])

    def test_prestation_facturee_conservee(self):
        """ Une prestation déjà facturée sans adhésion est conservée, les autres dates sont recalculées """
        self.Tarifs("famille")
        cotisation = self.Adherer("famille")
        self.Saisir(D1, D2)
        cotisation.delete()
        facture = Facture.objects.create(famille=self.famille, numero=1, date_edition=D1, date_debut=D1, date_fin=D1)
        Prestation.objects.filter(date=D1).update(facture=facture)
        pk = Prestation.objects.get(date=D1).pk
        for _ in range(2):
            self.grille().enregistrer()
            self.assertEqual(self.Get_labels(), ["Adhérent", "Général"])
            self.assertEqual(Prestation.objects.get(date=D1).pk, pk)


class Gestion(Scenarios, Base):
    MODE = "gestion"

    def Appliquer_forfait(self):
        request = RequestFactory().get("/")
        request.user, request.session = self.utilisateur, {}
        request._messages = FallbackStorage(request)
        Forfaits(request=request, famille=self.famille.pk, activites=[self.activite.pk], individus=[self.enfant.pk]).Applique_forfait(mode_inscription=True, selection_activite=self.activite.pk)
        return [str(message) for message in request._messages]

    def test_forfait_date(self):
        tarif = self.tarif("Séjour", [self.journee], 100, type_tarif="FORFAIT", forfait_saisie_auto=True)
        CombiTarif.objects.filter(tarif=tarif).update(date=D2)
        tarif.cotisations.add(self.types["famille"])
        messages = self.Appliquer_forfait()
        self.assertEqual(self.montants(), [])
        self.assertIn("l'adhésion demandée n'est pas à jour au 09/12/2026 (Adhésion famille)", " ".join(messages))
        self.Adherer("famille")
        self.Appliquer_forfait()
        self.assertEqual(self.montants(), [100.0])

    def test_forfait_date_caisse(self):
        """ La condition de caisse s'applique aussi aux forfaits datés """
        caf, msa = [Caisse.objects.create(nom=nom, regime=Regime.objects.get_or_create(nom=nom)[0]) for nom in ("CAF", "MSA")]
        for nom, montant, caisse in (("Séjour CAF", 100, caf), ("Séjour MSA", 120, msa), ("Assurance", 10, None)):
            tarif = self.tarif(nom, [self.journee], montant, type_tarif="FORFAIT", forfait_saisie_auto=True)
            CombiTarif.objects.filter(tarif=tarif).delete()
            if caisse:
                tarif.caisses.add(caisse)
        messages = " ".join(self.Appliquer_forfait())
        self.assertEqual(self.montants(), [10.0])
        self.assertIn("la caisse de la famille n'est pas renseignée", messages)
        Prestation.objects.all().delete()
        self.famille.caisse = msa
        self.famille.save()
        messages = " ".join(self.Appliquer_forfait())
        self.assertEqual(self.montants(), [10.0, 120.0])
        self.assertNotIn("n'a pas été appliqué", messages)

    def test_commande_controle(self):
        def Controler():
            sortie = io.StringIO()
            call_command("controle_tarifs_adhesions", date_debut="2026-12-01", stdout=sortie)
            return sortie.getvalue()
        self.assertIn("Aucun tarif", Controler())
        tarif = self.Tarifs("famille")
        self.Adherer("famille", fin=D1)
        Prestation.objects.bulk_create([Prestation(date=date, categorie="consommation", label="Adhérent", montant=5, activite=self.activite, tarif=tarif, famille=self.famille, individu=self.enfant) for date in (D1, D2)])
        self.assertIn("2 prestation(s) non facturée(s) depuis le 01/12/2026, dont 1 sans adhésion à jour (5.00 €, 1 famille(s))", Controler())
        self.assertEqual(Prestation.objects.count(), 2)


class Portail(Scenarios, Base):
    MODE = "portail"
