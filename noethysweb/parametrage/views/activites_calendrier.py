# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, datetime
from django.views.generic import TemplateView
from django.urls import reverse
from django.http import JsonResponse
from core.models import Unite, Ouverture
from core.utils import utils_dates
from parametrage.views.activites import Onglet
from parametrage.views.activites_ouvertures import Get_activite_autorisee, Reponse_interdite
from parametrage.utils import utils_calendrier_ouvertures


def Get_id(valeur=None):
    return int(valeur) if (valeur or "").isdigit() else None


def Get_calendrier_annuel_ouvertures(request):
    """ Renvoie les jours, les statistiques et les points à vérifier d'une période """
    activite = Get_activite_autorisee(request)
    if not activite:
        return Reponse_interdite()
    try:
        date_min, date_max = utils_calendrier_ouvertures.Get_dates_periode(request.POST.get("periode"))
    except ValueError:
        return JsonResponse({"erreur": "La période demandée n'est pas valide."}, status=400)
    consultation = utils_calendrier_ouvertures.Consultation(activite, date_min, date_max, idgroupe=Get_id(request.POST.get("groupe")), idunite=Get_id(request.POST.get("unite")))
    return JsonResponse(consultation.Get_calendrier())


def Get_detail_date_ouvertures(request):
    """ Renvoie le détail d'une date """
    activite = Get_activite_autorisee(request)
    if not activite:
        return Reponse_interdite()
    try:
        date = datetime.date.fromisoformat(request.POST.get("date") or "")
    except ValueError:
        return JsonResponse({"erreur": "La date demandée n'est pas valide."}, status=400)
    consultation = utils_calendrier_ouvertures.Consultation(activite, date, date, idgroupe=Get_id(request.POST.get("groupe")), idunite=Get_id(request.POST.get("unite")))
    return JsonResponse(consultation.Get_detail(date))


class View(Onglet, TemplateView):
    template_name = "parametrage/activite_calendrier.html"

    def test_func_page(self):
        return utils_calendrier_ouvertures.Get_activite(self.request, self.kwargs["idactivite"]) is not None

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        idactivite = kwargs.get("idactivite", None)
        context['box_titre'] = "Calendrier"
        context['box_introduction'] = "Le calendrier définit les dates d'ouverture de l'activité : seules les unités ouvertes peuvent être réservées ou pointées dans la grille des consommations et sur le portail. C'est également ici que vous définissez la capacité d'accueil maximale. Cliquez sur une date pour en voir le détail ou sur le bouton Modifier pour ouvrir ou fermer des dates."
        context['onglet_actif'] = "calendrier"
        liste_colonnes, liste_lignes = self.Get_ouvertures(idactivite=idactivite)
        context['liste_colonnes'] = liste_colonnes
        context['liste_lignes'] = json.dumps(liste_lignes)
        context['idactivite'] = idactivite
        context['structure'] = utils_calendrier_ouvertures.Structure_activite(context["activite"])
        date_fin = context["activite"].date_fin
        context['donnees'] = {
            "idactivite": idactivite,
            "annees_defaut": utils_calendrier_ouvertures.Get_annees_defaut(context["activite"]),
            "fin_validite": date_fin.strftime("%d/%m/%Y") if date_fin and date_fin.year < 2999 else "Illimitée",
            "url_calendrier": reverse("ajax_get_calendrier_annuel_ouvertures"),
            "url_detail": reverse("ajax_get_detail_date_ouvertures"),
            "url_modifier": reverse("activites_ouvertures", args=[idactivite]),
        }
        return context

    def Get_ouvertures(self, idactivite=None):
        # Préparation des colonnes
        liste_unites = Unite.objects.filter(activite_id=idactivite).order_by("ordre")
        liste_colonnes = ["Année/mois",] + [unite.abrege for unite in liste_unites]
        dict_colonnes = {unite.pk: index for index, unite in enumerate(liste_unites, start=1)}

        # Importation des ouvertures
        liste_ouvertures = Ouverture.objects.values("date", "unite").filter(activite_id=idactivite, unite__in=liste_unites).distinct()

        # Analyse des ouvertures
        dict_ouvertures = {}
        dict_totaux = {}
        for ouverture in liste_ouvertures:
            annee = ouverture["date"].year
            mois = ouverture["date"].month
            idunite = ouverture["unite"]

            if annee not in dict_ouvertures:
                dict_ouvertures[annee] = {}
            if mois not in dict_ouvertures[annee]:
                dict_ouvertures[annee][mois] = {}
            if idunite not in dict_ouvertures[annee][mois]:
                dict_ouvertures[annee][mois][idunite] = 0
            dict_ouvertures[annee][mois][idunite] += 1

            if annee not in dict_totaux:
                dict_totaux[annee] = {}
            if idunite not in dict_totaux[annee]:
                dict_totaux[annee][idunite] = 0
            dict_totaux[annee][idunite] += 1

        # Création des lignes
        liste_lignes = []

        liste_annees = list(dict_ouvertures.keys())
        liste_annees.sort()
        idannee = 10000
        for annee in liste_annees:
            ligne_annee = {"id": idannee, "pid": 0, "col0": str(annee), "regroupement": True}
            for idunite, nbre_dates in dict_totaux[annee].items():
                ligne_annee["col%d" % dict_colonnes[idunite]] = "%d date%s" % (nbre_dates, "s" if nbre_dates > 1 else "")
            liste_lignes.append(ligne_annee)

            liste_mois = list(dict_ouvertures[annee].keys())
            liste_mois.sort()
            for mois in liste_mois:
                ligne_mois = {"id": "mois-%d-%d" % (annee, mois), "pid": idannee, "col0": utils_dates.LISTE_MOIS[mois-1].capitalize()}
                for idunite, nbre_dates in dict_ouvertures[annee][mois].items():
                    ligne_mois["col%d" % dict_colonnes[idunite]] = "%d date%s" % (nbre_dates, "s" if nbre_dates > 1 else "")
                liste_lignes.append(ligne_mois)
            idannee += 1
        return liste_colonnes, liste_lignes
