# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime, json
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from core.models import CategorieProduit, Facture, Famille, Ferie, Historique, IndisponibiliteProduit, Location, LotFactures, Organisateur, Parametre, Prestation, Produit, QuestionnaireQuestion, QuestionnaireReponse, TarifProduit, Utilisateur, Vacance
from locations.utils import utils_locations, utils_planning_locations

DT = datetime.datetime


class Planning_locations(TestCase):
    def setUp(self):
        cache.clear()
        Organisateur.objects.create(pk=1, nom="Ville")
        categorie = CategorieProduit.objects.create(nom="Salles")
        self.salle = Produit.objects.create(categorie=categorie, nom="Salle des fêtes", quantite=1, montant=100)
        self.autre = Produit.objects.create(categorie=categorie, nom="Salle <b>polyvalente</b>", quantite=1, montant=50)
        self.chaise = Produit.objects.create(categorie=categorie, nom="Chaise", quantite=200, montant=0)
        TarifProduit.objects.create(produit=self.chaise, date_debut=datetime.date(2026, 1, 1), methode="produit_proportionnel_quantite", montant=2)
        self.famille = Famille.objects.create(nom="DUPONT <script>")
        self.autre_famille = Famille.objects.create(nom="MARTIN")
        self.utilisateur = Utilisateur.objects.create_user(username="agent", password="x", categorie="utilisateur")
        permission, created = Permission.objects.get_or_create(codename="planning_locations", content_type=ContentType.objects.get_for_model(Utilisateur), defaults={"name": "Planning des locations"})
        self.utilisateur.user_permissions.add(permission)
        self.client.force_login(self.utilisateur, backend="django.contrib.auth.backends.ModelBackend")
        self.location = self.Cree(self.salle, DT(2026, 12, 18, 14), DT(2026, 12, 18, 18))

    def Cree(self, produit, debut, fin, quantite=1, **kwargs):
        return Location.objects.create(famille=kwargs.pop("famille", self.famille), produit=produit, date_debut=debut, date_fin=fin, quantite=quantite, **kwargs)

    def Facture(self, location):
        facture = Facture.objects.create(numero=1, famille=self.famille, date_edition=datetime.date(2026, 12, 31), date_echeance=datetime.date(2027, 1, 31), date_debut=datetime.date(2026, 12, 1), date_fin=datetime.date(2026, 12, 31),
                                         total=100, regle=0, solde=100, lot=LotFactures.objects.create(nom="Lot"))
        return Prestation.objects.create(date=location.date_debut.date(), categorie="location", label="Salle des fêtes", montant_initial=100, montant=100, famille=self.famille, location=location, facture=facture)

    def Post(self, nom, **donnees):
        return self.client.post(reverse("ajax_planning_locations_%s" % nom), donnees, HTTP_X_REQUESTED_WITH="XMLHttpRequest")

    # ---------- Droits ----------
    def test_permissions(self):
        """ Toutes les requêtes AJAX exigent la permission de la page """
        from locations.urls import urlpatterns
        noms = [url.name.replace("ajax_planning_locations_", "") for url in urlpatterns if url.name.startswith("ajax_planning_locations_")]
        self.assertEqual(len(noms), 22)
        self.utilisateur.user_permissions.clear()
        self.assertEqual(self.client.get(reverse("planning_locations")).status_code, 403)
        for nom in noms:
            self.assertEqual(self.Post(nom, idlocation=self.location.pk).status_code, 403, nom)
        self.assertTrue(Location.objects.filter(pk=self.location.pk).exists())

    def test_page(self):
        reponse = self.client.get(reverse("planning_locations"))
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "Salle <b>polyvalente</b>")

    # ---------- Stock ----------
    def test_stock(self):
        a, b = DT(2026, 12, 18, 8), DT(2026, 12, 18, 20)
        self.Cree(self.chaise, DT(2026, 12, 18, 10), DT(2026, 12, 18, 12), 90)
        self.Cree(self.chaise, DT(2026, 12, 18, 12), DT(2026, 12, 18, 14), 150)
        self.assertEqual(utils_locations.Verifie_dispo_produit(self.chaise, a, b, quantite=50), [])
        self.assertEqual(len(utils_locations.Verifie_dispo_produit(self.chaise, a, b, quantite=51)), 1)
        self.assertEqual(utils_locations.Verifie_dispo_produit(self.chaise, a, DT(2026, 12, 18, 12), quantite=110), [])
        self.assertEqual(utils_locations.Calcule_reste(200, list(Location.objects.filter(produit=self.chaise)), a, b), 50)

    def test_location_sans_fin(self):
        self.Cree(self.autre, DT(2026, 1, 1), None)
        self.assertEqual(len(utils_locations.Verifie_dispo_produit(self.autre, DT(2028, 1, 1), DT(2028, 1, 2))), 1)
        donnees = self.Post("get_donnees", date_debut="2030-01-01T00:00", date_fin="2030-01-02T00:00").json()["locations"]
        self.assertEqual([(d["p"], d["e"]) for d in donnees], [(self.autre.pk, None)])

    def test_disponibilites(self):
        restes = self.Post("get_disponibilites", date_debut="2026-12-18T10:00", date_fin="2026-12-18T15:00").json()["restes"]
        self.assertEqual(restes, {str(self.salle.pk): 0, str(self.autre.pk): 1, str(self.chaise.pk): 200})
        self.assertEqual(self.Post("get_disponibilites", date_debut="2026-12-18T10:00", date_fin="2026-12-18T14:00").json()["restes"][str(self.salle.pk)], 1)
        self.assertEqual(self.Post("get_disponibilites", date_debut="2026-12-18T10:00", date_fin="2026-12-18T10:00").status_code, 401)

    # ---------- Déplacement ----------
    def Deplace(self, location, produit, debut, fin):
        return self.Post("modifier_location", idlocation=location.pk, produit=produit.pk, date_debut=debut, date_fin=fin)

    def test_deplacement(self):
        prestation = Prestation.objects.create(date=datetime.date(2026, 12, 18), categorie="location", label="Salle des fêtes", montant=100, famille=self.famille, location=self.location)
        self.Cree(self.salle, DT(2026, 12, 19, 8), DT(2026, 12, 19, 12))
        self.assertEqual(self.Deplace(self.location, self.salle, "2026-12-19T11:00", "2026-12-19T15:00").status_code, 401)
        self.location.refresh_from_db()
        self.assertEqual(self.location.date_debut, DT(2026, 12, 18, 14))
        # Deux locations qui se suivent sont acceptées, et la prestation suit la date
        self.assertEqual(self.Deplace(self.location, self.salle, "2026-12-19T12:00", "2026-12-19T16:00").json()["avertissement"], "")
        prestation.refresh_from_db()
        self.assertEqual(prestation.date, datetime.date(2026, 12, 19))
        # Changement de produit
        self.assertIn("vérifiez", self.Deplace(self.location, self.autre, "2026-12-19T12:00", "2026-12-19T16:00").json()["avertissement"])
        prestation.refresh_from_db()
        self.assertEqual((prestation.label, prestation.montant), (self.autre.nom, 100))
        self.assertEqual(self.Deplace(self.location, self.autre, "2026-12-19T16:00", "2026-12-19T12:00").status_code, 401)
        self.assertEqual(Historique.objects.filter(titre="Modification d'une location").count(), 2)

    def test_location_facturee(self):
        prestation = self.Facture(self.location)
        self.assertEqual(self.Deplace(self.location, self.salle, "2026-12-20T14:00", "2026-12-20T18:00").status_code, 401)
        reponse = self.Post("supprimer_location", idlocation=self.location.pk)
        self.assertEqual(reponse.status_code, 401)
        self.assertIn("facturée", reponse.json()["erreur"])
        self.assertTrue(Prestation.objects.filter(pk=prestation.pk).exists())
        # Le formulaire complet applique la même règle, mais les observations restent modifiables
        self.assertEqual(self.Formulaire(idlocation=self.location.pk, date_debut_0="20/12/2026", date_debut_1="14:00", date_fin_0="20/12/2026", date_fin_1="18:00").status_code, 401)
        self.assertEqual(self.Formulaire(idlocation=self.location.pk, observations="Clés remises").status_code, 200)
        self.location.refresh_from_db()
        self.assertEqual((self.location.observations, self.location.date_debut), ("Clés remises", DT(2026, 12, 18, 14)))

    def test_fiche_famille(self):
        """ Le formulaire de la fiche famille applique les mêmes contrôles """
        admin = Utilisateur.objects.create_superuser(username="admin", password="Motdepasse-123!")
        self.client.force_login(admin, backend="django.contrib.auth.backends.ModelBackend")
        self.Facture(self.location)
        url = reverse("famille_locations_modifier", args=[self.famille.pk, self.location.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        valeurs = {"produit": self.salle.pk, "selection_periode": "UNIQUE", "date_debut_0": "18/12/2026", "date_debut_1": "15:00", "date_fin_0": "18/12/2026", "date_fin_1": "18:00", "quantite": 1, "recurrence_frequence_type": 1,
                   "prestation_set-TOTAL_FORMS": 0, "prestation_set-INITIAL_FORMS": 0}
        self.assertContains(self.client.post(url, valeurs), "déjà facturée")
        self.assertEqual(self.client.post(url, {**valeurs, "date_debut_0": "18/12/2026", "date_debut_1": "14:00", "observations": "Test"}).status_code, 302)
        # Stock : 150 chaises puis 50 sur la même période, mais pas une de plus
        url = reverse("famille_locations_ajouter", args=[self.famille.pk])
        self.assertEqual([self.client.post(url, {**valeurs, "produit": self.chaise.pk, "quantite": quantite}).status_code for quantite in (150, 50, 1)], [302, 302, 200])

    # ---------- Saisie ----------
    def Formulaire(self, **donnees):
        valeurs = {"idlocation": "None", "famille": self.famille.pk, "produit": self.salle.pk, "selection_periode": "UNIQUE", "date_debut_0": "18/12/2026", "date_debut_1": "14:00", "date_fin_0": "18/12/2026", "date_fin_1": "18:00", "quantite": 1, "observations": "",
                   "recurrence_frequence_type": 1, "prestation_set-TOTAL_FORMS": 0, "prestation_set-INITIAL_FORMS": 0, "prestation_set-MIN_NUM_FORMS": 0, "prestation_set-MAX_NUM_FORMS": 1000}
        valeurs.update(donnees)
        return self.Post("valid_form_detail_location", **valeurs)

    def test_formulaire(self):
        self.assertIn("indisponible", self.Formulaire().json()["erreur"])
        self.assertEqual(self.Formulaire(date_debut_0="18/12/2026", date_debut_1="18:00", date_fin_0="18/12/2026", date_fin_1="20:00").status_code, 200)
        self.assertEqual(self.Formulaire(produit=self.chaise.pk, quantite=200).status_code, 200)
        self.assertEqual(self.Formulaire(produit=self.chaise.pk, quantite=1).status_code, 401)
        # Série : chaque vendredi de janvier
        reponse = self.Formulaire(produit=self.autre.pk, selection_periode="RECURRENCE", recurrence_date_debut="01/01/2027", recurrence_date_fin="31/01/2027", recurrence_heure_debut="09:00", recurrence_heure_fin="12:00",
                                  recurrence_jours_scolaires=[4], recurrence_jours_vacances=[4])
        self.assertEqual(reponse.status_code, 200, reponse.content)
        serie = Location.objects.filter(produit=self.autre)
        self.assertEqual(serie.count(), 5)
        self.assertEqual(Historique.objects.filter(titre="Ajout d'une série de locations").count(), 1)
        # Suppression d'une occurence puis de toute la série
        self.assertIn("form_html", self.Post("supprimer_location", idlocation=serie[0].pk).json())
        reponse = self.Post("supprimer_occurences", idlocation=serie[0].pk, donnees="OCCURENCE", periode="01/01/2027 - 31/01/2027")
        self.assertEqual(reponse.status_code, 200, reponse.content)
        self.assertEqual(serie.count(), 4)
        self.assertEqual(self.Post("supprimer_occurences", idlocation=serie[0].pk, donnees="TOUTES", periode="01/01/2027 - 31/01/2027").status_code, 200)
        self.assertEqual(Location.objects.filter(produit=self.autre).count(), 0)

    def Serie(self, **donnees):
        return self.Formulaire(**{**dict(produit=self.autre.pk, selection_periode="RECURRENCE", recurrence_date_debut="21/12/2026", recurrence_date_fin="03/01/2027", recurrence_heure_debut="09:00", recurrence_heure_fin="12:00",
                                  recurrence_jours_scolaires=[4]), **donnees})

    def Dates(self):
        return [location.date_debut.strftime("%d/%m") for location in Location.objects.filter(produit=self.autre).order_by("date_debut")]

    def test_recurrence(self):
        """ Fériés, vacances, horaires et série vide """
        Ferie.objects.create(type="fixe", nom="Noël", jour=25, mois=12, annee=0)
        self.assertIn("Aucune location", self.Serie(recurrence_date_fin="26/12/2026").json()["erreur"])
        self.assertEqual(self.Serie().status_code, 200)
        self.assertEqual(self.Dates(), ["01/01"])
        Location.objects.filter(produit=self.autre).delete()
        self.assertEqual(self.Serie(recurrence_feries="on").status_code, 200)
        self.assertEqual(self.Dates(), ["25/12", "01/01"])
        Location.objects.filter(produit=self.autre).delete()
        Vacance.objects.create(nom="Noël", annee=2026, date_debut=datetime.date(2026, 12, 19), date_fin=datetime.date(2026, 12, 27))
        self.assertEqual(self.Serie(recurrence_feries="on").json()["message"], "1 location enregistrée")
        Location.objects.filter(produit=self.autre).delete()
        # Les jours de vacances ne comptent que si la case est cochée
        self.Serie(recurrence_jours_vacances=[1, 2])
        self.assertEqual(self.Dates(), ["01/01"])
        Location.objects.filter(produit=self.autre).delete()
        self.Serie(recurrence_jours_vacances=[1, 2], recurrence_vacances="on")
        self.assertEqual(self.Dates(), ["22/12", "23/12", "01/01"])
        Location.objects.filter(produit=self.autre).delete()
        for anomalie in ({"recurrence_heure_fin": "09:00"}, {"recurrence_heure_fin": "08:00"}, {"recurrence_jours_scolaires": []}, {"recurrence_date_fin": "20/12/2026"}, {"recurrence_date_fin": "01/01/2035"}, {"recurrence_date_debut": ""}):
            self.assertEqual(self.Serie(**anomalie).status_code, 401, anomalie)
        self.assertEqual(self.Dates(), [])

    def test_recurrence_conflits(self):
        self.Cree(self.autre, DT(2026, 12, 25, 10), DT(2026, 12, 25, 11))
        question = QuestionnaireQuestion.objects.create(categorie="location", label="Personnes", controle="entier", ordre=1, visible=True)
        donnees = {"question_%d" % question.pk: 80, "prestation_set-TOTAL_FORMS": 2, "prestation_set-0-label": "Salle", "prestation_set-0-montant": "50", "prestation_set-0-tva": "0", "prestation_set-1-label": "Caution", "prestation_set-1-montant": "10", "prestation_set-1-tva": ""}
        self.assertIn("25/12/2026", self.Serie(**donnees).json()["erreur"])
        self.assertEqual(self.Serie(**donnees, recurrence_ignorer="on").json()["message"], "1 location enregistrée, 1 date ignorée")
        location = Location.objects.get(produit=self.autre, serie__isnull=False)
        self.assertEqual([(p.label, p.montant, p.montant_initial, p.date) for p in location.prestation_set.order_by("pk")], [("Salle", 50, 50, datetime.date(2027, 1, 1)), ("Caution", 10, 10, datetime.date(2027, 1, 1))])
        self.assertEqual(QuestionnaireReponse.objects.get(donnee=location.pk).reponse, "80")

    def test_periode(self):
        for anomalie in ({"date_fin_0": "", "date_fin_1": ""}, {"date_fin_1": ""}, {"date_fin_1": "14:00"}, {"date_fin_0": "17/12/2026"}, {"date_debut_0": ""}, {"quantite": 0}, {"quantite": ""}, {"date_debut_0": "n'importe quoi"}):
            self.assertEqual(self.Formulaire(**{"produit": self.autre.pk, **anomalie}).status_code, 401, anomalie)
        # Sans date de fin : la fin saisie auparavant est ignorée
        self.assertEqual(self.Formulaire(produit=self.autre.pk, selection_periode="ILLIMITEE").status_code, 200)
        location = Location.objects.get(produit=self.autre)
        self.assertIsNone(location.date_fin)
        self.assertEqual(self.Formulaire(idlocation=location.pk, produit=self.autre.pk, selection_periode="ILLIMITEE", observations="Test").status_code, 200)
        location.refresh_from_db()
        self.assertEqual((location.date_fin, location.observations), (None, "Test"))

    def test_prestations(self):
        self.assertEqual(self.Formulaire(produit=self.autre.pk, **{"prestation_set-TOTAL_FORMS": 1, "prestation_set-0-label": "", "prestation_set-0-montant": "50"}).status_code, 401)
        self.assertFalse(Location.objects.filter(produit=self.autre).exists())
        self.Formulaire(produit=self.autre.pk, **{"prestation_set-TOTAL_FORMS": 1, "prestation_set-0-label": "Salle", "prestation_set-0-montant": "50"})
        location = Location.objects.get(produit=self.autre)
        prestation = location.prestation_set.get()
        # Modification d'une ligne, ajout et suppression
        ligne = {"prestation_set-INITIAL_FORMS": 1, "prestation_set-TOTAL_FORMS": 2, "prestation_set-0-idprestation": prestation.pk, "prestation_set-0-label": "Salle", "prestation_set-0-montant": "60", "prestation_set-1-label": "Ménage", "prestation_set-1-montant": "15"}
        reponse = self.Formulaire(idlocation=location.pk, produit=self.autre.pk, date_debut_0="19/12/2026", date_fin_0="19/12/2026", **ligne)
        self.assertEqual(reponse.status_code, 200, reponse.content)
        self.assertEqual([(p.label, p.montant, p.date.day) for p in location.prestation_set.order_by("pk")], [("Salle", 60, 19), ("Ménage", 15, 19)])
        ligne.update({"prestation_set-INITIAL_FORMS": 1, "prestation_set-TOTAL_FORMS": 1, "prestation_set-0-DELETE": "on"})
        self.Formulaire(idlocation=location.pk, produit=self.autre.pk, date_debut_0="19/12/2026", date_fin_0="19/12/2026", **ligne)
        self.assertEqual([p.label for p in location.prestation_set.all()], ["Ménage"])

    def test_serie_conservee(self):
        """ Modifier une location ne la détache pas de sa série """
        Location.objects.filter(pk=self.location.pk).update(serie="abc")
        self.assertEqual(self.Formulaire(idlocation=self.location.pk, observations="Test").status_code, 200)
        self.location.refresh_from_db()
        self.assertEqual((self.location.serie, self.location.observations), ("abc", "Test"))

    def test_prestation_facturee(self):
        """ Une prestation facturée ne peut être ni modifiée ni supprimée depuis le formulaire """
        prestation = self.Facture(self.location)
        html = self.Post("get_form_detail_location", idlocation=self.location.pk).json()["form_html"]
        self.assertIn("Location facturée", html)
        self.assertNotIn("lf_tarif", html)
        ligne = {"prestation_set-INITIAL_FORMS": 1, "prestation_set-TOTAL_FORMS": 1, "prestation_set-0-idprestation": prestation.pk, "prestation_set-0-label": "X", "prestation_set-0-montant": "1", "prestation_set-0-DELETE": "on"}
        # Comme dans le navigateur : les champs verrouillés ne sont pas envoyés
        self.assertEqual(self.Post("valid_form_detail_location", idlocation=self.location.pk, observations="Clés", **ligne).status_code, 200)
        prestation.refresh_from_db()
        self.location.refresh_from_db()
        self.assertEqual((prestation.label, prestation.montant, self.location.observations, self.location.date_fin), ("Salle des fêtes", 100, "Clés", DT(2026, 12, 18, 18)))

    def Cree_serie(self):
        """ 4 vendredis de 9h à 12h dans la salle polyvalente, avec une prestation de 50 """
        self.Serie(recurrence_date_debut="01/01/2027", recurrence_date_fin="22/01/2027", observations="Cours", **{"prestation_set-TOTAL_FORMS": 1, "prestation_set-0-label": self.autre.nom, "prestation_set-0-montant": "50", "prestation_set-0-tva": "0"})
        return list(Location.objects.filter(produit=self.autre).order_by("date_debut"))

    def Modifie_serie(self, location, portee="SERIE", url=None, montant="50", **donnees):
        prestation = location.prestation_set.first()
        valeurs = {"idlocation": location.pk, "portee": portee, "produit": location.produit_id, "selection_periode": "UNIQUE", "date_debut_0": location.date_debut.strftime("%d/%m/%Y"), "date_debut_1": location.date_debut.strftime("%H:%M"),
                   "date_fin_0": location.date_fin.strftime("%d/%m/%Y"), "date_fin_1": location.date_fin.strftime("%H:%M"), "quantite": location.quantite, "observations": location.observations, "recurrence_frequence_type": 1,
                   "prestation_set-TOTAL_FORMS": 1, "prestation_set-INITIAL_FORMS": 1, "prestation_set-0-idprestation": prestation.pk, "prestation_set-0-label": prestation.label, "prestation_set-0-montant": montant, "prestation_set-0-tva": "0.00"}
        return self.client.post(reverse(url or "ajax_planning_locations_valid_form_detail_location"), {**valeurs, **donnees}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")

    def Etat(self, serie):
        return [(l.date_debut.strftime("%d %Hh"), l.date_fin.strftime("%d %Hh"), l.observations) for l in Location.objects.filter(serie=serie).order_by("date_debut")]

    def test_serie_horaires(self):
        serie = self.Cree_serie()
        self.assertEqual(len(serie), 4)
        apercu = self.Modifie_serie(serie[1], "SUIVANTES", "ajax_location_apercu", date_fin_1="14:00").json()
        self.assertEqual((apercu["nbre"], apercu["champs"], apercu["etat"]), (3, ["période"], "ok"))
        self.assertEqual(self.Modifie_serie(serie[1], "SUIVANTES", date_fin_1="14:00").json()["message"], "3 locations modifiées")
        self.assertEqual(self.Etat(serie[0].serie), [("01 09h", "01 12h", "Cours"), ("08 09h", "08 14h", "Cours"), ("15 09h", "15 14h", "Cours"), ("22 09h", "22 14h", "Cours")])
        # Décalage de toute la série au samedi : les heures de fin propres à chaque location sont remplacées par celle du formulaire
        serie[1].refresh_from_db()
        self.assertEqual(self.Modifie_serie(serie[1], date_debut_0="09/01/2027", date_debut_1="10:00", date_fin_0="09/01/2027").status_code, 200)
        self.assertEqual([etat[:2] for etat in self.Etat(serie[0].serie)], [("02 10h", "02 14h"), ("09 10h", "09 14h"), ("16 10h", "16 14h"), ("23 10h", "23 14h")])
        self.assertEqual(list(Prestation.objects.filter(location__serie=serie[0].serie).order_by("date").values_list("date__day", flat=True)), [2, 9, 16, 23])
        # Décalage d'une semaine : chaque location prend la place de la suivante sans conflit
        serie[0].refresh_from_db()
        self.assertEqual(self.Modifie_serie(serie[0], date_debut_0="09/01/2027", date_fin_0="09/01/2027").status_code, 200)
        self.assertEqual([etat[0] for etat in self.Etat(serie[0].serie)], ["09 10h", "16 10h", "23 10h", "30 10h"])

    def test_serie_champs(self):
        """ Seuls les champs modifiés sont appliqués aux autres locations """
        serie = self.Cree_serie()
        Location.objects.filter(pk=serie[2].pk).update(observations="Particulier")
        self.assertEqual(self.Modifie_serie(serie[0], montant="60").status_code, 200)
        self.assertEqual([(p.montant, p.montant_initial) for p in Prestation.objects.filter(location__serie=serie[0].serie)], [(60, 60)] * 4)
        self.assertEqual(self.Etat(serie[0].serie)[2][2], "Particulier")
        self.assertEqual(self.Modifie_serie(serie[0], montant="60", observations="Yoga").status_code, 200)
        self.assertEqual(set([etat[2] for etat in self.Etat(serie[0].serie)]), {"Yoga"})
        self.assertEqual(Prestation.objects.filter(location__serie=serie[0].serie).count(), 4)
        # Changement de produit : le libellé suit, le montant est conservé
        self.assertEqual(self.Modifie_serie(serie[0], montant="60", observations="Yoga", produit=self.chaise.pk, quantite=5).status_code, 200)
        self.assertEqual(Location.objects.filter(serie=serie[0].serie, produit=self.chaise, quantite=5).count(), 4)
        self.assertEqual(Prestation.objects.filter(location__serie=serie[0].serie, label="Chaise", montant=60).count(), 3)
        # Une seule location
        self.assertEqual(self.Modifie_serie(Location.objects.get(pk=serie[1].pk), "OCCURENCE", montant="60", observations="Seule").status_code, 200)
        self.assertEqual([etat[2] for etat in self.Etat(serie[0].serie)], ["Yoga", "Seule", "Yoga", "Yoga"])

    def test_serie_conflits(self):
        serie = self.Cree_serie()
        self.Cree(self.autre, DT(2027, 1, 15, 14), DT(2027, 1, 15, 16))
        self.Facture(serie[3])
        apercu = self.Modifie_serie(serie[0], url="ajax_location_apercu", date_fin_1="15:00").json()
        self.assertEqual((apercu["nbre"], apercu["nbre_ignorees"], apercu["nbre_facturees"], apercu["etat"]), (2, 1, 1, "ko"))
        self.assertIn("15 janv. 2027", self.Modifie_serie(serie[0], date_fin_1="15:00").json()["erreur"])
        self.assertEqual(set([etat[1][3:] for etat in self.Etat(serie[0].serie)]), {"12h"})
        self.assertEqual(self.Modifie_serie(serie[0], date_fin_1="15:00", recurrence_ignorer="on").json()["message"], "2 locations modifiées, 1 inchangée (produit indisponible), 1 inchangée (déjà facturée)")
        self.assertEqual([etat[1] for etat in self.Etat(serie[0].serie)], ["01 15h", "08 15h", "15 12h", "22 12h"])
        self.assertEqual(Prestation.objects.filter(location=serie[3], facture__isnull=False).count(), 1)
        # La location affichée doit elle-même être disponible, et une série garde une date de fin
        self.assertEqual(self.Modifie_serie(serie[2], date_fin_1="15:00", recurrence_ignorer="on").status_code, 401)
        self.assertEqual(self.Modifie_serie(serie[2], selection_periode="ILLIMITEE").status_code, 401)

    def test_serie_location_refusee(self):
        """ Une location laissée à sa place peut en gêner une autre """
        serie = self.Cree_serie()
        self.Cree(self.autre, DT(2027, 1, 29, 9), DT(2027, 1, 29, 12))
        reponse = self.Modifie_serie(serie[0], date_debut_0="08/01/2027", date_fin_0="08/01/2027", recurrence_ignorer="on")
        self.assertEqual(reponse.status_code, 401)
        self.assertEqual([etat[0] for etat in self.Etat(serie[0].serie)], ["01 09h", "08 09h", "15 09h", "22 09h"])

    def Apercu(self, **donnees):
        valeurs = {"idlocation": "None", "produit": self.salle.pk, "selection_periode": "UNIQUE", "date_debut_0": "18/12/2026", "date_debut_1": "09:00", "date_fin_0": "18/12/2026", "date_fin_1": "16:00", "quantite": 1, "recurrence_frequence_type": 1}
        return self.client.post(reverse("ajax_location_apercu"), {**valeurs, **donnees}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")

    def test_apercu(self):
        data = self.Apercu().json()
        self.assertEqual((data["etat"], data["titre"], len(data["frise"]["conflits"]), len(data["tarifs"])), ("ko", "Déjà réservé", 1, 1))
        self.assertIn("de 14h à 18h", data["message"])
        self.assertIn("Libre de 7h à 14h, de 18h à minuit", data["message"])
        self.assertEqual(self.Apercu(date_fin_1="14:00").json()["etat"], "ok")
        self.assertEqual(self.Apercu(idlocation=self.location.pk).json()["etat"], "ok")
        self.assertEqual(self.Apercu(selection_periode="ILLIMITEE").json()["etat"], "ko")
        self.assertEqual(self.Apercu(date_fin_0="20/12/2026").json()["etat"], "ko")
        self.assertEqual(self.Apercu(date_fin_0="20/06/2027").json()["etat"], "ko")
        for attente in ({"produit": ""}, {"date_fin_1": ""}, {"date_fin_1": "08:00"}, {"selection_periode": "RECURRENCE"}):
            self.assertEqual(self.Apercu(**attente).json()["etat"], "attente", attente)
        # Produit en plusieurs exemplaires
        self.Cree(self.chaise, DT(2026, 12, 18, 12), DT(2026, 12, 18, 14), 150)
        data = self.Apercu(produit=self.chaise.pk, quantite=60).json()
        self.assertEqual((data["etat"], data["titre"], data["stock"]), ("ko", "50 disponibles sur 200", 200))
        self.assertEqual([(tranche["reste"], tranche["ko"]) for tranche in data["frise"]["restes"]], [(200, False), (50, True), (200, False)])
        self.assertIn("120,00", data["tarifs"][0]["texte"])
        # Récurrence
        data = self.Apercu(selection_periode="RECURRENCE", recurrence_date_debut="14/12/2026", recurrence_date_fin="31/12/2026", recurrence_heure_debut="15:00", recurrence_heure_fin="16:00", recurrence_jours_scolaires=[4]).json()
        self.assertEqual((data["nbre"], data["nbre_ignorees"], [d["libre"] for d in data["dates"]]), (1, 1, [False, True]))
        self.utilisateur.user_permissions.clear()
        self.assertEqual(self.Apercu().status_code, 403)

    def test_saisie_rapide(self):
        infos = self.Post("get_infos_creation", produit=self.chaise.pk, quantite=10, date_debut="2026-12-20T09:00", date_fin="2026-12-20T18:00").json()
        self.assertEqual((infos["reste"], len(infos["tarifs"])), (200, 1))
        self.assertIn("20.00", infos["tarifs"][0])
        donnees = {"produit": self.chaise.pk, "quantite": 10, "date_debut": "2026-12-20T09:00", "date_fin": "2026-12-20T18:00", "famille": self.famille.pk}
        self.assertEqual(self.Post("creer_location", **donnees, tarif=0).status_code, 200)
        prestation = Prestation.objects.get(location__produit=self.chaise)
        self.assertEqual((prestation.montant, prestation.montant_initial, prestation.famille, prestation.date, prestation.categorie), (20, 20, self.famille, datetime.date(2026, 12, 20), "location"))
        self.assertEqual(self.Post("creer_location", **donnees, tarif="").status_code, 200)
        self.assertEqual(Prestation.objects.filter(location__produit=self.chaise).count(), 1)
        for anomalie in ({"quantite": 181}, {"quantite": 0}, {"famille": ""}, {"tarif": 5}, {"date_fin": "2026-12-20T08:00"}, {"date_debut": "n'importe quoi"}):
            self.assertEqual(self.Post("creer_location", **{**donnees, **anomalie}).status_code, 401, anomalie)
        self.assertEqual(Location.objects.filter(produit=self.chaise).count(), 2)

    def test_suppression(self):
        self.assertEqual(self.Post("supprimer_location", idlocation=self.location.pk).json(), {"succes": True})
        self.assertFalse(Location.objects.exists())
        self.assertEqual(Historique.objects.filter(titre="Suppression d'une location").count(), 1)
        self.assertEqual(self.Post("supprimer_location", idlocation=self.location.pk).status_code, 404)

    def test_form_detail(self):
        self.assertIn("Modifier", self.Post("get_form_detail_location", idlocation=self.location.pk).json()["titre"])
        html = self.Post("get_form_detail_location", dupliquer=self.location.pk).json()["form_html"]
        self.assertIn('value="14:00"', html)
        self.assertNotIn("DUPONT <script>", html)
        self.assertEqual(self.Post("get_form_detail_location", date_debut="2026-12-20T09:00", date_fin="2026-12-20T11:00").status_code, 200)

    # ---------- Cadres et réglages ----------
    def test_reperes(self):
        self.Cree(self.chaise, DT(2026, 12, 18, 8), DT(2026, 12, 20), 5, famille=self.autre_famille)
        bornes = json.dumps(["2026-12-%02dT00:00" % j for j in (17, 18, 19, 20, 21)])
        self.assertEqual(self.Post("get_reperes", bornes=bornes).json()["nombres"], [0, 2, 1, 0])
        self.assertEqual(self.Post("get_reperes", bornes=bornes, idfamille=self.famille.pk).json()["nombres"], [0, 1, 0, 0])
        self.assertEqual(self.Post("get_reperes", bornes=bornes, produits_masques=json.dumps([self.salle.pk])).json()["nombres"], [0, 1, 1, 0])
        self.assertEqual(self.Post("get_reperes", bornes="[1]").status_code, 401)

    def test_familles(self):
        self.assertEqual(len(self.Post("get_familles", recherche="").json()["results"]), 2)
        self.assertEqual([f["id"] for f in self.Post("get_familles", recherche="", avec_locations="true").json()["results"]], [self.famille.pk])

    def test_parametres(self):
        # Reprise des réglages de l'ancien planning
        Parametre.objects.create(nom="parametres", categorie="planning_locations", utilisateur=self.utilisateur, parametre=json.dumps({"vue_favorite": "dayGridMonth", "heure_min": "08:00:00", "heure_max": "22:00:00", "barre_label_observations": False}))
        parametres = utils_planning_locations.Get_parametres(self.utilisateur)
        self.assertEqual((parametres["vue"], parametres["presentation"], parametres["heure_min"], parametres["heure_max"], parametres["observations"]), ("mois", "calendrier", 8, 22, False))
        self.assertEqual(self.Post("valid_form_parametres", vue="annee", presentation="produits", heure_min=6, heure_max=23, observations="on").status_code, 200)
        self.assertEqual(self.Post("memoriser", scolaire="true", couleur="famille").status_code, 200)
        self.assertEqual(self.Post("memoriser", couleur="<script>").status_code, 200)
        parametres = utils_planning_locations.Get_parametres(self.utilisateur)
        self.assertEqual(parametres, {"vue": "annee", "presentation": "produits", "heure_min": 6, "heure_max": 23, "observations": True, "stock": True, "scolaire": True, "couleur": "famille"})
        self.assertEqual(self.Post("valid_form_parametres", vue="annee", presentation="produits", heure_min=20, heure_max=8).status_code, 401)
        self.assertEqual(self.Post("get_form_parametres").status_code, 200)

    # ---------- Editions ----------
    def test_editions(self):
        self.Cree(self.autre, DT(2026, 10, 1), None, observations="=1+1 & <b>test")
        self.Cree(self.chaise, DT(2026, 12, 18, 8), DT(2026, 12, 20), 250)
        for index in range(45):
            self.Cree(self.chaise, DT(2026, 12, 18, 8), DT(2026, 12, 18, 9))
        for vue, debut, fin in (("jour", "2026-12-18", "2026-12-19"), ("semaine", "2026-12-14", "2026-12-21"), ("mois", "2026-12-01", "2027-01-01"), ("annee", "2026-01-01", "2027-01-01"), ("annee", "2026-09-01", "2027-09-01")):
            for type_document in ("planning", "liste"):
                reponse = self.Post("imprimer", vue=vue, type=type_document, date_debut=debut + "T00:00", date_fin=fin + "T00:00")
                self.assertEqual(reponse.status_code, 200, (vue, type_document))
            self.assertTrue(self.Post("exporter_excel", date_debut=debut + "T00:00", date_fin=fin + "T00:00").json()["url"].endswith(".xlsx"))
        self.assertEqual(self.Post("exporter_excel", date_debut="2020-01-01T00:00", date_fin="2020-02-01T00:00").status_code, 401)

    # ---------- Options ----------
    def Dans(self, jours):
        return datetime.date.today() + datetime.timedelta(days=jours)

    def Option(self, jours=5, **kwargs):
        return self.Cree(self.autre, DT(2026, 12, 18, 14), DT(2026, 12, 18, 18), etat="OPTION", option_limite=self.Dans(jours) if jours is not None else None, **kwargs)

    def Dispo(self, produit=None, quantite=1):
        return not utils_locations.Verifie_dispo_produit(produit or self.autre, DT(2026, 12, 18, 10), DT(2026, 12, 18, 20), quantite=quantite)

    def test_option_bloquante(self):
        """ Une option réserve le produit jusqu'à sa date limite incluse """
        for jours, libre in ((None, False), (5, False), (0, False), (-1, True)):
            option = self.Option(jours)
            self.assertEqual(self.Dispo(), libre, jours)
            self.assertEqual(option.Est_bloquante(), not libre, jours)
            self.assertEqual(self.Post("get_disponibilites", date_debut="2026-12-18T10:00", date_fin="2026-12-18T20:00").json()["restes"][str(self.autre.pk)], int(libre))
            option.delete()
        self.Option(-1, famille=self.autre_famille)
        data = self.Post("get_donnees", date_debut="2026-12-18T00:00", date_fin="2026-12-19T00:00").json()
        self.assertEqual([(l["et"], l["exp"], l["bl"]) for l in data["locations"] if l["p"] == self.autre.pk], [("OPTION", True, False)])

    def test_option_formulaire(self):
        ligne = {"prestation_set-TOTAL_FORMS": 1, "prestation_set-0-label": "Salle", "prestation_set-0-montant": "50", "prestation_set-0-tva": "0"}
        self.assertEqual(self.Formulaire(produit=self.autre.pk, etat="OPTION", option_limite=self.Dans(-1).strftime("%d/%m/%Y")).status_code, 401)
        reponse = self.Formulaire(produit=self.autre.pk, etat="OPTION", option_limite=self.Dans(3).strftime("%d/%m/%Y"), **ligne)
        self.assertEqual(reponse.json()["message"], "Option enregistrée")
        option = Location.objects.get(produit=self.autre)
        self.assertEqual((option.etat, option.option_limite, option.prestation_set.count()), ("OPTION", self.Dans(3), 0))
        # Une option expirée reste modifiable, mais la prolonger exige que le produit soit libre
        Location.objects.filter(pk=option.pk).update(option_limite=self.Dans(-2))
        self.Cree(self.autre, DT(2026, 12, 18, 15), DT(2026, 12, 18, 16))
        donnees = dict(idlocation=option.pk, produit=self.autre.pk, etat="OPTION")
        self.assertEqual(self.Formulaire(**donnees, option_limite=self.Dans(-2).strftime("%d/%m/%Y"), observations="Rappeler").status_code, 200)
        self.assertEqual(self.Formulaire(**donnees, option_limite=self.Dans(2).strftime("%d/%m/%Y")).status_code, 401)
        self.assertEqual(self.Formulaire(**{**donnees, "etat": "CONFIRMEE"}, **ligne).status_code, 401)
        # Confirmation depuis le formulaire : la prestation est créée
        Location.objects.filter(produit=self.autre, etat="CONFIRMEE").delete()
        self.assertEqual(self.Formulaire(**{**donnees, "etat": "CONFIRMEE"}, **ligne).status_code, 200)
        option.refresh_from_db()
        self.assertEqual((option.etat, option.option_limite, option.prestation_set.get().montant), ("CONFIRMEE", None, 50))
        # Retour en option : la prestation est retirée
        self.assertEqual(self.Formulaire(**donnees).status_code, 200)
        self.assertEqual(Prestation.objects.filter(location=option).count(), 0)

    def Action(self, location, action, **donnees):
        return self.Post("valid_form_etat", idlocation=location.pk, action=action, **donnees)

    def test_confirmer(self):
        option = self.Option()
        html = self.Post("get_form_etat", idlocation=option.pk, action="confirmer").json()["form_html"]
        self.assertIn('<option value="0" selected>', html)
        self.assertEqual(self.Action(option, "confirmer", tarif="99").status_code, 401)
        self.assertEqual(self.Action(option, "confirmer", tarif="0").json()["message"], "Location confirmée")
        option.refresh_from_db()
        prestation = option.prestation_set.get()
        self.assertEqual((option.etat, option.option_limite, prestation.montant, prestation.date, prestation.categorie), ("CONFIRMEE", None, 50, datetime.date(2026, 12, 18), "location"))
        self.assertEqual(self.Action(option, "confirmer", tarif="0").status_code, 401)
        # Option expirée dont le produit a été reloué
        expiree = self.Option(-1)
        self.assertEqual(self.Action(expiree, "confirmer").status_code, 401)
        option.delete()
        self.assertEqual(self.Action(expiree, "confirmer").status_code, 200)
        self.assertEqual(expiree.prestation_set.count(), 0)

    def test_annuler(self):
        prestation = Prestation.objects.create(date=datetime.date(2026, 12, 18), categorie="location", label="Salle", montant=100, famille=self.famille, location=self.location)
        self.assertIn("100,00", self.Post("get_form_etat", idlocation=self.location.pk, action="annuler").json()["form_html"])
        self.assertEqual(self.Action(self.location, "annuler", motif="Désistement", prestation="CONSERVER").json()["message"], "Location annulée")
        self.location.refresh_from_db()
        self.assertEqual((self.location.etat, self.location.motif_annulation, Prestation.objects.count()), ("ANNULEE", "Désistement", 1))
        self.assertTrue(self.Dispo(self.salle))
        self.assertEqual(self.Deplace(self.location, self.salle, "2026-12-20T14:00", "2026-12-20T18:00").status_code, 401)
        self.assertEqual(self.Formulaire(idlocation=self.location.pk, date_debut_1="15:00").status_code, 401)
        self.assertEqual(self.Formulaire(idlocation=self.location.pk, observations="Vu").status_code, 200)
        self.location.refresh_from_db()
        self.assertEqual((self.location.etat, self.location.motif_annulation, self.location.observations), ("ANNULEE", "Désistement", "Vu"))
        # Rétablissement, refusé si le produit a été reloué
        autre = self.Cree(self.salle, DT(2026, 12, 18, 15), DT(2026, 12, 18, 16))
        self.assertEqual(self.Action(self.location, "retablir").status_code, 401)
        autre.delete()
        self.assertEqual(self.Action(self.location, "retablir").json()["message"], "Location rétablie")
        self.assertEqual(Prestation.objects.get().pk, prestation.pk)
        self.assertEqual(self.Action(self.location, "annuler", prestation="SUPPRIMER").status_code, 200)
        self.assertFalse(Prestation.objects.exists())

    def test_annuler_facturee(self):
        prestation = self.Facture(self.location)
        self.assertIn("conservée", self.Action(self.location, "annuler", prestation="SUPPRIMER").json()["message"])
        self.assertTrue(Prestation.objects.filter(pk=prestation.pk, location=self.location).exists())
        self.assertEqual(self.Formulaire(idlocation=self.location.pk, etat="OPTION").status_code, 200)
        self.location.refresh_from_db()
        self.assertEqual(self.location.etat, "ANNULEE")

    def test_etat_serie(self):
        self.Serie(recurrence_date_debut="01/01/2027", recurrence_date_fin="22/01/2027", etat="OPTION", option_limite=self.Dans(4).strftime("%d/%m/%Y"))
        serie = list(Location.objects.filter(produit=self.autre).order_by("date_debut"))
        self.assertEqual([(l.etat, l.option_limite) for l in serie], [("OPTION", self.Dans(4))] * 4)
        self.assertEqual(self.Action(serie[1], "confirmer", portee="SUIVANTES", tarif="0").json()["message"], "3 locations confirmées")
        self.assertEqual(Prestation.objects.filter(location__in=serie, montant=50).count(), 3)
        self.assertEqual(self.Action(serie[2], "annuler", portee="SUIVANTES", prestation="SUPPRIMER", motif="Arrêt").json()["message"], "2 locations annulées")
        self.assertEqual([l.etat for l in Location.objects.filter(produit=self.autre).order_by("date_debut")], ["OPTION", "CONFIRMEE", "ANNULEE", "ANNULEE"])
        self.assertEqual(Prestation.objects.filter(location__in=serie).count(), 1)
        # Une date reprise entre-temps reste annulée
        self.Cree(self.autre, DT(2027, 1, 22, 9), DT(2027, 1, 22, 12))
        self.assertEqual(self.Action(serie[2], "retablir", portee="SERIE", tarif="0").json()["message"], "Location rétablie, 1 inchangée (produit indisponible)")

    def test_etat_serie_formulaire(self):
        """ L'état peut aussi être appliqué à toute une série depuis le formulaire """
        serie = self.Cree_serie()
        Location.objects.filter(pk=serie[3].pk).update(etat="ANNULEE")
        self.assertEqual(self.Modifie_serie(serie[0], etat="OPTION", option_limite=self.Dans(3).strftime("%d/%m/%Y")).json()["message"], "3 locations modifiées")
        etats = [(l.etat, l.option_limite, l.prestation_set.count()) for l in Location.objects.filter(serie=serie[0].serie).order_by("date_debut")]
        self.assertEqual(etats, [("OPTION", self.Dans(3), 0)] * 3 + [("ANNULEE", None, 1)])

    # ---------- Indisponibilités ----------
    def Indisponible(self, debut=DT(2026, 12, 18, 8), fin=DT(2026, 12, 20), quantite=None, produits=None, motif="Travaux"):
        indisponibilite = IndisponibiliteProduit.objects.create(motif=motif, date_debut=debut, date_fin=fin, quantite=quantite)
        indisponibilite.produits.set(produits or [self.autre])
        return indisponibilite

    def Form_indispo(self, nom="valid_form_indisponibilite", **donnees):
        valeurs = {"idindisponibilite": "", "liste_produits": ["p%d" % self.autre.pk], "motif": "Travaux", "type_quantite": "TOUT", "type_periode": "UNIQUE", "indispo_debut_0": "18/12/2026", "indispo_debut_1": "08:00", "indispo_fin_0": "19/12/2026", "indispo_fin_1": "18:00", "observations": ""}
        return self.Post(nom, **{**valeurs, **donnees})

    def test_indisponibilite(self):
        self.Indisponible()
        self.assertFalse(self.Dispo())
        self.assertIn("indisponible", self.Formulaire(produit=self.autre.pk).json()["erreur"])
        apercu = self.Apercu(produit=self.autre.pk).json()
        self.assertEqual((apercu["etat"], apercu["titre"]), ("ko", "Indisponible"))
        self.assertIn("Travaux", apercu["message"])
        self.assertEqual(self.Post("get_infos_creation", produit=self.autre.pk, date_debut="2026-12-18T10:00", date_fin="2026-12-18T12:00").json()["indisponible"], "Travaux")
        self.Indisponible(quantite=150, produits=[self.chaise], fin=None)
        self.assertEqual((self.Dispo(self.chaise, 50), self.Dispo(self.chaise, 51)), (True, False))
        donnees = self.Post("get_donnees", date_debut="2026-12-18T00:00", date_fin="2026-12-19T00:00").json()["locations"]
        self.assertEqual(sorted([(d["f"], d["q"]) for d in donnees if d["et"] == "INDISPONIBLE"]), [("Travaux", 1), ("Travaux", 150)])

    def test_indisponibilite_location_conservee(self):
        """ Une location prévue avant l'indisponibilité est conservée et reste modifiable """
        self.Indisponible(produits=[self.salle])
        self.assertEqual(self.Formulaire(idlocation=self.location.pk, observations="Prévenir").status_code, 200)
        self.assertEqual(self.Apercu(idlocation=self.location.pk, date_debut_1="14:00", date_fin_1="18:00").json()["etat"], "attente")
        self.assertEqual(self.Formulaire(idlocation=self.location.pk, date_debut_1="15:00").status_code, 401)

    def test_formulaire_indisponibilite(self):
        data = self.Form_indispo("apercu_indisponibilite", liste_produits=["c%d" % self.salle.categorie_id]).json()
        self.assertEqual((data["etat"], data["titre"], len(data["liste"])), ("ko", "1 location existe déjà", 1))
        data = self.Form_indispo("apercu_indisponibilite", liste_produits=["p%d" % self.chaise.pk], type_quantite="PARTIE", quantite=60).json()
        self.assertEqual((data["etat"], data["titre"], data["stock"]), ("ok", "140 sur 200", 200))
        for anomalie in ({"liste_produits": []}, {"motif": ""}, {"indispo_fin_0": "17/12/2026"}, {"indispo_fin_0": ""}, {"liste_produits": ["p%d" % self.chaise.pk], "type_quantite": "PARTIE", "quantite": 201}, {"liste_produits": ["p%d" % self.chaise.pk], "type_quantite": "PARTIE", "quantite": ""}):
            self.assertEqual(self.Form_indispo(**anomalie).status_code, 401, anomalie)
        self.assertEqual(self.Form_indispo(liste_produits=["c%d" % self.salle.categorie_id], type_periode="ILLIMITEE").status_code, 200)
        indisponibilite = IndisponibiliteProduit.objects.get()
        self.assertEqual((indisponibilite.produits.count(), indisponibilite.date_fin, indisponibilite.quantite), (3, None, None))
        self.assertTrue(Location.objects.filter(pk=self.location.pk).exists())
        self.assertIn("Modifier", self.Post("get_form_indisponibilite", idindisponibilite=indisponibilite.pk).json()["titre"])
        self.assertEqual(self.Form_indispo(idindisponibilite=indisponibilite.pk, motif="Ménage").status_code, 200)
        indisponibilite.refresh_from_db()
        self.assertEqual((indisponibilite.motif, indisponibilite.produits.count(), indisponibilite.date_fin), ("Ménage", 1, DT(2026, 12, 19, 18)))
        self.assertEqual(self.Post("supprimer_indisponibilite", idindisponibilite=indisponibilite.pk).status_code, 200)
        self.assertEqual((IndisponibiliteProduit.objects.count(), Historique.objects.filter(classe="IndisponibiliteProduit").count()), (0, 3))

    # ---------- Annuler un déplacement ----------
    def test_annuler_deplacement(self):
        prestation = Prestation.objects.create(date=datetime.date(2026, 12, 18), categorie="location", label=self.salle.nom, montant=100, famille=self.famille, location=self.location)
        retour = self.Deplace(self.location, self.autre, "2026-12-20T10:00", "2026-12-20T16:00").json()["retour"]
        self.assertEqual(self.Post("modifier_location", idlocation=self.location.pk, **retour).status_code, 200)
        self.location.refresh_from_db()
        prestation.refresh_from_db()
        self.assertEqual((self.location.produit, self.location.date_debut, self.location.date_fin, prestation.label, prestation.date), (self.salle, DT(2026, 12, 18, 14), DT(2026, 12, 18, 18), self.salle.nom, datetime.date(2026, 12, 18)))
        # Refusé si la location a encore bougé, ou si sa place a été prise
        retour = self.Deplace(self.location, self.salle, "2026-12-20T10:00", "2026-12-20T16:00").json()["retour"]
        self.Deplace(self.location, self.salle, "2026-12-21T10:00", "2026-12-21T16:00")
        self.assertIn("entre-temps", self.Post("modifier_location", idlocation=self.location.pk, **retour).json()["erreur"])
        retour = self.Deplace(self.location, self.salle, "2026-12-22T10:00", "2026-12-22T16:00").json()["retour"]
        self.Cree(self.salle, DT(2026, 12, 21, 10), DT(2026, 12, 21, 12))
        self.assertIn("indisponible", self.Post("modifier_location", idlocation=self.location.pk, **retour).json()["erreur"])

    # ---------- Filtres, éditions et autres pages ----------
    def test_etats_editions(self):
        self.Option()
        self.Cree(self.chaise, DT(2026, 12, 18, 9), DT(2026, 12, 18, 10), etat="ANNULEE", motif_annulation="Pluie")
        self.Indisponible(quantite=10, produits=[self.chaise])
        bornes = json.dumps(["2026-12-18T00:00", "2026-12-19T00:00"])
        self.assertEqual([self.Post("get_reperes", bornes=bornes, etats=etats).json()["nombres"] for etats in ("CONFIRMEE,OPTION", "CONFIRMEE", "CONFIRMEE,OPTION,ANNULEE", "")], [[2], [1], [3], [0]])
        for vue, fin in (("jour", "2026-12-19"), ("semaine", "2026-12-25"), ("mois", "2027-01-18"), ("annee", "2027-12-18")):
            for type_document in ("planning", "liste"):
                reponse = self.Post("imprimer", type=type_document, vue=vue, date_debut="2026-12-18T00:00", date_fin=fin + "T00:00", etats="CONFIRMEE,OPTION,ANNULEE")
                self.assertEqual(reponse.status_code, 200, (vue, type_document))
        self.assertEqual(self.Post("exporter_excel", date_debut="2026-12-18T00:00", date_fin="2026-12-19T00:00", etats="CONFIRMEE,OPTION,ANNULEE").status_code, 200)

    def test_autres_pages(self):
        admin = Utilisateur.objects.create_superuser(username="admin", password="Motdepasse-123!")
        self.client.force_login(admin, backend="django.contrib.auth.backends.ModelBackend")
        option = self.Option()
        # Fiche famille : liste, confirmation et annulation
        self.assertEqual(self.client.get(reverse("famille_locations_liste", args=[self.famille.pk])).status_code, 200)
        lien = lambda location, action: reverse("famille_locations_etat", kwargs={"idfamille": self.famille.pk, "pk": location.pk, "action": action})
        self.assertContains(self.client.get(lien(option, "confirmer")), "Confirmer la location")
        self.assertEqual(self.client.post(lien(option, "confirmer"), {"tarif": "0"}).status_code, 302)
        self.assertContains(self.client.get(lien(option, "annuler")), "50,00")
        self.assertEqual(self.client.post(lien(option, "annuler"), {"motif": "Test", "prestation": "SUPPRIMER"}).status_code, 302)
        option.refresh_from_db()
        self.assertEqual((option.etat, option.prestation_set.count()), ("ANNULEE", 0))
        self.assertEqual(self.client.get(lien(option, "confirmer")).status_code, 302)
        self.assertEqual(self.client.get(reverse("famille_locations_modifier", args=[self.famille.pk, option.pk])).status_code, 200)
        for nom in ("locations_liste", "locations_impression", "locations_email", "synthese_locations", "statistiques_locations"):
            self.assertEqual(self.client.get(reverse(nom)).status_code, 200, nom)

    def test_jours_indisponibles(self):
        self.Indisponible(DT(2026, 12, 18, 8), DT(2026, 12, 20, 10))
        jours = utils_locations.Get_jours_indisponibles(datetime.date(2026, 12, 1), datetime.date(2026, 12, 31))
        self.assertEqual(sorted(jours[self.autre.pk]), [datetime.date(2026, 12, 18), datetime.date(2026, 12, 19)])

    def test_statistiques(self):
        """ Seules les locations confirmées comptent, et les jours d'indisponibilité sont retirés de la capacité """
        from locations.views import statistiques_locations
        from locations.views.synthese_locations import View as Synthese
        self.Option()
        self.Cree(self.chaise, DT(2026, 12, 18, 9), DT(2026, 12, 18, 10), etat="ANNULEE")
        self.Indisponible(DT(2026, 12, 21), DT(2026, 12, 25), produits=[self.salle])
        parametres = {"periode": "2026-12-01;2026-12-31", "categories_produits": CategorieProduit.objects.all(), "comparer": False}
        data = statistiques_locations.Get_data(parametres)
        self.assertEqual(len(statistiques_locations.Get_locations(parametres, datetime.date(2026, 12, 1), datetime.date(2026, 12, 31))), 1)
        self.assertEqual([(l["jours_occupes"], l["jours_disponibles"]) for l in data["lignes"] if l["produit"] == self.salle.nom], [(1, 27)])
        colonnes, lignes = Synthese().Get_resultats({"periode": "2026-12-01;2026-12-31", "categories_produits": CategorieProduit.objects.all(), "regroupement": "mois", "donnees": "quantite"})
        self.assertEqual(len(colonnes), 2)
