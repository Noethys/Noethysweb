# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Réservations à payer (activités dont le type de validation est « À réception du règlement »).

Les réservations saisies par les familles sur le portail sont enregistrées à l'état « apayer » avec une échéance (date).
Elles génèrent leurs prestations comme des réservations et bloquent les places.
- Confirmer() : passe en « reservation » les consommations dont la prestation est soldée, quel que soit le mode de règlement.
  Appelée après l'enregistrement d'un règlement, d'un paiement en ligne, d'une ventilation et chaque nuit.
- Expirer() : supprime (ou place en liste d'attente) les consommations non réglées dont l'échéance est dépassée.
- Traitement_nuit() : ventilation automatique, confirmation, expiration et rappels (lancé par la tâche planifiée Vider_rep_temp).
"""

import logging, datetime, decimal, json
logger = logging.getLogger(__name__)
from django.db import transaction
from django.db.models import Q, Sum
from core.models import Consommation, Activite, Famille, Individu, Ventilation, Reglement, Mandat, Paiement, ModeleEmail, Mail, Destinataire
from core.utils import utils_dates, utils_texte, utils_historique

ETAT = "apayer"

# Heure à partir de laquelle les consommations d'une journée peuvent commencer :
# un traitement quotidien lancé à partir de cette heure arrive trop tard pour les consommations du jour.
HEURE_DEBUT_ACTIVITES = 7
DELAI_PAIEMENT_EN_COURS = datetime.timedelta(hours=1)


def Is_confirmation_directe(activite=None, famille=None):
    """ Les familles en prélèvement automatique (mandat SEPA actif) peuvent être confirmées directement """
    return bool(activite.paiement_confirmer_prelevement and famille and Mandat.objects.filter(famille=famille, actif=True).exists())


def Get_heure_traitement():
    """ Heure de lancement du traitement quotidien, lue dans la tâche planifiée Vider_rep_temp (settings.CRONJOBS).
    Renvoie 0 (juste après minuit) si la tâche n'est pas trouvée ou si son heure n'est pas fixe. """
    from django.conf import settings
    for tache in getattr(settings, "CRONJOBS", []) or []:
        try:
            if str(tache[1]).endswith("Vider_rep_temp"):
                return int(str(tache[0]).split()[1])
        except (IndexError, ValueError, TypeError):
            pass
    return 0


def Get_date_limite(date_conso=None, heure_traitement=None):
    """ Dernière échéance possible pour une consommation : les réservations non réglées sont traitées au premier
    traitement quotidien qui suit la fin du jour de l'échéance. Ce traitement doit avoir lieu avant le début de la consommation :
    - traitement avant HEURE_DEBUT_ACTIVITES (ex : 00h10) : échéance au plus tard la veille de la consommation ;
    - traitement après (ex : 23h25) : échéance au plus tard l'avant-veille (le traitement de la veille au soir supprime). """
    heure_traitement = Get_heure_traitement() if heure_traitement is None else heure_traitement
    return date_conso - datetime.timedelta(days=1 if heure_traitement < HEURE_DEBUT_ACTIVITES else 2)


def Calculer_echeance(activite=None, dates=[], aujourdhui=None):
    """ Échéance de règlement d'un lot de réservations saisies ensemble (dernier jour inclus) :
    aujourd'hui + délai, plafonnée selon la première consommation et l'heure du traitement quotidien, jamais avant aujourd'hui """
    aujourdhui = aujourdhui or datetime.date.today()
    echeance = aujourdhui + datetime.timedelta(days=activite.paiement_delai or 0)
    if dates:
        echeance = min(echeance, Get_date_limite(min(dates)))
    return max(echeance, aujourdhui)


def Get_soldes_prestations(idprestations=[]):
    """ Renvoie {IDprestation: solde restant dû} """
    from core.models import Prestation
    idprestations = [idprestation for idprestation in set(idprestations) if idprestation]
    if not idprestations:
        return {}
    ventile = {ligne["prestation"]: ligne["total"] for ligne in Ventilation.objects.filter(prestation__in=idprestations).values("prestation").annotate(total=Sum("montant"))}
    return {prestation.pk: prestation.montant - ventile.get(prestation.pk, decimal.Decimal(0)) for prestation in Prestation.objects.filter(pk__in=idprestations)}


# --------------------------------------------- Confirmation --------------------------------------------------

def Confirmer(idfamilles=None):
    """ Passe en réservation les consommations à payer dont la prestation est soldée (ou gratuite, ou déjà facturée).
    idfamilles : liste d'IDfamille (None = toutes les familles). Renvoie le nombre de consommations confirmées. """
    conditions = Q(etat=ETAT)
    if idfamilles is not None:
        conditions &= Q(inscription__famille_id__in=list(idfamilles))
    consos = list(Consommation.objects.filter(conditions).values("pk", "prestation_id", "prestation__facture_id", "individu_id", "activite_id", "inscription__famille_id"))
    if not consos:
        return 0

    soldes = Get_soldes_prestations([conso["prestation_id"] for conso in consos])
    a_confirmer = [conso for conso in consos if not conso["prestation_id"] or conso["prestation__facture_id"] or soldes.get(conso["prestation_id"], decimal.Decimal(0)) <= 0]
    if not a_confirmer:
        return 0

    with transaction.atomic():
        ids = list(Consommation.objects.select_for_update().filter(pk__in=[conso["pk"] for conso in a_confirmer], etat=ETAT).values_list("pk", flat=True))
        nbre = Consommation.objects.filter(pk__in=ids).update(etat="reservation", expiration=None)

    # Historique : une ligne par individu et activité
    groupes = {}
    for conso in a_confirmer:
        if conso["pk"] in ids:
            cle = (conso["inscription__famille_id"], conso["individu_id"], conso["activite_id"])
            groupes[cle] = groupes.get(cle, 0) + 1
    utils_historique.Ajouter_plusieurs([{"titre": "Confirmation de réservations réglées", "detail": "%d réservation%s confirmée%s après règlement" % (nbre_conso, "s" if nbre_conso > 1 else "", "s" if nbre_conso > 1 else ""),
                                          "famille_id": idfamille, "individu_id": idindividu, "activite_id": idactivite, "objet": "Consommation", "classe": "Consommation"}
                                         for (idfamille, idindividu, idactivite), nbre_conso in groupes.items()])
    logger.debug("Réservations à payer : %d consommation(s) confirmée(s)." % nbre)
    return nbre


# --------------------------------------------- Données -------------------------------------------------------

def Get_texte_detail(consos=[]):
    """ Détail HTML des réservations (par individu puis par date) pour les emails """
    dict_detail = {}
    for conso in consos:
        nom_individu = conso.individu.prenom if conso.individu else ""
        nom_unite = conso.evenement.nom if conso.evenement_id else conso.unite.nom
        dict_detail.setdefault(nom_individu, {}).setdefault(conso.date, [])
        if nom_unite not in dict_detail[nom_individu][conso.date]:
            dict_detail[nom_individu][conso.date].append(nom_unite)
    texte = ""
    for nom_individu, dict_dates in sorted(dict_detail.items()):
        texte += "<b>%s</b> :<br>" % nom_individu
        for date, unites in sorted(dict_dates.items()):
            texte += " - %s : %s<br>" % (utils_dates.DateComplete(date), ", ".join(unites))
    return texte


def Get_texte_modes(activite=None):
    """ Modes de règlement acceptés + texte complémentaire """
    texte = ", ".join([mode.label for mode in activite.paiement_modes.all().order_by("label")])
    if activite.paiement_texte:
        texte = "%s. %s" % (texte, activite.paiement_texte) if texte else activite.paiement_texte
    return texte


def Get_groupes(conditions=Q()):
    """ Regroupe les consommations à payer par famille et activité.
    Renvoie une liste de dict : famille, activite, consos, nbre_conso, montant, echeance, individus """
    consos = list(Consommation.objects.select_related("individu", "unite", "evenement", "activite", "inscription__famille").filter(Q(etat=ETAT) & conditions).order_by("date"))
    soldes = Get_soldes_prestations([conso.prestation_id for conso in consos])
    groupes = {}
    for conso in consos:
        cle = (conso.inscription.famille_id, conso.activite_id)
        if cle not in groupes:
            groupes[cle] = {"famille": conso.inscription.famille, "activite": conso.activite, "consos": [], "prestations": set(), "echeance": None, "individus": []}
        groupe = groupes[cle]
        groupe["consos"].append(conso)
        if conso.prestation_id:
            groupe["prestations"].add(conso.prestation_id)
        if conso.expiration and (not groupe["echeance"] or conso.expiration < groupe["echeance"]):
            groupe["echeance"] = conso.expiration
        if conso.individu and conso.individu.prenom not in groupe["individus"]:
            groupe["individus"].append(conso.individu.prenom)
    for groupe in groupes.values():
        groupe["nbre_conso"] = len(groupe["consos"])
        groupe["montant"] = sum([max(soldes.get(idprestation, decimal.Decimal(0)), decimal.Decimal(0)) for idprestation in groupe["prestations"]], decimal.Decimal(0))
    return sorted(groupes.values(), key=lambda groupe: (groupe["echeance"] or datetime.date.max, groupe["famille"].nom or ""))


def Get_infos_famille(famille=None, activite=None):
    """ Données du bandeau du portail famille. Renvoie None si aucune réservation à payer. """
    conditions = Q(inscription__famille=famille) & ~Q(individu__in=famille.individus_masques.all())
    if activite:
        conditions &= Q(activite=activite)
    groupes = Get_groupes(conditions)
    if not groupes:
        return None
    activites = {groupe["activite"].pk: groupe["activite"] for groupe in groupes}
    modes, textes = [], []
    for activite_temp in activites.values():
        for mode in activite_temp.paiement_modes.all().order_by("label"):
            if mode.label not in modes:
                modes.append(mode.label)
        if activite_temp.paiement_texte and activite_temp.paiement_texte not in textes:
            textes.append(activite_temp.paiement_texte)
    echeances = [groupe["echeance"] for groupe in groupes if groupe["echeance"]]
    return {
        "nbre": sum([groupe["nbre_conso"] for groupe in groupes]),
        "montant": sum([groupe["montant"] for groupe in groupes], decimal.Decimal(0)),
        "echeance": min(echeances) if echeances else None,
        "modes": modes,
        "textes": textes,
        "attente": all([activite_temp.paiement_action == "ATTENTE" for activite_temp in activites.values()]),
    }


def Get_credit_famille(idfamille=None):
    """ Montant des règlements de la famille non encore ventilés """
    total_reglements = Reglement.objects.filter(famille_id=idfamille).aggregate(total=Sum("montant"))["total"] or decimal.Decimal(0)
    total_ventile = Ventilation.objects.filter(famille_id=idfamille).aggregate(total=Sum("montant"))["total"] or decimal.Decimal(0)
    return max(total_reglements - total_ventile, decimal.Decimal(0))


# --------------------------------------------- Emails --------------------------------------------------------

def Envoyer_mail(categorie="", groupes=[], valeurs_communes={}, request=None, idmodele=None):
    """ Envoie un email (modèle sélectionné ou modèle par défaut de la catégorie) à chaque famille des groupes. Renvoie le nombre de destinataires. """
    modele_email = None
    if idmodele:
        modele_email = ModeleEmail.objects.filter(pk=idmodele, categorie=categorie).first()
    modele_email = modele_email or ModeleEmail.objects.filter(categorie=categorie, defaut=True).first() or ModeleEmail.objects.filter(categorie=categorie).first()
    if not modele_email:
        logger.error("Réservations à payer : aucun modèle d'email de catégorie '%s'." % categorie)
        return 0

    # Un email par adresse d'expédition
    dict_adresses = {}
    for groupe in groupes:
        adresse_exp = groupe["activite"].reattribution_adresse_exp
        if not adresse_exp or not adresse_exp.actif:
            logger.error("Réservations à payer : aucune adresse d'expédition active pour l'activité '%s'." % groupe["activite"].nom)
            continue
        if not groupe["famille"].mail:
            continue
        dict_adresses.setdefault(adresse_exp, []).append(groupe)

    from outils.utils import utils_email
    nbre = 0
    for adresse_exp, groupes_adresse in dict_adresses.items():
        mail = Mail.objects.create(categorie=categorie, objet=modele_email.objet or "", html=modele_email.html or "", adresse_exp=adresse_exp,
                                   selection="NON_ENVOYE", utilisateur=request.user if request else None)
        for groupe in groupes_adresse:
            valeurs = {
                "{DETAIL_RESERVATIONS}": Get_texte_detail(groupe["consos"]),
                "{MONTANT}": utils_texte.Formate_montant(groupe["montant"]),
                "{DATE_ECHEANCE}": utils_dates.DateComplete(groupe["echeance"]).lower() if groupe.get("echeance") else "",
                "{MODES_REGLEMENT}": Get_texte_modes(groupe["activite"]),
                "{ACTIVITE_NOM}": groupe["activite"].nom,
            }
            valeurs.update(valeurs_communes)
            destinataire = Destinataire.objects.create(categorie="famille", famille=groupe["famille"], adresse=groupe["famille"].mail, valeurs=json.dumps(valeurs))
            mail.destinataires.add(destinataire)
            nbre += 1
        utils_email.Envoyer_model_mail(idmail=mail.pk, request=request)
    return nbre


def Envoyer_rappels(conditions=Q(), request=None, idmodele=None):
    """ Envoie un email de rappel aux familles concernées. Renvoie le nombre d'emails envoyés. """
    groupes = Get_groupes(conditions)
    return Envoyer_mail(categorie="portail_reservations_a_payer_rappel", groupes=groupes, request=request, idmodele=idmodele) if groupes else 0


# --------------------------------------------- Prolongation --------------------------------------------------

def Prolonger(idfamille=None, idactivite=None, nbre_jours=1, notifier=False, request=None, idmodele=None):
    """ Prolonge l'échéance des réservations à payer d'une famille sur une activité.
    Chaque consommation reste plafonnée à sa veille (et jamais avant aujourd'hui). Renvoie la nouvelle échéance. """
    aujourdhui = datetime.date.today()
    with transaction.atomic():
        consos = list(Consommation.objects.select_for_update().filter(etat=ETAT, inscription__famille_id=idfamille, activite_id=idactivite))
        if not consos:
            return None
        echeance_actuelle = min([conso.expiration for conso in consos if conso.expiration] or [aujourdhui])
        nouvelle_base = max(echeance_actuelle, aujourdhui) + datetime.timedelta(days=nbre_jours)
        heure_traitement = Get_heure_traitement()
        for conso in consos:
            conso.expiration = max(min(nouvelle_base, Get_date_limite(conso.date, heure_traitement)), aujourdhui)
        Consommation.objects.bulk_update(consos, ["expiration"])
    nouvelle_echeance = min([conso.expiration for conso in consos])

    utils_historique.Ajouter(titre="Prolongation de l'échéance de règlement", detail="Réservations à payer : échéance reportée au %s" % utils_dates.ConvertDateToFR(nouvelle_echeance),
                             utilisateur=request.user if request else None, famille=idfamille, activite=idactivite, objet="Consommation", classe="Consommation")
    if notifier:
        Envoyer_mail(categorie="portail_reservations_a_payer_prolongation", groupes=Get_groupes(Q(inscription__famille_id=idfamille, activite_id=idactivite)), request=request, idmodele=idmodele)
    return nouvelle_echeance


# --------------------------------------------- Expiration ----------------------------------------------------

def Get_familles_paiement_en_cours():
    """ Familles ayant un paiement en ligne commencé récemment et pas encore abouti (retour du prestataire attendu) """
    return set(Paiement.objects.filter(horodatage__gte=datetime.datetime.now() - DELAI_PAIEMENT_EN_COURS, reglements__isnull=True).values_list("famille_id", flat=True))


def Expirer(idfamilles=None, request=None, aujourdhui=None, anticiper=False):
    """ Traite les consommations à payer dont l'échéance est dépassée (échéance < aujourdhui), par suppression ou liste d'attente selon l'activité.
    anticiper=True (traitement quotidien lancé après HEURE_DEBUT_ACTIVITES) : traite aussi les consommations de demain dont l'échéance est
    aujourd'hui (réservations de dernière minute), car le prochain traitement arriverait après le début de la consommation.
    Renvoie le nombre de consommations traitées. """
    from consommations.utils.utils_grille_virtuelle import Grille_virtuelle
    aujourdhui = aujourdhui or datetime.date.today()
    conditions = Q(etat=ETAT, expiration__lt=aujourdhui)
    if anticiper:
        conditions |= Q(etat=ETAT, expiration=aujourdhui, date__lte=aujourdhui + datetime.timedelta(days=1))
    if idfamilles is not None:
        conditions &= Q(inscription__famille_id__in=list(idfamilles))
    familles_exclues = Get_familles_paiement_en_cours()
    consos = list(Consommation.objects.select_related("individu", "unite", "evenement", "activite", "activite__reattribution_adresse_exp", "inscription__famille")
                  .filter(conditions).exclude(inscription__famille_id__in=familles_exclues).order_by("date"))
    if not consos:
        return 0

    # Regroupement par famille, individu et activité (une grille virtuelle par groupe)
    dict_grilles = {}
    for conso in consos:
        dict_grilles.setdefault((conso.inscription.famille_id, conso.individu_id, conso.activite_id), []).append(conso)

    nbre_total = 0
    dict_mails = {}
    for (idfamille, idindividu, idactivite), consos_groupe in dict_grilles.items():
        activite = consos_groupe[0].activite
        try:
            with transaction.atomic():
                # Verrou : la confirmation d'un règlement peut arriver en même temps
                ids = set(Consommation.objects.select_for_update().filter(pk__in=[conso.pk for conso in consos_groupe], etat=ETAT, expiration__lte=aujourdhui).values_list("pk", flat=True))
                consos_groupe = [conso for conso in consos_groupe if conso.pk in ids]
                if not consos_groupe:
                    continue
                grille = Grille_virtuelle(request=request, idfamille=idfamille, idindividu=idindividu, idactivite=idactivite,
                                          date_min=min([conso.date for conso in consos_groupe]), date_max=max([conso.date for conso in consos_groupe]))
                for conso in consos_groupe:
                    if activite.paiement_action == "ATTENTE":
                        grille.Modifier(criteres={"pk": conso.pk}, modifications={"etat": "attente", "expiration": None})
                    else:
                        grille.Supprimer(criteres={"pk": conso.pk})
                grille.Enregistrer()
        except Exception as err:
            logger.exception("Réservations à payer : erreur pendant l'expiration (famille ID%d, activité ID%d) : %s" % (idfamille, idactivite, err))
            continue

        nbre_total += len(consos_groupe)
        utils_historique.Ajouter(titre="Réservations non réglées", detail="%d réservation%s %s à l'échéance" % (len(consos_groupe), "s" if len(consos_groupe) > 1 else "",
                                 "placée(s) en liste d'attente" if activite.paiement_action == "ATTENTE" else "supprimée(s)"),
                                 utilisateur=request.user if request else None, famille=idfamille, individu=idindividu, activite=idactivite, objet="Consommation", classe="Consommation")
        cle = (idfamille, idactivite)
        if cle not in dict_mails:
            dict_mails[cle] = {"famille": consos_groupe[0].inscription.famille, "activite": activite, "consos": [], "montant": decimal.Decimal(0), "echeance": None}
        dict_mails[cle]["consos"].extend(consos_groupe)

    # Information des familles
    for traitement in ("SUPPRIMER", "ATTENTE"):
        groupes = [groupe for groupe in dict_mails.values() if groupe["activite"].paiement_action == traitement]
        if groupes:
            Envoyer_mail(categorie="portail_reservations_a_payer_annulation", groupes=groupes, request=request,
                         valeurs_communes={"{TRAITEMENT}": "placées en liste d'attente" if traitement == "ATTENTE" else "annulées"})

    logger.debug("Réservations à payer : %d consommation(s) expirée(s)." % nbre_total)
    return nbre_total


# --------------------------------------------- Tâche planifiée -----------------------------------------------

def Traitement_nuit():
    """ Traitement quotidien, lancé par la tâche planifiée Vider_rep_temp (à n'importe quelle heure selon les installations) :
    - expiration : réservations dont l'échéance (dernier jour inclus) est passée, plus les réservations de dernière minute
      si le prochain traitement arriverait après le début de la consommation ;
    - rappel : traitement du matin (avant midi) = échéance du jour, traitement de l'après-midi ou du soir = échéance du lendemain. """
    from reglements.utils import utils_ventilation
    idfamilles = set(Consommation.objects.filter(etat=ETAT).values_list("inscription__famille_id", flat=True))
    if not idfamilles:
        return
    maintenant = datetime.datetime.now()
    aujourdhui = maintenant.date()

    # 1. Ventilation automatique des règlements saisis mais non ventilés
    anomalies = utils_ventilation.GetAnomaliesVentilation()
    for idfamille in idfamilles:
        if idfamille in anomalies:
            try:
                utils_ventilation.Ventilation_auto(IDfamille=idfamille)
            except Exception as err:
                logger.exception("Réservations à payer : erreur de ventilation automatique (famille ID%d) : %s" % (idfamille, err))

    # 2. Confirmation des réservations réglées
    Confirmer(idfamilles=idfamilles)

    # 3. Expiration des réservations non réglées à l'échéance
    Expirer(idfamilles=idfamilles, aujourdhui=aujourdhui, anticiper=maintenant.hour >= HEURE_DEBUT_ACTIVITES)

    # 4. Rappel avant l'échéance (le jour même si le traitement a lieu le matin, la veille s'il a lieu l'après-midi ou le soir)
    date_rappel = aujourdhui if maintenant.hour < 12 else aujourdhui + datetime.timedelta(days=1)
    idfamilles_echeance = set(Consommation.objects.filter(etat=ETAT, expiration=date_rappel, activite__paiement_rappel=True).values_list("inscription__famille_id", flat=True))
    if idfamilles_echeance:
        Envoyer_rappels(conditions=Q(inscription__famille_id__in=idfamilles_echeance, activite__paiement_rappel=True))
