# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import decimal
from django.contrib import messages
from django.db.models import Count, Q, Sum
from django.urls import reverse, reverse_lazy
from django.utils.html import format_html
from core.views.mydatatableview import MyDatatable, columns, helpers
from core.views import crud
from core.models import ComptaVirement, ComptaOperation
from core.utils import utils_structures
from comptabilite.forms.liste_virements import Formulaire
from comptabilite.utils.utils_rapprochements import Protection_verrouillage
from comptabilite.utils import utils_cloture, utils_compta, utils_periodes
from comptabilite.views.liste_par_compte import Liste_par_compte, Trier_par_date

# Nom sous lequel est mémorisée la période de la liste
NOM_PERIODE = "virements"


class Page(crud.Page):
    model = ComptaVirement
    # Le contrôle porte sur les deux comptes : voir test_func_page
    chemin_structure = None
    url_liste = "virements_liste"
    url_ajouter = "virements_ajouter"
    url_modifier = "virements_modifier"
    url_supprimer = "virements_supprimer"
    description_liste = "Voici ci-dessous la liste des virements."
    description_saisie = "Saisissez toutes les informations concernant le virement à saisir et cliquez sur le bouton Enregistrer."
    objet_singulier = "un virement"
    objet_pluriel = "des virements"
    boutons_liste = [
        {"label": "Ajouter", "classe": "btn btn-success", "href": reverse_lazy(url_ajouter), "icone": "fa fa-plus"},
    ]

    def test_func_page(self):
        """ Un virement n'est accessible que si l'utilisateur a accès à ses deux comptes """
        pk = self.kwargs.get("pk")
        return not pk or all(utils_structures.Est_autorise(self.request.user, ComptaVirement, [pk], "%s__structure" % champ) for champ in ("compte_debit", "compte_credit"))

    def form_valid(self, form):
        if getattr(self, "verbe_action", None) == "Supprimer":
            return super().form_valid(form)

        # Sauvegarde
        self.object = form.save()

        # Création du libellé du virement
        self.object.libelle = "Virement %s -> %s" % (self.object.compte_debit.nom, self.object.compte_credit.nom)

        # Création ou modification des opérations de trésorerie
        self.object.operation_debit, created = ComptaOperation.objects.update_or_create(virement=self.object, type="debit", defaults={
            "type": "debit", "date": self.object.date, "libelle": self.object.libelle, "compte": self.object.compte_debit,
            "releve": self.object.releve_debit, "montant": self.object.montant, "virement": self.object})

        self.object.operation_credit, created = ComptaOperation.objects.update_or_create(virement=self.object, type="credit", defaults={
            "type": "credit", "date": self.object.date, "libelle": self.object.libelle, "compte": self.object.compte_credit,
            "releve": self.object.releve_credit, "montant": self.object.montant, "virement": self.object})

        # Modification du virement
        self.object.save()

        # Le virement enregistré peut être en dehors de la période affichée dans la liste
        periode = utils_periodes.Get_periode_memorisee(self.request.user, NOM_PERIODE)
        if not utils_periodes.Contient(periode, self.object.date):
            messages.add_message(self.request, messages.INFO, "Ce virement n'est pas visible dans la liste, qui affiche « %s »." % periode["label"])

        return super().form_valid(form)


class Liste(Liste_par_compte, Page, crud.Liste):
    model = ComptaVirement
    template_name = "comptabilite/liste_virements.html"
    tous_par_defaut = True
    nom_periode = NOM_PERIODE
    nom_element = "virement"
    FILTRES = [("", "Tous"), ("a_pointer", "À pointer")]

    def Get_condition_comptes(self):
        """ Un virement est visible depuis chacun de ses deux comptes """
        if self.Est_tous_comptes():
            return utils_structures.Get_condition(self.request.user, "compte_debit__structure") | utils_structures.Get_condition(self.request.user, "compte_credit__structure")
        return Q(compte_debit=self.kwargs["categorie"]) | Q(compte_credit=self.kwargs["categorie"])

    def Get_condition_filtre(self, filtre=""):
        return Q(operation_debit__releve__isnull=True) | Q(operation_credit__releve__isnull=True) if filtre == "a_pointer" else Q()

    def get_queryset(self):
        return self.Get_operations().select_related("compte_debit", "compte_credit", "operation_debit__releve", "operation_credit__releve").filter(self.Get_condition_periode(), self.Get_condition_filtre(self.Get_filtre()))

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)
        idcompte = self.kwargs.get("categorie") or 0
        stats = ComptaVirement.objects.filter(self.Get_condition_comptes(), self.Get_condition_periode()).aggregate(
            nbre=Count("pk"), total=Sum("montant"), recus=Sum("montant", filter=Q(compte_credit=idcompte)), emis=Sum("montant", filter=Q(compte_debit=idcompte)))
        stats = {cle: valeur or decimal.Decimal(0) for cle, valeur in stats.items()}
        context["chiffres"] = {
            "nbre": int(stats["nbre"]), "total": utils_compta.Formate(stats["total"]), "recus": utils_compta.Formate(stats["recus"]), "emis": utils_compta.Formate(stats["emis"]),
            "difference": utils_compta.Formate(stats["recus"] - stats["emis"], signe=True), "difference_negative": stats["recus"] < stats["emis"],
        }
        return context

    class datatable_class(MyDatatable):
        filtres = ["idvirement", "date", "montant", "libelle"]
        compte_debit = columns.TextColumn("Du compte", sources=["compte_debit__nom"])
        compte_credit = columns.TextColumn("Vers le compte", sources=["compte_credit__nom"])
        pointage = columns.TextColumn("Pointage", sources=None, processor="Get_pointage")
        montant = columns.TextColumn("Montant", sources=["montant"], processor="Get_montant")
        actions = columns.TextColumn("Actions", sources=None, processor='Get_actions_speciales')

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ["idvirement", "date", "compte_debit", "compte_credit", "observations", "pointage", "montant", "actions"]
            hidden_columns = ["idvirement"]
            ordering = ["-date"]
            processors = {
                "date": helpers.format_date("%d/%m/%Y"),
            }

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.dates_cloture = utils_cloture.Get_dates()
            self.idcomptes = set(utils_compta.Get_comptes(kwargs["view"].request.user).values_list("pk", flat=True))
            self.superutilisateur = kwargs["view"].request.user.is_superuser

        def sort(self, queryset):
            return Trier_par_date(super().sort(queryset))

        def Get_montant(self, instance, **kwargs):
            return "%0.2f" % instance.montant

        def Get_pointage(self, instance, **kwargs):
            """ Les deux opérations du virement sont pointées séparément, sur le relevé de chaque compte """
            debit, credit = [bool(operation and operation.releve_id) for operation in (instance.operation_debit, instance.operation_credit)]
            texte = "Pointé" if debit and credit else "Débit pointé, crédit à pointer" if debit else "Crédit pointé, débit à pointer" if credit else "À pointer"
            return format_html("<i class='fa {} margin-r-5' aria-hidden='true'></i>{}", "fa-check-circle cpt-pointage-complet" if debit and credit else "fa-circle-o cpt-discret", texte)

        def Get_protection(self, instance):
            if not self.superutilisateur and not {instance.compte_debit_id, instance.compte_credit_id} <= self.idcomptes:
                return "Compte d'une autre structure"
            if any(idcompte in self.dates_cloture and instance.date <= self.dates_cloture[idcompte] for idcompte in (instance.compte_debit_id, instance.compte_credit_id)):
                return "Exercice clos"
            if any(operation and operation.releve and operation.releve.verrouille for operation in (instance.operation_debit, instance.operation_credit)):
                return "Relevé verrouillé"
            return None

        def Get_actions_speciales(self, instance, *args, **kwargs):
            protection = self.Get_protection(instance)
            if protection:
                return format_html("<span class='btn btn-xs' role='img' title='{}' aria-label='{}'><i class='fa fa-fw fa-lock'></i></span>", protection, protection)
            return self.Create_boutons_actions([
                self.Create_bouton_modifier(url=reverse(kwargs["view"].url_modifier, args=[instance.pk])),
                self.Create_bouton_supprimer(url=reverse(kwargs["view"].url_supprimer, args=[instance.pk])),
            ])


class Ajouter(Page, crud.Ajouter):
    form_class = Formulaire


class Modifier(Protection_verrouillage, Page, crud.Modifier):
    form_class = Formulaire


class Supprimer(Protection_verrouillage, Page, crud.Supprimer):
    pass
