# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Moteur de la fonctionnalité "Fusionner des inscriptions".

Des inscriptions successives d'un même individu à une activité (créées par exemple par plusieurs changements de groupe)
sont regroupées en une seule : la première inscription est conservée, elle prend le groupe choisi et la date de fin de
la dernière, puis les consommations et les mémos journaliers des inscriptions suivantes y sont rattachés avant leur
suppression. Les prestations des consommations qui changent de groupe peuvent ensuite être recalculées (les prestations
déjà facturées ne sont jamais modifiées).

Deux inscriptions sont successives si elles concernent la même famille, la même catégorie de tarif et le même statut et
si la seconde commence le lendemain de la fin de la première.
"""

import datetime, logging, time
logger = logging.getLogger(__name__)
from django.db import transaction
from django.db.models import Count
from django.db.models.deletion import ProtectedError
from core.models import Groupe, Inscription, Consommation, Ouverture, MemoJournee
from core.utils import utils_historique
from individus.utils.utils_inscriptions_assistant_lot import Erreur, Get_entier, Get_liste_entiers, Get_activite, Lire_parametres, Normaliser_texte, \
                                                            Get_nom_complet, Par_paquets
from individus.utils.utils_inscriptions_changer_groupe import Date_fr, ETATS_POINTES, Recalculer_lot, Supprimer_consos_fermees

LIBELLE_FONCTION = "Fusionner des inscriptions"
UN_JOUR = datetime.timedelta(days=1)


# ---------------------------------------------- Inscriptions successives ----------------------------------------------

def Is_suivante(precedente=None, suivante=None):
    """ La seconde inscription prolonge-t-elle exactement la première ? """
    return bool(precedente.date_fin) and suivante.date_debut == precedente.date_fin + UN_JOUR and \
        suivante.activite_id == precedente.activite_id and suivante.individu_id == precedente.individu_id and suivante.famille_id == precedente.famille_id and \
        suivante.categorie_tarif_id == precedente.categorie_tarif_id and suivante.statut == precedente.statut


def Get_chaines(inscriptions=[]):
    """ Regroupe les inscriptions successives. Retourne une liste de chaînes (listes d'au moins 2 inscriptions triées par date) """
    par_individu = {}
    for inscription in inscriptions:
        par_individu.setdefault((inscription.activite_id, inscription.individu_id, inscription.famille_id), []).append(inscription)
    chaines = []
    for liste in par_individu.values():
        liste.sort(key=lambda inscription: (inscription.date_debut, inscription.pk))
        chaine = [liste[0]]
        for inscription in liste[1:]:
            if Is_suivante(chaine[-1], inscription):
                chaine.append(inscription)
            else:
                if len(chaine) > 1:
                    chaines.append(chaine)
                chaine = [inscription]
        if len(chaine) > 1:
            chaines.append(chaine)
    return chaines


def Get_chaine(inscription=None):
    """ Chaîne d'inscriptions successives qui contient l'inscription (None si elle est isolée) """
    inscriptions = Inscription.objects.select_related("groupe", "individu", "famille", "categorie_tarif", "activite").filter(
        activite_id=inscription.activite_id, individu_id=inscription.individu_id, famille_id=inscription.famille_id)
    for chaine in Get_chaines(inscriptions):
        if inscription.pk in [element.pk for element in chaine]:
            return chaine
    return None


def Get_ids_fusionnables(inscriptions=[]):
    """ Identifiants des inscriptions qui font partie d'une chaîne d'inscriptions successives """
    return {inscription.pk for chaine in Get_chaines(inscriptions) for inscription in chaine}


def Decrire_periode(inscription=None):
    return "du %s au %s" % (Date_fr(inscription.date_debut), Date_fr(inscription.date_fin)) if inscription.date_fin else "depuis le %s" % Date_fr(inscription.date_debut)


def Decrire_chaine(chaine=[]):
    return [{"id": inscription.pk, "groupe": inscription.groupe_id, "nom_groupe": inscription.groupe.nom, "date_debut": str(inscription.date_debut),
             "date_fin": str(inscription.date_fin) if inscription.date_fin else None, "periode": Decrire_periode(inscription)} for inscription in chaine]


# ---------------------------------------------- Fusion ----------------------------------------------

class Fusion():
    """ Fusion d'inscriptions successives d'un individu dans un groupe """

    def __init__(self, inscriptions=[], idgroupe=None):
        inscriptions = sorted(inscriptions, key=lambda inscription: (inscription.date_debut, inscription.pk))
        if len(inscriptions) < 2:
            raise Erreur("Sélectionnez au moins deux inscriptions à fusionner")
        for precedente, suivante in zip(inscriptions, inscriptions[1:]):
            if not Is_suivante(precedente, suivante):
                raise Erreur("Seules des inscriptions successives (même famille, même catégorie de tarif, même statut, sans interruption) peuvent être fusionnées")
        self.inscriptions = inscriptions
        self.conservee, self.supprimees = inscriptions[0], inscriptions[1:]
        self.activite = self.conservee.activite
        self.groupe = Groupe.objects.filter(pk=Get_entier(idgroupe), activite_id=self.conservee.activite_id).first()
        if not self.groupe:
            raise Erreur("Sélectionnez le groupe de l'inscription fusionnée")
        individu = self.conservee.individu
        self.nom = Get_nom_complet(individu.nom, individu.prenom)

    def Analyser(self):
        """ Consommations à rattacher, consommations qui changent de groupe et contrôles """
        consos = []
        for paquet in Par_paquets([inscription.pk for inscription in self.inscriptions]):
            for pk, idinscription, date, idunite, nom_unite, idgroupe, etat, idfacture, forfait in Consommation.objects.filter(inscription_id__in=paquet).values_list(
                    "pk", "inscription_id", "date", "unite_id", "unite__nom", "groupe_id", "etat", "prestation__facture_id", "forfait"):
                consos.append({"pk": pk, "inscription": idinscription, "date": date, "unite": idunite, "nom_unite": nom_unite, "changement": idgroupe != self.groupe.pk,
                               "facturee": bool(idfacture), "verrouillee": etat in ETATS_POINTES or bool(idfacture) or bool(forfait)})
        consos.sort(key=lambda conso: (conso["date"], conso["unite"]))

        # Consommations qui changent de groupe : la date doit être ouverte dans le nouveau groupe
        a_changer = [conso for conso in consos if conso["changement"]]
        fermees = []
        if a_changer:
            ouvertures = set(Ouverture.objects.filter(activite_id=self.activite.pk, groupe=self.groupe, date__gte=a_changer[0]["date"],
                                                      date__lte=a_changer[-1]["date"]).values_list("date", "unite_id"))
            fermees = [conso for conso in a_changer if (conso["date"], conso["unite"]) not in ouvertures]
        blocage = None
        if any(conso["verrouillee"] for conso in fermees):
            blocage = "Des consommations pointées, facturées ou forfaitaires sont sur des dates fermées dans le groupe %s" % self.groupe.nom

        self.consos, self.a_changer, self.fermees = consos, a_changer, fermees
        derniere = self.inscriptions[-1]
        return {
            "nom": self.nom,
            "nom_famille": self.conservee.famille.nom,
            "ids": [inscription.pk for inscription in self.inscriptions],
            "inscriptions": Decrire_chaine(self.inscriptions),
            "groupe": self.groupe.pk,
            "nom_groupe": self.groupe.nom,
            "date_debut": Date_fr(self.conservee.date_debut),
            "date_fin": Date_fr(derniere.date_fin) if derniere.date_fin else None,
            "nbre_conso": len(consos),
            "nbre_changement_groupe": len(a_changer),
            "nbre_facturees": len([1 for conso in a_changer if conso["facturee"]]),
            "nbre_memos": MemoJournee.objects.filter(inscription__in=self.supprimees).count(),
            "fermees": [{"date": Date_fr(conso["date"]), "unite": conso["nom_unite"]} for conso in fermees],
            "blocage": blocage,
        }

    def Appliquer(self, supprimer_fermees=False, request=None):
        """ Fusionne les inscriptions. Doit être appelée dans une transaction. Retourne le résultat et la période à recalculer. """
        analyse = self.Analyser()
        if analyse["blocage"]:
            raise Erreur("%s : %s" % (self.nom, analyse["blocage"]))
        if self.fermees and not supprimer_fermees:
            raise Erreur("%s : des consommations sont sur des dates fermées dans le groupe %s" % (self.nom, self.groupe.nom))

        # Suppression des consommations sur les dates fermées dans le groupe choisi (avec leurs prestations)
        nbre_supprimees = 0
        inscriptions = {inscription.pk: inscription for inscription in self.inscriptions}
        par_inscription = {}
        for conso in self.fermees:
            par_inscription.setdefault(conso["inscription"], []).append(conso)
        for idinscription, fermees in par_inscription.items():
            nbre_supprimees += Supprimer_consos_fermees(request, inscriptions[idinscription], fermees)
        ids_fermees = {conso["pk"] for conso in self.fermees}

        # Rattachement des consommations et des mémos à l'inscription conservée
        conservee, groupe_avant = self.conservee, self.conservee.groupe.nom
        Consommation.objects.filter(inscription__in=self.supprimees).update(inscription=conservee)
        ids_changement = [conso["pk"] for conso in self.a_changer if conso["pk"] not in ids_fermees]
        for paquet in Par_paquets(ids_changement):
            Consommation.objects.filter(pk__in=paquet).update(groupe=self.groupe)
        nbre_memos = MemoJournee.objects.filter(inscription__in=self.supprimees).update(inscription=conservee)

        # Modification de l'inscription conservée et suppression des autres
        conservee.groupe = self.groupe
        conservee.date_fin = self.inscriptions[-1].date_fin
        conservee.save(update_fields=["groupe", "date_fin"])
        commun = {"utilisateur": request.user, "famille_id": conservee.famille_id, "individu_id": conservee.individu_id, "objet": "Inscription", "classe": "Inscription", "activite_id": conservee.activite_id}
        actions = [dict(commun, titre="Modifier une inscription", idobjet=conservee.pk, detail="Activité=%s, Groupe=%s (avant : %s), Période=%s, %d inscription(s) fusionnée(s) (%s)" % (
            conservee.activite.nom, self.groupe.nom, groupe_avant, Decrire_periode(conservee), len(self.supprimees), LIBELLE_FONCTION))]
        for inscription in self.supprimees:
            actions.append(dict(commun, titre="Supprimer une inscription", idobjet=inscription.pk, detail="Activité=%s, Groupe=%s, Période=%s (fusionnée avec l'inscription ID%d - %s)" % (
                conservee.activite.nom, inscription.groupe.nom, Decrire_periode(inscription), conservee.pk, LIBELLE_FONCTION)))
            try:
                inscription.delete()
            except ProtectedError:
                raise Erreur("%s : l'inscription du %s est utilisée ailleurs et ne peut pas être supprimée" % (self.nom, Date_fr(inscription.date_debut)))
        utils_historique.Ajouter_plusieurs(actions)

        # Période des consommations qui ont changé de groupe (pour le recalcul des prestations)
        dates = [conso["date"] for conso in self.a_changer if conso["pk"] not in ids_fermees]
        periode = (conservee, min(dates), max(dates), self.nom) if dates else None
        resultat = {"nom": self.nom, "idinscription": conservee.pk, "nbre_inscriptions": len(self.inscriptions), "nbre_conso": len(self.consos) - nbre_supprimees,
                    "nbre_changement_groupe": len(ids_changement), "nbre_facturees": analyse["nbre_facturees"], "nbre_memos": nbre_memos, "nbre_supprimees": nbre_supprimees}
        return resultat, periode


def Fusionner(fusions=[], supprimer_fermees=False, recalculer=True, request=None):
    """ Applique une liste de fusions dans une seule transaction puis recalcule les prestations """
    resultats, periodes = [], []
    with transaction.atomic():
        for fusion in fusions:
            resultat, periode = fusion.Appliquer(supprimer_fermees=supprimer_fermees, request=request)
            resultats.append(resultat)
            if periode:
                periodes.append(periode)
    erreurs = Recalculer_lot(request, periodes) if recalculer else []
    return resultats, erreurs


# ---------------------------------------------- Fiche individuelle ----------------------------------------------

def Get_inscriptions_individu(ids=[], idindividu=None, idfamille=None, request=None):
    """ Inscriptions de l'individu accessibles à l'utilisateur """
    ids = Get_liste_entiers(ids)
    inscriptions = list(Inscription.objects.select_related("activite", "groupe", "categorie_tarif", "individu", "famille").filter(
        pk__in=ids, individu_id=Get_entier(idindividu), famille_id=Get_entier(idfamille), activite__structure__in=request.user.structures.all()))
    if len(inscriptions) != len(set(ids)):
        raise Erreur("Une des inscriptions n'est pas accessible")
    return inscriptions


# ---------------------------------------------- Fusion par lot ----------------------------------------------

def Get_liste(activite=None):
    """ Individus de l'activité qui ont des inscriptions successives """
    inscriptions = list(Inscription.objects.select_related("individu", "famille", "groupe").filter(activite=activite))
    chaines = Get_chaines(inscriptions)
    ids = [inscription.pk for chaine in chaines for inscription in chaine]
    nbre_consos = {}
    for paquet in Par_paquets(ids):
        for ligne in Consommation.objects.filter(inscription_id__in=paquet).values("inscription_id").annotate(nbre=Count("pk")):
            nbre_consos[ligne["inscription_id"]] = ligne["nbre"]
    lignes = []
    for chaine in chaines:
        premiere = chaine[0]
        lignes.append({
            "id": premiere.pk,
            "ids": [inscription.pk for inscription in chaine],
            "nom": Get_nom_complet(premiere.individu.nom, premiere.individu.prenom),
            "nom_famille": premiere.famille.nom,
            "inscriptions": [dict(element, nbre_conso=nbre_consos.get(element["id"], 0)) for element in Decrire_chaine(chaine)],
            "groupe_propose": premiere.groupe_id,
            "nbre_conso": sum(nbre_consos.get(inscription.pk, 0) for inscription in chaine),
        })
    lignes.sort(key=lambda ligne: Normaliser_texte(ligne["nom"]))
    groupes = [{"id": groupe.pk, "nom": groupe.nom} for groupe in Groupe.objects.filter(activite=activite).order_by("ordre", "nom")]
    return {"activite": {"id": activite.pk, "nom": activite.nom}, "groupes": groupes, "lignes": lignes}


def Get_fusions_lot(parametres=None, request=None):
    """ Lecture des lignes cochées : [{"ids": [...], "groupe": id}] """
    p = Lire_parametres(parametres)
    activite = Get_activite(p.get("idactivite"), request)
    lignes = p.get("lignes") or []
    if not isinstance(lignes, list) or not lignes:
        raise Erreur("Cochez au moins un individu")
    demandes = []
    for ligne in lignes:
        ids = Get_liste_entiers(ligne.get("ids")) if isinstance(ligne, dict) else []
        if len(ids) < 2:
            raise Erreur("La liste des inscriptions n'est pas valide")
        demandes.append((ids, ligne.get("groupe")))
    tous_ids = [idinscription for ids, groupe in demandes for idinscription in ids]
    if len(tous_ids) != len(set(tous_ids)):
        raise Erreur("Une inscription figure plusieurs fois dans la liste")
    inscriptions = {}
    for paquet in Par_paquets(tous_ids):
        for inscription in Inscription.objects.select_related("activite", "groupe", "individu", "famille").filter(pk__in=paquet, activite=activite):
            inscriptions[inscription.pk] = inscription
    if len(inscriptions) != len(tous_ids):
        raise Erreur("Une des inscriptions n'existe plus. Actualisez la liste.")
    return p, [Fusion([inscriptions[idinscription] for idinscription in ids], groupe) for ids, groupe in demandes]


def Get_apercu(parametres=None, request=None):
    p, fusions = Get_fusions_lot(parametres, request)
    return {"lignes": [fusion.Analyser() for fusion in fusions]}


def Appliquer_lot(parametres=None, request=None):
    debut_traitement = time.time()
    p, fusions = Get_fusions_lot(parametres, request)
    resultats, erreurs = Fusionner(fusions, supprimer_fermees=bool(p.get("supprimer_fermees")), recalculer=bool(p.get("recalculer_prestations", True)), request=request)
    return {
        "nbre": len(resultats),
        "nbre_inscriptions": sum(resultat["nbre_inscriptions"] for resultat in resultats),
        "nbre_conso": sum(resultat["nbre_conso"] for resultat in resultats),
        "nbre_changement_groupe": sum(resultat["nbre_changement_groupe"] for resultat in resultats),
        "nbre_supprimees": sum(resultat["nbre_supprimees"] for resultat in resultats),
        "recalcul": bool(p.get("recalculer_prestations", True)),
        "erreurs": erreurs,
        "duree": round(time.time() - debut_traitement, 1),
    }
