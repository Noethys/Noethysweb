# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json
from django.http import JsonResponse
from django.urls import reverse_lazy, reverse
from core.views.mydatatableview import MyDatatable, columns, helpers
from core.views import crud
from core.models import AttestationFiscale
from core.utils import utils_texte
from facturation.utils import utils_attestations_fiscales_portail


def Get_attestations_cochees(request):
    try:
        liste_id = [int(idattestation) for idattestation in json.loads(request.POST.get("attestations") or "[]")]
    except (ValueError, TypeError):
        return []
    return list(AttestationFiscale.objects.select_related("famille").filter(pk__in=liste_id).order_by("pk"))


def Get_erreur_portail(request, blocage=""):
    """ Explique pourquoi la publication est impossible et indique où corriger le réglage """
    return JsonResponse({"blocage": blocage, "url": reverse("portail_parametres_modifier") if request.user.has_perm("core.portail_parametres_modifier") else None})


def Controler_publication(request):
    """ Points à signaler avant la publication sur le portail des attestations cochées """
    attestations = Get_attestations_cochees(request)
    if not attestations:
        return JsonResponse({"erreur": "Cochez au moins une attestation dans la liste"}, status=400)
    blocage = utils_attestations_fiscales_portail.Get_blocage()
    if blocage:
        return Get_erreur_portail(request, blocage)
    a_publier = [attestation for attestation in attestations if not attestation.date_publication]
    return JsonResponse({"nbre": len(a_publier), "nbre_deja": len(attestations) - len(a_publier), **utils_attestations_fiscales_portail.Controler(a_publier)})


def Publier(request):
    """ Publie les attestations cochées sur le portail """
    attestations = Get_attestations_cochees(request)
    blocage = utils_attestations_fiscales_portail.Get_blocage()
    if not attestations or blocage:
        return JsonResponse({"erreur": blocage or "Cochez au moins une attestation dans la liste"}, status=400)
    nbre, nbre_retirees = utils_attestations_fiscales_portail.Publier(attestations, utilisateur=request.user, retirer_anciennes=request.POST.get("retirer_anciennes") == "true")
    return JsonResponse({"nbre": nbre, "nbre_retirees": nbre_retirees, "compteurs": utils_attestations_fiscales_portail.Get_compteurs()})


def Retirer(request):
    """ Retire du portail les attestations cochées """
    attestations = Get_attestations_cochees(request)
    if not attestations:
        return JsonResponse({"erreur": "Cochez au moins une attestation dans la liste"}, status=400)
    nbre = utils_attestations_fiscales_portail.Retirer(attestations, utilisateur=request.user)
    return JsonResponse({"nbre": nbre, "compteurs": utils_attestations_fiscales_portail.Get_compteurs()})


class Page(crud.Page):
    model = AttestationFiscale
    url_liste = "liste_attestations_fiscales"
    url_supprimer = "attestations_fiscales_supprimer"
    menu_code = "liste_attestations_fiscales"
    description_liste = "Voici ci-dessous la liste des attestations fiscales générées."
    objet_singulier = "une attestation fiscale"
    objet_pluriel = "des attestations fiscales"
    url_supprimer_plusieurs = "attestations_fiscales_supprimer_plusieurs"


class Liste(Page, crud.Liste):
    template_name = "facturation/liste_attestations_fiscales.html"
    model = AttestationFiscale

    def get_queryset(self):
        return AttestationFiscale.objects.select_related('famille', 'lot').filter(self.Get_filtres("Q"))

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)
        context['impression_introduction'] = ""
        context['impression_conclusion'] = ""
        context['afficher_menu_brothers'] = True
        context['active_checkbox'] = True
        context['portail_compteurs'] = utils_attestations_fiscales_portail.Get_compteurs()
        context['portail_blocage'] = utils_attestations_fiscales_portail.Get_blocage()
        context['portail_parametres_autorises'] = self.request.user.has_perm("core.portail_parametres_modifier")
        return context

    class datatable_class(MyDatatable):
        filtres = ["fgenerique:famille", "idattestation", "date_edition", "famille", "numero", "date_debut", "date_fin", "total", "lot__nom", "date_publication", "date_telechargement"]
        check = columns.CheckBoxSelectColumn(label="")
        actions = columns.TextColumn("Actions", sources=None, processor='Get_actions_speciales')
        famille = columns.TextColumn("Famille", sources=['famille__nom'])
        total = columns.TextColumn("Total", sources=['total'], processor='Get_total')
        lot = columns.TextColumn("Lot", sources=['lot__nom'])
        portail = columns.TextColumn("Portail", sources=['date_publication'], processor='Get_portail')

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ["check", "idattestation", "date_edition", "famille", "numero", "date_debut", "date_fin", "total", "lot", "portail"]
            processors = {
                'date_edition': helpers.format_date('%d/%m/%Y'),
                'date_debut': helpers.format_date('%d/%m/%Y'),
                'date_fin': helpers.format_date('%d/%m/%Y'),
            }
            ordering = ["date_edition"]

        def Get_total(self, instance, **kwargs):
            return utils_texte.Formate_montant(instance.total)

        def Get_portail(self, instance, **kwargs):
            return utils_attestations_fiscales_portail.Get_statut(instance)

        def Get_actions_speciales(self, instance, *args, **kwargs):
            html = [
                self.Create_bouton_imprimer(url=reverse("famille_voir_attestation_fiscale", kwargs={"idfamille": instance.famille_id, "idattestation": instance.pk}), title="Imprimer ou envoyer par email l'attestation fiscale"),
                """<a type='button' class='btn btn-default btn-xs' href='#' onclick="%s(%d); return false;" title='%s'><i class="fa fa-fw %s"></i></a>""" % (
                    ("retirer_attestation", instance.pk, "Retirer du portail", "fa-eye-slash") if instance.date_publication else ("publier_attestation", instance.pk, "Publier sur le portail", "fa-globe")),
                self.Create_bouton_supprimer(url=reverse(kwargs["view"].url_supprimer, args=[instance.pk])),
            ]
            return self.Create_boutons_actions(html)


class Supprimer(Page, crud.Supprimer):
    pass


class Supprimer_plusieurs(Page, crud.Supprimer_plusieurs):
    pass