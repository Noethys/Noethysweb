# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Moteur de la fonctionnalité "Changer de groupe par lot".

Pour chaque inscription retenue : l'inscription d'origine est clôturée la veille de la date d'application, une copie
est créée dans le nouveau groupe à partir de la date d'application, puis les consommations et les mémos journaliers
à partir de cette date sont rattachés à la nouvelle inscription. Les prestations des consommations transférées
peuvent ensuite être recalculées (les prestations déjà facturées ne sont jamais modifiées).
"""

import datetime, json, logging, time
logger = logging.getLogger(__name__)
from django.db import transaction
from django.db.models import Q, Count
from django.db.models.deletion import ProtectedError
from django.urls import reverse
from core.models import Groupe, Inscription, Consommation, Ouverture, MemoJournee
from core.utils import utils_dates, utils_historique
from individus.utils.utils_inscriptions_assistant_lot import Erreur, Get_date, Get_entier, Get_liste_entiers, Get_activite, \
                                                            Lire_parametres, Calculer_age, Normaliser_texte, Get_nom_complet, Par_paquets

CLE_SESSION = "changer_groupe_lot"
LIBELLE_FONCTION = "Changer de groupe par lot"
ETATS_POINTES = ("present", "absentj", "absenti")


# ---------------------------------------------- Outils ----------------------------------------------

def Condition_non_terminee(date=None):
    """ Inscriptions qui ne sont pas terminées avant la date (y compris celles qui commencent après) """
    return Q(date_fin__isnull=True) | Q(date_fin__gte=date)


def Condition_active(date=None):
    return Q(date_debut__lte=date) & Condition_non_terminee(date)


def Date_fr(date=None):
    return utils_dates.ConvertDateToFR(date) if date else ""


def Get_infos_groupes(activite=None, date=None):
    """ Groupes de l'activité avec, à la date, le nombre d'inscriptions modifiables et le nombre d'inscrits validés """
    a_modifier = {ligne["groupe"]: ligne["nbre"] for ligne in Inscription.objects.filter(Condition_non_terminee(date), activite=activite).values("groupe").annotate(nbre=Count("pk"))}
    inscrits = {ligne["groupe"]: ligne["nbre"] for ligne in Inscription.objects.filter(Condition_active(date), activite=activite, statut="ok").values("groupe").annotate(nbre=Count("pk"))}
    return [{"id": groupe.pk, "nom": groupe.nom, "max": groupe.nbre_inscrits_max or None, "inscrits": inscrits.get(groupe.pk, 0), "a_modifier": a_modifier.get(groupe.pk, 0)}
            for groupe in Groupe.objects.filter(activite=activite).order_by("ordre", "nom")]


def Get_infos_activite(activite=None, date=None):
    groupes = Get_infos_groupes(activite, date)
    return {
        "id": activite.pk,
        "nom": activite.nom,
        "date_debut": str(activite.date_debut) if activite.date_debut else None,
        "date_fin": str(activite.date_fin) if activite.date_fin else None,
        "inscrits": sum(groupe["inscrits"] for groupe in groupes),
        "groupes": groupes,
    }


class Changement():
    """ Paramètres du changement de groupe, validés """

    def __init__(self, parametres=None, request=None):
        p = Lire_parametres(parametres)
        self.activite = Get_activite(p.get("idactivite"), request)
        self.date = Get_date(p.get("date_application"), obligatoire=True, nom="la date d'application")
        if self.activite.date_debut and self.date <= self.activite.date_debut:
            raise Erreur("La date d'application doit être postérieure au début de l'activité (%s)" % Date_fr(self.activite.date_debut))
        if self.activite.date_fin and self.date > self.activite.date_fin:
            raise Erreur("La date d'application doit être antérieure à la fin de l'activité (%s)" % Date_fr(self.activite.date_fin))
        self.groupes = {groupe.pk: groupe for groupe in Groupe.objects.filter(activite=self.activite)}
        self.destination = self.groupes.get(Get_entier(p.get("groupe_destination")))
        if not self.destination:
            raise Erreur("Sélectionnez le nouveau groupe")
        self.origines = [idgroupe for idgroupe in Get_liste_entiers(p.get("groupes_origine")) if idgroupe in self.groupes and idgroupe != self.destination.pk]
        if not self.origines:
            raise Erreur("Cochez au moins un groupe d'origine différent du nouveau groupe")
        self.recalculer = bool(p.get("recalculer_prestations", True))
        self.date_cloture = self.date - datetime.timedelta(days=1)

    def Get_places(self):
        """ Places occupées dans le nouveau groupe à la date d'application """
        inscrits = Inscription.objects.filter(Condition_active(self.date), activite=self.activite, groupe=self.destination, statut="ok").count()
        return {"id": self.destination.pk, "nom": self.destination.nom, "max": self.destination.nbre_inscrits_max or None, "inscrits": inscrits}


# ---------------------------------------------- Analyse ----------------------------------------------

def Analyser(changement=None, ids=None):
    """ Retourne {idinscription: ligne} : inscriptions des groupes d'origine non terminées à la date d'application,
    avec les consommations à transférer et les contrôles """
    inscriptions = Inscription.objects.select_related("individu", "famille", "groupe").filter(
        Condition_non_terminee(changement.date), activite=changement.activite, groupe_id__in=changement.origines)
    if ids is not None:
        inscriptions = inscriptions.filter(pk__in=ids)
    inscriptions = list(inscriptions)

    # Consommations à transférer
    consos = {}
    for paquet in Par_paquets([inscription.pk for inscription in inscriptions]):
        for pk, idinscription, date, idunite, etat, idprestation, idfacture, forfait in Consommation.objects.filter(inscription_id__in=paquet, date__gte=changement.date).values_list(
                "pk", "inscription_id", "date", "unite_id", "etat", "prestation_id", "prestation__facture_id", "forfait"):
            consos.setdefault(idinscription, []).append({"pk": pk, "date": date, "unite": idunite, "verrouillee": etat in ETATS_POINTES or bool(idfacture) or bool(forfait), "facturee": bool(idfacture)})

    # Ouvertures du nouveau groupe
    ouvertures = set(Ouverture.objects.filter(activite=changement.activite, groupe=changement.destination, date__gte=changement.date).values_list("date", "unite_id"))

    lignes = {}
    for inscription in inscriptions:
        individu = inscription.individu
        consos_inscription = consos.get(inscription.pk, [])
        fermees = [conso for conso in consos_inscription if (conso["date"], conso["unite"]) not in ouvertures]
        blocage = None
        if inscription.date_debut >= changement.date:
            blocage = "Inscription débutant le %s : modifiez directement son groupe dans la fiche individuelle" % Date_fr(inscription.date_debut)
        elif any(conso["verrouillee"] for conso in fermees):
            blocage = "Consommations pointées, facturées ou forfaitaires sur des dates fermées dans le nouveau groupe"
        lignes[inscription.pk] = {
            "id": inscription.pk,
            "individu": individu.pk,
            "famille": inscription.famille_id,
            "nom": Get_nom_complet(individu.nom, individu.prenom),
            "nom_famille": inscription.famille.nom,
            "date_naiss": str(individu.date_naiss) if individu.date_naiss else None,
            "age": Calculer_age(individu.date_naiss, changement.date),
            "date_debut": str(inscription.date_debut),
            "date_fin": str(inscription.date_fin) if inscription.date_fin else None,
            "groupe": inscription.groupe_id,
            "nom_groupe": inscription.groupe.nom,
            "statut": inscription.statut,
            "nbre_conso": len(consos_inscription),
            "nbre_facturees": len([1 for conso in consos_inscription if conso["facturee"]]),
            "dates_fermees": sorted({Date_fr(conso["date"]) for conso in fermees}, key=lambda d: d[6:] + d[3:5] + d[:2]),
            "nbre_fermees": len(fermees),
            "blocage": blocage,
            "_consos": consos_inscription,
            "_fermees": fermees,
        }
    return lignes


def Nettoyer(ligne={}):
    return {cle: valeur for cle, valeur in ligne.items() if not cle.startswith("_")}


def Get_apercu(parametres=None, request=None):
    changement = Changement(parametres, request)
    lignes = sorted(Analyser(changement).values(), key=lambda ligne: Normaliser_texte(ligne["nom"]))
    return {"lignes": [Nettoyer(ligne) for ligne in lignes], "destination": changement.Get_places()}


# ---------------------------------------------- Application ----------------------------------------------

def Recalculer_prestations(request=None, inscription=None, date_min=None, date_max=None):
    """ Recalcule les prestations de l'individu sur la période (les prestations facturées ne sont pas modifiées) """
    from consommations.utils.utils_grille_virtuelle import Grille_virtuelle
    grille = Grille_virtuelle(request=request, idfamille=inscription.famille_id, idindividu=inscription.individu_id, idactivite=inscription.activite_id, date_min=date_min, date_max=date_max)
    grille.Recalculer_tout()
    grille.Enregistrer()


def Recalculer_lot(request=None, inscriptions_periodes=[]):
    """ inscriptions_periodes = [(inscription, date_min, date_max, nom)]. Retourne la liste des erreurs. """
    erreurs = []
    for inscription, date_min, date_max, nom in inscriptions_periodes:
        try:
            Recalculer_prestations(request, inscription, date_min, date_max)
        except Exception as err:
            logger.exception("%s : erreur pendant le recalcul des prestations" % LIBELLE_FONCTION)
            erreurs.append({"nom": nom, "message": "Erreur pendant le recalcul des prestations : %s" % err})
    return erreurs


def Supprimer_consos_fermees(request=None, inscription=None, fermees=[]):
    """ Supprime avec la grille virtuelle (prestations comprises) les consommations sur des dates fermées dans le nouveau groupe """
    from consommations.utils.utils_grille_virtuelle import Grille_virtuelle
    dates = [conso["date"] for conso in fermees]
    grille = Grille_virtuelle(request=request, idfamille=inscription.famille_id, idindividu=inscription.individu_id, idactivite=inscription.activite_id, date_min=min(dates), date_max=max(dates))
    nbre_supprimees = 0
    for conso in fermees:
        supprimees, conservees = grille.Supprimer(criteres={"date": conso["date"], "unite": conso["unite"], "inscription": inscription.pk})
        if conservees:
            raise Erreur("%s : des consommations ne peuvent pas être supprimées (pointées, facturées ou forfaitaires)" % inscription.individu.Get_nom())
        nbre_supprimees += supprimees
    grille.Enregistrer()
    return nbre_supprimees


def Appliquer(parametres=None, lignes=None, request=None):
    debut_traitement = time.time()
    changement = Changement(parametres, request)

    # Lecture des inscriptions cochées et des décisions
    try:
        lignes = json.loads(lignes) if isinstance(lignes, str) else (lignes or [])
    except ValueError:
        raise Erreur("La liste des inscriptions n'est pas valide")
    decisions = {}
    for ligne in lignes:
        idinscription = Get_entier(ligne.get("id")) if isinstance(ligne, dict) else None
        if idinscription:
            decisions[idinscription] = "supprimer" if ligne.get("dates_fermees") == "supprimer" else "exclure"
    if not decisions:
        raise Erreur("Cochez au moins une inscription à modifier")

    # Nouveaux contrôles côté serveur
    analyse = Analyser(changement, ids=list(decisions.keys()))
    retenues, exclues = [], []
    for idinscription, decision in decisions.items():
        ligne = analyse.get(idinscription)
        if not ligne:
            raise Erreur("Une des inscriptions cochées n'est plus modifiable. Actualisez la liste.")
        if ligne["blocage"]:
            raise Erreur("%s : %s" % (ligne["nom"], ligne["blocage"]))
        if ligne["_fermees"] and decision != "supprimer":
            exclues.append(ligne)
            continue
        retenues.append(ligne)
    if not retenues:
        raise Erreur("Aucune inscription à modifier : tous les individus cochés ont été laissés dans leur groupe")
    retenues.sort(key=lambda ligne: Normaliser_texte(ligne["nom"]))

    # Places dans le nouveau groupe
    places = changement.Get_places()
    if places["max"]:
        nbre_validees = len([1 for ligne in retenues if ligne["statut"] == "ok"])
        places["apres"] = places["inscrits"] + nbre_validees

    nbre_supprimees, lot = 0, []
    with transaction.atomic():
        inscriptions = {inscription.pk: inscription for inscription in Inscription.objects.select_related("individu").filter(pk__in=[ligne["id"] for ligne in retenues])}
        actions = []
        for ligne in retenues:
            ancienne = inscriptions[ligne["id"]]

            # Suppression des consommations sur les dates fermées dans le nouveau groupe
            if ligne["_fermees"]:
                nbre_supprimees += Supprimer_consos_fermees(request, ancienne, ligne["_fermees"])

            # Clôture de l'inscription d'origine
            ancienne_date_fin = ancienne.date_fin
            ancienne.date_fin = changement.date_cloture
            ancienne.save(update_fields=["date_fin"])

            # Création de la nouvelle inscription (copie de l'inscription d'origine)
            nouvelle = Inscription.objects.get(pk=ancienne.pk)
            nouvelle.pk = None
            nouvelle.groupe = changement.destination
            nouvelle.date_debut = changement.date
            nouvelle.date_fin = ancienne_date_fin
            nouvelle.save()

            # Transfert des consommations et des mémos journaliers
            ids_consos = list(Consommation.objects.filter(inscription=ancienne, date__gte=changement.date).values_list("pk", flat=True))
            for paquet in Par_paquets(ids_consos):
                Consommation.objects.filter(pk__in=paquet).update(groupe=changement.destination, inscription=nouvelle)
            ids_memos = list(MemoJournee.objects.filter(inscription=ancienne, date__gte=changement.date).values_list("pk", flat=True))
            MemoJournee.objects.filter(pk__in=ids_memos).update(inscription=nouvelle)

            ids_facturees = list(Consommation.objects.filter(pk__in=ids_consos, prestation__facture__isnull=False).values_list("pk", flat=True)) if ids_consos else []
            lot.append({"ancienne": ancienne.pk, "ancienne_date_fin": str(ancienne_date_fin) if ancienne_date_fin else None, "nouvelle": nouvelle.pk,
                        "groupe_origine": ancienne.groupe_id, "consos": ids_consos, "facturees": ids_facturees, "memos": ids_memos,
                        "nom": ligne["nom"], "nom_groupe": ligne["nom_groupe"], "_nouvelle": nouvelle})

            # Historique
            commun = {"utilisateur": request.user, "famille_id": ancienne.famille_id, "individu_id": ancienne.individu_id, "objet": "Inscription", "classe": "Inscription", "activite_id": changement.activite.pk}
            actions.append(dict(commun, titre="Modifier une inscription", idobjet=ancienne.pk, detail="Activité=%s, Groupe=%s, Date de fin=%s (%s)" % (
                changement.activite.nom, ligne["nom_groupe"], Date_fr(changement.date_cloture), LIBELLE_FONCTION)))
            actions.append(dict(commun, titre="Ajouter une inscription", idobjet=nouvelle.pk, detail="Activité=%s, Groupe=%s, Date de début=%s, %d consommation(s) transférée(s) (%s)" % (
                changement.activite.nom, changement.destination.nom, Date_fr(changement.date), len(ids_consos), LIBELLE_FONCTION)))
        utils_historique.Ajouter_plusieurs(actions)

    # Recalcul des prestations des consommations transférées
    nbre_conso = sum(len(element["consos"]) for element in lot)
    nbre_facturees = sum(len(element["facturees"]) for element in lot)
    erreurs = []
    if changement.recalculer:
        periodes = []
        for element in lot:
            dates = list(Consommation.objects.filter(pk__in=element["consos"]).values_list("date", flat=True)) if element["consos"] else []
            if dates:
                periodes.append((element["_nouvelle"], min(dates), max(dates), element["nom"]))
        erreurs = Recalculer_lot(request, periodes)

    # Mémorisation pour permettre l'annulation
    request.session[CLE_SESSION] = {
        "activite": changement.activite.pk,
        "date_application": str(changement.date),
        "destination": changement.destination.pk,
        "recalculer": changement.recalculer,
        "lignes": [{cle: valeur for cle, valeur in element.items() if not cle.startswith("_")} for element in lot],
        "horodatage": datetime.datetime.now().isoformat(timespec="seconds"),
    }

    return {
        "nbre": len(lot),
        "nbre_exclus": len(exclues),
        "exclus": [{"nom": ligne["nom"], "groupe": ligne["nom_groupe"]} for ligne in sorted(exclues, key=lambda ligne: Normaliser_texte(ligne["nom"]))],
        "nbre_conso": nbre_conso,
        "nbre_memos": sum(len(element["memos"]) for element in lot),
        "nbre_supprimees": nbre_supprimees,
        "recalcul": changement.recalculer,
        "nbre_recalculees": nbre_conso - nbre_facturees if changement.recalculer else 0,
        "nbre_facturees": nbre_facturees,
        "erreurs": erreurs,
        "places": places,
        "activite": {"id": changement.activite.pk, "nom": changement.activite.nom},
        "destination": changement.destination.nom,
        "origines": sorted({element["nom_groupe"] for element in lot}),
        "date_application": Date_fr(changement.date),
        "date_cloture": Date_fr(changement.date_cloture),
        "lignes": [{"nom": element["nom"], "groupe": element["nom_groupe"], "nbre_conso": len(element["consos"])} for element in lot],
        "url_liste": reverse("inscriptions_activite_liste", kwargs={"activite": "A%d" % changement.activite.pk}),
        "duree": round(time.time() - debut_traitement, 1),
    }


# ---------------------------------------------- Annulation du dernier changement ----------------------------------------------

def Annuler_lot(request=None):
    lot = request.session.get(CLE_SESSION)
    if not lot or not lot.get("lignes"):
        raise Erreur("Aucun changement de groupe à annuler")
    activite = Get_activite(lot["activite"], request)
    date_application = Get_date(lot["date_application"], obligatoire=True)
    date_cloture = date_application - datetime.timedelta(days=1)
    lignes = lot["lignes"]

    anciennes = {i.pk: i for i in Inscription.objects.filter(pk__in=[ligne["ancienne"] for ligne in lignes], activite=activite)}
    nouvelles = {i.pk: i for i in Inscription.objects.filter(pk__in=[ligne["nouvelle"] for ligne in lignes], activite=activite)}

    # Contrôles : rien ne doit avoir été modifié depuis le changement de groupe
    bloques = []
    for ligne in lignes:
        ancienne, nouvelle = anciennes.get(ligne["ancienne"]), nouvelles.get(ligne["nouvelle"])
        if not ancienne or not nouvelle or ancienne.date_fin != date_cloture or nouvelle.groupe_id != lot["destination"] or nouvelle.date_debut != date_application:
            bloques.append(ligne["nom"])
            continue
        consos_actuelles = set(Consommation.objects.filter(inscription=nouvelle).values_list("pk", flat=True))
        facturees = set(Consommation.objects.filter(pk__in=ligne["consos"], prestation__facture__isnull=False).values_list("pk", flat=True)) if ligne["consos"] else set()
        memos_actuels = set(MemoJournee.objects.filter(inscription=nouvelle).values_list("pk", flat=True))
        if consos_actuelles != set(ligne["consos"]) or not facturees <= set(ligne["facturees"]) or not memos_actuels <= set(ligne["memos"]):
            bloques.append(ligne["nom"])
    if bloques:
        bloques = sorted(set(bloques))
        raise Erreur("Annulation impossible : des inscriptions, consommations ou factures ont été modifiées depuis pour %d individu(s) : %s%s" % (
            len(bloques), ", ".join(bloques[:10]), "..." if len(bloques) > 10 else ""))

    with transaction.atomic():
        actions = []
        for ligne in lignes:
            ancienne, nouvelle = anciennes[ligne["ancienne"]], nouvelles[ligne["nouvelle"]]
            for paquet in Par_paquets(ligne["consos"]):
                Consommation.objects.filter(pk__in=paquet).update(groupe_id=ligne["groupe_origine"], inscription=ancienne)
            MemoJournee.objects.filter(pk__in=ligne["memos"]).update(inscription=ancienne)
            ancienne.date_fin = Get_date(ligne["ancienne_date_fin"])
            ancienne.save(update_fields=["date_fin"])
            commun = {"utilisateur": request.user, "famille_id": ancienne.famille_id, "individu_id": ancienne.individu_id, "objet": "Inscription", "classe": "Inscription", "activite_id": activite.pk}
            actions.append(dict(commun, titre="Supprimer une inscription", idobjet=nouvelle.pk, detail="%s (annulation du changement de groupe - %s)" % (nouvelle, LIBELLE_FONCTION)))
            actions.append(dict(commun, titre="Modifier une inscription", idobjet=ancienne.pk, detail="Date de fin=%s (annulation du changement de groupe - %s)" % (
                Date_fr(ancienne.date_fin) or "aucune", LIBELLE_FONCTION)))
            try:
                nouvelle.delete()
            except ProtectedError:
                raise Erreur("Annulation impossible : l'inscription de %s est utilisée ailleurs" % ligne["nom"])
        utils_historique.Ajouter_plusieurs(actions)
    request.session.pop(CLE_SESSION, None)

    erreurs = []
    if lot.get("recalculer"):
        periodes = []
        for ligne in lignes:
            dates = list(Consommation.objects.filter(pk__in=ligne["consos"]).values_list("date", flat=True)) if ligne["consos"] else []
            if dates:
                periodes.append((anciennes[ligne["ancienne"]], min(dates), max(dates), ligne["nom"]))
        erreurs = Recalculer_lot(request, periodes)

    return {"nbre": len(lignes), "nbre_conso": sum(len(ligne["consos"]) for ligne in lignes), "erreurs": erreurs}
