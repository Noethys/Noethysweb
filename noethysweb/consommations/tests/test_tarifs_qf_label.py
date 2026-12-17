# -*- coding: utf-8 -*-
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Choix de la tranche de QF, label des prestations et formulaire des tarifs """

import datetime, decimal
from django.test import SimpleTestCase
from django.urls import reverse
from core.models import CombiTarif, Evenement, Facture, ModelePrestation, NomTarif, Prestation, Quotient, Tarif, TarifLigne, \
                        TypeCotisation, TypeQuotient, UniteCotisation, Utilisateur
from core.utils.utils_tranches_qf import Get_qf_tranche
from core.widgets import DatePickerWidget
from consommations.tests.test_fonctions_avancees import Base, D1
from fiche_famille.forms.famille_prestations_modele import Formulaire as Formulaire_modele
from individus.utils.utils_forfaits import Forfaits

TRANCHES = [(0, 400), (401, 650), (651, 999999)]


class Tranches(SimpleTestCase):
    def test_tranches(self):
        for qf, attendu in ((None, None), (0, 0), (400, 400), ("400.50", 400), ("400.99", 400), (401, 401), ("650.01", 650), ("999999.5", 999999)):
            resultat = Get_qf_tranche(decimal.Decimal(qf) if qf is not None else None, TRANCHES)
            self.assertEqual(resultat, attendu, qf)

    def test_inchange(self):
        """ Aucun changement si le QF est déjà dans une tranche ou si le trou est réel """
        d = decimal.Decimal
        self.assertEqual(Get_qf_tranche(d("400.50"), [(0, 400), (400, 650)]), d("400.50"))
        self.assertEqual(Get_qf_tranche(d("400.50"), [(0, d("400.99")), (401, 650)]), d("400.50"))
        self.assertEqual(Get_qf_tranche(d("480"), [(0, 400), (500, 650)]), d("480"))
        self.assertEqual(Get_qf_tranche(d("480"), []), d("480"))
        self.assertEqual(Get_qf_tranche(d("400.50"), [(None, None), (0, 400)]), 400)


class Tarifs(Base):
    MODE = "gestion"

    def setUp(self):
        super().setUp()
        self.admin = Utilisateur.objects.create_superuser(username="admin", password="Motdepasse-123!", email="a@test.fr")
        self.admin.structures.add(self.structure)
        self.client.force_login(self.admin, backend="django.contrib.auth.backends.ModelBackend")

    def Set_qf(self, valeur):
        type_quotient, _ = TypeQuotient.objects.get_or_create(nom="CAF")
        Quotient.objects.update_or_create(famille=self.famille, defaults=dict(date_debut=datetime.date(2020, 1, 1), date_fin=datetime.date(2099, 12, 31), quotient=valeur, type_quotient=type_quotient))

    def Get_tarif_qf(self, unites, **kwargs):
        tarif = self.tarif("Journée", unites, methode="qf", **kwargs)
        TarifLigne.objects.filter(tarif=tarif).delete()
        for index, ((qf_min, qf_max), montant) in enumerate(zip(TRANCHES, (6.2, 8.7, 16.6))):
            TarifLigne.objects.create(activite=self.activite, tarif=tarif, code="qf", num_ligne=index, qf_min=qf_min, qf_max=qf_max, montant_unique=montant)
        return tarif

    def Saisir(self, unite=None, evenement=None):
        g = self.grille(); g.ajouter(self.ins1, D1, unite or self.journee, evenement=evenement); g.enregistrer()

    def Get_prestations(self):
        return [(p.label, float(p.montant)) for p in Prestation.objects.order_by("pk")]

    # ---------------- QF ----------------

    def test_qf_decimal(self):
        self.Get_tarif_qf([self.journee])
        self.Set_qf("400.50")
        self.Saisir()
        self.assertEqual(self.montants(), [6.2])
        self.assertStable()

    def test_prestation_facturee_conservee(self):
        """ Une prestation déjà facturée n'est pas modifiée par le nouveau choix de la tranche """
        self.Get_tarif_qf([self.journee])
        self.Set_qf("700")
        self.Saisir()
        facture = Facture.objects.create(famille=self.famille, numero=1, date_edition=D1, date_debut=D1, date_fin=D1)
        Prestation.objects.update(facture=facture)
        self.Set_qf("400.50")
        self.assertStable()
        self.assertEqual(self.montants(), [16.6])

    def test_qf_forfait(self):
        tarif = self.Get_tarif_qf([self.journee], type_tarif="FORFAIT", forfait_saisie_manuelle=True, label_prestation="Séjour ski")
        CombiTarif.objects.filter(tarif=tarif).delete()
        self.Set_qf("650.75")
        Forfaits(famille=self.famille.pk, activites=[self.activite.pk], individus=[self.enfant.pk], saisie_manuelle=True, saisie_auto=False).Applique_forfait(request=self.Get_request(), selection_tarif=tarif.pk)
        self.assertEqual(self.Get_prestations(), [("Séjour ski", 8.7)])

    def Get_request(self):
        """ Requête acceptant les messages """
        from django.contrib.messages.storage.fallback import FallbackStorage
        from django.test import RequestFactory
        request = RequestFactory().get("/")
        request.user, request.session = self.admin, {}
        request._messages = FallbackStorage(request)
        return request

    def test_qf_adhesion_et_modele(self):
        tarifs = "0-400=5\n401-650=7\n651-9999=9"
        unite = UniteCotisation.objects.create(type_cotisation=TypeCotisation.objects.create(nom="Adhésion", structure=self.structure), nom="2026", date_debut=datetime.date(2026, 1, 1),
                                               date_fin=datetime.date(2026, 12, 31), montant=0, tarifs=tarifs)
        modele = ModelePrestation.objects.create(label="Modèle", public="famille", tarifs=tarifs, structure=self.structure)
        for qf, attendu in (("400.50", 5), ("401", 7), ("650.20", 7), ("700", 9)):
            self.Set_qf(qf)
            reponse = self.client.post(reverse("ajax_on_change_unite_cotisation"), {"idunite_cotisation": unite.pk, "idfamille": self.famille.pk}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
            self.assertEqual(float(reponse.json()["montant"]), attendu)
            self.assertEqual(Formulaire_modele(idfamille=self.famille.pk, idmodele=modele.pk, request=self.Get_request()).fields["montant"].initial, attendu)

    # ---------------- Label ----------------

    def test_get_label(self):
        for label, description, attendu in (
            (None, None, "Nom"), ("", None, "Nom"), ("nom_tarif", "Desc", "Nom"), ("NOM_TARIF", "Desc", "Nom"), ("description_tarif", "Desc", "Desc"), ("description_tarif", None, "Nom"),
            ("Repas cantine", "Desc", "Repas cantine"), ("autre:Repas cantine", None, "Repas cantine"), ("x" * 300, None, "x" * 200)):
            self.assertEqual(Tarif(label_prestation=label, description=description).Get_label_prestation("Nom"), attendu)

    def test_label_personnalise(self):
        self.tarif("Journée", [self.journee], 10, label_prestation="Label perso")
        self.Saisir()
        self.assertEqual(self.Get_prestations(), [("Label perso", 10.0)])
        self.assertStable()

    def test_label_remplace_ancien_nom(self):
        """ Prestation enregistrée avant la correction : pas de doublon, même facturée """
        self.tarif("Journée", [self.journee], 10, label_prestation="Label perso")
        self.Saisir()
        Prestation.objects.update(label="Journée")
        self.grille().enregistrer()
        self.assertEqual(self.Get_prestations(), [("Label perso", 10.0)])
        facture = Facture.objects.create(famille=self.famille, numero=1, date_edition=D1, date_debut=D1, date_fin=D1)
        Prestation.objects.update(label="Journée", facture=facture)
        self.assertStable()
        self.assertEqual(self.Get_prestations(), [("Journée", 10.0)])

    def test_label_evenement_facture(self):
        """ Evènement facturé avec son nom, alors que son tarif possède un label personnalisé """
        self.tarif("Sortie", [self.sortie], methode="montant_evenement")
        zoo = Evenement.objects.create(activite=self.activite, unite=self.sortie, groupe=self.g1, date=D1, nom="Zoo", montant=None)
        self.tarif("Zoo", [], 15, type_tarif="EVENEMENT", label_prestation="Sortie au zoo", evenement=zoo)
        self.Saisir(self.sortie, evenement=zoo)
        self.assertEqual(self.Get_prestations(), [("Sortie au zoo", 15.0)])
        self.assertStable()
        facture = Facture.objects.create(famille=self.famille, numero=1, date_edition=D1, date_debut=D1, date_fin=D1)
        Prestation.objects.update(label="Zoo", facture=facture)
        self.assertStable()
        self.assertEqual(self.Get_prestations(), [("Zoo", 15.0)])

    # ---------------- Formulaire ----------------

    def test_formulaire(self):
        nom = NomTarif.objects.create(activite=self.activite, nom="Journée")
        donnees = {"activite": self.activite.pk, "nom_tarif": nom.pk, "date_debut": "01/01/2026", "categories_tarifs": [self.cat.pk], "label_type": "PERSO", "label_prestation": "Label perso",
                   "groupes_type": "TOUS", "cotisations_type": "TOUS", "caisses_type": "TOUS", "ages_type": "TOUS", "periodes_type": "TOUS", "type": "JOURN", "etats": ["reservation", "present"],
                   "methode": "montant_unique", "tarifs_lignes_data": '[["5", ""]]', "forfait_beneficiaire": "individu", "validite_duree_forfait": "NON", "conso_forfait_type": "SANS_CONSO",
                   "date_facturation_forfait_type": "DATE_DEBUT_FORFAIT", "date_facturation_credit_type": "DATE_DEBUT_FORFAIT", "type_application": "MANUEL", "penalite": "",
                   "journ-TOTAL_FORMS": 1, "journ-INITIAL_FORMS": 0, "journ-MIN_NUM_FORMS": 1, "journ-MAX_NUM_FORMS": 1000, "journ-0-unites": [self.journee.pk]}
        self.assertEqual(self.client.post(reverse("activites_tarifs_ajouter", args=[self.activite.pk, nom.pk]), donnees).status_code, 302)
        tarif = Tarif.objects.get(nom_tarif=nom)
        self.Saisir()
        self.assertEqual(self.Get_prestations(), [("Label perso", 5.0)])

        # Réaffichage du label selon la valeur enregistrée
        url = reverse("activites_tarifs_modifier", args=[self.activite.pk, nom.pk, tarif.pk])
        for valeur, type_label, label in (("Label perso", "PERSO", "Label perso"), ("autre:Importé", "PERSO", "Importé"), ("nom_tarif", "NOM_TARIF", None), ("description_tarif", "DESCRIPTION", None)):
            Tarif.objects.update(label_prestation=valeur)
            form = self.client.get(url).context["form"]
            self.assertEqual((form["label_type"].value(), form["label_prestation"].value()), (type_label, label))

    def test_calendrier_formset(self):
        html = DatePickerWidget().render("forfait-0-date", None, {"id": "id_forfait-0-date", "class": "x"})
        self.assertIn("function init_datepicker_id_forfait_0_date()", html)
        self.assertIn('id="id_forfait-0-date"', html)
        self.assertIn("function init_datepicker_id_date()", DatePickerWidget().render("date", None, {"id": "id_date"}))
