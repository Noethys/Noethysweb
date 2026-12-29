# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django.contrib import messages
from django.db import transaction
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.views.generic import TemplateView
from core.models import ComptaCloture, ComptaOperation, ComptaRecurrence, Depot
from core.utils import utils_historique
from core.views.base import CustomView
from comptabilite.forms.cloture_exercice import Formulaire
from comptabilite.utils import utils_cloture, utils_compta, utils_depots_tresorerie


class View(CustomView, TemplateView):
    menu_code = "cloture_exercice"
    template_name = "comptabilite/cloture_exercice.html"

    def Get_date_defaut(self):
        return datetime.date(datetime.date.today().year - 1, 12, 31)

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context["page_titre"] = "Clôture d'exercice"
        context["afficher_menu_brothers"] = True
        # Date à contrôler
        try:
            date = datetime.date.fromisoformat(self.request.GET.get("date", ""))
        except ValueError:
            date = self.Get_date_defaut()
        context["date"] = date
        context["form"] = Formulaire(request=self.request, initial={"date": date})
        context["comptes"] = self.Get_comptes(date)
        return context

    def Get_comptes(self, date=None):
        comptes = list(utils_compta.Get_comptes(self.request.user))
        clotures = {}
        for cloture in ComptaCloture.objects.select_related("utilisateur").filter(compte__in=comptes).order_by("date", "pk"):
            clotures[cloture.compte_id] = cloture
        # Dépôts non repris : uniquement si la reprise est utilisée
        date_min = utils_depots_tresorerie.Get_parametres(self.request.user)["date_min"]
        depots = [depot for depot in utils_depots_tresorerie.Get_a_reprendre(self.request.user, date_min) if depot.date <= date] if date_min else []

        for compte in comptes:
            compte.cloture = clotures.get(compte.pk)
            compte.deja_clos = bool(compte.cloture and compte.cloture.date >= date)
            operations = ComptaOperation.objects.filter(compte=compte, date__lte=date)
            compte.solde = utils_compta.Formate(utils_compta.Get_solde_comptes([compte], date))
            controles = [
                (operations.filter(virement__isnull=True, comptaventilation__isnull=True).count(), "opération sans ventilation", "opérations sans ventilation"),
                (operations.filter(releve__isnull=True).count(), "opération non pointée", "opérations non pointées"),
                (ComptaRecurrence.objects.filter(compte=compte, prochaine_echeance__lte=date).count(), "opération récurrente à enregistrer", "opérations récurrentes à enregistrer"),
                (len([depot for depot in depots if depot.compte_id == compte.pk]), "dépôt de règlements à reprendre", "dépôts de règlements à reprendre"),
            ]
            compte.controles = ["%d %s" % (nbre, pluriel if nbre > 1 else singulier) for nbre, singulier, pluriel in controles if nbre]
        return comptes

    def post(self, request, *args, **kwargs):
        action, _, idcloture = request.POST.get("action", "").partition("_")
        if action == "rouvrir" and idcloture.isdigit():
            self.Rouvrir(int(idcloture))
            return HttpResponseRedirect(reverse("cloture_exercice"))
        form = Formulaire(request.POST, request=request)
        if not form.is_valid():
            messages.add_message(request, messages.ERROR, form.errors["date"][0] if "date" in form.errors else "Vérifiez la date.")
            return HttpResponseRedirect(reverse("cloture_exercice"))
        if action == "cloturer":
            self.Cloturer(form.cleaned_data["date"])
        return HttpResponseRedirect("%s?date=%s" % (reverse("cloture_exercice"), form.cleaned_data["date"]))

    @transaction.atomic
    def Cloturer(self, date=None):
        idcomptes = [int(pk) for pk in self.request.POST.getlist("comptes") if pk.isdigit()]
        dates = utils_cloture.Get_dates()
        nbre = 0
        for compte in utils_compta.Get_comptes(self.request.user).filter(pk__in=idcomptes):
            if compte.pk in dates and dates[compte.pk] >= date:
                continue
            cloture = ComptaCloture.objects.create(compte=compte, date=date, utilisateur=self.request.user)
            self.Ajouter_historique("Clôture d'exercice", cloture)
            nbre += 1
        if nbre:
            messages.add_message(self.request, messages.SUCCESS, "%s jusqu'au %s" % ("%d comptes clos" % nbre if nbre > 1 else "1 compte clos", date.strftime("%d/%m/%Y")))
        else:
            messages.add_message(self.request, messages.WARNING, "Cochez au moins un compte qui n'est pas déjà clos à cette date.")

    def Rouvrir(self, idcloture=None):
        """ Seule la dernière clôture d'un compte peut être annulée : la précédente s'applique de nouveau """
        cloture = ComptaCloture.objects.select_related("compte").filter(pk=idcloture, compte__in=utils_compta.Get_comptes(self.request.user)).first()
        if not cloture or cloture.date != utils_cloture.Get_date(cloture.compte_id):
            messages.add_message(self.request, messages.WARNING, "Cette clôture a déjà été annulée ou n'est plus la dernière.")
            return
        self.Ajouter_historique("Annulation d'une clôture d'exercice", cloture)
        compte = cloture.compte
        cloture.delete()
        date = utils_cloture.Get_date(compte.pk)
        messages.add_message(self.request, messages.SUCCESS, "Exercice rouvert pour le compte '%s'%s" % (compte.nom, ". Il reste clos jusqu'au %s" % date.strftime("%d/%m/%Y") if date else ""))

    def Ajouter_historique(self, titre="", cloture=None):
        utils_historique.Ajouter(titre=titre, detail="%s, %s" % (cloture.compte.nom, cloture.date.strftime("%d/%m/%Y")), utilisateur=self.request.user, objet="Clôture d'exercice", idobjet=cloture.pk, classe="ComptaCloture")
