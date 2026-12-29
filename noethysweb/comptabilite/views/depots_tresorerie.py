# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import decimal, datetime
from dateutil.relativedelta import relativedelta
from django.contrib import messages
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.views.generic import TemplateView
from core.models import ComptaOperation, Depot
from core.utils import utils_preferences, utils_structures
from core.views.base import CustomView
from comptabilite.forms.depots_tresorerie import Formulaire
from comptabilite.utils import utils_compta, utils_depots_tresorerie

ONGLETS = [("reprendre", "À reprendre"), ("repris", "Repris"), ("ignores", "Ignorés")]


class View(CustomView, TemplateView):
    """ Crée les opérations de trésorerie à partir des dépôts de règlements """
    menu_code = "depots_tresorerie"
    template_name = "comptabilite/depots_tresorerie.html"

    def Get_onglet(self):
        onglet = self.request.GET.get("onglet")
        return onglet if onglet in dict(ONGLETS) else "reprendre"

    def Get_parametres(self):
        parametres = utils_depots_tresorerie.Get_parametres(self.request.user)
        parametres["date_min"] = parametres["date_min"] or (datetime.date.today() - relativedelta(months=3)).replace(day=1)
        return parametres

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context["page_titre"] = "Reprise des dépôts de règlements"
        context["afficher_menu_brothers"] = True
        utilisateur, onglet, parametres = self.request.user, self.Get_onglet(), self.Get_parametres()
        date_min = parametres["date_min"]
        context["form"] = Formulaire(request=self.request, initial=parametres)
        context["monnaie"] = utils_preferences.Get_symbole_monnaie()

        # Dépôts de l'onglet
        listes = {
            "reprendre": utils_depots_tresorerie.Get_a_reprendre(utilisateur, date_min),
            "repris": utils_depots_tresorerie.Get_depots(utilisateur, date__gte=date_min, operation_tresorerie__isnull=False),
            "ignores": utils_depots_tresorerie.Get_depots(utilisateur, date__gte=date_min, operation_tresorerie__isnull=True, ignorer_tresorerie=True),
        }
        context["onglet"] = onglet
        context["onglets"] = [{"code": code, "label": label, "nbre": len(listes[code])} for code, label in ONGLETS]
        context["depots"] = listes[onglet]
        if onglet == "reprendre":
            utils_depots_tresorerie.Associer_correspondances(context["depots"])
        context["ecarts"] = utils_depots_tresorerie.Get_ecarts(utilisateur)
        for depot in context["ecarts"]:
            depot.blocage = utils_depots_tresorerie.Get_blocage(depot)
            depot.montant_operation = utils_compta.Formate(depot.operation_tresorerie.montant)
        for depot in context["depots"] + context["ecarts"]:
            depot.total_formate = utils_compta.Formate(depot.total)
        return context

    def post(self, request, *args, **kwargs):
        url = "%s?onglet=%s" % (reverse("depots_tresorerie"), self.Get_onglet())
        form = Formulaire(request.POST, request=request)
        if not form.is_valid():
            messages.add_message(request, messages.ERROR, "Vérifiez la date, la catégorie et le poste analytique.")
            return HttpResponseRedirect(url)
        utils_depots_tresorerie.Set_parametres(request.user, **form.cleaned_data)

        # Action transmise sous la forme action ou action_iddepot
        action, _, iddepot = request.POST.get("action", "").partition("_")
        if action == "reprendre":
            self.Reprendre(form.cleaned_data["categorie"], form.cleaned_data["analytique"])
        elif action in ("ignorer", "retablir", "maj", "delier") and iddepot.isdigit():
            self.Traiter_depot(action, int(iddepot))
        return HttpResponseRedirect(url)

    def Get_montant(self, iddepot):
        """ Montant affiché dans la page : permet de détecter une modification du dépôt entre-temps """
        try:
            return decimal.Decimal(self.request.POST.get("montant_%d" % iddepot, ""))
        except decimal.InvalidOperation:
            return None

    def Reprendre(self, categorie=None, analytique=None):
        selections = [(int(pk), self.request.POST.get("operation_%s" % pk, "")) for pk in self.request.POST.getlist("depots") if pk.isdigit()]
        if not selections:
            messages.add_message(self.request, messages.ERROR, "Cochez au moins un dépôt.")
            return
        if any(not idoperation for pk, idoperation in selections) and not (categorie and analytique):
            messages.add_message(self.request, messages.ERROR, "Choisissez la catégorie et le poste analytique des opérations à créer.")
            return
        nbre_crees, nbre_relies, nbre_refus = 0, 0, 0
        for iddepot, idoperation in selections:
            if not utils_depots_tresorerie.Reprendre(self.request.user, iddepot, self.Get_montant(iddepot), int(idoperation) if idoperation.isdigit() else None, categorie, analytique):
                nbre_refus += 1
            elif idoperation:
                nbre_relies += 1
            else:
                nbre_crees += 1
        if nbre_crees:
            messages.add_message(self.request, messages.SUCCESS, "%d opérations créées" % nbre_crees if nbre_crees > 1 else "1 opération créée")
        if nbre_relies:
            messages.add_message(self.request, messages.SUCCESS, "%d dépôts reliés à une opération existante" % nbre_relies if nbre_relies > 1 else "1 dépôt relié à une opération existante")
        if nbre_refus:
            messages.add_message(self.request, messages.WARNING, "%s : les données ont changé depuis l'affichage de la page. Vérifiez la liste." % ("%d dépôts non repris" % nbre_refus if nbre_refus > 1 else "1 dépôt non repris"))

    def Traiter_depot(self, action="", iddepot=None):
        depots = Depot.objects.filter(utils_structures.Get_condition(self.request.user, "compte__structure"), pk=iddepot)
        if action == "maj":
            resultat, texte = utils_depots_tresorerie.Mettre_a_jour(self.request.user, iddepot, self.Get_montant(iddepot)), "Opération mise à jour"
        elif action == "delier":
            resultat, texte = ComptaOperation.objects.filter(depot__in=depots).update(depot=None), "Dépôt délié : l'opération de trésorerie a été conservée"
        else:
            resultat = depots.filter(operation_tresorerie__isnull=True).update(ignorer_tresorerie=action == "ignorer")
            texte = "Dépôt ignoré" if action == "ignorer" else "Dépôt rétabli"
        if resultat:
            messages.add_message(self.request, messages.SUCCESS, texte)
        else:
            messages.add_message(self.request, messages.WARNING, "Action impossible : les données ont changé depuis l'affichage de la page.")
