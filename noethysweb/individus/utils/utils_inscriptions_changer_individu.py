# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Changement de groupe ou de catégorie de tarif d'une inscription à partir d'une date (fiche individuelle).

L'inscription est clôturée la veille de la date d'application et une copie est créée avec le nouveau groupe ou la
nouvelle catégorie de tarif. Les consommations et les mémos journaliers à partir de la date d'application sont
rattachés à la nouvelle inscription, puis leurs prestations peuvent être recalculées (sauf les prestations facturées).
"""

import datetime, logging
logger = logging.getLogger(__name__)
from django.db import transaction
from django.db.models.deletion import ProtectedError
from core.models import Groupe, CategorieTarif, Inscription, Consommation, Ouverture, MemoJournee
from core.utils import utils_historique
from individus.utils.utils_inscriptions_assistant_lot import Erreur, Get_date, Get_entier, Get_nom_complet
from individus.utils.utils_inscriptions_changer_groupe import Condition_active, Date_fr, ETATS_POINTES, Recalculer_lot, Supprimer_consos_fermees

CLE_SESSION = "changer_inscription_individu"
MODES = {
    "groupe": {"titre": "Changer de groupe", "champ": "groupe", "libelle": "groupe", "nouveau": "Nouveau groupe", "modele": Groupe},
    "categorie": {"titre": "Changer de catégorie de tarif", "champ": "categorie_tarif", "libelle": "catégorie de tarif", "nouveau": "Nouvelle catégorie de tarif", "modele": CategorieTarif},
}


def Get_mode(mode=None):
    if mode not in MODES:
        raise Erreur("Ce changement n'existe pas")
    return MODES[mode]


def Get_inscription(idinscription=None, idindividu=None, idfamille=None, request=None):
    """ Retourne l'inscription si elle appartient à l'individu et que l'utilisateur a accès à l'activité """
    inscription = Inscription.objects.select_related("activite", "groupe", "categorie_tarif", "individu", "famille").filter(
        pk=Get_entier(idinscription), individu_id=Get_entier(idindividu), famille_id=Get_entier(idfamille),
        activite__structure__in=request.user.structures.all()).first()
    if not inscription:
        raise Erreur("Cette inscription n'est pas accessible")
    return inscription


def Get_choix(inscription=None, mode=None):
    """ Groupes ou catégories de tarif de l'activité, sauf la valeur actuelle """
    if mode == "groupe":
        return [{"id": groupe.pk, "nom": groupe.nom, "max": groupe.nbre_inscrits_max or None}
                for groupe in Groupe.objects.filter(activite=inscription.activite).exclude(pk=inscription.groupe_id).order_by("ordre", "nom")]
    return [{"id": categorie.pk, "nom": categorie.nom} for categorie in CategorieTarif.objects.filter(activite=inscription.activite).exclude(pk=inscription.categorie_tarif_id).order_by("nom")]


def Is_modifiable(inscription=None, mode=None, nbre_choix=None):
    """ Le changement est proposé si l'inscription dure plus d'un jour et qu'il existe une autre valeur possible """
    if inscription.date_fin and inscription.date_fin <= inscription.date_debut:
        return False
    if nbre_choix is None:
        nbre_choix = len(Get_choix(inscription, mode))
    return nbre_choix > 0


def Get_date_proposee(inscription=None):
    """ Aujourd'hui si possible, sinon le lendemain du début de l'inscription """
    date = max(datetime.date.today(), inscription.date_debut + datetime.timedelta(days=1))
    if inscription.date_fin and date > inscription.date_fin:
        date = inscription.date_fin
    return date


class Changement():

    def __init__(self, inscription=None, mode=None, date_application=None, idvaleur=None):
        self.inscription = inscription
        self.mode = mode
        self.infos_mode = Get_mode(mode)
        self.date = Get_date(date_application, obligatoire=True, nom="la date d'application")
        if self.date <= inscription.date_debut:
            raise Erreur("La date d'application doit être postérieure au début de l'inscription (%s)" % Date_fr(inscription.date_debut))
        if inscription.date_fin and self.date > inscription.date_fin:
            raise Erreur("La date d'application doit être antérieure à la fin de l'inscription (%s)" % Date_fr(inscription.date_fin))
        self.valeur = self.infos_mode["modele"].objects.filter(pk=Get_entier(idvaleur), activite=inscription.activite).first()
        if not self.valeur:
            raise Erreur("Sélectionnez la %s" % self.infos_mode["nouveau"].lower() if mode == "categorie" else "Sélectionnez le nouveau groupe")
        if self.valeur.pk == getattr(inscription, self.infos_mode["champ"] + "_id"):
            raise Erreur("Choisissez une valeur différente de la valeur actuelle")
        self.date_cloture = self.date - datetime.timedelta(days=1)

    def Analyser(self):
        """ Consommations et mémos à transférer, contrôles et places """
        consos = []
        for pk, date, idunite, nom_unite, etat, idfacture, forfait in Consommation.objects.filter(inscription=self.inscription, date__gte=self.date).values_list(
                "pk", "date", "unite_id", "unite__nom", "etat", "prestation__facture_id", "forfait").order_by("date"):
            consos.append({"pk": pk, "date": date, "unite": idunite, "nom_unite": nom_unite, "facturee": bool(idfacture),
                           "verrouillee": etat in ETATS_POINTES or bool(idfacture) or bool(forfait)})
        fermees, places = [], None
        if self.mode == "groupe":
            ouvertures = set(Ouverture.objects.filter(activite=self.inscription.activite, groupe=self.valeur, date__gte=self.date).values_list("date", "unite_id"))
            fermees = [conso for conso in consos if (conso["date"], conso["unite"]) not in ouvertures]
            inscrits = Inscription.objects.filter(Condition_active(self.date), activite=self.inscription.activite, groupe=self.valeur, statut="ok").count()
            places = {"max": self.valeur.nbre_inscrits_max or None, "inscrits": inscrits, "apres": inscrits + (1 if self.inscription.statut == "ok" else 0)}
        blocage = None
        if any(conso["verrouillee"] for conso in fermees):
            blocage = "Des consommations pointées, facturées ou forfaitaires sont sur des dates fermées dans le nouveau groupe. Choisissez une autre date d'application."
        self.consos, self.fermees = consos, fermees
        return {
            "date_application": str(self.date),
            "date_cloture": Date_fr(self.date_cloture),
            "nouvelle_valeur": self.valeur.nom,
            "valeur_actuelle": getattr(self.inscription, self.infos_mode["champ"]).nom,
            "nbre_conso": len(consos),
            "date_min": Date_fr(consos[0]["date"]) if consos else None,
            "date_max": Date_fr(consos[-1]["date"]) if consos else None,
            "nbre_facturees": len([1 for conso in consos if conso["facturee"]]),
            "nbre_memos": MemoJournee.objects.filter(inscription=self.inscription, date__gte=self.date).count(),
            "fermees": [{"date": Date_fr(conso["date"]), "unite": conso["nom_unite"]} for conso in fermees],
            "blocage": blocage,
            "places": places,
        }

    def Appliquer(self, supprimer_fermees=False, recalculer=True, request=None):
        analyse = self.Analyser()
        if analyse["blocage"]:
            raise Erreur(analyse["blocage"])
        if self.fermees and not supprimer_fermees:
            raise Erreur("Acceptez la suppression des consommations sur les dates fermées ou choisissez une autre date d'application")
        ancienne = self.inscription
        champ = self.infos_mode["champ"]
        nom = Get_nom_complet(ancienne.individu.nom, ancienne.individu.prenom)
        nbre_supprimees = 0

        with transaction.atomic():
            if self.fermees:
                nbre_supprimees = Supprimer_consos_fermees(request, ancienne, self.fermees)

            # Clôture de l'inscription et création de la nouvelle
            ancienne_date_fin = ancienne.date_fin
            ancienne.date_fin = self.date_cloture
            ancienne.save(update_fields=["date_fin"])
            nouvelle = Inscription.objects.get(pk=ancienne.pk)
            nouvelle.pk = None
            setattr(nouvelle, champ, self.valeur)
            nouvelle.date_debut = self.date
            nouvelle.date_fin = ancienne_date_fin
            nouvelle.save()

            # Transfert des consommations et des mémos
            ids_consos = list(Consommation.objects.filter(inscription=ancienne, date__gte=self.date).values_list("pk", flat=True))
            modifications = {"inscription": nouvelle, champ: self.valeur}
            Consommation.objects.filter(pk__in=ids_consos).update(**modifications)
            ids_memos = list(MemoJournee.objects.filter(inscription=ancienne, date__gte=self.date).values_list("pk", flat=True))
            MemoJournee.objects.filter(pk__in=ids_memos).update(inscription=nouvelle)
            ids_facturees = list(Consommation.objects.filter(pk__in=ids_consos, prestation__facture__isnull=False).values_list("pk", flat=True))

            # Historique
            commun = {"utilisateur": request.user, "famille_id": ancienne.famille_id, "individu_id": ancienne.individu_id, "objet": "Inscription", "classe": "Inscription", "activite_id": ancienne.activite_id}
            utils_historique.Ajouter_plusieurs([
                dict(commun, titre="Modifier une inscription", idobjet=ancienne.pk, detail="Activité=%s, Date de fin=%s (%s)" % (ancienne.activite.nom, Date_fr(self.date_cloture), self.infos_mode["titre"])),
                dict(commun, titre="Ajouter une inscription", idobjet=nouvelle.pk, detail="Activité=%s, %s=%s, Date de début=%s, %d consommation(s) transférée(s) (%s)" % (
                    ancienne.activite.nom, self.infos_mode["libelle"].capitalize(), self.valeur.nom, Date_fr(self.date), len(ids_consos), self.infos_mode["titre"])),
            ])

        # Recalcul des prestations
        erreurs = []
        if recalculer and ids_consos:
            dates = list(Consommation.objects.filter(pk__in=ids_consos).values_list("date", flat=True))
            erreurs = Recalculer_lot(request, [(nouvelle, min(dates), max(dates), nom)])

        # Mémorisation pour l'annulation
        request.session[CLE_SESSION] = {
            "mode": self.mode, "individu": ancienne.individu_id, "famille": ancienne.famille_id, "activite": ancienne.activite_id,
            "date_application": str(self.date), "ancienne": ancienne.pk, "ancienne_date_fin": str(ancienne_date_fin) if ancienne_date_fin else None,
            "valeur_origine": getattr(ancienne, champ + "_id"), "nouvelle": nouvelle.pk, "valeur": self.valeur.pk,
            "consos": ids_consos, "facturees": ids_facturees, "memos": ids_memos, "recalculer": bool(recalculer), "nbre_supprimees": nbre_supprimees,
            "message": Message_resultat(self.mode, nom, self.valeur.nom, Date_fr(self.date), len(ids_consos), bool(recalculer), len(ids_facturees), nbre_supprimees),
        }
        return {"nbre_conso": len(ids_consos), "nbre_supprimees": nbre_supprimees, "nbre_facturees": len(ids_facturees), "erreurs": erreurs, "nouvelle": nouvelle.pk}


def Message_resultat(mode="", nom="", valeur="", date="", nbre_conso=0, recalcul=True, nbre_facturees=0, nbre_supprimees=0):
    if mode == "groupe":
        texte = "%s est passé(e) en %s le %s." % (nom, valeur, date)
    else:
        texte = "%s a la catégorie de tarif %s à partir du %s." % (nom, valeur, date)
    details = ["%d consommation%s transférée%s" % (nbre_conso, "s" if nbre_conso > 1 else "", "s" if nbre_conso > 1 else "")]
    if nbre_conso:
        details.append(("prestations recalculées" + (" (%d facturée%s inchangée%s)" % (nbre_facturees, "s" if nbre_facturees > 1 else "", "s" if nbre_facturees > 1 else "") if nbre_facturees else "")) if recalcul else "prestations non recalculées")
    if nbre_supprimees:
        details.append("%d consommation%s supprimée%s" % (nbre_supprimees, "s" if nbre_supprimees > 1 else "", "s" if nbre_supprimees > 1 else ""))
    return {"titre": texte, "detail": ", ".join(details).capitalize() + "."}


def Get_lot(request=None, idindividu=None, idfamille=None):
    lot = request.session.get(CLE_SESSION)
    if lot and lot.get("individu") == Get_entier(idindividu) and lot.get("famille") == Get_entier(idfamille):
        return lot
    return None


def Annuler(request=None, idindividu=None, idfamille=None):
    lot = Get_lot(request, idindividu, idfamille)
    if not lot:
        raise Erreur("Aucun changement à annuler")
    champ = Get_mode(lot["mode"])["champ"]
    date_application = Get_date(lot["date_application"], obligatoire=True)
    ancienne = Inscription.objects.filter(pk=lot["ancienne"], activite__structure__in=request.user.structures.all()).first()
    nouvelle = Inscription.objects.filter(pk=lot["nouvelle"]).first()

    # Contrôles : rien ne doit avoir changé depuis
    valide = bool(ancienne and nouvelle) and ancienne.date_fin == date_application - datetime.timedelta(days=1) and nouvelle.date_debut == date_application \
             and getattr(nouvelle, champ + "_id") == lot["valeur"]
    if valide:
        consos = set(Consommation.objects.filter(inscription=nouvelle).values_list("pk", flat=True))
        facturees = set(Consommation.objects.filter(pk__in=lot["consos"], prestation__facture__isnull=False).values_list("pk", flat=True))
        memos = set(MemoJournee.objects.filter(inscription=nouvelle).values_list("pk", flat=True))
        valide = consos == set(lot["consos"]) and facturees <= set(lot["facturees"]) and memos <= set(lot["memos"])
    if not valide:
        raise Erreur("Annulation impossible : l'inscription, ses consommations ou ses factures ont été modifiées depuis le changement")

    with transaction.atomic():
        Consommation.objects.filter(pk__in=lot["consos"]).update(**{"inscription": ancienne, champ + "_id": lot["valeur_origine"]})
        MemoJournee.objects.filter(pk__in=lot["memos"]).update(inscription=ancienne)
        ancienne.date_fin = Get_date(lot["ancienne_date_fin"])
        ancienne.save(update_fields=["date_fin"])
        commun = {"utilisateur": request.user, "famille_id": ancienne.famille_id, "individu_id": ancienne.individu_id, "objet": "Inscription", "classe": "Inscription", "activite_id": ancienne.activite_id}
        utils_historique.Ajouter_plusieurs([
            dict(commun, titre="Supprimer une inscription", idobjet=nouvelle.pk, detail="%s (annulation - %s)" % (nouvelle, MODES[lot["mode"]]["titre"])),
            dict(commun, titre="Modifier une inscription", idobjet=ancienne.pk, detail="Date de fin=%s (annulation - %s)" % (Date_fr(ancienne.date_fin) or "aucune", MODES[lot["mode"]]["titre"])),
        ])
        try:
            nouvelle.delete()
        except ProtectedError:
            raise Erreur("Annulation impossible : la nouvelle inscription est utilisée ailleurs")
    request.session.pop(CLE_SESSION, None)

    erreurs = []
    if lot.get("recalculer") and lot["consos"]:
        dates = list(Consommation.objects.filter(pk__in=lot["consos"]).values_list("date", flat=True))
        if dates:
            erreurs = Recalculer_lot(request, [(ancienne, min(dates), max(dates), Get_nom_complet(ancienne.individu.nom, ancienne.individu.prenom))])
    return {"nbre_conso": len(lot["consos"]), "erreurs": erreurs, "nbre_supprimees": lot.get("nbre_supprimees", 0)}
