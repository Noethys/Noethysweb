# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Etat des locations : confirmer une option, annuler ou rétablir une location, seule ou dans une série """

import decimal
from django.db import transaction
from django.db.models import ProtectedError
from core.models import Location, Prestation, Produit
from core.utils import utils_historique
from locations.utils import utils_locations

# Etats de départ autorisés pour chaque action
ETATS = {"confirmer": ["OPTION"], "annuler": ["CONFIRMEE", "OPTION"], "retablir": ["ANNULEE"]}


class Erreur_etat(Exception):
    """ Erreur à afficher à l'utilisateur """


def Get_concernees(location=None, action="annuler", portee="OCCURENCE"):
    """ Locations concernées par l'action """
    locations = Location.objects.select_related("produit", "famille").filter(etat__in=ETATS[action]).order_by("date_debut", "pk")
    if portee == "OCCURENCE" or not location.serie:
        return locations.filter(pk=location.pk)
    locations = locations.filter(serie=location.serie)
    return locations.filter(date_debut__gte=location.date_debut) if portee == "SUIVANTES" else locations


def Choisit_tarif(location=None, idtarif=None, modele=None):
    """ Tarif d'une location de la série : le tarif choisi, ou celui qui le remplace à cette date """
    tarifs = utils_locations.Get_tarifs_produit(location.produit, location.date_debut.date(), location.quantite)
    return next((tarif for tarif in tarifs if tarif["id"] == idtarif), tarifs[0] if len(tarifs) == 1 else modele)


def Cree_prestation(location=None, tarif=None):
    montant = tarif["montant"] or 0
    return Prestation.objects.create(date=location.date_debut.date(), categorie="location", label=tarif["label"], montant_initial=montant, montant=montant, tva=decimal.Decimal(str(tarif["tva"] or 0)), famille=location.famille, location=location)


@transaction.atomic
def Change_etat(form=None, utilisateur=None):
    """ Applique l'action du formulaire et renvoie le message de confirmation """
    action, donnees, location = form.action, form.cleaned_data, form.location
    locations = list(Get_concernees(location, action, donnees.get("portee") or "OCCURENCE"))
    if location.pk not in [element.pk for element in locations]:
        raise Erreur_etat("L'état de cette location a changé entre-temps. Actualisez la page.")
    if action == "annuler":
        message = Annule(locations, donnees.get("motif"), donnees.get("prestation") != "CONSERVER")
        titre = "Annulation d'une location"
    else:
        message = Confirme(location, locations, donnees.get("tarif"), action)
        titre = "Confirmation d'une option de location" if action == "confirmer" else "Rétablissement d'une location"
    utils_historique.Ajouter(titre=titre, detail="%s : %s%s" % (message, utils_locations.Texte_location(location), " (%s)" % donnees["motif"] if donnees.get("motif") else ""), utilisateur=utilisateur, famille=location.famille_id, objet="Location", idobjet=location.pk, classe="Location")
    return message


def Annule(locations=[], motif=None, supprimer_prestations=True):
    options = all([location.etat == "OPTION" for location in locations])
    for location in locations:
        location.etat, location.motif_annulation = "ANNULEE", motif or None
        location.save()
    nbre_facturees = 0
    if supprimer_prestations:
        # Les prestations facturées sont toujours conservées
        nbre_facturees = Prestation.objects.filter(location__in=locations, facture__isnull=False).values("location_id").distinct().count()
        try:
            for prestation in Prestation.objects.filter(location__in=locations, facture__isnull=True):
                prestation.delete()
        except ProtectedError:
            raise Erreur_etat("La prestation ne peut pas être supprimée car elle est rattachée à d'autres données. Choisissez de la conserver.")
    nbre, s = len(locations), "s" if len(locations) > 1 else ""
    message = "%s annulée" % ("Option" if options else "Location") if nbre == 1 else "%d %ss annulées" % (nbre, "option" if options else "location")
    if nbre_facturees:
        message += ". La prestation déjà facturée est conservée" if nbre_facturees == 1 else ". Les %d prestations déjà facturées sont conservées" % nbre_facturees
    return message


def Confirme(location=None, locations=[], idtarif=None, action="confirmer"):
    """ Les options en cours réservent déjà le produit. Les options expirées et les locations annulées doivent être encore disponibles. """
    idtarif = int(idtarif) if idtarif not in (None, "") else None
    modele = Choisit_tarif(location, idtarif) if idtarif is not None else None
    # Les produits sont verrouillés pour éviter deux réservations simultanées
    list(Produit.objects.select_for_update().filter(pk__in=set([element.produit_id for element in locations])).order_by("pk"))
    confirmees, indisponibles = [], []
    for element in sorted(locations, key=lambda element: element.pk != location.pk):
        if not element.Est_bloquante() and utils_locations.Verifie_dispo_produit(produit=element.produit, date_debut=element.date_debut, date_fin=element.date_fin, location_exclue=element, quantite=element.quantite):
            if element.pk == location.pk:
                raise Erreur_etat("%s n'est plus disponible sur cette période : modifiez les dates ou le produit avant de confirmer" % element.produit.nom if action == "confirmer" else "%s n'est plus disponible sur cette période : cette location ne peut pas être rétablie" % element.produit.nom)
            indisponibles.append(element)
            continue
        element.etat, element.option_limite, element.motif_annulation = "CONFIRMEE", None, None
        element.save()
        confirmees.append(element)
        if modele and not Prestation.objects.filter(location=element).exists():
            Cree_prestation(element, Choisit_tarif(element, idtarif, modele))
    mot = "confirmée" if action == "confirmer" else "rétablie"
    message = "Location %s" % mot if len(confirmees) == 1 else "%d locations %ss" % (len(confirmees), mot)
    if indisponibles:
        message += ", %d inchangée%s (produit indisponible)" % (len(indisponibles), "s" if len(indisponibles) > 1 else "")
    return message
