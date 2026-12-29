# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, decimal, datetime
from django.views.generic import TemplateView
from django.db.models import Q, Sum
from core.views.base import CustomView
from core.models import ComptaVentilation, ComptaOperationBudgetaire, ComptaCategorieBudget, ComptaCategorie
from comptabilite.forms.suivi_budget import Formulaire
from comptabilite.utils import utils_compta, utils_recettes

ZERO = decimal.Decimal(0)


class View(CustomView, TemplateView):
    menu_code = "suivi_budget"
    template_name = "comptabilite/suivi_budget.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context['page_titre'] = "Suivi du budget"
        context['afficher_menu_brothers'] = True
        return context

    def get(self, request, *args, **kwargs):
        # A l'ouverture, on affiche directement le budget de la période en cours
        form = Formulaire(request=request)
        idbudget = request.GET.get("budget", "")
        budget = (form.fields["budget"].queryset.filter(pk=idbudget).first() if idbudget.isdigit() else None) or form.Get_budget_defaut()
        if not budget:
            return self.render_to_response(self.get_context_data(form_parametres=form))
        form.initial["budget"] = budget
        return self.Afficher(form, {"budget": budget, "budget_comparaison": None, "date_arret": datetime.date.today(), "recettes_familles": "", "afficher_categories_non_budgetees": False})

    def post(self, request, **kwargs):
        form = Formulaire(request.POST, request=self.request)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form_parametres=form))
        return self.Afficher(form, form.cleaned_data)

    def Afficher(self, form, parametres):
        resultats = self.Get_resultats(parametres, actualiser="recalculer" in self.request.POST)
        resultats["liste_lignes"] = json.dumps(resultats["liste_lignes"])
        return self.render_to_response(self.get_context_data(form_parametres=form, resultats=resultats, budget=parametres["budget"]))

    def Get_condition(self, budget=None, date_arret=None):
        date_fin = min(budget.date_fin, date_arret) if date_arret else budget.date_fin
        return Q(analytique__in=budget.analytiques.all(), date_budget__range=[budget.date_debut, date_fin])

    def Get_realise(self, budget=None, date_arret=None, recettes=None):
        """ Total réalisé par catégorie, avec les recettes automatiques du budget """
        recettes = recettes or utils_recettes.Recettes(budget, date_arret)
        dict_realise = recettes.Get_montants()
        for modele in (ComptaVentilation, ComptaOperationBudgetaire):
            for ventilation in recettes.Filtrer(modele.objects.filter(self.Get_condition(budget, date_arret))).values("categorie").annotate(total=Sum("montant")):
                dict_realise[ventilation["categorie"]] = dict_realise.get(ventilation["categorie"], ZERO) + ventilation["total"]
        return dict_realise

    def Get_details(self, budget=None, date_arret=None, recettes=None):
        """ Lignes affichées sous chaque catégorie : {idcategorie: [(libellé, montant)]} """
        condition, operations = self.Get_condition(budget, date_arret), {}
        for v in recettes.Filtrer(ComptaVentilation.objects.select_related("operation", "operation__tiers").filter(condition)):
            operations.setdefault(v.categorie_id, []).append((v.date_budget, v.operation.libelle, v.operation.tiers.nom if v.operation.tiers else "", v.montant))
        for o in recettes.Filtrer(ComptaOperationBudgetaire.objects.filter(condition)):
            operations.setdefault(o.categorie_id, []).append((o.date_budget, o.libelle or "Opération budgétaire", "", o.montant))
        details = {idcategorie: [("%s   %s%s" % (date.strftime("%d/%m/%Y"), libelle, " (%s)" % tiers if tiers else ""), montant) for date, libelle, tiers, montant in sorted(lignes, key=lambda x: (x[0], x[1]))]
                   for idcategorie, lignes in operations.items()}
        # Recettes automatiques
        non_comptees = recettes.Get_operations_non_comptees() if recettes.lignes else {}
        for idcategorie, ligne in recettes.lignes.items():
            details[idcategorie] = list(ligne["details"])
            if ligne["erreur"]:
                details[idcategorie].append((ligne["erreur"], None))
            if idcategorie in non_comptees:
                details[idcategorie].append(("%s : %s" % ("Déjà reçu" if ligne["source"] == "calcul" else "Opérations saisies", utils_recettes.Formater_operations(*non_comptees[idcategorie])), None))
        return details

    def Get_recettes_automatiques(self, recettes=None):
        """ Cadre Recettes automatiques """
        if not recettes.lignes:
            return None
        mode = dict(utils_recettes.MODES)[recettes.mode]
        lignes, total, avertissements = [], {"montant": ZERO, "recu": ZERO, "reste": ZERO}, []
        for ligne in sorted(recettes.lignes.values(), key=lambda x: x["categorie"].nom.lower()):
            for cle in total:
                total[cle] += ligne[cle]
            lignes.append({"nom": ligne["categorie"].nom, "source": ligne["source"], "label": "Familles, %s" % mode.lower() if ligne["source"] == "familles" else "Calcul, estimé",
                           "erreur": ligne["erreur"], **{cle: utils_compta.Formate(ligne[cle]) for cle in total}})
        dates = [ligne["date_calcul"] for ligne in recettes.lignes.values() if ligne["date_calcul"]]

        def Lister(montants):
            return ", ".join(["%s (%s)" % (nom, utils_compta.Formate(montant)) for nom, montant in list(montants.items())[:6]]) + ("..." if len(montants) > 6 else "")

        non_associes = recettes.Get_non_associes(self.request.user)
        if non_associes:
            avertissements.append({"texte": "Recettes des familles qui ne sont associées à aucune catégorie : %s." % Lister(non_associes), "associer": True})
        if recettes.autres_categories:
            avertissements.append({"texte": "Recettes des familles non comptées, car la source de leur catégorie n'est pas « Recettes familles » dans ce budget : %s." % Lister(recettes.autres_categories)})
        depots = recettes.Get_depots_non_comptes()
        if depots[1]:
            avertissements.append({"texte": "Reprise des dépôts de règlements : %s, pour ne pas compter ces recettes deux fois." % utils_recettes.Formater_operations(*depots)})
        if recettes.avec_familles and recettes.mode == "encaisse":
            non_ventile = utils_recettes.Get_non_ventile(self.request.user, recettes.date_debut, recettes.date_fin)
            if non_ventile:
                avertissements.append({"texte": "Règlements de la période sans prestation associée, toutes activités confondues : %s. Ils ne sont pas comptés." % utils_compta.Formate(non_ventile)})
        return {"lignes": lignes, "total": {cle: utils_compta.Formate(valeur) for cle, valeur in total.items()}, "date_calcul": min(dates) if dates else None, "avertissements": avertissements}

    def Get_resultats(self, parametres={}, actualiser=False):
        budget, date_arret = parametres["budget"], parametres.get("date_arret")
        comparaison = parametres.get("budget_comparaison")
        dict_categories = {categorie.pk: categorie for categorie in ComptaCategorie.objects.all()}
        mode_familles = parametres.get("recettes_familles") or None
        recettes = utils_recettes.Recettes(budget, date_arret, mode_familles, actualiser)
        dict_realise = self.Get_realise(budget, date_arret, recettes)
        details = self.Get_details(budget, date_arret, recettes)
        mentions = {idcategorie: "estimé" if ligne["source"] == "calcul" else dict(utils_recettes.MODES)[recettes.mode].lower() for idcategorie, ligne in recettes.lignes.items()}

        # Une même catégorie peut avoir été saisie plusieurs fois dans un budget
        dict_budgete = {}
        for ligne in ComptaCategorieBudget.objects.filter(budget=budget):
            dict_budgete[ligne.categorie_id] = dict_budgete.get(ligne.categorie_id, ZERO) + ligne.montant

        # Budget de comparaison : arrêté au même nombre de jours depuis le début de sa période
        dict_comparaison, date_comparaison = {}, None
        if comparaison:
            date_comparaison = comparaison.date_fin
            if date_arret and date_arret < budget.date_fin:
                date_comparaison = min(comparaison.date_fin, comparaison.date_debut + (date_arret - budget.date_debut))
            dict_comparaison = self.Get_realise(comparaison, date_comparaison, utils_recettes.Recettes(comparaison, date_comparaison, mode_familles))

        # Part de la période écoulée
        duree = (budget.date_fin - budget.date_debut).days + 1
        ecoule = min(max(((date_arret or budget.date_fin) - budget.date_debut).days + 1, 0), duree) * 100.0 / duree

        # Catégories à afficher
        idcategories = set(dict_budgete)
        nbre_non_budgetees = len([1 for idcategorie, montant in dict_realise.items() if idcategorie not in dict_budgete and montant])
        if parametres.get("afficher_categories_non_budgetees"):
            idcategories |= set(dict_realise) | set(dict_comparaison)
        categories = sorted([dict_categories[idcategorie] for idcategorie in idcategories], key=lambda x: (x.type != "debit", x.nom.lower()))

        lignes, totaux, depassements = [], {}, []
        for type_categorie, label in (("debit", "Débit"), ("credit", "Crédit")):
            total = totaux[type_categorie] = {"realise": ZERO, "budgete": ZERO, "comparaison": ZERO}
            categories_type = [categorie for categorie in categories if categorie.type == type_categorie]
            if not categories_type:
                continue
            ligne_total = {"id": "total_%s" % type_categorie, "pid": 0, "regroupement": True, "label": label}
            lignes.append(ligne_total)

            for categorie in categories_type:
                realise, budgete, compare = dict_realise.get(categorie.pk, ZERO), dict_budgete.get(categorie.pk, ZERO), dict_comparaison.get(categorie.pk, ZERO)
                total["realise"] += realise
                total["budgete"] += budgete
                total["comparaison"] += compare
                depasse = type_categorie == "debit" and categorie.pk in dict_budgete and realise > budgete
                if depasse:
                    depassements.append(categorie.nom)
                lignes.append({"id": "cat_%d" % categorie.pk, "pid": ligne_total["id"], "regroupement": False, "categorie": True, "label": categorie.nom, "mention": mentions.get(categorie.pk),
                               "depasse": depasse, "non_budgetee": categorie.pk not in dict_budgete, **self.Get_valeurs(type_categorie, realise, budgete, compare)})
                for index, (libelle, montant) in enumerate(details.get(categorie.pk, [])):
                    lignes.append({"id": "ope_%d_%d" % (categorie.pk, index), "pid": "cat_%d" % categorie.pk, "regroupement": False, "detail": True,
                                   "label": libelle, "realise": float(montant) if montant is not None else None})
            ligne_total.update(self.Get_valeurs(type_categorie, **{"realise": total["realise"], "budgete": total["budgete"], "compare": total["comparaison"]}))

        # Résultat
        resultat = {cle: totaux["credit"][cle] - totaux["debit"][cle] for cle in ("realise", "budgete", "comparaison")}
        if lignes:
            lignes.append({"id": "resultat", "pid": 0, "regroupement": True, "label": "Résultat", **self.Get_valeurs("credit", resultat["realise"], resultat["budgete"], resultat["comparaison"]), "pourcentage": None})

        def Pourcentage(total):
            return ("%.1f %% du budget" % (total["realise"] * 100 / total["budgete"])).replace(".", ",") if total["budgete"] else "Non budgété"

        return {
            "liste_lignes": lignes, "ecoule": round(ecoule, 1), "date_arret": date_arret, "nbre_non_budgetees": nbre_non_budgetees if not parametres.get("afficher_categories_non_budgetees") else 0,
            "comparaison": comparaison, "date_comparaison": date_comparaison,
            "depenses": utils_compta.Formate(totaux["debit"]["realise"]), "depenses_detail": Pourcentage(totaux["debit"]),
            "recettes": utils_compta.Formate(totaux["credit"]["realise"]), "recettes_detail": Pourcentage(totaux["credit"]),
            "resultat": utils_compta.Formate(resultat["realise"], signe=True), "resultat_positif": resultat["realise"] >= 0, "resultat_prevu": utils_compta.Formate(resultat["budgete"], signe=True),
            "depassements": depassements, "recettes_auto": self.Get_recettes_automatiques(recettes),
        }

    def Get_valeurs(self, type_categorie=None, realise=ZERO, budgete=ZERO, compare=ZERO):
        return {"realise": float(realise), "budgete": float(budgete), "comparaison": float(compare),
                "pourcentage": round(float(realise) * 100 / float(budgete), 1) if budgete else None,
                "ecart": float((budgete - realise) if type_categorie == "debit" else (realise - budgete))}
