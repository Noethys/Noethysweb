# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django.test import TestCase
from core.models import Activite, Groupe, Structure, Unite, UniteRemplissage
from parametrage.forms.activites_unites_conso import Formulaire


class TestFormulaireUnitesConso(TestCase):
    """ Contrôles du formulaire de saisie des unités de consommation """

    def setUp(self):
        self.activite = Activite.objects.create(nom="Activité test", structure=Structure.objects.create(nom="Structure test"))
        self.groupe = Groupe.objects.create(nom="Groupe test", ordre=1, activite=self.activite)
        self.matin = Unite.objects.create(nom="Matin", abrege="M", ordre=1, activite=self.activite, date_debut=datetime.date(1977, 1, 1), date_fin=datetime.date(2999, 1, 1))
        self.remplissage = UniteRemplissage.objects.create(nom="Matin", abrege="M", ordre=1, activite=self.activite)

    def Get_form(self, instance=None, **valeurs):
        data = {"nom": "Garderie", "abrege": "G", "ordre": 2, "type": "Unitaire", "activite": self.activite.pk, "visible_portail": "on",
                "validite_type": "ILLIMITEE", "groupes_type": "TOUS", "categories_tarifs_type": "TOUS"}
        data.update(valeurs)
        return Formulaire(data=data, instance=instance, idactivite=self.activite.pk)

    def Verifie_erreurs(self, champs, **valeurs):
        self.assertEqual(set(self.Get_form(**valeurs).errors), set(champs))

    def test_unites_remplissage(self):
        unite = self.Get_form(unites_remplissage=[self.remplissage.pk]).save()
        self.assertEqual(list(unite.unite_remplissage_unites.all()), [self.remplissage])
        form = Formulaire(instance=unite, idactivite=self.activite.pk)
        self.assertEqual(list(form["unites_remplissage"].value()), [self.remplissage.pk])
        self.Get_form(instance=unite).save()
        self.assertFalse(unite.unite_remplissage_unites.exists())

    def test_unites_remplissage_autre_activite(self):
        autre = Activite.objects.create(nom="Autre", structure=self.activite.structure)
        remplissage = UniteRemplissage.objects.create(nom="Autre", abrege="A", ordre=1, activite=autre)
        self.Verifie_erreurs(["unites_remplissage"], unites_remplissage=[remplissage.pk])

    def test_doublon(self):
        self.Verifie_erreurs(["nom"], nom=" matin ")
        # Un doublon existant reste modifiable
        doublon = Unite.objects.create(nom="Matin", abrege="M2", ordre=2, activite=self.activite)
        self.assertTrue(self.Get_form(instance=doublon, nom="Matin", abrege="M3").is_valid())

    def test_horaires(self):
        self.Verifie_erreurs(["heure_fin"], type="Horaire", heure_debut="18:00", heure_fin="16:00")
        self.Verifie_erreurs([], type="Unitaire", heure_debut="20:00", heure_fin="08:00")
        self.Verifie_erreurs(["heure_debut"], type="Horaire", heure_debut="07:00", heure_debut_min="07:30")
        self.Verifie_erreurs(["heure_fin_max"], type="Horaire", heure_fin_min="19:00", heure_fin_max="18:00")
        self.Verifie_erreurs(["heure_debut"], type="Horaire", heure_debut_fixe="on")
        self.Verifie_erreurs([], type="Horaire", heure_debut="16:30", heure_debut_min="16:30", heure_fin="18:30", heure_fin_max="19:00", heure_debut_fixe="on")

    def test_relations_contradictoires(self):
        self.Verifie_erreurs(["dependances"], incompatibilites=[self.matin.pk], dependances=[self.matin.pk])
        self.Verifie_erreurs(["solidaires"], incompatibilites=[self.matin.pk], solidaires=[self.matin.pk])

    def test_validite(self):
        self.Verifie_erreurs(["validite_date_fin"], validite_type="LIMITEE")
        self.Verifie_erreurs(["validite_date_fin"], validite_type="LIMITEE", validite_date_debut="01/09/2026", validite_date_fin="01/08/2026")
        unite = self.Get_form(validite_type="LIMITEE", validite_date_fin="31/12/2026").save()
        self.assertEqual((unite.date_debut, unite.date_fin), (datetime.date(1977, 1, 1), datetime.date(2026, 12, 31)))
        form = Formulaire(instance=unite, idactivite=self.activite.pk)
        self.assertEqual((form["validite_type"].value(), form["validite_date_debut"].value(), form["validite_date_fin"].value()), ("LIMITEE", None, datetime.date(2026, 12, 31)))
        # Seule date de début
        unite = self.Get_form(nom="Soir", validite_type="LIMITEE", validite_date_debut="01/09/2026").save()
        self.assertEqual(Formulaire(instance=unite, idactivite=self.activite.pk)["validite_type"].value(), "LIMITEE")

    def test_selection_groupes(self):
        self.Verifie_erreurs(["groupes"], groupes_type="SELECTION")
        self.assertEqual(list(self.Get_form(groupes_type="SELECTION", groupes=[self.groupe.pk]).save().groupes.all()), [self.groupe])
