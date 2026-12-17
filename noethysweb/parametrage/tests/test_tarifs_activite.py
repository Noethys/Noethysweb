# -*- coding: utf-8 -*-
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Tarifs d'une activité : vue d'ensemble, conflits, formulaire et noms de tarifs """

import datetime, decimal, json
from django.test import TestCase
from django.urls import reverse
from core.models import Activite, CategorieTarif, CombiTarif, Evenement, Famille, Groupe, Historique, NomTarif, Prestation, Structure, Tarif, TarifLigne, TypeCotisation, Unite, Utilisateur
from parametrage.forms.activites_tarifs import Clean_tarifs_lignes_data
from parametrage.utils.utils_vue_tarifs import Formate_nombre, Vue

AUJOURDHUI = datetime.date(2026, 12, 17)


class Base(TestCase):
    def setUp(self):
        self.structure = Structure.objects.create(nom="Structure")
        self.activite = Activite.objects.create(nom="Activité", abrege="ACT", structure=self.structure)
        self.unites = [Unite.objects.create(activite=self.activite, nom=nom, abrege=nom[:2], ordre=ordre) for ordre, nom in enumerate(("Journée", "Repas"), start=1)]
        self.groupes = [Groupe.objects.create(activite=self.activite, nom=nom, abrege=nom, ordre=ordre) for ordre, nom in enumerate(("G1", "G2"), start=1)]
        self.categories = [CategorieTarif.objects.create(activite=self.activite, nom=nom) for nom in ("Commune", "Hors commune")]
        self.nom = NomTarif.objects.create(activite=self.activite, nom="Journée")
        self.autre_nom = NomTarif.objects.create(activite=self.activite, nom="Repas")
        self.utilisateur = Utilisateur.objects.create_superuser(username="test", password="Motdepasse-123!", email="test@test.fr")
        self.utilisateur.structures.add(self.structure)
        self.client.force_login(self.utilisateur, backend="django.contrib.auth.backends.ModelBackend")
        self.url = reverse("activites_tarifs_liste", args=[self.activite.pk])

    def Creer(self, date_debut="2026-09-01", nom=None, categories=(0,), combis=((0,),), methode="montant_unique", lignes=None, type="JOURN", etats=("reservation", "present"), **kwargs):
        tarif = Tarif.objects.create(activite=self.activite, nom_tarif=nom or self.nom, date_debut=date_debut, type=type, methode=methode, etats=list(etats), label_prestation="nom_tarif", **kwargs)
        tarif.categories_tarifs.set([self.categories[index] for index in categories])
        for combi in combis:
            CombiTarif.objects.create(tarif=tarif, type=type).unites.set([self.unites[index] for index in combi])
        for num_ligne, ligne in enumerate(lignes or [{"montant_unique": 6.2}]):
            TarifLigne.objects.create(activite=self.activite, tarif=tarif, code=methode, num_ligne=num_ligne, **ligne)
        return Tarif.objects.get(pk=tarif.pk)

    def Get_etat(self, tarif):
        return [t.label_etat for t in Vue(self.activite.pk, date=AUJOURDHUI).tarifs if t.pk == tarif.pk][0]

    def Get_conflits(self):
        return [tuple(sorted(tarif.pk for tarif in conflit["tarifs"])) for conflit in Vue(self.activite.pk, date=AUJOURDHUI).Get_conflits()]


class Vue_ensemble(Base):
    def test_etats(self):
        ancien = self.Creer("2025-09-01")
        self.assertEqual(self.Get_etat(ancien), "En vigueur")
        self.Creer("2026-09-01")
        self.assertEqual(self.Get_etat(ancien), "Remplacé")
        self.assertEqual(self.Get_etat(self.Creer("2027-09-01")), "À venir")
        self.assertEqual(self.Get_etat(self.Creer("2024-09-01", date_fin=datetime.date(2025, 8, 31))), "Terminé")

    def test_remplacement_partiel(self):
        """ Un tarif encore utile n'est jamais classé dans les anciens """
        cas = {
            "catégorie": ({"categories": (0, 1)}, {}),
            "unités": ({"combis": ((0,), (1,))}, {}),
            "états": ({"etats": ("present", "absenti")}, {}),
            "durée limitée": ({}, {"date_fin": datetime.date(2026, 12, 31)}),
            "condition": ({}, {"age_max": 11}),
            "autre nom": ({}, {"nom": self.autre_nom}),
        }
        for label, (ancien, recent) in cas.items():
            Tarif.objects.all().delete()
            tarif = self.Creer("2025-09-01", **ancien)
            self.Creer("2026-09-01", **recent)
            self.assertEqual(self.Get_etat(tarif), "En vigueur", label)
        # Remplacement par deux tarifs complémentaires
        Tarif.objects.all().delete()
        tarif = self.Creer("2025-09-01", categories=(0, 1))
        self.Creer(categories=(0,))
        self.Creer(categories=(1,))
        self.assertEqual(self.Get_etat(tarif), "Remplacé")

    def test_conflits(self):
        tarif1 = self.Creer()
        tarif2 = self.Creer(nom=self.autre_nom)
        self.assertEqual(self.Get_conflits(), [(tarif1.pk, tarif2.pk)])
        for label, valeurs in {"catégorie": {"categories": (1,)}, "unités": {"combis": ((0, 1),)}, "états": {"etats": ("absentj",)}, "dates": {"date_debut": "2027-01-01", "date_fin": datetime.date(2027, 2, 1)},
                               "âges": {"age_min": 12}, "jours": {"jours_vacances": ["1"]}, "évolution": {"nom": self.nom, "date_debut": "2027-09-01"}}.items():
            Tarif.objects.all().delete()
            self.Creer(**{"dates": {"date_fin": datetime.date(2026, 12, 31)}, "âges": {"age_max": 11}, "jours": {"jours_scolaires": ["1"]}}.get(label, {}))
            self.Creer(**{"nom": self.autre_nom, **valeurs})
            self.assertEqual(self.Get_conflits(), [], label)
        # Même nom et même date
        Tarif.objects.all().delete()
        self.Creer(); tarif = self.Creer()
        self.assertEqual(len(self.Get_conflits()), 1)
        # Tarif réservé aux adhérents : prioritaire
        tarif.cotisations.add(TypeCotisation.objects.create(nom="Adhésion", structure=self.structure))
        self.assertEqual(self.Get_conflits(), [])
        # Groupes différents
        tarif.cotisations.clear()
        for tarif, groupe in zip(Tarif.objects.all(), self.groupes):
            tarif.groupes.add(groupe)
        self.assertEqual(self.Get_conflits(), [])

    def test_page(self):
        self.Creer(methode="qf", lignes=[{"qf_min": 0, "qf_max": 400, "montant_unique": 6.2}, {"qf_min": 401, "qf_max": 999999, "montant_unique": decimal.Decimal("8.755")}], description="<script>alert(1)</script>")
        self.Creer(nom=self.autre_nom, jours_scolaires=["2"], age_min=3)
        contenu = self.client.get(self.url).content.decode()
        for texte in ("QF 0 à 400", "6,20 €", "QF 401 et plus", "8,755 €", "Tarifs en conflit", "Période scolaire (mer.)", "À partir de 3 ans", "Aucun tarif en vigueur pour : Hors commune", "&lt;script&gt;alert(1)"):
            self.assertIn(texte, contenu)
        self.assertNotIn("<script>alert(1)", contenu)
        self.assertEqual(self.client.get(reverse("activites_tarifs_liste", args=[self.activite.pk, self.nom.pk])).status_code, 200)

    def test_page_vide(self):
        NomTarif.objects.all().delete()
        self.assertContains(self.client.get(self.url), "Commencez par créer un nom de tarif")

    def test_toutes_methodes(self):
        from core.models import LISTE_METHODES_TARIFS
        for methode in LISTE_METHODES_TARIFS:
            self.Creer(methode=methode["code"], lignes=[{}])
            Tarif.objects.create(activite=self.activite, nom_tarif=self.nom, date_debut="2026-09-01", methode=methode["code"])
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_noms_tarifs(self):
        self.client.post(self.url, {"idnom_tarif": "", "nom": "Goûter"})
        nom = NomTarif.objects.get(activite=self.activite, nom="Goûter")
        self.assertRedirects(self.client.post(self.url, {"idnom_tarif": nom.pk, "nom": "Goûter du soir"}), "%s#nom_%d" % (self.url, nom.pk))
        nom.refresh_from_db()
        self.assertEqual(nom.nom, "Goûter du soir")
        self.assertEqual(Historique.objects.filter(classe="NomTarif").count(), 2)
        # Saisie vide et nom d'une autre activité
        autre = NomTarif.objects.create(activite=Activite.objects.create(nom="Autre", structure=self.structure), nom="Autre")
        for idnom_tarif, valeur in ((nom.pk, ""), (autre.pk, "Piraté"), ("abc", "X")):
            self.client.post(self.url, {"idnom_tarif": idnom_tarif, "nom": valeur})
        self.assertEqual(sorted(NomTarif.objects.values_list("nom", flat=True)), ["Autre", "Goûter du soir", "Journée", "Repas"])

    def test_nom_tarif_evenement(self):
        """ Un nom de tarif utilisé par un évènement n'est pas proposé à la suppression """
        url = reverse("activites_noms_tarifs_supprimer", args=[self.activite.pk, self.nom.pk])
        self.assertContains(self.client.get(self.url), url)
        evenement = Evenement.objects.create(activite=self.activite, unite=self.unites[0], groupe=self.groupes[0], date=AUJOURDHUI, nom="Zoo")
        Tarif.objects.create(activite=self.activite, nom_tarif=self.nom, evenement=evenement, type="EVENEMENT", date_debut=AUJOURDHUI)
        reponse = self.client.get(self.url)
        self.assertNotContains(reponse, url)
        self.assertContains(reponse, "utilisé par 1 tarif avancé d'évènement")

    def test_permission(self):
        utilisateur = Utilisateur.objects.create_user(username="sans_droit", password="Motdepasse-123!", categorie="utilisateur")
        self.client.force_login(utilisateur, backend="django.contrib.auth.backends.ModelBackend")
        self.assertNotEqual(self.client.get(self.url).status_code, 200)
        self.client.post(self.url, {"idnom_tarif": "", "nom": "Interdit"})
        self.assertFalse(NomTarif.objects.filter(nom="Interdit").exists())


class Formulaire(Base):
    def Get_donnees(self, tarif=None, **kwargs):
        donnees = {"activite": self.activite.pk, "nom_tarif": self.nom.pk, "date_debut": "01/09/2026", "categories_tarifs": [self.categories[0].pk], "label_type": "NOM_TARIF", "groupes_type": "TOUS", "cotisations_type": "TOUS",
                   "caisses_type": "TOUS", "ages_type": "TOUS", "periodes_type": "TOUS", "type": "JOURN", "etats": ["reservation", "present"], "forfait_beneficiaire": "individu", "validite_duree_forfait": "NON",
                   "conso_forfait_type": "SANS_CONSO", "date_facturation_forfait_type": "DATE_DEBUT_FORFAIT", "date_facturation_credit_type": "DATE_DEBUT_FORFAIT", "type_application": "MANUEL", "penalite": "",
                   "methode": "qf", "tarifs_lignes_data": json.dumps([["0", "400", "6,20"], ["401", "1 250,5", "8.7"]]), "journ-TOTAL_FORMS": 1, "journ-INITIAL_FORMS": 0, "journ-MIN_NUM_FORMS": 1, "journ-MAX_NUM_FORMS": 1000,
                   "journ-0-unites": [self.unites[0].pk]}
        if tarif:
            donnees.update({"journ-INITIAL_FORMS": 1, "journ-0-idcombi_tarif": tarif.combitarif_set.get().pk})
        donnees.update(kwargs)
        return donnees

    def test_virgule(self):
        self.assertEqual(self.client.post(reverse("activites_tarifs_ajouter", args=[self.activite.pk, self.nom.pk]), self.Get_donnees()).status_code, 302)
        d = decimal.Decimal
        self.assertEqual(list(TarifLigne.objects.values_list("qf_min", "qf_max", "montant_unique")), [(d("0"), d("400"), d("6.2")), (d("401"), d("1250.5"), d("8.7"))])
        # Réaffichage avec une virgule
        tarif = Tarif.objects.get()
        form = self.client.get(reverse("activites_tarifs_modifier", args=[self.activite.pk, self.nom.pk, tarif.pk])).context["form"]
        self.assertEqual(json.loads(form.fields["parametres_tarif"].widget.attrs["tarifs_lignes_data"]), [["0", "400", "6,20"], ["401", "1250,5", "8,70"]])

    def test_valeurs_incorrectes(self):
        url = reverse("activites_tarifs_ajouter", args=[self.activite.pk, self.nom.pk])
        for valeur in ("abc", "6,2,0", "NaN", "Infinity", "=A1*2"):
            reponse = self.client.post(url, self.Get_donnees(tarifs_lignes_data=json.dumps([["0", "400", valeur]])))
            self.assertEqual(reponse.status_code, 200, valeur)
            self.assertEqual(reponse.context["champs_erreurs"], ["parametres_tarif"])
        self.assertEqual(Tarif.objects.count(), 0)
        self.assertEqual(Clean_tarifs_lignes_data(tarifs_lignes_data=[["0,0125", "", "", "", ""]], code_methode="taux_montant_unique"), [{"taux": decimal.Decimal("0.0125")}])

    def test_lignes_conservees(self):
        """ Un enregistrement sans changement de montant ne détache pas les prestations de leur ligne de tarif """
        lignes = [{"qf_min": 0, "qf_max": 400, "montant_unique": decimal.Decimal("6.2")}, {"qf_min": 401, "qf_max": decimal.Decimal("1250.5"), "montant_unique": decimal.Decimal("8.7")}]
        tarif = self.Creer(methode="qf", lignes=lignes)
        ligne = TarifLigne.objects.first()
        prestation = Prestation.objects.create(date="2026-10-01", categorie="consommation", label="Journée", montant=6.2, activite=self.activite, tarif=tarif, tarif_ligne=ligne, famille=Famille.objects.create())
        url = reverse("activites_tarifs_modifier", args=[self.activite.pk, self.nom.pk, tarif.pk])
        self.assertContains(self.client.get(url), "1 prestation</b>")
        self.assertEqual(self.client.post(url, self.Get_donnees(tarif, description="Nouvelle description")).status_code, 302)
        prestation.refresh_from_db(); tarif.refresh_from_db()
        self.assertEqual((prestation.tarif_ligne_id, tarif.description), (ligne.pk, "Nouvelle description"))
        # Changement de montant
        self.client.post(url, self.Get_donnees(tarif, tarifs_lignes_data='[["0", "400", "6,30"]]'))
        self.assertEqual([float(montant) for montant in TarifLigne.objects.values_list("montant_unique", flat=True)], [6.3])

    def test_formate_nombre(self):
        for valeur, decimales, attendu in ((6.2, 2, "6,20"), (0, 2, "0,00"), (decimal.Decimal("400.00"), 0, "400"), (decimal.Decimal("400.50"), 0, "400,5"), (decimal.Decimal("0.012345"), 2, "0,012345"), (-0.1234, 2, "-0,1234"), (1e-06, 0, "0,000001")):
            self.assertEqual(Formate_nombre(valeur, decimales), attendu)
