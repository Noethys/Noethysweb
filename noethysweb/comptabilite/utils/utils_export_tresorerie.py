# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Export des écritures de trésorerie. Seule la collecte est spécifique : la mise en colonnes et l'écriture du fichier
sont celles de l'export générique (facturation/utils/utils_export_generique.py). """

from core.models import ComptaOperation
from facturation.utils import utils_export_generique as moteur
from comptabilite.utils import utils_compta


class Exporter(moteur.Exporter):
    """ options : cleaned_data du formulaire """
    def __init__(self, *args, **kwargs):
        super(Exporter, self).__init__(*args, **kwargs)
        # Anomalies : {clé: {"type", "objet", "nbre"}}
        self.anomalies = {}

    def Signaler(self, type_anomalie="", objet=None):
        cle = (type_anomalie, getattr(objet, "pk", None))
        self.anomalies.setdefault(cle, {"type": type_anomalie, "objet": objet, "nbre": 0})["nbre"] += 1

    def Get_ecritures(self):
        if self.ecritures is None:
            self.anomalies = {}
            self.ecritures = self.Collecter()
        return self.ecritures

    def Collecter(self):
        """ Une pièce par opération : la banque d'un côté, le compte de chaque catégorie de l'autre """
        p, ecritures, num_ecriture = self.parametres, [], 0
        idcategories_exclues = {categorie.pk for categorie in p["categories_exclues"]}
        operations = ComptaOperation.objects.select_related("compte", "tiers", "mode").prefetch_related("comptaventilation_set__categorie__compte_comptable", "comptaventilation_set__analytique").filter(
            compte__in=p["comptes"], date__range=(self.date_debut, self.date_fin)).order_by("date", "pk")
        self.nbre_depots = operations.filter(depot__isnull=False).count()
        if p["exclure_depots"]:
            operations = operations.filter(depot__isnull=True)

        for operation in operations:
            compte = operation.compte
            est_virement = bool(operation.virement_id)
            commun = {
                "type_piece": "virement" if est_virement else "operation", "journal": compte.code_journal or p["journal_banque"], "journal_libelle": compte.nom,
                "date": operation.date, "date_piece": operation.date, "date_echeance": None, "piece": operation.num_piece or "", "reference": operation.ref_piece or "",
                "tiers_nom": operation.tiers.nom if operation.tiers else "", "famille_nom": "", "mode_reglement": operation.mode.label if operation.mode else "", "analytique": "",
            }
            commun["libelle"] = moteur.Formater_gabarit(p["libelle_operation"], dict(commun, libelle=operation.libelle)).strip() or operation.libelle

            # Contreparties : [(montant, valeurs)]
            contreparties = []
            if est_virement:
                contreparties.append((operation.montant, {"compte": p["compte_virements"], "compte_libelle": "Virements internes"}))
                if not p["compte_virements"]:
                    self.Signaler("virement")
            else:
                ventilations = list(operation.comptaventilation_set.all())
                retenues = [ventilation for ventilation in ventilations if ventilation.categorie_id not in idcategories_exclues]
                if ventilations and not retenues:
                    continue
                for ventilation in retenues:
                    compte_comptable = ventilation.categorie.compte_comptable
                    numero = compte_comptable.numero if compte_comptable else None
                    contreparties.append((ventilation.montant, {"compte": numero or "", "compte_libelle": compte_comptable.nom if compte_comptable else ventilation.categorie.nom,
                                                                "analytique": ventilation.analytique.abrege or ventilation.analytique.nom}))
                    if not numero:
                        self.Signaler("categorie", ventilation.categorie)
                if not ventilations:
                    contreparties.append((operation.montant, {"compte": "", "compte_libelle": ""}))
                    self.Signaler("operation", operation)

            compte_banque = compte.code_compta or p["compte_banque_defaut"] or ""
            if not compte_banque:
                self.Signaler("banque", compte)

            # Une dépense crédite la banque, une recette la débite
            sens_banque, sens_contrepartie = ("credit", "debit") if operation.type == "debit" else ("debit", "credit")
            total = sum([montant for montant, valeurs in contreparties], moteur.ZERO)
            lignes = [moteur.Ecriture(**{sens_banque: total}, **dict(commun, compte=compte_banque, compte_libelle=compte.nom))]
            lignes += [moteur.Ecriture(**{sens_contrepartie: montant}, **dict(commun, **valeurs)) for montant, valeurs in contreparties]
            lignes = [ligne for ligne in lignes if ligne["debit"] or ligne["credit"]]
            if lignes:
                num_ecriture += 1
                for ligne in lignes:
                    ligne["num_ecriture"] = num_ecriture
                    ligne["num_ligne"] = len(ecritures) + 1
                    ecritures.append(ligne)
        return ecritures

    def Get_controle(self, nbre_lignes=20):
        """ Données de l'aperçu """
        ecritures = self.Get_ecritures()
        controle = moteur.Controler(ecritures)
        lignes = [{**ecriture, "debit_texte": utils_compta.Formate(ecriture["debit"], symbole=False) if ecriture["debit"] else "",
                   "credit_texte": utils_compta.Formate(ecriture["credit"], symbole=False) if ecriture["credit"] else ""} for ecriture in ecritures[:nbre_lignes]]
        return {
            "nbre_depots": self.nbre_depots, "depots_exclus": self.parametres["exclure_depots"], "nbre_pieces": controle["nbre_pieces"], "nbre_lignes": controle["nbre_lignes"], "lignes": lignes, "nbre_affichees": len(lignes),
            "total_debit": utils_compta.Formate(controle["total_debit"]), "total_credit": utils_compta.Formate(controle["total_credit"]),
            "equilibre": controle["total_debit"] == controle["total_credit"], "nbre_sans_compte": len(controle["sans_compte"]),
            "anomalies": sorted(self.anomalies.values(), key=lambda x: (x["type"], str(x["objet"] or ""))),
        }
