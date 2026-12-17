# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Evolution des tarifs d'une activité : création de nouveaux tarifs à partir d'une date, sans modifier les tarifs existants """

import datetime, decimal
from copy import deepcopy
from django.db import transaction
from core.models import CombiTarif, Tarif, TarifLigne, LISTE_METHODES_TARIFS
from parametrage.utils.utils_vue_tarifs import CHAMPS_ENFANTS, Formate_date, Formate_nombre, Formate_qf, Vue

DICT_METHODES = {methode["code"]: methode for methode in LISTE_METHODES_TARIFS}
MONTANT_MAX = decimal.Decimal("9999999")


class ErreurEvolution(Exception):
    pass


def Dupliquer_tarif(tarif=None, valeurs={}, montants={}):
    """ Duplique un tarif avec ses catégories, conditions, combinaisons d'unités et lignes.
        valeurs = champs du tarif à modifier - montants = {idligne: {champ: montant}} """
    nouveau_tarif = deepcopy(Tarif.objects.get(pk=tarif.pk))
    nouveau_tarif.pk = None
    for champ, valeur in valeurs.items():
        setattr(nouveau_tarif, champ, valeur)
    nouveau_tarif.save()
    for champ in ("categories_tarifs", "groupes", "cotisations", "caisses"):
        getattr(nouveau_tarif, champ).set(getattr(tarif, champ).all())

    # Duplication des combinaisons d'unités
    for combi in CombiTarif.objects.filter(tarif=tarif).order_by("pk"):
        nouvelle_combi = deepcopy(combi)
        nouvelle_combi.pk = None
        nouvelle_combi.tarif = nouveau_tarif
        nouvelle_combi.save()
        nouvelle_combi.unites.set(combi.unites.all())

    # Duplication des lignes
    for ligne in TarifLigne.objects.filter(tarif=tarif).order_by("num_ligne"):
        nouvelle_ligne = deepcopy(ligne)
        nouvelle_ligne.pk = None
        nouvelle_ligne.tarif = nouveau_tarif
        for champ, montant in montants.get(ligne.pk, {}).items():
            setattr(nouvelle_ligne, champ, montant)
        nouvelle_ligne.save()
    return nouveau_tarif


def Get_date_defaut():
    """ Prochaine rentrée scolaire """
    aujourdhui = datetime.date.today()
    date = datetime.date(aujourdhui.year, 9, 1)
    return date if date > aujourdhui else datetime.date(aujourdhui.year + 1, 9, 1)


def Get_champs_montants(tarif):
    """ Champs dont le montant peut évoluer. Les taux, les formules et les ajustements ne sont jamais modifiés """
    if tarif.methode == "formule" or "taux" in tarif.methode:
        return []
    return [champ for champ in DICT_METHODES.get(tarif.methode, {}).get("champs", ()) if champ in ["montant_unique", "montant_min", "montant_max"] + CHAMPS_ENFANTS]


def Get_label_ligne(tarif, ligne):
    """ Conditions de la ligne : QF, horaires, durée """
    champs = DICT_METHODES[tarif.methode]["champs"]
    heure = lambda valeur: valeur.strftime("%Hh%M") if valeur else "?"
    labels = []
    if "qf_min" in champs:
        if ligne.num_ligne and ligne.qf_max is not None and ligne.qf_max >= 9999:
            labels.append("QF %s et plus" % Formate_qf(ligne.qf_min or 0))
        else:
            labels.append("QF %s à %s" % (Formate_qf(ligne.qf_min or 0), Formate_qf(ligne.qf_max or 0)))
    if "heure_debut_min" in champs:
        labels.append("arrivée %s à %s, départ %s à %s" % tuple([heure(getattr(ligne, champ)) for champ in ("heure_debut_min", "heure_debut_max", "heure_fin_min", "heure_fin_max")]))
    if "duree_min" in champs and ligne.duree_max and ligne.duree_max != datetime.time(0, 0):
        labels.append("durée %s à %s" % (heure(ligne.duree_min), heure(ligne.duree_max)))
    if tarif.methode == "choix" and ligne.label:
        labels.append(ligne.label)
    texte = ", ".join(labels)
    return texte[:1].upper() + texte[1:]


def Get_label_champ(champ, nbre_champs):
    if champ in CHAMPS_ENFANTS:
        nbre = int(champ[-1])
        return "%d individu%s" % (nbre, "s" if nbre > 1 else "")
    return {"montant_min": "Montant min", "montant_max": "Montant max"}.get(champ, "Montant" if nbre_champs == 1 else "Tarif")


class Evolution():
    def __init__(self, idactivite=None):
        self.vue = Vue(idactivite=idactivite)
        self.tarifs = {}
        self.exclus = {}
        for nom in self.vue.Get_noms():
            for tarif in nom["tarifs"]:
                motif = self.Get_motif_exclusion(tarif)
                if motif:
                    self.exclus.setdefault(motif, [])
                    if nom["nom"] not in self.exclus[motif]:
                        self.exclus[motif].append(nom["nom"])
                else:
                    self.Prepare_tarif(tarif)
                    self.tarifs[tarif.pk] = tarif

    def Get_motif_exclusion(self, tarif):
        if tarif.type == "FORFAIT":
            return "Forfait daté : dupliquez le tarif, puis saisissez une date de fin dans l'ancien"
        if tarif.type not in ("JOURN", "CREDIT"):
            return "%s : dupliquez le tarif si besoin" % tarif.get_type_display()
        if tarif.methode == "montant_evenement":
            return "Montant saisi dans chaque évènement"
        if tarif.methode.endswith("_date"):
            return "Montants saisis date par date"
        if not tarif.lignes:
            return "Aucun montant"
        return None

    def Prepare_tarif(self, tarif):
        """ Prépare les montants, l'évolution déjà prévue et les avertissements """
        champs = Get_champs_montants(tarif)
        tarif.montants_evolution, tarif.avertissements = [], []
        for ligne in tarif.lignes:
            # Les montants à 0 des champs facultatifs signifient "non renseigné"
            champs_ligne = [champ for champ in champs if champ == "montant_unique" or getattr(ligne, champ)] or champs[:1]
            label_ligne = Get_label_ligne(tarif, ligne)
            for champ in champs_ligne:
                label_champ = Get_label_champ(champ, len(champs_ligne))
                montant = getattr(ligne, champ) or decimal.Decimal(0)
                tarif.montants_evolution.append({
                    "cle": "%d_%s" % (ligne.pk, champ), "label": " - ".join([label for label in (label_ligne, label_champ if not label_ligne or len(champs_ligne) > 1 else "") if label]),
                    "valeur": str(montant), "texte": Formate_nombre(montant),
                })

        # Evolution déjà prévue du même nom de tarif, pour une catégorie et des unités communes
        suivants = [autre for autre in self.vue.tarifs if autre.nom_tarif_id == tarif.nom_tarif_id and autre.type == tarif.type and autre.date_debut > tarif.date_debut and autre.etat == "avenir" and autre.cles & tarif.cles]
        if suivants:
            tarif.avertissements.append("Évolution déjà prévue au %s" % Formate_date(min([autre.date_debut for autre in suivants])))
        if not champs:
            tarif.avertissements.append("%s à l'identique : à modifier ensuite" % ("Formule reprise" if tarif.methode == "formule" else "Taux d'effort repris"))
        if any(ligne.montant_questionnaire and ligne.montant_questionnaire != "0" for ligne in tarif.lignes):
            tarif.avertissements.append("Montant du questionnaire inchangé")
        if tarif.type == "CREDIT" and not tarif.forfait_auto:
            tarif.avertissements.append("L'ancien forfait restera proposé à la saisie")
        tarif.coche = not tarif.avertissements

    def Verifie_selection(self, date=None, selection={}):
        """ selection = {idtarif: {"idligne_champ": montant texte}}. Renvoie {tarif: {idligne: {champ: montant}}} """
        if not selection:
            raise ErreurEvolution("Vous devez cocher au moins un tarif")
        resultats = {}
        for idtarif, saisie in selection.items():
            tarif = self.tarifs.get(idtarif)
            if not tarif:
                raise ErreurEvolution("Un des tarifs sélectionnés n'est plus disponible. Rechargez la page puis recommencez")
            nom = "%s (%s)" % (tarif.nom_tarif.nom, ", ".join([categorie.nom for categorie in tarif.categories]))
            if date <= tarif.date_debut:
                raise ErreurEvolution("%s : la nouvelle date doit être postérieure au %s, date de début du tarif" % (nom, Formate_date(tarif.date_debut)))

            # Montants
            montants = {}
            for montant in tarif.montants_evolution:
                try:
                    valeur = decimal.Decimal("".join(str(saisie.get(montant["cle"], "")).split()).replace(",", "."))
                except decimal.InvalidOperation:
                    valeur = None
                if valeur is None or not valeur.is_finite() or valeur < 0 or valeur > MONTANT_MAX:
                    raise ErreurEvolution("%s : le nouveau montant de la ligne '%s' n'est pas valide" % (nom, montant["label"]))
                idligne, champ = montant["cle"].split("_", 1)
                montants.setdefault(int(idligne), {})[champ] = round(valeur, TarifLigne._meta.get_field(champ).decimal_places)

            # Un tarif équivalent existe déjà à cette date (double validation par exemple)
            copie = deepcopy(tarif)
            copie.date_debut, copie.date_fin = date, self.Get_date_fin(tarif, date)
            for autre in self.vue.tarifs:
                if autre.nom_tarif_id == tarif.nom_tarif_id and autre.type == tarif.type and autre.date_debut == date and autre.cles & copie.cles and self.vue.Is_conflit(copie, autre):
                    raise ErreurEvolution("%s : un tarif équivalent existe déjà à partir du %s" % (nom, Formate_date(date)))
            resultats[tarif] = montants
        return resultats

    def Get_date_fin(self, tarif, date):
        """ La date de fin est conservée uniquement si elle reste postérieure à la nouvelle date de début """
        return tarif.date_fin if tarif.date_fin and tarif.date_fin >= date else None

    @transaction.atomic
    def Creer(self, date=None, selection={}):
        """ Crée les nouveaux tarifs. Renvoie une liste de (ancien tarif, nouveau tarif) """
        selection = self.Verifie_selection(date=date, selection=selection)
        return [(tarif, Dupliquer_tarif(tarif, valeurs={"date_debut": date, "date_fin": self.Get_date_fin(tarif, date)}, montants=montants)) for tarif, montants in selection.items()]
