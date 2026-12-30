# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django.contrib import messages
from django.db import transaction
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse, reverse_lazy
from django.views.generic import TemplateView
from core.models import Organisateur, Vacance
from core.utils import utils_dates, utils_historique, utils_vacances
from core.views.base import CustomView


DICT_ZONES_SCOLAIRES = {
    "A": [25, 39, 70, 90, 24, 33, 40, 47, 64, 21, 58, 71, 89, 3, 15, 43, 63, 7, 26, 38, 73, 74, 19, 23, 87, 1, 42, 69, 16, 17, 79, 86],
    "B": [4, 5, 13, 84, 2, 60, 80, 14, 50, 61, 59, 62, 54, 55, 57, 88, 44, 49, 53, 72, 85, 6, 83, 18, 28, 36, 37, 41, 45, 8, 10, 51, 52, 22, 29, 35, 56, 27, 76, 67, 68],
    "C": [77, 93, 94, 75, 11, 30, 34, 48, 66, 9, 12, 31, 32, 46, 65, 81, 82, 78, 91, 92, 95],
}

ACADEMIES = {
    "A": "Besançon, Bordeaux, Clermont-Ferrand, Dijon, Grenoble, Limoges, Lyon, Poitiers",
    "B": "Aix-Marseille, Amiens, Lille, Nancy-Metz, Nantes, Nice, Normandie, Orléans-Tours, Reims, Rennes, Strasbourg",
    "C": "Créteil, Montpellier, Paris, Toulouse, Versailles",
}


def Rechercher_zone_scolaire(cp=""):
    departement = (cp or "").strip()[:2]
    if not departement.isdigit():
        # Code postal absent ou non numérique (ex : Corse 2A/2B)
        return None
    for zone, liste_departements in DICT_ZONES_SCOLAIRES.items():
        if int(departement) in liste_departements: return zone
    return None


def Get_zone_organisateur():
    """ Recherche de la zone de l'organisateur """
    organisateur = Organisateur.objects.filter(pk=1).first()
    return Rechercher_zone_scolaire(organisateur.cp) if organisateur else None


def Formate_date(date, annee=True):
    """ Exemple : dimanche 1er novembre 2026 """
    texte = "%s %s %s" % (utils_dates.LISTE_JOURS[date.weekday()].lower(), "1er" if date.day == 1 else date.day, utils_dates.LISTE_MOIS[date.month - 1])
    return "%s %d" % (texte, date.year) if annee else texte


def Get_periodes(calendrier, zone):
    """ Périodes officielles d'une zone, avec leur état : nouvelle, corriger (dates différentes) ou enregistree """
    existantes = {}
    for vacance in Vacance.objects.order_by("pk"):
        existantes.setdefault((vacance.annee, vacance.nom), []).append(vacance)

    periodes = calendrier.GetVacances(zone)
    for periode in periodes:
        date_debut, date_fin = periode["date_debut"], periode["date_fin"]
        vacances = existantes.get((periode["annee"], periode["nom"]), [])
        periode["vacance"] = vacances[0] if vacances else None
        if not vacances:
            periode["etat"] = "nouvelle"
        elif any((vacance.date_debut, vacance.date_fin) == (date_debut, date_fin) for vacance in vacances):
            periode["etat"] = "enregistree"
        else:
            periode["etat"] = "corriger"
        # Clé stable pour retrouver la période au moment de l'import
        periode["cle"] = "%s|%s" % (date_debut.isoformat(), periode["nom"])
        periode["dates"] = "Du %s au %s" % (Formate_date(date_debut, annee=date_debut.year != date_fin.year), Formate_date(date_fin))
        periode["nbre_jours"] = (date_fin - date_debut).days + 1
    return periodes


def Get_annees_scolaires(periodes):
    """ Regroupe les périodes par année scolaire. Les années terminées sont proposées décochées """
    annees = {}
    for periode in periodes:
        annee = periode["date_debut"].year - (0 if periode["date_debut"].month >= 9 else 1)
        annees.setdefault(annee, []).append(periode)
    resultats = []
    for annee, liste in annees.items():
        terminee = datetime.date(annee + 1, 8, 31) < datetime.date.today()
        nouvelles, corrections = [len([periode for periode in liste if periode["etat"] == etat]) for etat in ("nouvelle", "corriger")]
        resultats.append({
            "label": "%d-%d" % (annee, annee + 1), "terminee": terminee, "periodes": liste, "nbre": nouvelles + corrections,
            "resume": ", ".join(["%d %s" % (nbre, texte) for nbre, texte in ((nouvelles, "à importer"), (corrections, "à corriger")) if nbre]) or "Tout est enregistré",
        })
    return resultats


class View(CustomView, TemplateView):
    menu_code = "vacances_liste"
    template_name = "parametrage/vacances_importation.html"

    def get(self, request, *args, **kwargs):
        # La page s'affiche immédiatement, puis elle demande les périodes : le téléchargement du calendrier peut être long
        if "periodes" in request.GET:
            return self.Get_contenu_periodes(request)
        return super(View, self).get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        zone_organisateur = Get_zone_organisateur()
        zone = self.kwargs["zone"].upper()
        context.update({
            "page_titre": "Gestion des périodes de vacances",
            "box_titre": "Importer depuis internet",
            "box_introduction": "Importez les vacances scolaires depuis le calendrier officiel de l'Education nationale. Vérifiez votre zone et les périodes cochées, puis cliquez sur le bouton Importer. Les périodes déjà enregistrées ne sont pas importées en double.",
            "menu_actif": "vacances_liste",
            "zones": ACADEMIES,
            "zone_organisateur": zone_organisateur,
            "zone": zone if zone in ACADEMIES else zone_organisateur or "A",
        })
        return context

    def Get_contenu_periodes(self, request):
        calendrier = utils_vacances.Calendrier()
        zones = []
        for zone in ACADEMIES:
            annees = Get_annees_scolaires(Get_periodes(calendrier, zone))
            anciennes = [annee for annee in annees if annee["terminee"]]
            zones.append({"code": zone, "annees": [annee for annee in annees if not annee["terminee"]], "anciennes": anciennes[::-1], "nbre_anciennes": sum([annee["nbre"] for annee in anciennes])})
        return render(request, "parametrage/vacances_importation_periodes.html", {"zones": zones, "erreur": calendrier.erreur, "date_copie": calendrier.date_copie})

    def post(self, request, zone="x"):
        zone = request.POST.get("zone")
        cles = set(request.POST.getlist("items"))
        periodes = Get_periodes(utils_vacances.Calendrier(telecharger=False), zone) if zone in ACADEMIES else []
        periodes = [periode for periode in periodes if periode["cle"] in cles]
        if not periodes:
            messages.add_message(request, messages.ERROR, "Aucune période n'a été importée. Vérifiez les périodes cochées puis réessayez.")
            return HttpResponseRedirect(reverse("vacances_importation", args=[zone.lower() if zone in ACADEMIES else "x"]))

        nbre_ajouts, nbre_corrections = 0, 0
        with transaction.atomic():
            for periode in periodes:
                dates = {"date_debut": periode["date_debut"], "date_fin": periode["date_fin"]}
                texte_dates = "du %s au %s" % (utils_dates.ConvertDateToFR(dates["date_debut"]), utils_dates.ConvertDateToFR(dates["date_fin"]))
                if periode["etat"] == "nouvelle":
                    vacance = Vacance.objects.create(nom=periode["nom"], annee=periode["annee"], **dates)
                    titre, detail = "Ajouter une période de vacances", "%s : %s" % (vacance, texte_dates)
                    nbre_ajouts += 1
                elif periode["etat"] == "corriger":
                    vacance = periode["vacance"]
                    titre = "Modifier une période de vacances"
                    detail = "%s : %s (auparavant du %s au %s)" % (vacance, texte_dates, utils_dates.ConvertDateToFR(vacance.date_debut), utils_dates.ConvertDateToFR(vacance.date_fin))
                    Vacance.objects.filter(pk=vacance.pk).update(**dates)
                    nbre_corrections += 1
                else:
                    continue
                utils_historique.Ajouter(titre=titre, detail="%s - Import du calendrier officiel" % detail, utilisateur=request.user, objet="période de vacance", idobjet=vacance.pk, classe="Vacance")

        resultats = ["%d période%s %s%s" % (nbre, "s" if nbre > 1 else "", texte, "s" if nbre > 1 else "") for nbre, texte in ((nbre_ajouts, "importée"), (nbre_corrections, "corrigée")) if nbre]
        messages.add_message(request, messages.SUCCESS, " et ".join(resultats) if resultats else "Ces périodes étaient déjà enregistrées")
        return HttpResponseRedirect(reverse_lazy("vacances_liste"))
