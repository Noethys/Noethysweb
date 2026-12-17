# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django.urls import reverse_lazy, reverse
from django.utils.html import format_html, format_html_join
from core.views.mydatatableview import MyDatatable, columns, helpers, Deplacer_lignes
from core.views import crud
from parametrage.views.activites import Onglet
from core.models import PortailPeriode, Vacance
from parametrage.forms.activites_portail_periodes import Formulaire
from django.db.models import Q

MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]

# Etats d'une période sur le portail : label et icône
ETATS = {
    "OUVERTE": ("Ouverte", "fa-check-circle"),
    "AVENIR": ("À venir", "fa-clock-o"),
    "CONSULTATION": ("Consultation seule", "fa-eye"),
    "PASSEE": ("Dates passées", "fa-calendar-times-o"),
    "TERMINEE": ("Terminée", "fa-archive"),
    "MASQUEE": ("Masquée", "fa-eye-slash"),
}

NOMS_VACANCES = {"Février": "Vacances de février", "Pâques": "Vacances de Pâques", "Eté": "Vacances d'été", "Toussaint": "Vacances de la Toussaint", "Noël": "Vacances de Noël"}


def Formate_dates(date_debut, date_fin):
    """ Exemple : 13 → 28 févr. 2027 """
    def Formate(date, avec_mois=True, avec_annee=True):
        texte = "1er" if date.day == 1 else str(date.day)
        if avec_mois:
            texte += " %s" % MOIS[date.month - 1]
        return "%s %d" % (texte, date.year) if avec_annee else texte
    if date_debut == date_fin:
        return Formate(date_debut)
    meme_annee = date_debut.year == date_fin.year
    return "%s → %s" % (Formate(date_debut, avec_mois=not (meme_annee and date_debut.month == date_fin.month), avec_annee=not meme_annee), Formate(date_fin))


def Formate_horodatage(valeur):
    return "%s à %dh%02d" % (valeur.strftime("%d/%m/%Y"), valeur.hour, valeur.minute)


def Get_detail_etat(periode, etat):
    """ Précision affichée sous l'état de la période """
    aujourdhui = datetime.date.today()
    if etat == "MASQUEE":
        return "Non affichée sur le portail"
    if etat == "AVENIR":
        nbre_jours = (periode.affichage_date_debut.date() - aujourdhui).days
        delai = {0: "aujourd'hui", 1: "demain"}.get(nbre_jours, "dans %d jours" % nbre_jours)
        return "Ouvre %s, le %s" % (delai, Formate_horodatage(periode.affichage_date_debut))
    if etat == "TERMINEE":
        return "Depuis le %s" % Formate_horodatage(periode.affichage_date_fin)
    if periode.affichage == "TOUJOURS":
        detail = "Affichage permanent"
    else:
        nbre_jours = (periode.affichage_date_fin.date() - aujourdhui).days
        delai = "Dernier jour" if nbre_jours == 0 else "Encore %d jour%s" % (nbre_jours, "s" if nbre_jours > 1 else "")
        detail = "%s, jusqu'au %s" % (delai, Formate_horodatage(periode.affichage_date_fin))
    if etat == "OUVERTE" and periode.mode_consultation and periode.mode_consultation_date:
        detail += ". Consultation seule dès le %s" % Formate_horodatage(periode.mode_consultation_date)
    return detail


def Get_vacances():
    """ Périodes de vacances pour la frise et le préremplissage des dates """
    return [{"nom": "%s %d" % (NOMS_VACANCES.get(vacance.nom, vacance.nom), vacance.annee), "debut": str(vacance.date_debut), "fin": str(vacance.date_fin)}
            for vacance in Vacance.objects.order_by("date_debut")]


class Page(Onglet):
    model = PortailPeriode
    url_liste = "activites_portail_periodes_liste"
    url_ajouter = "activites_portail_periodes_ajouter"
    url_modifier = "activites_portail_periodes_modifier"
    url_supprimer = "activites_portail_periodes_supprimer"
    description_liste = "Les périodes de réservation définissent les dates que les familles peuvent réserver sur le portail (exemples : Décembre 2025, Vacances d'hiver 2026), ainsi que leur période d'affichage. Elles sont indispensables pour permettre aux usagers d'enregistrer des réservations depuis le portail famille."
    description_saisie = "Saisissez le nom de la période, les dates réservables et les conditions d'affichage sur le portail puis cliquez sur le bouton Enregistrer."
    objet_singulier = "une période de réservation"
    objet_pluriel = "des périodes de réservation"

    def get_context_data(self, **kwargs):
        """ Context data spécial pour onglet """
        context = super(Page, self).get_context_data(**kwargs)
        context['box_titre'] = "Périodes de réservation"
        context['onglet_actif'] = "portail_periodes"
        context['boutons_liste'] = [
            {"label": "Ajouter", "classe": "btn btn-success", "href": reverse_lazy(self.url_ajouter, kwargs={'idactivite': self.Get_idactivite()}), "icone": "fa fa-plus"},
        ]
        return context

    def get_form_kwargs(self, **kwargs):
        """ Envoie l'idactivite au formulaire """
        form_kwargs = super(Page, self).get_form_kwargs(**kwargs)
        form_kwargs["idactivite"] = self.Get_idactivite()
        return form_kwargs

    def get_success_url(self):
        """ Renvoie vers la liste après le formulaire """
        url = self.url_liste
        if "SaveAndNew" in self.request.POST:
            url = self.url_ajouter
        return reverse_lazy(url, kwargs={'idactivite': self.Get_idactivite()})


class Liste(Page, crud.Liste):
    model = PortailPeriode
    template_name = "parametrage/activite_periodes_liste.html"

    def get_queryset(self):
        return PortailPeriode.objects.prefetch_related("categories", "unites").filter(Q(activite=self.Get_idactivite()) & self.Get_filtres("Q"))

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)

        # Cas où les familles ne voient aucune période, quel que soit leur état
        activite = context["activite"]
        if activite.portail_reservations_affichage != "TOUJOURS":
            context["alerte_periodes"] = "Les réservations ne sont pas autorisées sur le portail pour cette activité : les familles ne voient aucune de ces périodes."
            context["alerte_periodes_url"] = reverse("activites_portail_reservations", kwargs={"idactivite": activite.pk})
        elif activite.date_fin and activite.date_fin < datetime.date.today():
            context["alerte_periodes"] = "Cette activité est terminée : les familles ne voient aucune de ces périodes."

        # Frise
        context["donnees_periodes"] = {
            "vacances": Get_vacances(),
            "periodes": [{
                "nom": periode.nom,
                "url": reverse(self.url_modifier, args=[periode.activite_id, periode.pk]),
                "debut": str(periode.date_debut),
                "fin": str(periode.date_fin),
                "affichage": periode.affichage,
                "affichage_debut": str(periode.affichage_date_debut.date()) if periode.affichage_date_debut else None,
                "affichage_fin": str(periode.affichage_date_fin.date()) if periode.affichage_date_fin else None,
                "etat": periode.Get_etat(),
            } for periode in self.get_queryset().order_by("date_debut", "date_fin", "nom")],
        }
        return context

    class datatable_class(MyDatatable):
        filtres = ['idperiode', 'date_debut', 'date_fin', 'nom']
        nom = columns.TextColumn("Période", sources=['nom'], processor='Get_nom')
        date_debut = columns.DateColumn("Dates réservables", sources=['date_debut'], processor='Get_dates')
        affichage = columns.DisplayColumn("État sur le portail", sources="affichage_date_debut", processor='Get_affichage')
        actions = columns.TextColumn("Actions", sources=None, processor='Get_actions_speciales')

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ['idperiode', 'nom', 'date_debut', 'date_fin', 'affichage']
            hidden_columns = ['idperiode', 'date_fin']
            ordering = ['date_debut']
            processors = {
                'date_fin': helpers.format_date('%d/%m/%Y'),
            }

        def Get_nom(self, instance, **kwargs):
            options = []
            if instance.introduction:
                options.append(("fa-commenting-o", "Introduction", instance.introduction))
            if instance.prefacturation:
                options.append(("fa-euro", "Préfacturation", "La préfacturation est activée"))
            if instance.types_categories == "AUCUNE":
                options.append(("fa-users", "Sans catégorie", instance.get_types_categories_display()))
            if instance.types_categories == "SELECTION":
                categories = ", ".join([categorie.nom for categorie in instance.categories.all()])
                options.append(("fa-users", categories, "%s : %s" % (instance.get_types_categories_display(), categories)))
            if instance.types_villes != "TOUTES" and instance.villes:
                options.append(("fa-map-marker", "%s%s" % ("Sauf " if instance.types_villes == "SELECTION_INVERSE" else "", instance.villes),
                                "%s : %s" % (instance.get_types_villes_display(), instance.villes)))
            unites = [unite.nom for unite in instance.unites.all()]
            if unites:
                options.append(("fa-tag", "%d unité%s" % (len(unites), "s" if len(unites) > 1 else ""), "Unités affichées : %s" % ", ".join(unites)))
            html_options = format_html_join("", ' <span class="pr-option" title="{2}"><i class="fa {0}" aria-hidden="true"></i> <span>{1}</span></span>', options)
            return format_html('<span class="pr-nom">{}</span>{}', instance.nom, html_options)

        def Get_dates(self, instance, **kwargs):
            type_date = {"VACANCES": "Vacances uniquement", "SCOLAIRES": "Hors vacances uniquement"}.get(instance.type_date, "Toutes les dates")
            return format_html('<span class="pr-dates">{}</span> <span class="pr-detail">{}</span>', Formate_dates(instance.date_debut, instance.date_fin), type_date)

        def Get_affichage(self, instance, **kwargs):
            etat = instance.Get_etat()
            label, icone = ETATS[etat]
            return format_html('<span class="pr-etat pr-etat-{}"><i class="fa {}" aria-hidden="true"></i> {}</span> <span class="pr-detail">{}</span>',
                               etat.lower(), icone, label, Get_detail_etat(instance, etat))

        def Get_actions_speciales(self, instance, *args, **kwargs):
            """ Inclut l'idactivite dans les boutons d'actions """
            html = [
                self.Create_bouton_modifier(url=reverse(kwargs["view"].url_modifier, args=[instance.activite_id, instance.pk])),
                self.Create_bouton_supprimer(url=reverse(kwargs["view"].url_supprimer, args=[instance.activite_id, instance.pk])),
            ]
            return self.Create_boutons_actions(html)


class Page_formulaire(Page):
    form_class = Formulaire
    template_name = "parametrage/activite_periodes_edit.html"

    def get_context_data(self, **kwargs):
        context = super(Page_formulaire, self).get_context_data(**kwargs)
        context["donnees_periodes"] = {"vacances": Get_vacances()}
        return context


class Ajouter(Page_formulaire, crud.Ajouter):
    pass


class Modifier(Page_formulaire, crud.Modifier):
    pass


class Supprimer(Page, crud.Supprimer):
    template_name = "parametrage/activite_delete.html"
