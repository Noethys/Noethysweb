# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json
from django.http import Http404
from django.urls import reverse
from django.views.generic import TemplateView
from django.db.models import Q
from core.views.base import CustomView
from core.utils import utils_dates
from core.models import Consommation, Groupe, UniteRemplissage, Evenement


# L'une au moins de ces permissions est nécessaire : elles donnent déjà accès aux consommations des individus
PERMISSIONS = ("suivi_consommations", "gestionnaire_conso", "liste_consommations", "edition_liste_conso", "liste_attente", "liste_demandes",
               "famille_consommations", "famille_consommations_modifier", "individu_consommations")


class View(CustomView, TemplateView):
    menu_code = "accueil"
    template_name = "consommations/detail_consommations.html"

    def test_func_page(self):
        if not any(self.request.user.has_perm("core.%s" % code) for code in PERMISSIONS):
            return False
        # Le groupe et l'événement demandés doivent appartenir à une activité des structures de l'utilisateur
        condition = Q(activite__structure__in=self.request.user.structures.all())
        parties = self.kwargs["donnee"].split("_")
        try:
            if "event" in self.kwargs["donnee"]:
                return Groupe.objects.filter(condition, pk=int(parties[3])).exists() and Evenement.objects.filter(condition, pk=int(parties[4])).exists()
            return Groupe.objects.filter(condition, pk=int(parties[2])).exists()
        except (IndexError, ValueError):
            raise Http404

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context["page_titre"] = "Détail des consommations"
        context["resultats"] = self.Get_resultats(donnee=kwargs["donnee"])
        return context

    def Get_resultats(self, donnee=None):
        if "event" in donnee:
            date = utils_dates.ConvertDateENGtoDate(donnee.split("_")[1])
            unite_remplissage = UniteRemplissage.objects.prefetch_related("unites").get(pk=int(donnee.split("_")[2]))
            groupe = Groupe.objects.get(pk=int(donnee.split("_")[3]))
            evenement = Evenement.objects.get(pk=donnee.split("_")[4])
            conditions = Q(evenement_id=evenement.pk)
        else:
            date = utils_dates.ConvertDateENGtoDate(donnee.split("_")[0])
            unite_remplissage = UniteRemplissage.objects.prefetch_related("unites").get(pk=int(donnee.split("_")[1]))
            groupe = Groupe.objects.get(pk=int(donnee.split("_")[2]))
            evenement = None
            conditions = Q(date=date) & Q(unite__in=unite_remplissage.unites.all()) & Q(groupe=groupe)

        # Importation des consommations associées à l'unité de remplissage
        dict_conso = {}
        consommations = Consommation.objects.select_related('unite', 'activite', 'groupe', 'evenement', 'inscription', 'individu').filter(conditions).order_by("individu__nom", "individu__prenom")
        for conso in consommations:
            dict_conso.setdefault(conso.individu, [])
            dict_conso[conso.individu].append(conso)

        # Remplissage du tableau
        liste_lignes = []
        for individu, liste_conso in dict_conso.items():
            label = individu.Get_nom()
            unites = " + ".join(["%s (%s)" % (conso.unite.nom, conso.get_etat_display()) for conso in liste_conso])
            date_saisie = liste_conso[0].date_saisie.strftime("%d/%m/%Y %H:%M")
            action = " ".join([
                "<a type='button' title='Accéder à la fiche famille' class='btn btn-default btn-xs' href='%s'><i class='fa fa-folder-open-o'></i></a>" % reverse("famille_resume", args=[liste_conso[0].inscription.famille_id]),
                "<a type='button' title='Accéder aux consommations' class='btn btn-default btn-xs' href='%s'><i class='fa fa-fw fa-calendar'></i></a>" % reverse("famille_consommations", args=[liste_conso[0].inscription.famille_id, liste_conso[0].inscription.individu_id]),
            ])
            liste_lignes.append({"label": label, "unites": unites, "date_saisie": date_saisie, "action": action})

        return {"date": date, "unite_remplissage": unite_remplissage, "groupe": groupe, "evenement": evenement, "liste_lignes": json.dumps(liste_lignes)}
