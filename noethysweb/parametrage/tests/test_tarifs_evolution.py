# -*- coding: utf-8 -*-
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Evolution des tarifs, duplication et protection des noms de tarifs """

import datetime, decimal, json
from django.urls import reverse
from core.models import Caisse, CombiTarif, Evenement, Famille, Historique, LISTE_METHODES_TARIFS, NomTarif, Prestation, Regime, Tarif, TarifLigne, TypeCotisation
from parametrage.tests.test_tarifs_activite import Base as Base_tarifs
from parametrage.utils.utils_evolution_tarifs import Evolution

BAREME = [{"qf_min": 0, "qf_max": 400, "montant_unique": decimal.Decimal("6.2")}, {"qf_min": 401, "qf_max": 999999, "montant_unique": decimal.Decimal("8.7")}]
AN = datetime.date.today().year + 1


def Get_contenu(tarif):
    """ Contenu complet d'un tarif, sans les identifiants """
    contenu = {champ.attname: getattr(tarif, champ.attname) for champ in Tarif._meta.concrete_fields if not champ.primary_key}
    contenu.update({champ: sorted(getattr(tarif, champ).values_list("pk", flat=True)) for champ in ("categories_tarifs", "groupes", "cotisations", "caisses")})
    contenu["combis"] = [(combi.type, combi.date, combi.groupe_id, combi.quantite_max, sorted(combi.unites.values_list("pk", flat=True))) for combi in CombiTarif.objects.filter(tarif=tarif).order_by("pk")]
    contenu["lignes"] = [{champ: valeur for champ, valeur in ligne.items() if champ not in ("idligne", "tarif_id")} for ligne in TarifLigne.objects.filter(tarif=tarif).order_by("num_ligne").values()]
    return contenu


class Evolutions(Base_tarifs):
    def setUp(self):
        super().setUp()
        self.url_evolution = reverse("activites_tarifs_evolution", args=[self.activite.pk])

    def test_date_defaut(self):
        """ 1er janvier de l'année à venir par défaut """
        self.Creer()
        self.assertEqual(self.client.get(self.url_evolution).context["form"]["date"].value(), datetime.date(AN, 1, 1))

    def Envoyer(self, *tarifs, date="01/09/%d" % AN, coef=decimal.Decimal("1.1"), **kwargs):
        evolution = Evolution(self.activite.pk)
        saisie = {tarif.pk: {montant["cle"]: str(round(decimal.Decimal(montant["valeur"]) * coef, 3)).replace(".", ",") for montant in evolution.tarifs[tarif.pk].montants_evolution} for tarif in tarifs}
        for idtarif in saisie:
            saisie[idtarif].update(kwargs.get("montants", {}))
        return self.client.post(self.url_evolution, {"date": date, "saisie": json.dumps({"tarifs": saisie})}, follow=True)

    def Get_messages(self, reponse):
        return " ".join([str(message) for message in reponse.context["messages"]])

    def Creer_complet(self):
        tarif = self.Creer("2025-09-01", methode="qf", lignes=BAREME, combis=((0,), (0, 1)), description="Description", observations="Obs", code_compta="706", tva=5.5, age_min=3, age_max=11, jours_scolaires=["2"],
                           penalite="pourcentage", penalite_pourcentage=50, penalite_label="Pénalité")
        tarif.groupes.add(self.groupes[0])
        tarif.cotisations.add(TypeCotisation.objects.create(nom="Adhésion", structure=self.structure))
        tarif.caisses.add(Caisse.objects.create(nom="CAF", regime=Regime.objects.create(nom="Général")))
        return Tarif.objects.get(pk=tarif.pk)

    def test_creation(self):
        """ Le nouveau tarif reprend tout le paramétrage sauf la date et les montants, l'ancien reste intact """
        tarif = self.Creer_complet()
        avant, lignes = Get_contenu(tarif), list(TarifLigne.objects.values_list("pk", flat=True))
        reponse = self.Envoyer(tarif)
        self.assertRedirects(reponse, self.url)
        self.assertIn("1 nouveau tarif a été créé", self.Get_messages(reponse))
        self.assertEqual(Get_contenu(Tarif.objects.get(pk=tarif.pk)), avant)
        self.assertEqual(list(TarifLigne.objects.filter(tarif=tarif).values_list("pk", flat=True)), lignes)
        apres = Get_contenu(Tarif.objects.exclude(pk=tarif.pk).get())
        self.assertEqual(apres.pop("date_debut"), datetime.date(AN, 9, 1))
        self.assertEqual([ligne.pop("montant_unique") for ligne in apres["lignes"]], [decimal.Decimal("6.820"), decimal.Decimal("9.570")])
        avant.pop("date_debut")
        [ligne.pop("montant_unique") for ligne in avant["lignes"]]
        self.assertEqual(apres, avant)
        self.assertEqual(Historique.objects.filter(titre="Faire évoluer un tarif").count(), 1)

    def test_duplication(self):
        """ La duplication d'origine reste identique """
        tarif = self.Creer_complet()
        self.client.post(reverse("activites_tarifs_dupliquer", args=[self.activite.pk, self.nom.pk, tarif.pk]), {"dupliquer": ""})
        avant, apres = Get_contenu(tarif), Get_contenu(Tarif.objects.exclude(pk=tarif.pk).get())
        self.assertEqual(apres.pop("description"), "Copie du tarif ID%d" % tarif.pk)
        avant.pop("description")
        self.assertEqual(apres, avant)

    def test_toutes_methodes(self):
        """ Seuls les montants évoluent, quelle que soit la méthode """
        d, h = decimal.Decimal, datetime.time
        valeurs = dict(qf_min=d(0), qf_max=d("999.5"), heure_debut_min=h(7), heure_debut_max=h(9), heure_fin_min=h(16), heure_fin_max=h(19), duree_min=h(0), duree_max=h(4), temps_facture=h(3, 30), unite_horaire=h(0, 30), duree_seuil=h(1),
                       duree_plafond=h(3), duree_arrondi=h(0, 15), montant_unique=d("0.035"), taux=d("0.012345"), montant_min=d("1.1"), montant_max=d("9.3"), ajustement=d("-0.1234"), label="Label", date=datetime.date(2026, 12, 2), formule="QF*0,01",
                       **{"montant_enfant_%d" % num: d(num) for num in range(1, 5)})
        proposees = []
        for methode in LISTE_METHODES_TARIFS:
            Tarif.objects.all().delete()
            tarif = self.Creer("2025-09-01", methode=methode["code"], lignes=[{champ: valeurs[champ] for champ in methode["champs"] if champ in valeurs}] * 2)
            if tarif.pk not in Evolution(self.activite.pk).tarifs:
                continue
            proposees.append(methode["code"])
            self.assertRedirects(self.Envoyer(tarif, coef=2), self.url)
            avant, apres = Get_contenu(tarif)["lignes"], Get_contenu(Tarif.objects.exclude(pk=tarif.pk).get())["lignes"]
            differences = {champ for ligne1, ligne2 in zip(avant, apres) for champ in ligne1 if ligne1[champ] != ligne2[champ]}
            if methode["code"] == "formule" or "taux" in methode["code"]:
                self.assertEqual(differences, set(), methode["code"])
            else:
                self.assertEqual(differences, {champ for champ in methode["champs"] if champ.startswith("montant_") and valeurs.get(champ)}, methode["code"])
                self.assertTrue(all(ligne2[champ] == ligne1[champ] * 2 for ligne1, ligne2 in zip(avant, apres) for champ in differences), methode["code"])
        self.assertEqual({methode["code"] for methode in LISTE_METHODES_TARIFS} - set(proposees), {"montant_evenement", "montant_unique_date", "qf_date", "taux_date"})

    def test_refus(self):
        """ Aucune création partielle en cas d'erreur """
        tarif1, tarif2 = self.Creer("2025-09-01"), self.Creer("2026-09-01", nom=self.autre_nom, combis=((1,),))
        cle = Evolution(self.activite.pk).tarifs[tarif2.pk].montants_evolution[0]["cle"]
        for kwargs, texte in (({"date": "abc"}, "date valide"), ({"date": "01/09/2026"}, "doit être postérieure au 1er sept. 2026"), ({"montants": {cle: "-1"}}, "n'est pas valide"), ({"montants": {cle: ""}}, "n'est pas valide"),
                              ({"montants": {cle: "NaN"}}, "n'est pas valide"), ({"montants": {cle: "99999999999"}}, "n'est pas valide")):
            reponse = self.Envoyer(tarif1, tarif2, **kwargs)
            self.assertEqual(reponse.status_code, 200)
            self.assertIn(texte, self.Get_messages(reponse))
            self.assertIsNotNone(reponse.context["saisie"])
            self.assertEqual(Tarif.objects.count(), 2, kwargs)
        for saisie in ("", "[]", "{}", '{"tarifs": {}}', '{"tarifs": {"abc": {}}}', '{"tarifs": {"999999": {}}}', '{"tarifs": 5}', "null"):
            reponse = self.client.post(self.url_evolution, {"date": "01/09/%d" % AN, "saisie": saisie})
            self.assertEqual((reponse.status_code, Tarif.objects.count()), (200, 2), saisie)

    def test_double_validation(self):
        for type_tarif in ("JOURN", "CREDIT"):
            Tarif.objects.all().delete()
            tarif = self.Creer("2025-09-01", type=type_tarif, etats=("present",) if type_tarif == "JOURN" else ())
            self.Envoyer(tarif)
            self.assertIn("existe déjà", self.Get_messages(self.Envoyer(tarif)))
            self.assertEqual(Tarif.objects.count(), 2)

    def test_tarifs_complementaires(self):
        """ Deux tarifs de groupes différents peuvent évoluer ensemble """
        tarifs = [self.Creer("2025-09-01"), self.Creer("2025-09-01")]
        for tarif, groupe in zip(tarifs, self.groupes):
            tarif.groupes.add(groupe)
        self.Envoyer(tarifs[0])
        self.Envoyer(tarifs[1])
        self.assertEqual(Tarif.objects.count(), 4)

    def test_date_fin(self):
        for date_fin, attendu in ((datetime.date(AN, 7, 5), None), (datetime.date(AN, 12, 31), datetime.date(AN, 12, 31))):
            Tarif.objects.all().delete()
            tarif = self.Creer("2025-09-01", date_fin=date_fin)
            self.Envoyer(tarif)
            self.assertEqual(Tarif.objects.exclude(pk=tarif.pk).get().date_fin, attendu)

    def test_selection_par_defaut(self):
        simple = self.Creer("2025-09-01")
        prevu = self.Creer("2025-09-01", nom=self.autre_nom, combis=((1,),))
        suivant = self.Creer("%d-09-01" % AN, nom=self.autre_nom, combis=((1,),))
        taux = self.Creer("2025-09-01", nom=NomTarif.objects.create(activite=self.activite, nom="Taux"), methode="taux_montant_unique", lignes=[{"taux": 0.01}])
        credit = self.Creer("2025-09-01", nom=NomTarif.objects.create(activite=self.activite, nom="Crédit"), type="CREDIT")
        forfait = self.Creer("2025-09-01", nom=NomTarif.objects.create(activite=self.activite, nom="Séjour"), type="FORFAIT")
        evolution = Evolution(self.activite.pk)
        self.assertEqual({idtarif: tarif.coche for idtarif, tarif in evolution.tarifs.items()}, {simple.pk: True, prevu.pk: False, suivant.pk: True, taux.pk: False, credit.pk: False})
        self.assertEqual(evolution.exclus, {"Forfait daté : dupliquez le tarif, puis saisissez une date de fin dans l'ancien": ["Séjour"]})
        # Ouverture depuis un tarif
        tarifs = self.client.get(self.url_evolution, {"tarif": prevu.pk}).context["tarifs"]
        self.assertEqual([tarif.pk for tarif in tarifs if tarif.coche], [prevu.pk])
        self.assertContains(self.client.get(self.url_evolution, {"tarif": forfait.pk}), "ne peut pas évoluer automatiquement")

    def test_prestations_existantes(self):
        tarif = self.Creer("2025-09-01")
        famille = Famille.objects.create()
        for jour in (1, 2):
            Prestation.objects.create(date=datetime.date(AN, 9, jour), categorie="consommation", label="Journée", montant=6.2, activite=self.activite, tarif=tarif, famille=famille)
        self.assertIn("2 prestations non facturées", self.Get_messages(self.Envoyer(tarif)))

    def test_autre_activite(self):
        """ Un tarif d'une autre activité ne peut pas être modifié depuis cette page """
        tarif = self.Creer("2025-09-01")
        Tarif.objects.filter(pk=tarif.pk).update(activite=type(self.activite).objects.create(nom="Autre", structure=self.structure))
        reponse = self.client.post(self.url_evolution, {"date": "01/09/%d" % AN, "saisie": json.dumps({"tarifs": {tarif.pk: {}}})})
        self.assertEqual((reponse.status_code, Tarif.objects.count()), (200, 1))

    def test_suppression_nom_tarif(self):
        """ Un nom de tarif utilisé par un évènement ne peut pas être supprimé """
        evenement = Evenement.objects.create(activite=self.activite, unite=self.unites[0], groupe=self.groupes[0], date="2026-12-02", nom="Zoo")
        tarif = Tarif.objects.create(activite=self.activite, nom_tarif=self.nom, evenement=evenement, type="EVENEMENT", date_debut="2026-12-02")
        url = reverse("activites_noms_tarifs_supprimer", args=[self.activite.pk, self.nom.pk])
        self.assertContains(self.client.get(url), "1 tarif avancé d&#x27;évènement utilise ce nom de tarif")
        self.client.post(url)
        self.assertTrue(Tarif.objects.filter(pk=tarif.pk).exists() and NomTarif.objects.filter(pk=self.nom.pk).exists())
        # Les autres noms de tarifs restent supprimables
        self.client.post(reverse("activites_noms_tarifs_supprimer", args=[self.activite.pk, self.autre_nom.pk]))
        self.assertFalse(NomTarif.objects.filter(pk=self.autre_nom.pk).exists())
