# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging, json, datetime, decimal
logger = logging.getLogger(__name__)
from django.http import JsonResponse
from django.db.models import Q
from django.views.generic import TemplateView
from core.views.base import CustomView
from core.models import Activite, ModeleEmail
from core.utils import utils_dates, utils_texte
from consommations.utils import utils_reservations_a_payer


def Get_activites(request):
    """ Activités avec validation à réception du règlement accessibles à l'utilisateur """
    return Activite.objects.filter(validation_type="PAIEMENT", structure__in=request.user.structures.all()).order_by("-date_debut", "nom")


def Get_couples(request):
    """ Lecture et contrôle des couples (famille, activité) cochés """
    if not request.user.has_perm("core.liste_reservations_a_payer"):
        return None, JsonResponse({"erreur": "Vous n'avez pas l'autorisation d'effectuer cette action"}, status=401)
    try:
        couples = [(int(ligne["famille"]), int(ligne["activite"])) for ligne in json.loads(request.POST.get("lignes", "[]"))]
    except (ValueError, TypeError, KeyError):
        return None, JsonResponse({"erreur": "La sélection n'est pas valide"}, status=401)
    if not couples:
        return None, JsonResponse({"erreur": "Cochez au moins une ligne dans la liste"}, status=401)
    activites_autorisees = set(Get_activites(request).values_list("pk", flat=True))
    if any(idactivite not in activites_autorisees for idfamille, idactivite in couples):
        return None, JsonResponse({"erreur": "Vous n'avez pas accès à une des activités sélectionnées"}, status=401)
    return couples, None


def Get_modeles_emails(request, categorie=""):
    """ Modèles d'emails d'une catégorie accessibles à l'utilisateur """
    return ModeleEmail.objects.filter(Q(categorie=categorie) & (Q(structure__isnull=True) | Q(structure__in=request.user.structures.all()))).order_by("-defaut", "nom")


def Get_modeles_rappel(request):
    return Get_modeles_emails(request, "portail_reservations_a_payer_rappel")


def Get_modeles_prolongation(request):
    return Get_modeles_emails(request, "portail_reservations_a_payer_prolongation")


def Prolonger(request):
    couples, erreur = Get_couples(request)
    if erreur:
        return erreur
    try:
        nbre_jours = int(request.POST.get("nbre_jours", 0))
    except ValueError:
        nbre_jours = 0
    if not 1 <= nbre_jours <= 60:
        return JsonResponse({"erreur": "Saisissez un nombre de jours entre 1 et 60"}, status=401)
    notifier = request.POST.get("notifier") == "true"
    idmodele = int(request.POST.get("idmodele", 0) or 0)
    if notifier and not Get_modeles_prolongation(request).filter(pk=idmodele).exists():
        return JsonResponse({"erreur": "Sélectionnez un modèle d'email"}, status=401)
    for idfamille, idactivite in couples:
        utils_reservations_a_payer.Prolonger(idfamille=idfamille, idactivite=idactivite, nbre_jours=nbre_jours, notifier=notifier, request=request, idmodele=idmodele)
    return JsonResponse({"succes": True, "message": "Échéance prolongée de %d jour%s pour %d ligne%s" % (nbre_jours, "s" if nbre_jours > 1 else "", len(couples), "s" if len(couples) > 1 else "")})


def Envoyer_rappel(request):
    couples, erreur = Get_couples(request)
    if erreur:
        return erreur
    conditions = Q()
    for idfamille, idactivite in couples:
        conditions |= Q(inscription__famille_id=idfamille, activite_id=idactivite)
    idmodele = int(request.POST.get("idmodele", 0) or 0)
    if not Get_modeles_rappel(request).filter(pk=idmodele).exists():
        return JsonResponse({"erreur": "Sélectionnez un modèle d'email"}, status=401)
    nbre = utils_reservations_a_payer.Envoyer_rappels(conditions=conditions, request=request, idmodele=idmodele)
    if not nbre:
        return JsonResponse({"erreur": "Aucun email n'a été envoyé : vérifiez l'adresse d'expédition des activités et les adresses email des familles"}, status=401)
    return JsonResponse({"succes": True, "message": "%d rappel%s envoyé%s" % (nbre, "s" if nbre > 1 else "", "s" if nbre > 1 else "")})


def Ventiler(request):
    """ Ventilation automatique des règlements non ventilés des familles cochées, puis confirmation des réservations réglées """
    couples, erreur = Get_couples(request)
    if erreur:
        return erreur
    from reglements.utils import utils_ventilation
    idfamilles = {idfamille for idfamille, idactivite in couples}
    impossibles = []
    for idfamille in idfamilles:
        if utils_ventilation.GetAnomaliesVentilation(idfamille=idfamille) and not utils_ventilation.Ventilation_auto(IDfamille=idfamille):
            impossibles.append(idfamille)
    nbre = utils_reservations_a_payer.Confirmer(idfamilles=idfamilles)
    message = "%d réservation%s confirmée%s" % (nbre, "s" if nbre > 1 else "", "s" if nbre > 1 else "")
    if impossibles:
        message += ". Ventilation automatique impossible pour %d famille%s (à ventiler manuellement)" % (len(impossibles), "s" if len(impossibles) > 1 else "")
    return JsonResponse({"succes": True, "message": message})


class View(CustomView, TemplateView):
    menu_code = "liste_reservations_a_payer"
    template_name = "consommations/liste_reservations_a_payer.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context["page_titre"] = "Liste des réservations à payer"
        context["box_introduction"] = "Voici les réservations du portail en attente de règlement (activités dont le type de validation est <i>À réception du règlement</i>). Les réservations réglées sont confirmées automatiquement. Celles qui ne sont pas réglées à l'échéance sont traitées chaque nuit."
        context["activites"] = Get_activites(self.request)
        context["idactivite"] = int(self.request.GET.get("activite", 0) or 0)
        context["resultats"] = self.Get_resultats(context["activites"], context["idactivite"])
        context["modeles_rappel"] = Get_modeles_rappel(self.request)
        context["modeles_prolongation"] = Get_modeles_prolongation(self.request)
        return context

    def Get_resultats(self, activites=[], idactivite=0):
        aujourdhui = datetime.date.today()
        conditions = Q(activite__in=activites)
        if idactivite:
            conditions &= Q(activite_id=idactivite)
        groupes = utils_reservations_a_payer.Get_groupes(conditions)
        credits = {}
        lignes = []
        for groupe in groupes:
            idfamille = groupe["famille"].pk
            if idfamille not in credits:
                credits[idfamille] = utils_reservations_a_payer.Get_credit_famille(idfamille=idfamille)
            echeance = groupe["echeance"]
            if not echeance or echeance <= aujourdhui:
                classe_echeance = "danger"
            elif echeance <= aujourdhui + datetime.timedelta(days=3):
                classe_echeance = "warning"
            else:
                classe_echeance = "light"
            lignes.append({
                "famille": groupe["famille"], "activite": groupe["activite"], "individus": ", ".join(groupe["individus"]),
                "nbre_conso": groupe["nbre_conso"], "montant": groupe["montant"], "credit": credits[idfamille],
                "echeance": echeance, "classe_echeance": classe_echeance,
                "label_echeance": "Aujourd'hui" if echeance == aujourdhui else utils_dates.ConvertDateToFR(echeance) if echeance else "Non définie",
                "detail": utils_reservations_a_payer.Get_texte_detail(groupe["consos"]),
            })

        def Totaliser(liste):
            return {"nbre": len({ligne["famille"].pk for ligne in liste}), "montant": utils_texte.Formate_montant(sum([ligne["montant"] for ligne in liste], decimal.Decimal(0)))}

        return {
            "lignes": lignes,
            "aujourdhui": Totaliser([ligne for ligne in lignes if ligne["classe_echeance"] == "danger"]),
            "bientot": Totaliser([ligne for ligne in lignes if ligne["classe_echeance"] == "warning"]),
            "total": Totaliser(lignes),
        }
