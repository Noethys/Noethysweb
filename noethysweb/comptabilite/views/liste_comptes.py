# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime, decimal
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import Coalesce
from django.urls import reverse
from django.utils.html import format_html
from core.views.mydatatableview import MyDatatable, columns
from core.views import crud
from core.models import CompteBancaire, ComptaReleve
from comptabilite.utils import utils_cloture, utils_compta


def Get_solde(condition=Q()):
    """ Solde initial et total crédit - débit des opérations du compte """
    zero = decimal.Decimal(0)
    return Coalesce(F("solde_initial"), zero) + Coalesce(Sum("comptaoperation__montant", filter=condition & Q(comptaoperation__type="credit")), zero) - Coalesce(Sum("comptaoperation__montant", filter=condition & Q(comptaoperation__type="debit")), zero)


class Page(crud.Page):
    model = CompteBancaire
    menu_code = "comptabilite_liste_comptes"
    url_liste = "comptabilite_liste_comptes"
    objet_pluriel = "des comptes bancaires"


class Liste(Page, crud.Liste):
    model = CompteBancaire
    template_name = "comptabilite/liste_comptes.html"

    def get_queryset(self):
        aujourdhui = datetime.date.today()
        return CompteBancaire.objects.filter(self.Get_filtres("Q"), self.Get_condition_structure()).annotate(
            solde_jour=Get_solde(Q(comptaoperation__date__lte=aujourdhui)), solde_pointe=Get_solde(Q(comptaoperation__releve__isnull=False)), solde_final=Get_solde(),
            nbre_a_pointer=Count("comptaoperation", filter=Q(comptaoperation__releve__isnull=True, comptaoperation__date__lte=aujourdhui)))

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)
        context['page_titre'] = "Liste des comptes bancaires"
        context['box_titre'] = "Liste des comptes bancaires"
        context['box_introduction'] = ""
        context['impression_introduction'] = ""
        context['impression_conclusion'] = ""
        context['afficher_menu_brothers'] = True
        totaux = {"solde_jour": decimal.Decimal(0), "solde_pointe": decimal.Decimal(0), "solde_final": decimal.Decimal(0), "nbre_a_pointer": 0}
        comptes = list(self.get_queryset())
        for compte in comptes:
            for cle in totaux:
                totaux[cle] += getattr(compte, cle)
        context["chiffres"] = {**{cle: utils_compta.Formate(totaux[cle]) for cle in ("solde_jour", "solde_pointe", "solde_final")}, "nbre_a_pointer": totaux["nbre_a_pointer"], "nbre": len(comptes)}
        return context

    class datatable_class(MyDatatable):
        filtres = ["idcompte", "numero", "nom"]
        nom = columns.TextColumn("Compte", sources=["nom"], processor="Get_nom")
        solde_initial = columns.TextColumn("Solde initial", sources=["solde_initial"], processor="Get_solde_initial")
        solde_jour = columns.TextColumn("Solde du jour", sources="solde_jour", processor="Formate_montant")
        solde_pointe = columns.TextColumn("Solde pointé", sources="solde_pointe", processor="Formate_montant")
        solde_final = columns.TextColumn("Solde final", sources="solde_final", processor="Formate_montant")
        nbre_a_pointer = columns.TextColumn("À pointer", sources="nbre_a_pointer")
        releve = columns.TextColumn("Dernier relevé", sources=None, processor="Get_releve")
        cloture = columns.TextColumn("Clôture", sources=None, processor="Get_cloture")
        actions = columns.TextColumn("Actions", sources=None, processor='Get_actions_speciales')

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ["idcompte", "nom", "solde_initial", "solde_jour", "solde_pointe", "solde_final", "nbre_a_pointer", "releve", "cloture", "actions"]
            hidden_columns = ["idcompte", "solde_initial"]
            ordering = ["nom"]

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.utilisateur = kwargs["view"].request.user
            self.dates_cloture = utils_cloture.Get_dates()
            self.releves = {releve.compte_id: releve for releve in ComptaReleve.objects.filter(compte__in=utils_compta.Get_comptes(self.utilisateur)).order_by("date_fin", "pk")}

        def Get_nom(self, instance, **kwargs):
            numero = format_html("<span class='cpt-export'> - </span><span class='cpt-ligne2'>{}</span>", instance.numero) if instance.numero else ""
            return format_html("<b>{}</b>{}", instance.nom, numero)

        def Get_solde_initial(self, instance, **kwargs):
            if instance.solde_initial is None:
                return ""
            return "%s au %s" % (utils_compta.Formate(instance.solde_initial), instance.date_solde_initial.strftime("%d/%m/%Y"))

        def Formate_montant(self, instance, **kwargs):
            return "%0.2f" % kwargs["default_value"]

        def Get_releve(self, instance, **kwargs):
            releve = self.releves.get(instance.pk)
            if not releve:
                return ""
            etat = "Verrouillé" if releve.verrouille else "En cours"
            nom = format_html("<a href='{}'>{}</a>", reverse("rapprochements_consulter", args=[releve.pk]), releve.nom) if self.utilisateur.has_perm("core.rapprochements_liste") else releve.nom
            return format_html("{}<span class='cpt-export'> - </span><span class='cpt-ligne2'>{}</span>", nom, etat)

        def Get_cloture(self, instance, **kwargs):
            date = self.dates_cloture.get(instance.pk)
            return format_html("<i class='fa fa-lock margin-r-5' aria-hidden='true'></i>{}", date.strftime("%d/%m/%Y")) if date else ""

        def Get_actions_speciales(self, instance, *args, **kwargs):
            """ Seules les pages accessibles à l'utilisateur sont proposées """
            boutons = [
                ("operations_tresorerie_liste", "operations_tresorerie_liste", "Opérations", "fa-exchange"),
                ("rapprochements_liste", "rapprochements_liste", "Relevés", "fa-check-square-o"),
                ("virements_liste", "virements_liste", "Virements", "fa-arrows-h"),
                ("suivi_tresorerie", "suivi_tresorerie", "Suivi de la trésorerie", "fa-line-chart"),
                ("comptes_bancaires_liste", "comptes_bancaires_modifier", "Modifier les paramètres du compte", "fa-pencil"),
            ]
            return self.Create_boutons_actions([self.Create_bouton(url=reverse(url, args=[instance.pk]), title=titre, icone=icone) for code, url, titre, icone in boutons if self.utilisateur.has_perm("core.%s" % code)])
