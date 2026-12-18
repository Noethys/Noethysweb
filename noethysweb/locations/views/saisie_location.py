# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.http import JsonResponse
from core.models import Location
from locations.utils import utils_locations, utils_saisie_location, utils_serie_locations
from fiche_famille.forms.famille_locations import Formulaire, FORMSET_PRESTATIONS
from fiche_famille.views.famille_locations import Calcule_occurences, Get_tarifs_produit

PERMISSIONS = ("core.planning_locations", "core.famille_locations_modifier")


def Apercu(request):
    """ Disponibilité, dates d'une récurrence et tarifs, actualisés pendant la saisie d'une location """
    if not any([request.user.has_perm(permission) for permission in PERMISSIONS]):
        return JsonResponse({"erreur": "Vous n'avez pas la permission d'accéder à cette fonctionnalité"}, status=403)

    # Les champs non valides (famille non saisie...) sont simplement ignorés
    idlocation = request.POST.get("idlocation") or ""
    location = Location.objects.filter(pk=int(idlocation)).first() if idlocation.isdigit() else None
    form = Formulaire(request.POST, request=request, instance=location)
    form.is_valid()
    donnees = form.cleaned_data
    produit, quantite = donnees.get("produit"), donnees.get("quantite") or 1
    if not produit:
        return JsonResponse({"etat": "attente", "message": "Sélectionnez un produit pour connaître ses disponibilités.", "tarifs": []})

    recurrence = donnees.get("selection_periode") == "RECURRENCE"
    noms = [nom for nom in form.fields if nom.startswith("recurrence_")] if recurrence else ["date_debut", "date_fin"]
    erreurs = [erreur for nom in noms + ["option_limite"] for erreur in form.errors.get(nom, [])]
    date_debut = donnees.get("recurrence_date_debut") if recurrence else (donnees["date_debut"].date() if donnees.get("date_debut") else None)
    resultat = {"nom": produit.nom, "stock": produit.quantite, "tarifs": utils_saisie_location.Formate_tarifs(Get_tarifs_produit(produit, date_debut, quantite) if date_debut else [])}
    if erreurs:
        resultat.update({"etat": "attente", "message": erreurs[0]})
    elif form.Get_portee() != "OCCURENCE":
        prestations = FORMSET_PRESTATIONS(request.POST, instance=location)
        resultat.update(utils_serie_locations.Formate_plan(utils_serie_locations.Prepare_modification(form, prestations.has_changed())))
    elif recurrence:
        occurences, ignorees = utils_locations.Verifie_occurences(produit, Calcule_occurences(donnees), quantite)
        resultat.update(utils_saisie_location.Formate_occurences(occurences, ignorees))
    else:
        resultat.update(utils_saisie_location.Analyse_periode(produit, donnees["date_debut"], donnees["date_fin"], quantite, location))
        if location and form.instance.Est_expiree():
            resultat.update({"etat": "attente", "message": "Cette option a expiré : elle ne réserve plus le produit. Modifiez la date limite ou confirmez-la pour le réserver de nouveau."})
        elif location and resultat["etat"] == "ko" and not form.Reservation_modifiee():
            # Location conservée malgré une indisponibilité saisie ensuite
            resultat.update({"etat": "attente", "message": "Le produit est aussi réservé ou indisponible par ailleurs sur cette période. Cette location est conservée tant que vous ne changez ni le produit, ni les dates, ni la quantité."})
    return JsonResponse(resultat)
