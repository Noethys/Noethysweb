# -*- coding: utf-8 -*-
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Tests de non-régression : enregistrement d'une grille devenue obsolète
Une prestation référencée par la grille a été supprimée entre-temps par une autre session :
l'enregistrement doit être entièrement annulé (aucune écriture partielle) et signalé proprement.
"""

import json, uuid
from django.test import TestCase, RequestFactory
from django.contrib.messages.storage.fallback import FallbackStorage
from core.models import Consommation, Prestation, Deduction, Historique, Utilisateur
from consommations.views import grille as vue_grille
from consommations.views.grille import Save_grille, GrilleObsolete
from consommations.tests.test_double_inscription import Base, D1, D2


class GrilleObsoleteTests(Base):
    MODE = "gestion"

    def setUp(self):
        super().setUp()
        self.agent = Utilisateur.objects.create_user(username="agent", password="123456", categorie="utilisateur")

    # ------------------------------------------------------------------ Outils

    def grille_avec_conso_d1(self):
        """ Grille chargée par une première session alors qu'une conso D1 existe """
        self.creer_conso(self.ins1, D1, self.journee)
        return self.grille_gestion([self.ins1])

    def supprimer_prestation_par_autre_session(self):
        """ Une autre session recalcule : la prestation de D1 est supprimée et remplacée """
        g = self.grille_gestion([self.ins1])
        conso = g.cases["%s_%s_%s" % (D1, self.ins1.pk, self.journee.pk)][0]
        ancienne = conso["prestation"]
        nouvelle = Prestation.objects.create(date=D1, categorie="consommation", label="Journée", montant_initial=10, montant=10, activite=self.activite,
                                             tarif=self.tarif_journee, famille=self.famille, individu=self.enfant, categorie_tarif=self.cat)
        Consommation.objects.filter(pk=conso["pk"]).update(prestation=nouvelle)
        Prestation.objects.filter(pk=ancienne).delete()
        return ancienne

    def instantane(self):
        return (sorted(Consommation.objects.values_list("pk", "etat", "prestation_id")), sorted(Prestation.objects.values_list("pk", flat=True)),
                Deduction.objects.count(), Historique.objects.count())

    def donnees_save(self, g, conso_modifiee, prestation_perimee, avec_ajout=True):
        """ Données envoyées par la grille de la 1ère session : conso D1 modifiée (prestation périmée) + ajout D2 avec nouvelle prestation """
        conso_modifiee.update({"etat": "present", "prestation": prestation_perimee, "dirty": True})
        prestations = {k: v for k, v in g.prestations.items() if k != str(prestation_perimee)}
        if avec_ajout:
            id_temp = str(uuid.uuid4())
            g.ajouter(self.ins1, D2, self.journee, prestation=id_temp)
            prestations[id_temp] = {"date": D2, "categorie": "consommation", "label": "Journée", "montant_initial": 10, "montant": 10, "activite": self.activite.pk,
                                    "tarif": self.tarif_journee.pk, "facture": None, "famille": self.famille.pk, "individu": self.enfant.pk, "categorie_tarif": self.cat.pk,
                                    "temps_facture": None, "quantite": 1, "tarif_ligne": None, "tva": None, "code_compta": None, "aides": [],
                                    "forfait_date_debut": None, "forfait_date_fin": None, "forfait": None}
        return json.loads(json.dumps({"activite": self.activite.pk, "consommations": g.cases, "memos": {}, "prestations": prestations,
                                      "suppressions": {"consommations": [], "prestations": [], "memos": []}}))

    def requete(self, donnees, ajax=False, user=None):
        kwargs = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"} if ajax else {}
        request = RequestFactory().post("/", {"donnees": json.dumps(donnees)}, **kwargs)
        request.user = user or self.agent
        request.session = {}
        setattr(request, "_messages", FallbackStorage(request))
        return request

    # ------------------------------------------------------------------ Save_grille

    def test_01_prestation_supprimee_annule_tout(self):
        """ Scénario NOETHYS-PD : rien ne doit être écrit (ni prestation D2, ni conso D2, ni modification D1, ni historique) """
        g = self.grille_avec_conso_d1()
        conso = g.cases["%s_%s_%s" % (D1, self.ins1.pk, self.journee.pk)][0]
        perimee = self.supprimer_prestation_par_autre_session()
        avant = self.instantane()
        with self.assertRaises(GrilleObsolete):
            Save_grille(request=None, donnees=self.donnees_save(g, conso, perimee))
        self.assertEqual(self.instantane(), avant)

    def test_02_id_temporaire_non_resolu(self):
        """ Une conso référençant un ID temporaire inconnu est refusée sans écriture """
        g = self.grille_gestion([self.ins1])
        g.ajouter(self.ins1, D1, self.journee, prestation=str(uuid.uuid4()))
        avant = self.instantane()
        with self.assertRaises(GrilleObsolete):
            Save_grille(request=None, donnees=json.loads(json.dumps({"activite": self.activite.pk, "consommations": g.cases, "memos": {}, "prestations": {},
                                                                      "suppressions": {"consommations": [], "prestations": [], "memos": []}})))
        self.assertEqual(self.instantane(), avant)

    def test_03_enregistrement_normal_inchange(self):
        """ Sans conflit, l'enregistrement fonctionne comme avant (ajout + modification + suppression de prestation) """
        g = self.grille_avec_conso_d1()
        g.ajouter(self.ins1, D2, self.journee)
        g.cases["%s_%s_%s" % (D1, self.ins1.pk, self.journee.pk)][0].update({"etat": "present", "dirty": True})
        g.enregistrer()
        consos, prestations, orph, ml = self.etat()
        self.assertEqual(sorted(c[3] for c in consos), ["present", "reservation"])
        self.assertEqual(self.montants(), [10.0, 10.0])
        self.assertEqual((orph, ml), (0, 0))

    def test_04_conso_non_modifiee_avec_prestation_perimee_ignoree(self):
        """ Une conso non dirty n'est pas enregistrée : sa prestation n'est pas contrôlée """
        g = self.grille_avec_conso_d1()
        conso = g.cases["%s_%s_%s" % (D1, self.ins1.pk, self.journee.pk)][0]
        perimee = self.supprimer_prestation_par_autre_session()
        donnees = self.donnees_save(g, conso, perimee)
        for liste in donnees["consommations"].values():
            for c in liste:
                if c["date"] == D1:
                    c["dirty"] = False
        Save_grille(request=None, donnees=donnees)
        self.assertEqual(Consommation.objects.count(), 2)
        self.assertEqual(self.etat()[3], 0)

    # ------------------------------------------------------------------ Facturer (mode pointeuse)

    def donnees_pointeuse(self, g):
        donnees = g.get_donnees_facturation()
        donnees["mode"] = "pointeuse"
        return json.loads(json.dumps(donnees))

    def test_05_pointeuse_normale(self):
        """ Le pointage fonctionne toujours (enregistrement direct, réponse 200) """
        g = self.grille_gestion([self.ins1]); g.ajouter(self.ins1, D1, self.journee, etat="present", dirty=True)
        reponse = vue_grille.Facturer(self.requete(self.donnees_pointeuse(g), ajax=True))
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(Consommation.objects.count(), 1)
        self.assertEqual(Prestation.objects.count(), 1)
        self.assertEqual(self.etat()[3], 0)

    def test_06_pointeuse_prestation_perimee(self):
        """ Tablette restée ouverte : réponse 409 avec message, aucune écriture """
        g = self.grille_avec_conso_d1()
        conso = g.cases["%s_%s_%s" % (D1, self.ins1.pk, self.journee.pk)][0]
        perimee = self.supprimer_prestation_par_autre_session()
        g.prestations.pop(str(perimee), None)
        conso.update({"etat": "present", "dirty": True})
        g.ajouter(self.ins1, D2, self.journee, etat="present", dirty=True)
        donnees = self.donnees_pointeuse(g)
        # La 2e case touchée n'est pas recalculée : seule D2 l'est, D1 garde son ID périmé
        donnees["cases_touchees"] = {k: v for k, v in donnees["cases_touchees"].items() if k.startswith(D2)}
        avant = self.instantane()
        reponse = vue_grille.Facturer(self.requete(donnees, ajax=True))
        self.assertEqual(reponse.status_code, 409)
        self.assertTrue(json.loads(reponse.content)["grille_obsolete"])
        self.assertEqual(self.instantane(), avant)

    # ------------------------------------------------------------------ Vues de sauvegarde

    def test_07_gestionnaire_redirection_avec_message(self):
        from consommations.views.gestionnaire import View
        g = self.grille_avec_conso_d1()
        conso = g.cases["%s_%s_%s" % (D1, self.ins1.pk, self.journee.pk)][0]
        perimee = self.supprimer_prestation_par_autre_session()
        avant = self.instantane()
        request = self.requete(self.donnees_save(g, conso, perimee))
        vue = View(); vue.request = request; vue.kwargs = {}
        reponse = vue.post(request)
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(reponse.url, request.get_full_path())
        self.assertEqual(len(list(request._messages)), 1)
        self.assertEqual(self.instantane(), avant)

    def test_08_portail_redirection_avec_message(self):
        """ Portail : si Save_grille signale une grille obsolète, la famille est renvoyée sur son planning """
        from unittest import mock
        from portail.views import planning
        g = self.grille(mode="portail")
        g.ajouter(self.ins1, D1, self.journee)
        vue = g.Get_vue(self.enfant)
        request = self.requete({"activite": self.activite.pk, "consommations": g.cases, "memos": {}, "prestations": {},
                                "suppressions": {"consommations": [], "prestations": [], "memos": []}}, user=self.utilisateur)
        vue.request = request
        with mock.patch.object(planning, "Save_grille", side_effect=GrilleObsolete("test")):
            reponse = vue.post(request)
        self.assertEqual(reponse.status_code, 302)
        self.assertIn(str(self.periode.pk), reponse.url)
        self.assertEqual(Consommation.objects.count(), 0)
