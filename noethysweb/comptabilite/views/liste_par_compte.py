# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.db.models import Count, Q, QuerySet
from core.models import CompteBancaire
from core.utils import utils_structures
from comptabilite.utils import utils_compta, utils_periodes


def Trier_par_date(resultats, champ_date="date"):
    """ A utiliser dans la fonction sort du datatable : du plus récent au plus ancien, les opérations d'une même date suivent aussi cet ordre """
    if not isinstance(resultats, QuerySet):
        return resultats
    tri = resultats.query.order_by
    return resultats.order_by(*tri[:-1], "-pk") if tri[:1] == ("-%s" % champ_date,) else resultats


class Liste_par_compte():
    """ Base commune aux listes de la comptabilité (opérations, virements, relevés) : choix du compte, période et filtres rapides.
    A placer en premier. La catégorie 0 dans l'adresse correspond à tous les comptes.
    tous_par_defaut : affiche tous les comptes si l'adresse n'indique pas de compte """
    modele_categorie = CompteBancaire
    tous_par_defaut = False
    avec_periode = True
    nom_element = "opération"
    champ_date = "date"
    nom_periode = "operations_tresorerie"
    periode_avec_budgets = False
    FILTRES = [("", "Toutes")]

    def Get_operations(self):
        """ A surcharger : opérations du compte, avec les filtres personnalisés de la liste """
        return self.model.objects.filter(self.Get_condition_comptes() & self.Get_filtres("Q"))

    def Get_condition_filtre(self, filtre=""):
        """ A surcharger : condition de chaque filtre rapide """
        return Q()

    def Est_tous_comptes(self):
        return not self.kwargs.get("categorie") if self.tous_par_defaut else self.kwargs.get("categorie") == 0

    def Get_condition_comptes(self):
        return utils_structures.Get_condition(self.request.user, "compte__structure") if self.Est_tous_comptes() else Q(compte=self.kwargs.get("categorie") or self.Get_categorie())

    def Get_filtre(self):
        filtre = self.request.GET.get("filtre")
        return filtre if filtre in dict(self.FILTRES) else ""

    def Get_periode(self):
        """ Période demandée dans l'adresse ou, à défaut, dernière période utilisée """
        if not self.avec_periode:
            return utils_periodes.Get_periode("tout")
        if not hasattr(self, "periode"):
            self.periode = utils_periodes.Get_periode(self.request.GET.get("periode", ""), self.request.user if self.periode_avec_budgets else None) \
                or utils_periodes.Get_periode_memorisee(self.request.user, self.nom_periode, self.periode_avec_budgets)
        return self.periode

    def Get_condition_periode(self):
        periode, condition = self.Get_periode(), Q()
        if periode["debut"]:
            condition &= Q(**{"%s__gte" % self.champ_date: periode["debut"]})
        if periode["fin"]:
            condition &= Q(**{"%s__lte" % self.champ_date: periode["fin"]})
        if periode["analytiques"] is not None:
            condition &= Q(analytique__in=periode["analytiques"])
        return condition

    def get_datatable_kwargs(self, **kwargs):
        """ Conserve la période et le filtre rapide lors du chargement des lignes """
        kwargs = super().get_datatable_kwargs(**kwargs)
        kwargs["url"] = "%s?periode=%s&filtre=%s" % (self.request.path, self.Get_periode()["code"], self.Get_filtre())
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['impression_introduction'] = ""
        context['impression_conclusion'] = ""
        context['afficher_menu_brothers'] = True
        context["tous_comptes"] = self.Est_tous_comptes()
        # Les boutons d'ajout sont placés à côté du choix du compte. L'introduction n'est utile que s'il n'y a pas de compte
        context["boutons_liste"] = []
        if self.tous_par_defaut:
            context["categorie"] = self.kwargs.get("categorie") or 0
            context["liste_categories"] = [(compte.pk, compte.nom) for compte in utils_compta.Get_comptes(self.request.user)]
        if context["liste_categories"]:
            context["box_introduction"] = ""

        # Période
        periode = self.Get_periode()
        if self.avec_periode and self.request.GET.get("periode"):
            utils_periodes.Memoriser_periode(self.request.user, periode, self.nom_periode)
        context["periode"] = periode
        context["choix_periodes"] = [(code, label) for code, label, debut, fin in utils_periodes.Get_choix()] if self.avec_periode else []
        context["choix_budgets"] = utils_periodes.Get_choix_budgets(self.request.user) if self.periode_avec_budgets else []

        # Filtres rapides
        context["nom_element"] = self.nom_element
        compteurs = self.Get_operations().filter(self.Get_condition_periode()).aggregate(**{"nbre_%s" % code: Count("pk", filter=self.Get_condition_filtre(code)) if code else Count("pk") for code, label in self.FILTRES})
        context["filtre"] = self.Get_filtre()
        context["filtres_rapides"] = [{"code": code, "label": label, "nbre": compteurs["nbre_%s" % code]} for code, label in self.FILTRES]
        context["nbre_hors_periode"] = self.Get_operations().count() - compteurs["nbre_"] if periode["debut"] or periode["fin"] else 0
        return context
