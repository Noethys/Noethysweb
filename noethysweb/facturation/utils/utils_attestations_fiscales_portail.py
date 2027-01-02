# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2027 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Publication des attestations fiscales sur le portail famille.
Une attestation n'est visible par la famille que si elle a été publiée par un utilisateur et si le téléchargement
des attestations fiscales est autorisé dans les paramètres du portail. """

import datetime, json
from django.db import transaction
from django.db.models import Count, Q
from django.utils.html import format_html
from core.models import AttestationFiscale, Famille, ModeleImpression
from core.utils import utils_historique, utils_portail


def Get_modele_impression(parametres_portail=None):
    """ Renvoie le modèle d'impression sélectionné dans les paramètres du portail, s'il existe toujours """
    parametres_portail = parametres_portail or utils_portail.Get_dict_parametres()
    idmodele = str(parametres_portail.get("facturation_modele_impression_attestation_fiscale") or "")
    if not idmodele.isdecimal():
        return None
    return ModeleImpression.objects.select_related("modele_document").filter(pk=int(idmodele), categorie="attestation_fiscale", modele_document__isnull=False).first()


def Get_blocage(parametres_portail=None):
    """ Renvoie la raison pour laquelle les familles ne peuvent pas accéder aux attestations, ou None si tout est prêt """
    parametres_portail = parametres_portail or utils_portail.Get_dict_parametres()
    if not parametres_portail.get("facturation_autoriser_telechargement_attestation_fiscale"):
        return "Le téléchargement des attestations fiscales n'est pas autorisé sur le portail."
    if not parametres_portail.get("facturation_afficher_page"):
        return "La page de la facturation n'est pas affichée sur le portail."
    if not Get_modele_impression(parametres_portail):
        return "Aucun modèle d'impression n'est sélectionné pour les attestations fiscales du portail."
    return None


def Get_attestations_famille(famille, parametres_portail=None):
    """ Attestations que la famille peut télécharger sur le portail """
    if not famille or Get_blocage(parametres_portail):
        return AttestationFiscale.objects.none()
    return AttestationFiscale.objects.filter(famille=famille, date_publication__isnull=False).order_by("-date_debut", "-date_edition", "-pk")


def Get_compteurs():
    """ Nombre d'attestations publiées ou non, affiché au-dessus de la liste """
    return AttestationFiscale.objects.aggregate(
        non_publiees=Count("pk", filter=Q(date_publication__isnull=True)), publiees=Count("pk", filter=Q(date_publication__isnull=False)),
        telechargees=Count("pk", filter=Q(date_publication__isnull=False, date_telechargement__isnull=False)))


def Get_statut(attestation):
    """ Statut affiché dans la colonne Portail des listes """
    telechargement = "Téléchargée par la famille le %s" % attestation.date_telechargement.strftime("%d/%m/%Y à %Hh%M") if attestation.date_telechargement else ""
    if not attestation.date_publication:
        return format_html("<span class='text-muted text-nowrap' title='{}'>Non publiée</span>", telechargement + ", puis retirée" if telechargement else "")
    publication = "Publiée le %s" % attestation.date_publication.strftime("%d/%m/%Y à %Hh%M")
    if telechargement:
        return format_html("<span class='text-green text-nowrap' title='{}. {}'><i class='fa fa-download' aria-hidden='true'></i> Téléchargée</span>", publication, telechargement)
    return format_html("<span class='text-nowrap' title='{}'><i class='fa fa-globe text-primary' aria-hidden='true'></i> Publiée</span>", publication)


def Meme_periode(attestation1, attestation2):
    return attestation1.date_debut <= attestation2.date_fin and attestation2.date_debut <= attestation1.date_fin


def Get_anciennes(attestations=[]):
    """ Autres attestations déjà publiées pour les mêmes familles et sur la même période """
    selection = {}
    for attestation in attestations:
        selection.setdefault(attestation.famille_id, []).append(attestation)
    publiees = AttestationFiscale.objects.select_related("famille").filter(famille__in=selection.keys(), date_publication__isnull=False).exclude(pk__in=[attestation.pk for attestation in attestations])
    return [publiee for publiee in publiees if any(Meme_periode(publiee, attestation) for attestation in selection[publiee.famille_id])]


def Controler(attestations=[]):
    """ Points à signaler à l'utilisateur avant la publication. Renvoie des listes de noms de familles. """
    familles = Famille.objects.select_related("utilisateur").prefetch_related("individus_masques").in_bulk({attestation.famille_id for attestation in attestations})
    doublons, masques = set(), set()
    for index, attestation in enumerate(attestations):
        if any(autre.famille_id == attestation.famille_id and Meme_periode(autre, attestation) for autre in attestations[:index]):
            doublons.add(attestation.famille_id)
        individus_masques = {individu.pk for individu in familles[attestation.famille_id].individus_masques.all()}
        if individus_masques and individus_masques & {ligne["idindividu"] for ligne in json.loads(attestation.detail or "[]")}:
            masques.add(attestation.famille_id)
    sans_compte = {famille.pk for famille in familles.values() if not famille.internet_actif or not famille.utilisateur or not famille.utilisateur.is_active}

    def Get_noms(liste):
        return sorted({familles[idfamille].nom or "" for idfamille in liste})

    return {"anciennes": Get_noms({attestation.famille_id for attestation in Get_anciennes(attestations)}), "doublons": Get_noms(doublons),
            "masques": Get_noms(masques), "sans_compte": Get_noms(sans_compte)}


def Ajouter_historique(titre="", attestations=[], utilisateur=None):
    utils_historique.Ajouter_plusieurs([{
        "titre": titre, "detail": "Attestation fiscale n°%s du %s au %s" % (attestation.numero, attestation.date_debut.strftime("%d/%m/%Y"), attestation.date_fin.strftime("%d/%m/%Y")),
        "utilisateur": utilisateur, "famille_id": attestation.famille_id, "objet": "Attestation fiscale", "idobjet": attestation.pk, "classe": "AttestationFiscale",
    } for attestation in attestations])


@transaction.atomic
def Publier(attestations=[], utilisateur=None, retirer_anciennes=False):
    """ Publie les attestations qui ne le sont pas encore. Une attestation retirée puis publiée à nouveau redevient nouvelle pour la famille. """
    attestations = [attestation for attestation in attestations if not attestation.date_publication]
    anciennes = Get_anciennes(attestations) if retirer_anciennes else []
    if anciennes:
        Retirer(anciennes, utilisateur)
    if attestations:
        AttestationFiscale.objects.filter(pk__in=[attestation.pk for attestation in attestations]).update(date_publication=datetime.datetime.now(), date_telechargement=None)
        Ajouter_historique("Publication d'une attestation fiscale sur le portail", attestations, utilisateur)
    return len(attestations), len(anciennes)


@transaction.atomic
def Retirer(attestations=[], utilisateur=None):
    """ Retire les attestations du portail. La date de téléchargement est conservée à titre d'information. """
    attestations = [attestation for attestation in attestations if attestation.date_publication]
    if attestations:
        AttestationFiscale.objects.filter(pk__in=[attestation.pk for attestation in attestations]).update(date_publication=None)
        Ajouter_historique("Retrait d'une attestation fiscale du portail", attestations, utilisateur)
    return len(attestations)
