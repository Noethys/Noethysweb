# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, decimal, datetime
from django.db.models import Count, Min
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.views.generic import TemplateView
from core.models import AchatArticle, ComptaCategorie, ComptaCategorieBudget, ComptaOperation, ComptaReleve, ComptaBudget
from core.utils import utils_structures
from core.views.base import CustomView
from comptabilite.forms.suivi_tresorerie import Formulaire as Formulaire_parametres
from comptabilite.utils import utils_compta, utils_depots_tresorerie, utils_recurrences
from comptabilite.views import suivi_budget, suivi_tresorerie

NBRE_JOURS_ACHATS = 7


class View(CustomView, TemplateView):
    """ Chaque bloc n'est calculé et affiché que si l'utilisateur a accès à la page correspondante """
    menu_code = "comptabilite_tableau_bord"
    template_name = "comptabilite/tableau_bord.html"

    def Autoriser(self, code=""):
        return self.request.user.has_perm("core.%s" % code)

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context["page_titre"] = "Synthèse comptable"
        context["afficher_menu_brothers"] = True
        self.aujourdhui = datetime.date.today()
        self.comptes = list(utils_compta.Get_comptes(self.request.user))
        self.compte_defaut = next((compte for compte in self.comptes if compte.defaut), self.comptes[0] if self.comptes else None)
        context["compte_defaut"] = self.compte_defaut
        self.budgets = self.Get_budgets() if self.Autoriser("suivi_budget") else None

        context["budgets"] = self.budgets
        context["taches"] = self.Get_taches()
        if self.comptes and self.Autoriser("suivi_tresorerie"):
            context["tresorerie"] = self.Get_tresorerie()
            if "form_parametres" not in context:
                context["form_parametres"] = Formulaire_parametres(request=self.request, avec_periode=False, initial=suivi_tresorerie.Get_parametres_memorises(self.request.user, self.comptes))
        if self.comptes and (self.Autoriser("comptabilite_liste_comptes") or self.Autoriser("suivi_tresorerie")):
            context["comptes"], context["total_comptes"] = self.Get_comptes()
        if self.comptes and self.Autoriser("operations_tresorerie_liste"):
            context["operations"] = [{"operation": op, "montant": utils_compta.Formate(op.montant if op.type == "credit" else -op.montant, signe=True)}
                                     for op in ComptaOperation.objects.select_related("tiers", "compte").filter(compte__in=self.comptes, date__lte=self.aujourdhui).order_by("-date", "-pk")[:8]]
        return context

    def post(self, request, *args, **kwargs):
        """ Paramètres de la trésorerie, partagés avec la page Suivi de la trésorerie """
        if self.Autoriser("suivi_tresorerie"):
            form = Formulaire_parametres(request.POST, request=request, avec_periode=False)
            if not form.is_valid():
                return self.render_to_response(self.get_context_data(form_parametres=form))
            suivi_tresorerie.Memoriser_parametres(request.user, form.cleaned_data)
        return HttpResponseRedirect(reverse("comptabilite_tableau_bord"))

    def Get_tresorerie(self):
        """ Mêmes calculs et mêmes paramètres que la page Suivi de la trésorerie """
        resultats = suivi_tresorerie.View().Get_resultats(suivi_tresorerie.Get_parametres_memorises(self.request.user, self.comptes))
        graphiques = resultats["graphiques"]
        for cle in ("entrees", "sorties"):
            resultats["%s_mois" % cle] = utils_compta.Formate(graphiques[cle][-1])
            resultats["%s_mois_precedent" % cle] = utils_compta.Formate(graphiques[cle][-2])
        resultats["graphiques"] = json.dumps(graphiques)
        return resultats

    def Get_comptes(self):
        lignes, total_jour, total_pointe = [], decimal.Decimal(0), decimal.Decimal(0)
        derniers_releves = {}
        for releve in ComptaReleve.objects.filter(compte__in=self.comptes).order_by("date_fin", "pk"):
            derniers_releves[releve.compte_id] = releve
        for compte in self.comptes:
            solde_jour = utils_compta.Get_solde_comptes([compte], self.aujourdhui)
            solde_pointe = utils_compta.Get_solde_comptes([compte], pointe=True)
            total_jour += solde_jour
            total_pointe += solde_pointe
            lignes.append({"compte": compte, "solde_jour": utils_compta.Formate(solde_jour), "solde_pointe": utils_compta.Formate(solde_pointe), "releve": derniers_releves.get(compte.pk)})
        return lignes, {"solde_jour": utils_compta.Formate(total_jour), "solde_pointe": utils_compta.Formate(total_pointe)}

    def Get_budgets(self):
        """ Budgets de la période en cours, arrêtés à la date du jour comme dans la page Suivi du budget """
        dict_types = dict(ComptaCategorie.objects.values_list("pk", "type"))
        dict_noms = dict(ComptaCategorie.objects.values_list("pk", "nom"))
        resultats = []
        for budget in ComptaBudget.objects.filter(utils_structures.Get_condition(self.request.user), date_debut__lte=self.aujourdhui, date_fin__gte=self.aujourdhui).order_by("nom"):
            realise = suivi_budget.View().Get_realise(budget, self.aujourdhui)
            budgete = {}
            for idcategorie, montant in ComptaCategorieBudget.objects.filter(budget=budget).values_list("categorie_id", "montant"):
                budgete[idcategorie] = budgete.get(idcategorie, decimal.Decimal(0)) + montant
            jauges = []
            depassements = sorted([dict_noms[pk] for pk, montant in budgete.items() if dict_types[pk] == "debit" and realise.get(pk, 0) > montant])
            for type_categorie, label in (("debit", "dépenses"), ("credit", "recettes")):
                total = sum([montant for pk, montant in budgete.items() if dict_types[pk] == type_categorie])
                if total:
                    pourcentage = float(sum([realise.get(pk, 0) for pk in budgete if dict_types[pk] == type_categorie]) * 100 / total)
                    jauges.append({"label": "%s, %s" % (budget.nom, label), "pourcentage": pourcentage, "largeur": "%.1f" % min(max(pourcentage, 0), 100),
                                   "depassements": depassements if type_categorie == "debit" else []})
            duree = (budget.date_fin - budget.date_debut).days + 1
            resultats.append({"budget": budget, "jauges": jauges, "depassements": depassements, "ecoule": "%.1f" % (((self.aujourdhui - budget.date_debut).days + 1) * 100.0 / duree)})
        # Les budgets avec dépassement en premier
        return sorted(resultats, key=lambda x: not x["depassements"])

    def Get_taches(self):
        taches = []

        def Ajouter(icone, titre, detail, bouton, url):
            taches.append({"icone": icone, "titre": titre, "detail": detail, "bouton": bouton, "url": url})

        def Pluriel(nbre, singulier, pluriel):
            return "%d %s" % (nbre, pluriel if nbre > 1 else singulier)

        # Opérations récurrentes
        if self.Autoriser("operations_recurrentes_liste"):
            recurrences = list(utils_recurrences.Get_a_enregistrer(self.request.user))
            if recurrences:
                nbre = sum([len(list(recurrence.Get_echeances(date_max=self.aujourdhui))) for recurrence in recurrences])
                Ajouter("repeat", Pluriel(nbre, "opération récurrente à enregistrer", "opérations récurrentes à enregistrer"),
                        "%s, échéance du %s" % (recurrences[0].libelle, recurrences[0].prochaine_echeance.strftime("%d/%m/%Y")), "Enregistrer", reverse("operations_recurrentes_liste"))

        # Dépôts de règlements : uniquement si l'utilisateur a déjà utilisé la page de reprise
        if self.Autoriser("depots_tresorerie"):
            date_min = utils_depots_tresorerie.Get_parametres(self.request.user)["date_min"]
            if date_min:
                depots = utils_depots_tresorerie.Get_a_reprendre(self.request.user, date_min)
                if depots:
                    Ajouter("download", Pluriel(len(depots), "dépôt de règlements à reprendre", "dépôts de règlements à reprendre"),
                            "Total : %s" % utils_compta.Formate(sum([depot.total for depot in depots])), "Reprendre", reverse("depots_tresorerie"))
                ecarts = utils_depots_tresorerie.Get_ecarts(self.request.user)
                if ecarts:
                    Ajouter("exclamation-triangle", Pluriel(len(ecarts), "dépôt modifié depuis sa reprise", "dépôts modifiés depuis leur reprise"),
                            "%s, %s" % (ecarts[0].nom, ecarts[0].date.strftime("%d/%m/%Y")), "Voir", reverse("depots_tresorerie"))

        # Opérations à pointer : uniquement pour les comptes sur lesquels le rapprochement est utilisé
        if self.Autoriser("rapprochements_liste"):
            idcomptes = set(ComptaReleve.objects.filter(compte__in=self.comptes).values_list("compte_id", flat=True))
            stats = ComptaOperation.objects.filter(compte_id__in=idcomptes, releve__isnull=True, date__lte=self.aujourdhui).aggregate(nbre=Count("pk"), date=Min("date"))
            if stats["nbre"]:
                releves = list(ComptaReleve.objects.filter(compte_id__in=idcomptes, verrouille=False).order_by("-date_fin")[:2])
                url = reverse("rapprochements_consulter", args=[releves[0].pk]) if len(releves) == 1 else reverse("rapprochements_liste")
                Ajouter("check-square-o", Pluriel(stats["nbre"], "opération à pointer", "opérations à pointer"), "La plus ancienne date du %s" % stats["date"].strftime("%d/%m/%Y"), "Pointer", url)

        # Budgets dépassés
        depasses = [budget for budget in self.budgets or [] if budget["depassements"]]
        if depasses:
            noms = depasses[0]["depassements"]
            Ajouter("tasks", Pluriel(len(depasses), "budget avec dépassement", "budgets avec dépassement"),
                    "%s : %s%s" % (depasses[0]["budget"].nom, ", ".join(noms[:2]), "..." if len(noms) > 2 else ""), "Voir", "%s?budget=%d" % (reverse("suivi_budget"), depasses[0]["budget"].pk))

        # Achats
        if self.Autoriser("achats_demandes_liste"):
            date_max = self.aujourdhui + datetime.timedelta(days=NBRE_JOURS_ACHATS)
            articles = AchatArticle.objects.select_related("demande").filter(utils_structures.Get_condition(self.request.user, "demande__structure"), demande__date_echeance__lte=date_max, achete=False).order_by("demande__date_echeance", "pk")
            nbre = articles.count()
            if nbre:
                demande = articles[0].demande
                Ajouter("shopping-cart", "%s avant le %s" % (Pluriel(nbre, "achat à faire", "achats à faire"), date_max.strftime("%d/%m/%Y")),
                        "Demande la plus urgente : %s, %s" % (demande.libelle or "sans libellé", demande.date_echeance.strftime("%d/%m/%Y")), "Voir", reverse("achats_demandes_modifier", args=[demande.pk]))
        return taches
