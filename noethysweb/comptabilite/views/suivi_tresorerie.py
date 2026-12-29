# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, decimal, datetime
from dateutil.relativedelta import relativedelta
from django.db.models import Q
from django.views.generic import TemplateView
from core.models import ComptaOperation, ComptaRecurrence, CompteBancaire
from core.utils import utils_parametres
from core.views.base import CustomView
from comptabilite.forms.suivi_tresorerie import Formulaire
from comptabilite.utils import utils_compta

NOMS_MOIS = ("Janv.", "Févr.", "Mars", "Avr.", "Mai", "Juin", "Juil.", "Août", "Sept.", "Oct.", "Nov.", "Déc.")


def Get_parametres_memorises(utilisateur=None, comptes=[]):
    """ Derniers paramètres utilisés. Sert aussi à la synthèse comptable """
    parametres = utils_parametres.Get_categorie(categorie="suivi_tresorerie", utilisateur=utilisateur, parametres={"comptes": [], "previsionnel": 3, "seuil": ""})
    return {
        "comptes": [compte for compte in comptes if compte.pk in (parametres["comptes"] or [])] or comptes, "periode": "12mois",
        "previsionnel": parametres["previsionnel"] or 0, "seuil": decimal.Decimal(str(parametres["seuil"])) if parametres["seuil"] else None,
    }


def Memoriser_parametres(utilisateur=None, parametres={}):
    seuil = parametres["seuil"]
    utils_parametres.Set_categorie(categorie="suivi_tresorerie", utilisateur=utilisateur, parametres={
        "comptes": [compte.pk for compte in parametres["comptes"]], "previsionnel": parametres["previsionnel"], "seuil": str(seuil) if seuil is not None else ""})


class View(CustomView, TemplateView):
    menu_code = "suivi_tresorerie"
    template_name = "comptabilite/suivi_tresorerie.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context['page_titre'] = "Suivi de la trésorerie"
        context['afficher_menu_brothers'] = True
        return context

    def test_func_page(self):
        # Vérifie que l'utilisateur a une permission d'accéder à ce compte
        idcompte = self.kwargs.get("categorie")
        return not idcompte or utils_compta.Get_comptes(self.request.user).filter(pk=idcompte).exists()

    def get(self, request, *args, **kwargs):
        comptes = list(utils_compta.Get_comptes(request.user))
        if not comptes:
            return self.render_to_response(self.get_context_data(aucun_compte=True))
        initial = Get_parametres_memorises(request.user, comptes)
        if self.kwargs.get("categorie"):
            initial["comptes"] = [compte for compte in comptes if compte.pk == self.kwargs["categorie"]]
        return self.Afficher(Formulaire(request=request, initial=initial), initial)

    def post(self, request, *args, **kwargs):
        form = Formulaire(request.POST, request=request)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form_parametres=form))
        Memoriser_parametres(request.user, form.cleaned_data)
        return self.Afficher(form, form.cleaned_data)

    def Afficher(self, form, parametres):
        resultats = self.Get_resultats(parametres)
        resultats["graphiques"] = json.dumps(resultats["graphiques"])
        return self.render_to_response(self.get_context_data(form_parametres=form, resultats=resultats))

    def Get_resultats(self, parametres={}):
        aujourdhui = datetime.date.today()
        idcomptes = [compte.pk for compte in parametres["comptes"]]
        seuil = parametres["seuil"]
        operations = ComptaOperation.objects.filter(compte_id__in=idcomptes)

        # Période
        if parametres["periode"] == "12mois":
            premier_mois = aujourdhui.replace(day=1) - relativedelta(months=11)
        else:
            premier_mois = datetime.date(int(parametres["periode"]), 1, 1)
        mois = [premier_mois + relativedelta(months=index) for index in range(12)]
        mois = [m for m in mois if m <= aujourdhui]
        fin_periode = min(mois[-1] + relativedelta(months=1, days=-1), aujourdhui)

        # Mouvements de la période. Les virements entre deux comptes sélectionnés ne sont ni des entrées ni des sorties
        internes = Q(virement__isnull=False, virement__compte_debit_id__in=idcomptes, virement__compte_credit_id__in=idcomptes)
        entrees, sorties = {m: decimal.Decimal(0) for m in mois}, {m: decimal.Decimal(0) for m in mois}
        for type_operation, date, montant in operations.filter(date__range=(premier_mois, fin_periode)).exclude(internes).values_list("type", "date", "montant"):
            (entrees if type_operation == "credit" else sorties)[date.replace(day=1)] += montant

        # Solde à la fin de chaque mois
        solde = utils_compta.Get_solde_comptes(idcomptes, premier_mois - datetime.timedelta(days=1))
        # Les soldes initiaux fixés pendant la période s'ajoutent au solde sans être des entrées
        soldes_initiaux = {}
        for date, montant in CompteBancaire.objects.filter(pk__in=idcomptes, solde_initial__isnull=False, date_solde_initial__gte=premier_mois).values_list("date_solde_initial", "solde_initial"):
            soldes_initiaux[date.replace(day=1)] = soldes_initiaux.get(date.replace(day=1), 0) + montant
        soldes = []
        for m in mois:
            solde += entrees[m] - sorties[m] + soldes_initiaux.get(m, 0)
            soldes.append(solde)
        solde_jour = utils_compta.Get_solde_comptes(idcomptes, aujourdhui)

        # Prévisionnel : uniquement si la période va jusqu'à aujourd'hui
        previsions, mois_futurs, alerte, solde_prevu = [], [], None, None
        nbre_mois = int(parametres["previsionnel"] or 0) if fin_periode == aujourdhui else 0
        if nbre_mois:
            mois_futurs = [aujourdhui.replace(day=1) + relativedelta(months=index) for index in range(1, nbre_mois + 1)]
            flux = self.Get_flux_futurs(idcomptes, operations, aujourdhui, mois_futurs[-1] + relativedelta(months=1, days=-1))
            solde_prevu = solde_jour
            dict_soldes = {}
            for date, montant in flux:
                solde_prevu += montant
                dict_soldes[date] = solde_prevu
            for m in mois_futurs:
                dates = [date for date in dict_soldes if date < m + relativedelta(months=1)]
                previsions.append(dict_soldes[max(dates)] if dates else solde_jour)
            # Première journée qui se termine sous le seuil
            if seuil is not None and solde_jour >= seuil:
                for date in sorted(dict_soldes):
                    if dict_soldes[date] < seuil:
                        alerte = {"date": date, "solde": utils_compta.Formate(dict_soldes[date])}
                        break

        total_entrees, total_sorties = sum(entrees.values()), sum(sorties.values())
        return {
            "solde_jour": utils_compta.Formate(solde_jour), "solde_jour_sous_seuil": seuil is not None and solde_jour < seuil, "nbre_comptes": len(idcomptes),
            "entrees": utils_compta.Formate(total_entrees), "sorties": utils_compta.Formate(total_sorties), "difference": utils_compta.Formate(total_entrees - total_sorties, signe=True),
            "periode": "du %s au %s" % (premier_mois.strftime("%d/%m/%Y"), fin_periode.strftime("%d/%m/%Y")),
            "solde_prevu": utils_compta.Formate(solde_prevu) if nbre_mois else None, "date_prevue": mois_futurs[-1] + relativedelta(months=1, days=-1) if nbre_mois else None,
            "solde_prevu_sous_seuil": bool(nbre_mois and seuil is not None and solde_prevu < seuil),
            "seuil": utils_compta.Formate(seuil) if seuil is not None else None, "alerte": alerte, "avec_previsionnel": bool(nbre_mois),
            "graphiques": {
                "mois": [self.Get_label(m, aujourdhui) for m in mois], "mois_futurs": [self.Get_label(m, aujourdhui) for m in mois_futurs],
                "soldes": [float(valeur) for valeur in soldes], "previsions": [float(valeur) for valeur in previsions],
                "entrees": [float(entrees[m]) for m in mois], "sorties": [float(sorties[m]) for m in mois], "seuil": float(seuil) if seuil is not None else None,
            },
        }

    def Get_label(self, mois, aujourdhui):
        label = NOMS_MOIS[mois.month - 1]
        return label if mois.year == aujourdhui.year else "%s %02d" % (label, mois.year % 100)

    def Get_flux_futurs(self, idcomptes, operations, aujourdhui, date_max):
        """ Mouvements à venir, triés par date : opérations déjà saisies et échéances des opérations récurrentes.
        Une échéance en retard est comptée le lendemain """
        flux = [(date, montant if type_operation == "credit" else -montant) for type_operation, date, montant in operations.filter(date__gt=aujourdhui, date__lte=date_max).values_list("type", "date", "montant")]
        for recurrence in ComptaRecurrence.objects.filter(compte_id__in=idcomptes, prochaine_echeance__lte=date_max):
            montant = recurrence.montant if recurrence.type == "credit" else -recurrence.montant
            flux.extend([(max(echeance, aujourdhui + datetime.timedelta(days=1)), montant) for echeance in recurrence.Get_echeances(date_max=date_max)])
        return sorted(flux, key=lambda x: x[0])
