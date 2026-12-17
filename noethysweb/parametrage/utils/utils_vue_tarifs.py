# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Vue d'ensemble des tarifs d'une activité : états, montants, déclenchement et conflits """

import datetime, decimal
from django.db.models import Count, Q
from core.models import CategorieTarif, NomTarif, Tarif, TarifLigne

CHAMPS_ENFANTS = ["montant_enfant_%d" % num for num in range(1, 7)]
MOIS = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc.")
NBRE_TRANCHES_MAX = 10


def Formate_nombre(valeur, decimales=2):
    """ 6.2 -> 6,20 - 0.0125 -> 0,0125 """
    valeur = decimal.Decimal(str(valeur))
    texte = "%.*f" % (decimales, valeur)
    if decimal.Decimal(texte) != valeur:
        texte = format(valeur, "f").rstrip("0")
    return texte.replace(".", ",")

def Formate_euros(valeur):
    return "%s €" % Formate_nombre(valeur)

def Formate_qf(valeur):
    return Formate_nombre(valeur, decimales=0)

def Formate_date(date):
    return "%s %s %d" % ("1er" if date.day == 1 else date.day, MOIS[date.month - 1], date.year)

def Formate_intervalle(valeurs, formateur):
    mini, maxi = min(valeurs), max(valeurs)
    return formateur(mini) if mini == maxi else "%s à %s" % (formateur(mini), formateur(maxi))


def Get_montants(tarif, lignes):
    """ Renvoie {"tranches": [...]} pour un barème de QF, sinon {"texte": "..."} """
    if tarif.methode == "montant_evenement":
        return {"texte": "Montant de l'évènement"}
    if not lignes:
        return {"texte": "Aucun montant", "vide": True}
    if tarif.methode == "formule":
        return {"texte": "Formule personnalisée"}
    if tarif.methode == "qf" and len(lignes) <= NBRE_TRANCHES_MAX and all(ligne.qf_min is not None and ligne.qf_max is not None for ligne in lignes):
        tranches = []
        for index, ligne in enumerate(lignes):
            if index and ligne.qf_max >= 9999:
                label = "%s et plus" % Formate_qf(ligne.qf_min)
            else:
                label = "%s à %s" % (Formate_qf(ligne.qf_min), Formate_qf(ligne.qf_max))
            tranches.append({"label": label, "montant": Formate_euros(ligne.montant_unique or 0)})
        return {"tranches": tranches}
    if "taux" in tarif.methode:
        return {"texte": "Taux d'effort : %s" % Formate_intervalle([ligne.taux or 0 for ligne in lignes], Formate_nombre)}
    if "nbre_ind" in tarif.methode:
        valeurs = [getattr(ligne, champ) for ligne in lignes for champ in CHAMPS_ENFANTS if getattr(ligne, champ)] or [0]
    else:
        if any(ligne.montant_questionnaire and ligne.montant_questionnaire != "0" for ligne in lignes):
            return {"texte": "Montant selon le questionnaire"}
        valeurs = [ligne.montant_unique or 0 for ligne in lignes]
    texte = Formate_intervalle(valeurs, Formate_euros)
    unites = {ligne.unite_horaire for ligne in lignes}
    if "coeff" in tarif.methode and len(unites) == 1 and None not in unites:
        unite = unites.pop()
        texte += " par %s" % ("heure" if unite == datetime.time(1, 0) else "tranche de %d min" % (unite.hour * 60 + unite.minute))
    return {"texte": texte}


def Get_conditions(tarif):
    """ Renvoie une liste de conditions (icône, titre, texte) """
    conditions = []
    for icone, titre, objets in (("fa-users", "Groupes", tarif.groupes.all()), ("fa-folder-o", "Adhésions", tarif.cotisations.all()), ("fa-building-o", "Caisses", tarif.caisses.all())):
        if objets:
            conditions.append((icone, titre, ", ".join([objet.nom for objet in objets])))
    if tarif.Has_condition_age():
        if tarif.age_min is None:
            texte = "Jusqu'à %d ans" % tarif.age_max
        elif tarif.age_max is None:
            texte = "À partir de %d ans" % tarif.age_min
        else:
            texte = "De %d à %d ans" % (tarif.age_min, tarif.age_max)
        conditions.append(("fa-birthday-cake", "Âges", texte))
    if tarif.jours_scolaires or tarif.jours_vacances:
        textes = []
        for label, jours in (("période scolaire", tarif.jours_scolaires), ("vacances", tarif.jours_vacances)):
            if jours:
                textes.append("%s (%s)" % (label, ", ".join([("lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim.")[int(jour)] for jour in jours])))
        conditions.append(("fa-calendar-o", "Jours", " et ".join(textes).capitalize()))
    return conditions


class Vue():
    def __init__(self, idactivite=None, date=None):
        self.idactivite = idactivite
        self.date = date or datetime.date.today()
        lignes = {}
        for ligne in TarifLigne.objects.filter(tarif__activite_id=idactivite).order_by("num_ligne"):
            lignes.setdefault(ligne.tarif_id, []).append(ligne)

        self.tarifs = list(Tarif.objects.filter(activite_id=idactivite, nom_tarif__isnull=False).exclude(type="EVENEMENT").select_related("nom_tarif")
                           .prefetch_related("categories_tarifs", "groupes", "cotisations", "caisses", "combitarif_set__unites"))
        for tarif in self.tarifs:
            tarif.lignes = lignes.get(tarif.pk, [])
            tarif.categories = sorted(tarif.categories_tarifs.all(), key=lambda categorie: categorie.nom)
            tarif.combis = [sorted(combi.unites.all(), key=lambda unite: unite.ordre) for combi in tarif.combitarif_set.all()]
            tarif.conditions = Get_conditions(tarif)
            tarif.montants = Get_montants(tarif, tarif.lignes)
            # Clés de déclenchement : un tarif par catégorie et par combinaison d'unités
            tarif.cles = {(categorie.pk, frozenset(unite.pk for unite in combi)) for categorie in tarif.categories for combi in tarif.combis if combi}
        for tarif in self.tarifs:
            self.Calcule_etat(tarif)

    def Calcule_etat(self, tarif):
        if tarif.date_fin and tarif.date_fin < self.date:
            tarif.etat, tarif.label_etat = "ancien", "Terminé"
        elif tarif.date_debut > self.date:
            tarif.etat, tarif.label_etat = "avenir", "À venir"
        elif self.Is_remplace(tarif):
            tarif.etat, tarif.label_etat = "ancien", "Remplacé"
        else:
            tarif.etat, tarif.label_etat = "actif", "En vigueur"
        if tarif.date_fin:
            tarif.dates = "du %s au %s" % (Formate_date(tarif.date_debut), Formate_date(tarif.date_fin))
        else:
            tarif.dates = "%s %s" % ("à partir du" if tarif.etat == "avenir" else "depuis le", Formate_date(tarif.date_debut))

    def Is_remplace(self, tarif):
        """ Un tarif est remplacé si tous ses déclenchements sont repris définitivement par des tarifs plus récents et sans condition """
        if tarif.type != "JOURN" or not tarif.cles:
            return False
        cles = set()
        for recent in self.tarifs:
            if recent.nom_tarif_id == tarif.nom_tarif_id and recent.type == "JOURN" and tarif.date_debut < recent.date_debut <= self.date and not recent.conditions \
                and (not recent.date_fin or (tarif.date_fin and recent.date_fin >= tarif.date_fin)) and set(tarif.etats or []) <= set(recent.etats or []):
                cles |= recent.cles
        return tarif.cles <= cles

    def Get_noms(self):
        """ Renvoie les noms de tarifs et leurs tarifs """
        categories = list(CategorieTarif.objects.filter(activite_id=self.idactivite).order_by("nom"))
        ordre = {"actif": 0, "avenir": 1, "ancien": 2}
        noms = []
        for nom in NomTarif.objects.filter(activite_id=self.idactivite).annotate(nbre_tarifs_evenements=Count("tarif", filter=Q(tarif__type="EVENEMENT"))).order_by("nom"):
            tarifs = sorted([tarif for tarif in self.tarifs if tarif.nom_tarif_id == nom.pk], key=lambda tarif: (ordre[tarif.etat], -tarif.date_debut.toordinal(), [categorie.nom for categorie in tarif.categories], tarif.pk))
            couvertes = {categorie.pk for tarif in tarifs for categorie in tarif.categories if tarif.etat == "actif"}
            noms.append({
                "pk": nom.pk, "nom": nom.nom, "types": sorted({tarif.get_type_display() for tarif in tarifs}), "vide": not tarifs,
                # Les tarifs avancés des évènements sont rattachés à un nom de tarif : sa suppression entraînerait la leur
                "nbre_tarifs_evenements": nom.nbre_tarifs_evenements,
                "tarifs": [tarif for tarif in tarifs if tarif.etat != "ancien"], "anciens": [tarif for tarif in tarifs if tarif.etat == "ancien"],
                "categories_absentes": [categorie.nom for categorie in categories if categorie.pk not in couvertes] if couvertes else [],
            })
        return noms

    def Get_conflits(self):
        """ Tarifs journaliers visant les mêmes unités, la même catégorie et la même période : un seul des deux sera facturé """
        tarifs = [tarif for tarif in self.tarifs if tarif.type == "JOURN" and tarif.etat != "ancien"]
        conflits = {}
        for index, tarif1 in enumerate(tarifs):
            for tarif2 in tarifs[index + 1:]:
                cles = tarif1.cles & tarif2.cles
                if cles and self.Is_conflit(tarif1, tarif2):
                    conflits.setdefault(tuple(sorted((tarif1.nom_tarif.nom, tarif2.nom_tarif.nom))), []).append((tarif1, tarif2, cles))
        resultats = []
        for noms, liste in sorted(conflits.items()):
            tarif1, tarif2, cles = liste[0]
            dict_unites = {unite.pk: unite for combi in tarif1.combis for unite in combi}
            idcategorie, idunites = min(cles, key=lambda cle: (cle[0], sorted(cle[1])))
            resultats.append({
                "tarifs": (tarif1, tarif2), "meme_nom": noms[0] == noms[1],
                "categorie": [categorie.nom for categorie in tarif1.categories if categorie.pk == idcategorie][0],
                "unites": " + ".join([unite.nom for unite in sorted([dict_unites[idunite] for idunite in idunites], key=lambda unite: unite.ordre)]),
            })
        return resultats

    def Is_conflit(self, tarif1, tarif2):
        # Une évolution du même nom de tarif n'est pas un conflit : le tarif le plus récent s'applique
        if tarif1.nom_tarif_id == tarif2.nom_tarif_id and tarif1.date_debut != tarif2.date_debut:
            return False
        fin = datetime.date(2999, 1, 1)
        if max(tarif1.date_debut, tarif2.date_debut) > min(tarif1.date_fin or fin, tarif2.date_fin or fin):
            return False
        if tarif1.type == "JOURN" and not set(tarif1.etats or []) & set(tarif2.etats or []):
            return False
        # Un tarif réservé à des adhérents est prioritaire sur le tarif général de même date
        if {cotisation.pk for cotisation in tarif1.cotisations.all()} != {cotisation.pk for cotisation in tarif2.cotisations.all()}:
            return False
        # Conditions incompatibles entre elles : les deux tarifs ne concernent jamais le même individu
        for champ in ("groupes", "caisses"):
            valeurs1, valeurs2 = [{objet.pk for objet in getattr(tarif, champ).all()} for tarif in (tarif1, tarif2)]
            if valeurs1 and valeurs2 and not valeurs1 & valeurs2:
                return False
        if tarif1.Has_condition_age() and tarif2.Has_condition_age():
            if max(tarif1.age_min or 0, tarif2.age_min or 0) > min(999 if tarif1.age_max is None else tarif1.age_max, 999 if tarif2.age_max is None else tarif2.age_max):
                return False
        jours1, jours2 = [(set(tarif.jours_scolaires or []), set(tarif.jours_vacances or [])) for tarif in (tarif1, tarif2)]
        if any(jours1) and any(jours2) and not jours1[0] & jours2[0] and not jours1[1] & jours2[1]:
            return False
        return True
