# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Pages "Liste des inscriptions" et "Liste des inscriptions à une activité" : effectifs, file d'attente, soldes et actions sur les inscriptions """

import datetime, decimal, json, logging
logger = logging.getLogger(__name__)
from django.db import transaction
from django.db.models import Q, F, Count, Sum
from core.data import data_civilites
from core.models import Inscription, Groupe, Prestation, Ventilation, Mail, Destinataire, Rattachement
from core.utils import utils_historique, utils_structures

# Statuts proposés dans le cadre Paramètres : code utilisé dans l'URL, libellé, icône, infobulle
STATUTS = [
    ("toutes", "Toutes", "fa-users", "Toutes les inscriptions"),
    ("encours", "En cours", "fa-check-circle-o", "Inscriptions validées et non terminées"),
    ("attente", "En attente", "fa-hourglass-2", "Inscriptions en attente"),
    ("refus", "Refusées", "fa-times-circle", "Inscriptions refusées"),
    ("terminees", "Terminées", "fa-sign-out", "Inscriptions validées dont la date de fin est passée"),
]
LIBELLES_STATUTS = {"ok": "validée", "attente": "en attente", "refus": "refusée"}

# Téléphones des responsables, par ordre de préférence
TYPES_TEL = {"portable": ("Téléphone portable", "fa-mobile"), "domicile": ("Téléphone du domicile", "fa-home"), "travail": ("Téléphone professionnel", "fa-briefcase")}


class Erreur(Exception):
    pass


# ---------------------------------------------- Effectifs ----------------------------------------------

def Get_conditions_statuts():
    """ Conditions des statuts. Une inscription est terminée si sa date de fin est passée. Pour une activité elle-même
    terminée, la référence est la fin de l'activité : les individus inscrits jusqu'au bout restent comptés. """
    terminee = Q(date_fin__isnull=False, date_fin__lt=datetime.date.today()) & (Q(activite__date_fin__isnull=True) | Q(date_fin__lt=F("activite__date_fin")))
    return {
        "encours": Q(statut="ok") & (Q(date_fin__isnull=True) | Q(date_fin__gte=datetime.date.today()) | Q(date_fin__gte=F("activite__date_fin"))),
        "attente": Q(statut="attente"),
        "refus": Q(statut="refus"),
        "terminees": Q(statut="ok") & terminee,
    }


def Is_terminee(inscription=None):
    """ Même règle que Get_conditions_statuts, pour une inscription validée """
    if inscription.statut != "ok" or not inscription.date_fin or inscription.date_fin >= datetime.date.today():
        return False
    return not inscription.activite.date_fin or inscription.date_fin < inscription.activite.date_fin


def Get_effectifs(activites=[]):
    """ Retourne {(idactivite, idgroupe): {"encours": 0, "attente": 0, "refus": 0, "terminees": 0}} """
    compteurs = {code: Count("pk", filter=condition) for code, condition in Get_conditions_statuts().items()}
    return {(ligne["activite_id"], ligne["groupe_id"]): {code: ligne[code] for code in compteurs}
            for ligne in Inscription.objects.filter(activite__in=activites).values("activite_id", "groupe_id").annotate(**compteurs)}


def Additionner(effectifs=[]):
    total = {"encours": 0, "attente": 0, "refus": 0, "terminees": 0}
    for effectif in effectifs:
        for code in total:
            total[code] += effectif[code]
    total["toutes"] = sum(total.values())
    return total


def Get_jauge(effectif={}, maxi=None):
    """ Complète un effectif avec les places disponibles et l'affichage de la jauge """
    jauge = dict(effectif, max=maxi or None, places=None, taux=0, couleur="", texte="Places illimitées")
    if maxi:
        jauge["places"] = maxi - effectif["encours"]
        jauge["taux"] = min(100, round(effectif["encours"] * 100 / maxi))
        if jauge["places"] > 0:
            jauge["texte"] = "%d place%s" % (jauge["places"], "s" if jauge["places"] > 1 else "")
            jauge["couleur"] = "presque" if effectif["encours"] >= maxi * 0.9 else ""
        elif jauge["places"] == 0:
            jauge["texte"], jauge["couleur"] = "Complet", "presque"
        else:
            jauge["texte"], jauge["couleur"] = "Dépassement : %d" % -jauge["places"], "depassement"
    return jauge


def Get_file_attente(activites=[]):
    """ File d'attente des activités : {idinscription: (rang dans le groupe, place disponible)}. Les places restantes du groupe et de
    l'activité sont attribuées dans l'ordre d'enregistrement des demandes. """
    activites = {activite.pk: activite for activite in activites}
    effectifs = Get_effectifs(list(activites))
    places = {}
    for groupe in Groupe.objects.filter(activite__in=list(activites)):
        occupees = effectifs.get((groupe.activite_id, groupe.pk), {}).get("encours", 0)
        places[("groupe", groupe.pk)] = groupe.nbre_inscrits_max - occupees if groupe.nbre_inscrits_max else None
    for activite in activites.values():
        occupees = sum(effectif["encours"] for cle, effectif in effectifs.items() if cle[0] == activite.pk)
        places[("activite", activite.pk)] = activite.nbre_inscrits_max - occupees if activite.nbre_inscrits_max else None
    rangs, resultats = {}, {}
    for idinscription, idactivite, idgroupe in Inscription.objects.filter(activite__in=list(activites), statut="attente").order_by("pk").values_list("pk", "activite_id", "groupe_id"):
        rangs[idgroupe] = rangs.get(idgroupe, 0) + 1
        cles = [("groupe", idgroupe), ("activite", idactivite)]
        disponible = all(places.get(cle) is None or places[cle] > 0 for cle in cles)
        if disponible:
            for cle in cles:
                if places.get(cle) is not None:
                    places[cle] -= 1
        resultats[idinscription] = (rangs[idgroupe], disponible)
    return resultats


def Get_max_activite(activite=None, groupes=[]):
    """ Nombre maximal d'inscrits de l'activité ou, à défaut, somme des groupes s'ils sont tous limités """
    if activite.nbre_inscrits_max:
        return activite.nbre_inscrits_max
    if groupes and all(groupe.nbre_inscrits_max for groupe in groupes):
        return sum(groupe.nbre_inscrits_max for groupe in groupes)
    return None


def Get_resume_activites(activites=[]):
    """ Cartes de la page de choix de l'activité """
    effectifs, groupes = {}, {}
    for (idactivite, idgroupe), effectif in Get_effectifs(activites).items():
        effectifs.setdefault(idactivite, []).append(effectif)
    for groupe in Groupe.objects.filter(activite__in=activites):
        groupes.setdefault(groupe.activite_id, []).append(groupe)
    return [{"activite": activite, "jauge": Get_jauge(Additionner(effectifs.get(activite.pk, [])), Get_max_activite(activite, groupes.get(activite.pk, [])))}
            for activite in activites]


def Get_soldes(idactivite=None):
    """ Total des prestations et solde de l'activité : {(idfamille, idindividu): {"total": x, "solde": x}} """
    centimes, zero = decimal.Decimal("0.01"), decimal.Decimal(0)
    regle = {(ligne["prestation__famille_id"], ligne["prestation__individu_id"]): ligne["total"] or zero for ligne in
             Ventilation.objects.filter(prestation__activite_id=idactivite).values("prestation__famille_id", "prestation__individu_id").annotate(total=Sum("montant"))}
    resultats = {}
    for ligne in Prestation.objects.filter(activite_id=idactivite).values("famille_id", "individu_id").annotate(total=Sum("montant")):
        cle, total = (ligne["famille_id"], ligne["individu_id"]), ligne["total"] or zero
        resultats[cle] = {"total": total.quantize(centimes), "solde": (regle.get(cle, zero) - total).quantize(centimes)}
    return resultats


def Get_responsables(familles=[]):
    """ Responsables des enfants des familles : {(idfamille, idenfant): [(individu, numéro, type de téléphone)]}.
    Le numéro est le portable ou, à défaut, le téléphone du domicile puis le téléphone professionnel. """
    parents, enfants = {}, []
    rattachements = Rattachement.objects.filter(categorie__in=(1, 2), famille__in=familles)
    for idfamille, idindividu in rattachements.filter(categorie=2).values_list("famille_id", "individu_id"):
        enfants.append((idfamille, idindividu))
    for rattachement in rattachements.filter(categorie=1, individu__isnull=False).select_related("individu").only(
            "famille_id", "individu_id", "individu__prenom", "individu__mail", "individu__tel_mobile", "individu__tel_domicile", "individu__travail_tel").order_by("pk"):
        individu = rattachement.individu
        numeros = [((valeur or "").strip().rstrip("."), type_tel) for valeur, type_tel in ((individu.tel_mobile, "portable"), (individu.tel_domicile, "domicile"), (individu.travail_tel, "travail"))]
        numero, type_tel = next(((numero, type_tel) for numero, type_tel in numeros if numero), ("", None))
        parents.setdefault(rattachement.famille_id, []).append((individu, numero, type_tel))
    return {cle: parents.get(cle[0], []) for cle in enfants}


def Get_synthese(activite=None, idgroupe=None):
    """ Garçons, filles et soldes à régler (de l'activité ou du groupe) """
    inscriptions = Inscription.objects.filter(activite=activite)
    if idgroupe:
        inscriptions = inscriptions.filter(groupe_id=idgroupe)
    sexes = {civilite["id"]: civilite["sexe"] for categorie, civilites in data_civilites.LISTE_CIVILITES for civilite in civilites}
    synthese = {"M": 0, "F": 0}
    for ligne in inscriptions.filter(Get_conditions_statuts()["encours"]).values("individu__civilite").annotate(nbre=Count("individu", distinct=True)):
        sexe = sexes.get(ligne["individu__civilite"])
        if sexe:
            synthese[sexe] += ligne["nbre"]
    soldes = Get_soldes(activite.pk)
    synthese["nbre_soldes"] = len([1 for cle in set(inscriptions.values_list("famille_id", "individu_id")) if cle in soldes and soldes[cle]["solde"] < 0])
    return synthese


# ---------------------------------------------- Actions sur les inscriptions cochées ----------------------------------------------

def Get_inscriptions_cochees(request=None):
    try:
        listepk = [int(pk) for pk in json.loads(request.POST.get("inscriptions") or "[]")]
    except (ValueError, TypeError):
        raise Erreur("La liste des inscriptions n'est pas valide")
    if not listepk:
        raise Erreur("Cochez au moins une inscription dans la liste")
    utils_structures.Verifier(request, Inscription, listepk, "activite__structure")
    inscriptions = list(Inscription.objects.select_related("individu", "famille", "activite", "groupe").filter(pk__in=listepk).order_by("individu__nom", "individu__prenom"))
    if len(inscriptions) != len(set(listepk)):
        raise Erreur("Une des inscriptions cochées n'existe plus. Actualisez la liste.")
    return inscriptions


def Get_depassements(inscriptions=[]):
    """ Groupes et activités dont la capacité serait dépassée si ces inscriptions étaient validées """
    ajouts = {}
    for inscription in inscriptions:
        # Une inscription déjà terminée n'occupe pas de place
        if not inscription.date_fin or inscription.date_fin >= datetime.date.today():
            for objet in (inscription.groupe, inscription.activite):
                ajouts.setdefault(objet, 0)
                ajouts[objet] += 1
    effectifs = Get_effectifs({inscription.activite for inscription in inscriptions})
    depassements = []
    for objet, nbre in ajouts.items():
        position = 1 if isinstance(objet, Groupe) else 0
        apres = nbre + sum(effectif["encours"] for cle, effectif in effectifs.items() if cle[position] == objet.pk)
        if objet.nbre_inscrits_max and apres > objet.nbre_inscrits_max:
            depassements.append("%s : %d inscrits pour %d places" % (objet.nom, apres, objet.nbre_inscrits_max))
    return depassements


def Changer_statut(request=None):
    """ Change le statut des inscriptions cochées. Comme dans la fiche individuelle, la validation applique les forfaits datés automatiques. """
    statut = request.POST.get("statut")
    if statut not in LIBELLES_STATUTS:
        raise Erreur("Sélectionnez le nouveau statut")
    inscriptions = [inscription for inscription in Get_inscriptions_cochees(request) if inscription.statut != statut]
    if not inscriptions:
        raise Erreur("Les inscriptions cochées ont déjà ce statut")

    # Confirmation si la capacité est dépassée
    if statut == "ok" and request.POST.get("confirmation") != "1":
        depassements = Get_depassements(inscriptions)
        if depassements:
            return {"confirmation": "Le nombre maximal d'inscrits sera dépassé.", "details": depassements}

    with transaction.atomic():
        actions = []
        for inscription in inscriptions:
            ancien = LIBELLES_STATUTS.get(inscription.statut, inscription.statut)
            inscription.statut = statut
            inscription.save(update_fields=["statut"])
            actions.append({"titre": "Modifier une inscription", "utilisateur": request.user, "famille_id": inscription.famille_id, "individu_id": inscription.individu_id,
                            "objet": "Inscription", "idobjet": inscription.pk, "classe": "Inscription", "activite_id": inscription.activite_id,
                            "detail": "Activité=%s, Groupe=%s, Statut=%s (auparavant %s)" % (inscription.activite.nom, inscription.groupe.nom, LIBELLES_STATUTS[statut], ancien)})
        utils_historique.Ajouter_plusieurs(actions)

    # Application des forfaits datés
    a_choisir, erreurs = [], []
    if statut == "ok":
        from individus.utils import utils_forfaits
        for inscription in inscriptions:
            nom = inscription.individu.Get_nom()
            try:
                forfaits = utils_forfaits.Forfaits(request=request, famille=inscription.famille_id, activites=[inscription.activite_id], individus=[inscription.individu_id])
                forfaits.Applique_forfait(mode_inscription=True, selection_activite=inscription.activite_id)
                if forfaits.montants_a_choisir:
                    a_choisir.append(nom)
            except Exception:
                logger.exception("Changement de statut : erreur pendant l'application du forfait")
                erreurs.append(nom)
    return {"nbre": len(inscriptions), "libelle": LIBELLES_STATUTS[statut], "a_choisir": a_choisir, "erreurs": erreurs}


def Creer_mail(request=None):
    """ Crée un brouillon de mail destiné aux familles des inscriptions cochées """
    familles = {inscription.famille_id: inscription.famille for inscription in Get_inscriptions_cochees(request)}.values()
    destinataires = [famille for famille in familles if famille.mail and not famille.email_blocage]
    sans_mail = sorted(famille.nom or "" for famille in familles if not famille.mail)
    bloquees = sorted(famille.nom or "" for famille in familles if famille.mail and famille.email_blocage)
    if not destinataires:
        raise Erreur("Aucune des familles cochées ne peut recevoir d'email (adresse manquante ou refus des emails groupés)")
    with transaction.atomic():
        mail = Mail.objects.create(categorie="saisie_libre", objet="", html="", adresse_exp=request.user.Get_adresse_exp_defaut(), selection="NON_ENVOYE", utilisateur=request.user)
        for famille in destinataires:
            mail.destinataires.add(Destinataire.objects.create(categorie="famille", famille=famille, adresse=famille.mail))
    return mail, sans_mail, bloquees
