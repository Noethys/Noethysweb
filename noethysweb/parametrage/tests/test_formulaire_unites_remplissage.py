# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django.db.models import Q
from django.test import TestCase
from consommations.views.suivi_consommations import Get_data
from core.models import Activite, Groupe, Ouverture, Remplissage, Structure, Unite, UniteRemplissage
from parametrage.forms.activites_unites_remplissage import Formulaire


class TestFormulaireUnitesRemplissage(TestCase):
    """ Contrôles du formulaire de saisie des unités de remplissage et de leur affichage """

    def setUp(self):
        self.activite = Activite.objects.create(nom="Activité test", structure=Structure.objects.create(nom="Structure test"))
        self.groupe = Groupe.objects.create(nom="Groupe test", ordre=1, activite=self.activite)
        self.matin = Unite.objects.create(nom="Matin", abrege="M", ordre=2, activite=self.activite)
        self.journee = Unite.objects.create(nom="Journée", abrege="J", ordre=1, activite=self.activite)
        self.matin.incompatibilites.add(self.journee)

    def Get_form(self, instance=None, **valeurs):
        data = {"nom": "Matinée", "abrege": "M", "ordre": 1, "activite": self.activite.pk, "unites": [self.matin.pk, self.journee.pk], "seuil_alerte": 5,
                "afficher_page_accueil": "on", "afficher_grille_conso": "on", "plage_type": "TOUS", "validite_type": "ILLIMITEE"}
        data.update(valeurs)
        return Formulaire(data=data, instance=instance, idactivite=self.activite.pk)

    def Verifie_erreurs(self, champs, **valeurs):
        self.assertEqual(set(self.Get_form(**valeurs).errors), set(champs))

    def test_unites(self):
        self.Verifie_erreurs(["unites"], unites=[])
        unite = self.Get_form().save()
        self.assertEqual(unite.unites.count(), 2)
        lignes = Formulaire(instance=unite, idactivite=self.activite.pk).Get_unites()
        self.assertEqual([(ligne["unite"], ligne["coche"], ligne["incompatibles"]) for ligne in lignes],
                         [(self.journee, True, str(self.matin.pk)), (self.matin, True, str(self.journee.pk))])

    def test_unite_autre_activite(self):
        autre = Unite.objects.create(nom="Autre", abrege="A", ordre=1, activite=Activite.objects.create(nom="Autre", structure=self.activite.structure))
        self.Verifie_erreurs(["unites"], unites=[autre.pk])

    def test_doublon(self):
        unite = self.Get_form().save()
        self.Verifie_erreurs(["nom"], nom=" matinée ")
        self.assertTrue(self.Get_form(instance=unite, abrege="MAT").is_valid())

    def test_seuil(self):
        self.Verifie_erreurs(["seuil_alerte"], seuil_alerte=-1)
        self.Verifie_erreurs([], seuil_alerte=0)

    def test_plage(self):
        self.Verifie_erreurs(["heure_min", "heure_max"], plage_type="SELECTION")
        self.Verifie_erreurs(["heure_max"], plage_type="SELECTION", heure_min="08:00")
        self.Verifie_erreurs(["heure_max"], plage_type="SELECTION", heure_min="08:30", heure_max="08:00")
        unite = self.Get_form(plage_type="SELECTION", heure_min="08:00", heure_max="08:30").save()
        self.assertEqual(Formulaire(instance=unite, idactivite=self.activite.pk)["plage_type"].value(), "SELECTION")
        unite = self.Get_form(instance=unite, heure_min="08:00", heure_max="08:30").save()
        self.assertEqual((unite.heure_min, unite.heure_max), (None, None))

    def test_validite(self):
        self.Verifie_erreurs(["validite_date_fin"], validite_type="LIMITEE")
        self.Verifie_erreurs(["validite_date_fin"], validite_type="LIMITEE", validite_date_debut="01/09/2026", validite_date_fin="01/08/2026")
        unite = self.Get_form(validite_type="LIMITEE", validite_date_debut="01/09/2026").save()
        self.assertEqual((unite.date_debut, unite.date_fin), (datetime.date(2026, 9, 1), datetime.date(2999, 1, 1)))
        self.assertEqual(Formulaire(instance=unite, idactivite=self.activite.pk)["validite_type"].value(), "LIMITEE")

    def test_suivi(self):
        """ Masquage dans le suivi, sans désactiver le contrôle des places de la liste d'attente """
        unite = self.Get_form(validite_type="LIMITEE", validite_date_fin="01/09/2026").save()
        dates = [datetime.date(2026, 9, 1), datetime.date(2026, 9, 2)]
        for date in dates:
            Ouverture.objects.create(activite=self.activite, unite=self.matin, groupe=self.groupe, date=date)
            Remplissage.objects.create(activite=self.activite, unite_remplissage=unite, groupe=self.groupe, date=date, places=5)
        cles = ["%s_%d_%d" % (date, unite.pk, self.groupe.pk) for date in dates]
        suivi = {"activites": [self.activite.pk], "periode": {"periodes": ["2026-09-01;2026-09-30"]}}
        controle = {"liste_activites": [self.activite], "condition_periodes": Q(date__in=dates)}

        cases = Get_data(suivi)["dict_cases"]
        self.assertEqual([cle in cases for cle in cles], [True, False])
        # 5 places restantes avec un seuil de 5 : même couleur que dans la grille
        self.assertEqual(cases[cles[0]]["classe"], "dernieresplaces")
        self.assertTrue(all(cle in Get_data(controle)["dict_cases"] for cle in cles))

        UniteRemplissage.objects.update(afficher_page_accueil=False)
        self.assertEqual(Get_data(suivi)["dict_cases"], {})
        self.assertTrue(all(cle in Get_data(controle)["dict_cases"] for cle in cles))
