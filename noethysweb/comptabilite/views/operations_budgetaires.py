# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, decimal
from django.contrib import messages
from django.http import JsonResponse
from django.urls import reverse_lazy, reverse
from django.db.models import Count, Q, Sum
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from core.views.mydatatableview import MyDatatable, columns, helpers
from core.views import crud
from core.models import ComptaOperationBudgetaire, CompteBancaire
from core.utils import utils_structures
from comptabilite.forms.operations_budgetaires import Formulaire
from comptabilite.forms.operations_tresorerie_lot import Formulaire as Formulaire_lot
from comptabilite.utils import utils_cloture, utils_compta, utils_operations, utils_periodes
from comptabilite.utils.utils_rapprochements import Protection_verrouillage
from comptabilite.views.liste_par_compte import Liste_par_compte, Trier_par_date
from comptabilite.views.operations_tresorerie import Colonne_montant

# Nom sous lequel est mémorisée la période de la liste
NOM_PERIODE = "operations_budgetaires"


def Modifier_lot(request):
    """ Modifie la catégorie ou le poste analytique des opérations cochées """
    listepk = [int(pk) for pk in json.loads(request.POST.get("operations") or "[]")]
    utils_structures.Verifier(request, ComptaOperationBudgetaire, listepk, "compte__structure")
    if not listepk:
        return JsonResponse({"erreur": "Cochez au moins une opération."}, status=401)
    form = Formulaire_lot(request.POST, request=request, avec_tiers=False)
    if not form.is_valid():
        return JsonResponse({"erreur": " ".join([str(erreur) for erreurs in form.errors.values() for erreur in erreurs])}, status=401)
    operations = ComptaOperationBudgetaire.objects.filter(pk__in=listepk)
    nbre, ignorees = utils_operations.Modifier_lot_budgetaires(operations, utilisateur=request.user, categorie=form.cleaned_data["lot_categorie"], analytique=form.cleaned_data["lot_analytique"])
    return JsonResponse(utils_operations.Get_bilan_lot(nbre, ignorees))


class Page(crud.Page):
    model = ComptaOperationBudgetaire
    chemin_structure = "compte__structure"
    url_liste = "operations_budgetaires_liste"
    url_modifier = "operations_budgetaires_modifier"
    url_supprimer = "operations_budgetaires_supprimer"
    url_ajouter_debit = "operations_budgetaires_ajouter_debit"
    url_ajouter_credit = "operations_budgetaires_ajouter_credit"
    description_liste = "Voici ci-dessous la liste des opérations budgétaires."
    description_saisie = "Saisissez toutes les informations concernant l'opération à saisir et cliquez sur le bouton Enregistrer."
    objet_singulier = "une opération budgétaire"
    objet_pluriel = "des opérations budgétaires"

    def get_context_data(self, **kwargs):
        """ Context data spécial pour onglet """
        context = super(Page, self).get_context_data(**kwargs)
        if getattr(self, "type", None) == "debit":
            context["box_titre"] += " au débit"
        if getattr(self, "type", None) == "credit":
            context["box_titre"] += " au crédit"
        context["categorie"] = self.Get_categorie()
        context['label_categorie'] = "Compte"
        context['liste_categories'] = [(item.pk, item.nom) for item in CompteBancaire.objects.filter(Q(structure__in=self.request.user.structures.all()) | Q(structure__isnull=True)).order_by("nom")]
        if not context['liste_categories']:
            context['box_introduction'] = "Vous pouvez saisir ici des opérations budgétaires.<br><b>Vous devez avoir enregistré au moins un compte bancaire avant de pouvoir ajouter des opérations !</b>"
        return context

    def test_func_page(self):
        # Vérifie que l'utilisateur a une permission d'accéder à ce compte
        idcompte = self.Get_categorie()
        if idcompte and idcompte not in [compte.pk for compte in CompteBancaire.objects.filter(self.Get_condition_structure())]:
            return False
        return True

    def Get_categorie(self):
        idcompte = self.kwargs.get('categorie', None)
        if idcompte:
            return idcompte
        compte = CompteBancaire.objects.filter(self.Get_condition_structure()).order_by("nom")
        return compte[0].pk if compte else 0

    def get_form_kwargs(self, **kwargs):
        form_kwargs = super(Page, self).get_form_kwargs(**kwargs)
        form_kwargs["categorie"] = self.Get_categorie()
        form_kwargs["type"] = getattr(self, "type", None)
        return form_kwargs

    def get_success_url(self):
        """ Renvoie vers la liste après le formulaire """
        url = self.url_liste
        if "SaveAndNew" in self.request.POST:
            # On conserve le type (débit ou crédit) de l'opération qui vient d'être enregistrée
            type_operation = getattr(self, "type", None) or self.object.type
            url = self.url_ajouter_credit if type_operation == "credit" else self.url_ajouter_debit
        elif self.request.GET.get("retour") == "tous":
            # Opération ouverte depuis la liste de tous les comptes
            return reverse(url, kwargs={"categorie": 0})
        return reverse_lazy(url, kwargs={'categorie': self.Get_categorie()})

    def form_valid(self, form):
        reponse = super().form_valid(form)
        if getattr(self, "verbe_action", None) != "Supprimer":
            # L'opération enregistrée peut être en dehors de la sélection affichée dans la liste
            periode = utils_periodes.Get_periode_memorisee(self.request.user, NOM_PERIODE, avec_budgets=True)
            if not utils_periodes.Contient(periode, self.object.date_budget, self.object.analytique_id):
                messages.add_message(self.request, messages.INFO, "Cette opération n'est pas visible dans la liste, qui affiche « %s »." % periode["label"])
        return reponse


class Liste(Liste_par_compte, Page, crud.Liste):
    model = ComptaOperationBudgetaire
    template_name = "comptabilite/operations_budgetaires.html"
    champ_date = "date_budget"
    nom_periode = NOM_PERIODE
    periode_avec_budgets = True
    FILTRES = [("", "Toutes"), ("debit", "Dépenses"), ("credit", "Recettes")]

    def Get_condition_filtre(self, filtre=""):
        return Q(type=filtre) if filtre else Q()

    def get_queryset(self):
        return self.Get_operations().select_related("analytique", "categorie", "compte").filter(self.Get_condition_periode(), self.Get_condition_filtre(self.Get_filtre()))

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)

        # Chiffres clés
        stats = ComptaOperationBudgetaire.objects.filter(self.Get_condition_comptes(), self.Get_condition_periode()).aggregate(
            depenses=Sum("montant", filter=Q(type="debit")), recettes=Sum("montant", filter=Q(type="credit")), nbre_depenses=Count("pk", filter=Q(type="debit")), nbre_recettes=Count("pk", filter=Q(type="credit")))
        depenses, recettes = stats["depenses"] or decimal.Decimal(0), stats["recettes"] or decimal.Decimal(0)
        context["chiffres"] = {
            "depenses": utils_compta.Formate(depenses), "nbre_depenses": stats["nbre_depenses"], "recettes": utils_compta.Formate(recettes), "nbre_recettes": stats["nbre_recettes"],
            "difference": utils_compta.Formate(recettes - depenses, signe=True), "difference_negative": recettes < depenses,
        }

        # Modification par lot
        context["active_checkbox"] = True
        context["bouton_supprimer"] = False
        context["boutons_coches"] = json.dumps([{"id": "bouton_modifier_lot", "action": "afficher_modifier_lot()", "title": "Modifier les opérations cochées", "label": "<i class='fa fa-pencil margin-r-5'></i>Modifier"}])
        context["form_lot"] = Formulaire_lot(request=self.request, avec_tiers=False)
        context["url_modifier_lot"] = reverse("ajax_operations_budgetaires_modifier_lot")
        return context

    class datatable_class(MyDatatable):
        filtres = ["idoperation_budgetaire", "type", "date_budget", "libelle", "analytique__nom", "categorie__nom", "montant"]
        check = columns.CheckBoxSelectColumn(label="")
        compte = columns.TextColumn("Compte", sources=["compte__nom"])
        categorie = columns.TextColumn("Catégorie", sources=["categorie__nom"], processor="Get_categorie")
        analytique = columns.TextColumn("Poste analytique", sources=["analytique__nom"])
        debit = Colonne_montant("Débit", sources=["montant"], processor="Get_montant_debit")
        credit = Colonne_montant("Crédit", sources=["montant"], processor="Get_montant_credit")
        actions = columns.TextColumn("Actions", sources=None, processor='Get_actions_speciales')

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ["check", "idoperation_budgetaire", "date_budget", "compte", "categorie", "analytique", "libelle", "debit", "credit", "actions"]
            hidden_columns = ["idoperation_budgetaire", "analytique"]
            ordering = ["-date_budget"]
            processors = {
                "date_budget": helpers.format_date('%d/%m/%Y'),
            }

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            # Le compte n'est utile que dans la liste de tous les comptes
            self.columns["compte"].visible = kwargs["view"].Est_tous_comptes()

        def sort(self, queryset):
            return Trier_par_date(super().sort(queryset), "date_budget")

        def Get_categorie(self, instance, **kwargs):
            return format_html("<b>{}</b><span class='cpt-export'> - </span><span class='cpt-ligne2'>{}</span>", instance.categorie.nom, instance.analytique.nom)

        def Get_montant_debit(self, instance, **kwargs):
            return "%0.2f" % instance.montant if instance.type == "debit" else None

        def Get_montant_credit(self, instance, **kwargs):
            return "%0.2f" % instance.montant if instance.type == "credit" else None

        def Get_cloture(self, instance):
            if not hasattr(self, "dates_cloture"):
                self.dates_cloture = utils_cloture.Get_dates()
            date_cloture = self.dates_cloture.get(instance.compte_id)
            return bool(date_cloture and instance.date_budget <= date_cloture)

        def Get_actions_speciales(self, instance, *args, **kwargs):
            """ Inclut la catégorie dans les boutons d'actions """
            view = kwargs["view"]
            # Une opération sans compte n'apparaît que dans la liste de tous les comptes
            idcompte = instance.compte_id or view.Get_categorie()
            retour = "?retour=tous" if view.Est_tous_comptes() else ""
            dupliquer = self.Create_bouton_dupliquer(url="%s?dupliquer=%d%s" % (reverse(view.url_ajouter_credit if instance.type == "credit" else view.url_ajouter_debit, args=[idcompte]), instance.pk, "&retour=tous" if retour else ""))
            if self.Get_cloture(instance):
                return self.Create_boutons_actions([mark_safe("<span class='btn btn-xs' role='img' title='Exercice clos' aria-label='Exercice clos'><i class='fa fa-fw fa-lock'></i></span>"), dupliquer])
            return self.Create_boutons_actions([
                self.Create_bouton_modifier(url=reverse(view.url_modifier, args=[idcompte, instance.pk]) + retour),
                dupliquer,
                self.Create_bouton_supprimer(url=reverse(view.url_supprimer, args=[idcompte, instance.pk]) + retour),
            ])


class Ajouter(Page, crud.Ajouter):
    form_class = Formulaire
    type = "debit"

    def get_form_kwargs(self, **kwargs):
        form_kwargs = super(Ajouter, self).get_form_kwargs(**kwargs)
        # Duplication d'une opération existante
        idoperation = self.request.GET.get("dupliquer", "")
        if idoperation.isdecimal():
            form_kwargs["modele"] = ComptaOperationBudgetaire.objects.filter(utils_structures.Get_condition(self.request.user, "compte__structure"), pk=idoperation, type=self.type).first()
        return form_kwargs


class Modifier(Protection_verrouillage, Page, crud.Modifier):
    form_class = Formulaire


class Supprimer(Protection_verrouillage, Page, crud.Supprimer):
    pass
