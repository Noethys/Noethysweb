# -*- coding: utf-8 -*-
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Evénements d'une activité : saisie, modification par lot, suppression et liste """

import datetime, io, shutil, tempfile
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from core.models import Consommation, Evenement, Famille, Historique, Individu, Inscription, Ouverture, Prestation, Tarif, Unite, UniteRemplissage
from parametrage.tests.test_tarifs_activite import Base

DATE = datetime.date(2027, 2, 10)


class Evenements(Base):
    def setUp(self):
        super().setUp()
        self.unite = Unite.objects.create(activite=self.activite, nom="Sortie", abrege="S", ordre=9, type="Evenement", date_debut=datetime.date(1977, 1, 1), date_fin=datetime.date(2999, 1, 1))

    def Creer_evenement(self, nbre_tarifs=0, **kwargs):
        evenement = Evenement.objects.create(**{"activite": self.activite, "unite": self.unite, "groupe": self.groupes[0], "date": DATE, "nom": "X", "montant": None, **kwargs})
        for index in range(nbre_tarifs):
            Tarif.objects.create(activite=self.activite, evenement=evenement, date_debut=DATE, date_fin=DATE, methode="montant_unique", type="JOURN")
        return evenement

    def Envoyer(self, evenement=None, **kwargs):
        url = reverse("activites_evenements_modifier", args=[self.activite.pk, evenement.pk]) if evenement else reverse("activites_evenements_ajouter", args=[self.activite.pk])
        data = {"activite": self.activite.pk, "nom": "X", "unite": self.unite.pk, "groupe": self.groupes[0].pk, "groupes": [self.groupes[0].pk], "mode_saisie": "UNIQUE", "date": "10/02/2027",
                "type_nbre_places": "NON", "type_tarification": "GRATUIT", "visible_portail": "on", "multidates_planning_frequence_type": 1, **kwargs}
        reponse = self.client.post(url, data)
        if evenement:
            evenement.refresh_from_db()
        return reponse

    def Envoyer_lot(self, *evenements, **kwargs):
        reponse = self.client.post(reverse("activites_evenements_modifier_plusieurs", args=[self.activite.pk, ";".join(str(e.pk) for e in evenements)]),
                                   {"type_nbre_places": "NON", "type_tarification": "GRATUIT", "visible_portail": "OUI", **kwargs})
        [evenement.refresh_from_db() for evenement in evenements]
        return reponse

    def test_dates_invalides(self):
        for valeurs in ({"mode_saisie": "MULTIDATES_SAISIE"}, {"mode_saisie": "MULTIDATES_CALENDRIER"}, {"mode_saisie": "MULTIDATES_SAISIE", "multidates_saisie": "31/02/2027"}, {"mode_saisie": "MULTIDATES_PLANNING"},
                        {"date": ""}, {"groupes": []}, {"heure_debut": "17:00", "heure_fin": "09:00"}, {"type_nbre_places": "OUI", "capacite_max": "0"}, {"type_tarification": "SIMPLE", "montant": "0"}):
            reponse = self.Envoyer(**valeurs)
            self.assertEqual(reponse.status_code, 200, valeurs)
            self.assertTrue(reponse.context["form"].errors, valeurs)
        self.assertFalse(Evenement.objects.exists())

    def test_dates_et_groupes(self):
        """ Un événement par date et par groupe, sans doublon """
        self.Creer_evenement()
        self.Envoyer(mode_saisie="MULTIDATES_SAISIE", multidates_saisie="10/02/2027;17/02/2027;17/02/2027", groupes=[g.pk for g in self.groupes])
        self.assertEqual(Evenement.objects.count(), 4)
        self.assertEqual(Ouverture.objects.count(), 3)
        self.assertEqual(self.Envoyer().status_code, 200)

    def test_modification(self):
        evenement = self.Creer_evenement(capacite_max=20, nbre_tarifs=1)
        self.Envoyer(evenement, type_tarification="AVANCE", date="11/02/2027", groupe=self.groupes[1].pk)
        self.assertEqual((evenement.capacite_max, evenement.date, evenement.groupe), (None, datetime.date(2027, 2, 11), self.groupes[1]))
        self.assertEqual(Tarif.objects.get().date_debut, evenement.date)
        self.Envoyer(evenement, type_tarification="SIMPLE", montant="5")
        self.assertEqual((float(evenement.montant), Tarif.objects.count()), (5, 0))
        self.Envoyer(evenement, type_tarification="EXISTANT", copie_evenement=self.Creer_evenement(nbre_tarifs=2).pk)
        self.assertEqual((evenement.montant, Tarif.objects.filter(evenement=evenement).count()), (None, 2))

    def test_lot(self):
        evenement, source = self.Creer_evenement(montant=5, capacite_max=20), self.Creer_evenement(nbre_tarifs=2)
        for valeurs in ({}, {"modifier_tarif": "on", "type_tarification": "SIMPLE", "montant": "0"}, {"modifier_places": "on", "type_nbre_places": "OUI", "capacite_max": "0"}):
            self.assertEqual(self.Envoyer_lot(evenement, **valeurs).status_code, 200)
        self.assertEqual((float(evenement.montant), evenement.capacite_max), (5, 20))
        for index in range(2):
            self.Envoyer_lot(evenement, source, modifier_tarif="on", type_tarification="EXISTANT", copie_evenement=source.pk)
            self.assertEqual([Tarif.objects.filter(evenement=e).count() for e in (evenement, source)], [2, 2])
        self.Envoyer_lot(evenement, modifier_tarif="on", modifier_visible_portail="on", visible_portail="NON")
        self.assertEqual((Tarif.objects.filter(evenement=evenement).count(), evenement.visible_portail), (0, False))

    def test_suppression(self):
        """ L'ouverture n'est supprimée que si elle n'est plus utilisée """
        evenements = [self.Creer_evenement(), self.Creer_evenement(nom="Y")]
        Ouverture.objects.create(activite=self.activite, unite=self.unite, groupe=self.groupes[0], date=DATE)
        for evenement, nbre in zip(evenements, (1, 0)):
            self.client.post(reverse("activites_evenements_supprimer", args=[self.activite.pk, evenement.pk]), {"supprimer_ouvertures": "on"})
            self.assertEqual(Ouverture.objects.count(), nbre)

    def test_liste(self):
        """ Le nombre de requêtes ne dépend pas du nombre d'événements """
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        nbres = []
        for index in range(3):
            [self.Creer_evenement(nbre_tarifs=1) for i in range(8)]
            with CaptureQueriesContext(connection) as requetes:
                self.client.get(reverse("activites_evenements_liste", args=[self.activite.pk]) + "?periode=TOUS&draw=1&start=0&length=25", HTTP_X_REQUESTED_WITH="XMLHttpRequest")
            nbres.append(len(requetes))
        self.assertEqual(nbres[1], nbres[2], nbres)

    def test_lot_tarifs_utilises(self):
        """ Un tarif avancé déjà utilisé par une prestation n'est pas remplacé """
        evenement = self.Creer_evenement(nbre_tarifs=1)
        Prestation.objects.create(date=DATE, label="X", tarif=Tarif.objects.get(), famille=Famille.objects.create(nom="F"))
        self.assertIn("type_tarification", self.Envoyer_lot(evenement, modifier_tarif="on").context["form"].errors)
        self.assertIn("type_tarification", self.Envoyer(evenement).context["form"].errors)
        self.assertEqual(Tarif.objects.count(), 1)

    def test_lot_image_et_historique(self):
        """ Chaque événement a son propre fichier """
        dossier = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, dossier, ignore_errors=True)
        contenu = io.BytesIO()
        Image.new("RGB", (800, 400), "red").save(contenu, "PNG")
        evenements = [self.Creer_evenement(), self.Creer_evenement(nom="Y")]
        with override_settings(MEDIA_ROOT=dossier):
            self.assertIn("image", self.Envoyer_lot(*evenements, modifier_image="on").context["form"].errors)
            self.Envoyer_lot(*evenements, modifier_image="on", image=SimpleUploadedFile("a.png", contenu.getvalue(), "image/png"),
                             cropper_data='{"x": 0, "y": 0, "width": 800, "height": 200, "rotate": 0, "largeur": 400, "hauteur": 100, "ratio": 4}')
            self.assertEqual([evenement.image.width for evenement in evenements], [400, 400])
        self.assertNotEqual(evenements[0].image.name, evenements[1].image.name)
        self.assertEqual(Historique.objects.filter(titre="Modifier un lot d'événements").count(), 2)

    def test_copie_tarif_autre_groupe(self):
        source = self.Creer_evenement(nbre_tarifs=1)
        Tarif.objects.get().groupes.add(self.groupes[0])
        self.Envoyer(nom="Y", groupes=[self.groupes[1].pk], type_tarification="EXISTANT", copie_evenement=source.pk)
        self.assertIn(self.groupes[1], Tarif.objects.get(evenement__nom="Y").groupes.all())

    def test_seuil(self):
        """ La jauge utilise le seuil d'alerte de l'unité de remplissage """
        self.Creer_evenement(capacite_max=8)
        url = reverse("activites_evenements_liste", args=[self.activite.pk]) + "?periode=TOUS&draw=1&start=0&length=25"
        self.assertNotIn("ev-dernieres", self.client.get(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest").content.decode())
        UniteRemplissage.objects.create(activite=self.activite, nom="Sortie", abrege="S", ordre=1, seuil_alerte=10).unites.add(self.unite)
        self.assertIn("ev-dernieres", self.client.get(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest").content.decode())

    def test_deplacement(self):
        """ L'ancienne ouverture est supprimée seulement si l'événement est déplacé et que rien d'autre ne l'utilise """
        evenement, autre = self.Creer_evenement(), self.Creer_evenement(nom="Y")
        Ouverture.objects.create(activite=self.activite, unite=self.unite, groupe=self.groupes[0], date=DATE)
        Get_dates = lambda: sorted(ouverture.date.day for ouverture in Ouverture.objects.all())
        self.Envoyer(evenement, nom="Z")
        self.assertEqual(Get_dates(), [10])
        self.Envoyer(evenement, date="11/02/2027")
        self.assertEqual(Get_dates(), [10, 11])
        self.Envoyer(autre, nom="Y", date="12/02/2027")
        self.assertEqual(Get_dates(), [11, 12])
        self.Envoyer(autre, nom="Y", date="12/02/2027", groupe=self.groupes[1].pk)
        self.assertEqual([(o.date.day, o.groupe) for o in Ouverture.objects.order_by("date")], [(11, self.groupes[0]), (12, self.groupes[1])])

    def test_verrou(self):
        """ La date n'est plus modifiable et l'ouverture est conservée dès qu'il y a une consommation """
        evenement = self.Creer_evenement()
        Ouverture.objects.create(activite=self.activite, unite=self.unite, groupe=self.groupes[0], date=DATE)
        famille, individu = Famille.objects.create(nom="F"), Individu.objects.create(nom="I", civilite=1)
        inscription = Inscription.objects.create(individu=individu, famille=famille, activite=self.activite, groupe=self.groupes[0], categorie_tarif=self.categories[0], date_debut=DATE)
        Consommation.objects.create(individu=individu, inscription=inscription, activite=self.activite, date=DATE, unite=self.unite, groupe=self.groupes[0], etat="attente",
                                    categorie_tarif=self.categories[0], evenement=evenement, date_saisie=timezone.now())
        self.Envoyer(evenement, date="11/02/2027", groupe=self.groupes[1].pk)
        self.assertEqual((evenement.date, evenement.groupe, Ouverture.objects.get().date), (DATE, self.groupes[0], DATE))
