# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django.contrib import messages
from django.http import HttpResponseRedirect
from django.urls import reverse, reverse_lazy
from django.views.generic import TemplateView
from core.models import ComptaRecurrence, ComptaRecurrenceVentilation
from core.utils import utils_structures
from core.views import crud
from core.views.mydatatableview import MyDatatable, columns, helpers
from comptabilite.forms.operations_recurrentes import Formulaire
from comptabilite.utils import utils_cloture, utils_compta, utils_recurrences, utils_ventilation


class Page(crud.Page):
    model = ComptaRecurrence
    chemin_structure = "compte__structure"
    url_liste = "operations_recurrentes_liste"
    url_modifier = "operations_recurrentes_modifier"
    url_supprimer = "operations_recurrentes_supprimer"
    description_liste = "Les échéances arrivées à terme vous sont proposées ici. Rien n'est enregistré sans votre accord."
    description_saisie = "Saisissez toutes les informations concernant l'opération récurrente et cliquez sur le bouton Enregistrer."
    objet_singulier = "une opération récurrente"
    objet_pluriel = "des opérations récurrentes"
    boutons_liste = [
        {"label": "Ajouter un débit", "classe": "btn btn-success", "href": reverse_lazy("operations_recurrentes_ajouter_debit"), "icone": "fa fa-plus"},
        {"label": "Ajouter un crédit", "classe": "btn btn-default", "href": reverse_lazy("operations_recurrentes_ajouter_credit"), "icone": "fa fa-plus"},
    ]

    def get_form_kwargs(self, **kwargs):
        form_kwargs = super(Page, self).get_form_kwargs(**kwargs)
        form_kwargs["type"] = getattr(self, "type", None)
        return form_kwargs

    def form_valid(self, form):
        if getattr(self, "verbe_action", None) == "Supprimer":
            return super().form_valid(form)
        self.object = form.save()
        utils_ventilation.Enregistrer(ComptaRecurrenceVentilation.objects, form.cleaned_data["ventilation"], self.request, recurrence=self.object)
        return super().form_valid(form)


class Liste(Page, crud.Liste):
    model = ComptaRecurrence
    template_name = "comptabilite/operations_recurrentes.html"

    def get_queryset(self):
        return ComptaRecurrence.objects.select_related("compte").filter(self.Get_filtres("Q"), utils_structures.Get_condition(self.request.user, "compte__structure"))

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)
        context['impression_introduction'] = ""
        context['impression_conclusion'] = ""
        context['afficher_menu_brothers'] = True
        context["echeances"] = []
        aujourdhui = datetime.date.today()
        for recurrence in utils_recurrences.Get_a_enregistrer(self.request.user):
            context["echeances"].append({"recurrence": recurrence, "montant": utils_compta.Formate(recurrence.montant if recurrence.type == "credit" else -recurrence.montant, signe=True),
                                         "nbre": len(list(recurrence.Get_echeances(date_max=aujourdhui)))})
        context["nbre_echeances"] = sum(echeance["nbre"] for echeance in context["echeances"])
        return context

    class datatable_class(MyDatatable):
        filtres = ["idrecurrence", "type", "libelle", "montant", "frequence", "prochaine_echeance", "date_fin"]
        compte = columns.TextColumn("Compte", sources=["compte__nom"])
        type = columns.TextColumn("Type", sources=["type"], processor="Get_type")
        montant = columns.TextColumn("Montant", sources=["montant"], processor="Get_montant")
        frequence = columns.TextColumn("Fréquence", sources=["frequence"], processor="Get_frequence")
        etat = columns.TextColumn("État", sources=None, processor="Get_etat")
        actions = columns.TextColumn("Actions", sources=None, processor="Get_actions_standard")

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ["idrecurrence", "libelle", "type", "montant", "compte", "frequence", "derniere_echeance", "prochaine_echeance", "etat", "actions"]
            ordering = ["libelle"]
            processors = {
                "derniere_echeance": helpers.format_date("%d/%m/%Y"),
                "prochaine_echeance": helpers.format_date("%d/%m/%Y"),
            }

        def Get_type(self, instance, **kwargs):
            return instance.get_type_display()

        def Get_montant(self, instance, **kwargs):
            return utils_compta.Formate(instance.montant)

        def Get_frequence(self, instance, **kwargs):
            return instance.get_frequence_display()

        def Get_etat(self, instance, **kwargs):
            if not instance.prochaine_echeance:
                return "<small class='badge text-bg-secondary'>Terminée</small>"
            if instance.prochaine_echeance <= datetime.date.today():
                return "<small class='badge text-bg-warning'>À enregistrer</small>"
            return "<small class='badge text-bg-info'>À venir</small>"


class Ajouter(Page, crud.Ajouter):
    form_class = Formulaire
    type = "debit"


class Modifier(Page, crud.Modifier):
    form_class = Formulaire


class Supprimer(Page, crud.Supprimer):
    pass


class Traiter(Page, TemplateView):
    """ Enregistre ou ignore des échéances """
    menu_code = "operations_recurrentes_liste"

    def get(self, request, *args, **kwargs):
        return HttpResponseRedirect(reverse(self.url_liste))

    def post(self, request, *args, **kwargs):
        enregistrer = request.POST.get("action") != "ignorer"
        nbre, clos = 0, False
        recurrences = utils_recurrences.Get_a_enregistrer(request.user)
        if request.POST.get("action") == "tout":
            for recurrence in recurrences:
                clos = clos or utils_cloture.Est_clos(recurrence.compte_id, recurrence.prochaine_echeance)
                for echeance in list(recurrence.Get_echeances(date_max=datetime.date.today())):
                    nbre += utils_recurrences.Traiter_echeance(recurrence.pk, echeance)
        else:
            # L'échéance affichée est transmise pour ne pas en traiter une autre en cas de double-clic
            recurrence = recurrences.filter(pk=int(request.POST["idrecurrence"])).first()
            if recurrence and str(recurrence.prochaine_echeance) == request.POST.get("echeance"):
                clos = enregistrer and utils_cloture.Est_clos(recurrence.compte_id, recurrence.prochaine_echeance)
                nbre += utils_recurrences.Traiter_echeance(recurrence.pk, recurrence.prochaine_echeance, enregistrer)

        if clos:
            messages.add_message(request, messages.WARNING, "Des échéances n'ont pas été enregistrées car leur date est comprise dans un exercice clos ou antérieure au solde initial du compte. Vous pouvez les ignorer.")
        if not nbre and clos:
            pass
        elif not nbre:
            messages.add_message(request, messages.WARNING, "Cette échéance a déjà été traitée.")
        elif enregistrer:
            messages.add_message(request, messages.SUCCESS, "%d opérations enregistrées" % nbre if nbre > 1 else "1 opération enregistrée")
        else:
            messages.add_message(request, messages.SUCCESS, "Échéance ignorée")
        return HttpResponseRedirect(reverse(self.url_liste))
