# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json
from django.urls import reverse_lazy, reverse
from django.db.models import Count, Exists, OuterRef, Q
from django.http import HttpResponseRedirect, JsonResponse
from django.contrib import messages
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.views.generic import TemplateView
from core.views.mydatatableview import MyDatatable, columns, helpers
from core.views import crud
from core.models import ComptaReleve, ComptaOperation
from core.utils import utils_structures
from comptabilite.forms.rapprochements import Formulaire
from comptabilite.utils import utils_rapprochements, utils_compta
from comptabilite.utils.utils_rapprochements import Protection_verrouillage
from comptabilite.views.liste_par_compte import Liste_par_compte, Trier_par_date

# Nombre d'opérations à pointer affichées à la fois
NBRE_OPERATIONS_TRANCHE = 300


class Page(crud.Page):
    model = ComptaReleve
    chemin_structure = "compte__structure"
    url_liste = "rapprochements_liste"
    url_ajouter = "rapprochements_ajouter"
    url_modifier = "rapprochements_modifier"
    url_supprimer = "rapprochements_supprimer"
    url_consulter = "rapprochements_consulter"
    description_liste = "Vous pouvez ici effectuer du rapprochement bancaire. Cliquez sur Ajouter pour créer un nouveau relevé de compte ou cliquez sur Modifier pour accéder au détail du relevé."
    objet_singulier = "un rapprochement bancaire"
    objet_pluriel = "des rapprochements bancaires"
    boutons_liste = [
        {"label": "Ajouter", "classe": "btn btn-success", "href": reverse_lazy(url_ajouter), "icone": "fa fa-plus"},
    ]

    def get_context_data(self, **kwargs):
        context = super(Page, self).get_context_data(**kwargs)
        context['page_titre'] = "Rapprochement bancaire"
        return context


class Liste(Liste_par_compte, Page, crud.Liste):
    model = ComptaReleve
    template_name = "comptabilite/rapprochements_liste.html"
    tous_par_defaut = True
    avec_periode = False
    FILTRES = [("", "Tous"), ("en_cours", "En cours"), ("verrouilles", "Verrouillés")]

    def Get_condition_filtre(self, filtre=""):
        return {"en_cours": Q(verrouille=False), "verrouilles": Q(verrouille=True)}.get(filtre, Q())

    def get_queryset(self):
        dernier = ComptaReleve.objects.filter(compte=OuterRef("compte"), date_debut__gt=OuterRef("date_debut"))
        return self.Get_operations().select_related("compte").filter(self.Get_condition_filtre(self.Get_filtre())).annotate(nbre_operations=Count("comptaoperation"), avec_suivant=Exists(dernier))

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)
        context['box_titre'] = "Liste des relevés bancaires"
        return context

    class datatable_class(MyDatatable):
        filtres = ["idreleve", "nom", "date_debut", "date_fin", "compte__nom"]
        nbre_operations = columns.TextColumn("Opérations", sources="nbre_operations")
        compte = columns.TextColumn("Compte", sources=["compte__nom"])
        solde_fin = columns.TextColumn("Solde de fin", sources=["solde_fin"], processor="Get_solde_fin")
        ecart = columns.TextColumn("Écart", sources=None, processor="Get_ecart")
        verrouille = columns.TextColumn("État", sources=["verrouille"], processor="Get_etat")
        actions = columns.TextColumn("Actions", sources=None, processor='Get_actions_speciales')

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ["idreleve", "nom", "compte", "date_debut", "date_fin", "nbre_operations", "solde_fin", "ecart", "verrouille", "actions"]
            hidden_columns = ["idreleve"]
            processors = {
                "date_debut": helpers.format_date("%d/%m/%Y"),
                "date_fin": helpers.format_date("%d/%m/%Y"),
            }
            labels = {
                "date_debut": "Du",
                "date_fin": "Au",
            }
            ordering = ["-date_debut"]

        def sort(self, queryset):
            return Trier_par_date(super().sort(queryset), "date_debut")

        def _get_current_page(self):
            lignes = list(super()._get_current_page())
            self.ecarts = utils_rapprochements.Get_ecarts(lignes)
            return lignes

        def Get_solde_fin(self, instance, **kwargs):
            return utils_compta.Formate(instance.solde_fin) if instance.solde_fin is not None else ""

        def Get_ecart(self, instance, **kwargs):
            ecart = self.ecarts.get(instance.pk)
            if ecart is None:
                return mark_safe("<span class='cpt-discret'>Solde de fin à renseigner</span>")
            if not ecart:
                return mark_safe("<span class='cpt-positif'><i class='fa fa-check margin-r-5' aria-hidden='true'></i>Équilibré</span>")
            return format_html("<span class='cpt-negatif'>{}</span>", utils_compta.Formate(ecart, signe=True))

        def Get_etat(self, instance, **kwargs):
            if instance.verrouille:
                return "<small class='badge text-bg-success'><i class='fa fa-lock margin-r-5'></i>Verrouillé</small>"
            return "<small class='badge text-bg-warning'>En cours</small>"

        def Get_actions_speciales(self, instance, *args, **kwargs):
            view = kwargs["view"]
            html = [self.Create_bouton(url=reverse(view.url_consulter, args=[instance.pk]), title="Ouvrir", icone="fa-check-square-o")]
            if not instance.avec_suivant:
                html.append(self.Create_bouton(url="%s?suivant=%d" % (reverse(view.url_ajouter), instance.pk), title="Relevé suivant", icone="fa-forward"))
            if not instance.verrouille:
                html.append(self.Create_bouton_supprimer(url=reverse(view.url_supprimer, args=[instance.pk])))
            return self.Create_boutons_actions(html)


class Ajouter(Page, crud.Ajouter):
    form_class = Formulaire

    def get_form_kwargs(self, **kwargs):
        form_kwargs = super(Ajouter, self).get_form_kwargs(**kwargs)
        # Relevé qui suit un relevé existant
        idreleve = self.request.GET.get("suivant", "")
        if idreleve.isdecimal():
            form_kwargs["precedent"] = ComptaReleve.objects.filter(utils_structures.Get_condition(self.request.user, "compte__structure"), pk=idreleve).first()
        return form_kwargs

    def get_context_data(self, **kwargs):
        context = super(Ajouter, self).get_context_data(**kwargs)
        context['box_titre'] = "Ajouter un relevé bancaire"
        return context

    def get_success_url(self):
        return reverse_lazy(self.url_consulter, kwargs={'pk': self.object.idreleve})


class Modifier(Protection_verrouillage, Page, crud.Modifier):
    form_class = Formulaire

    def get_context_data(self, **kwargs):
        context = super(Modifier, self).get_context_data(**kwargs)
        context['box_titre'] = "Modifier un relevé bancaire"
        return context
    
    def get_success_url(self):
        return reverse_lazy(self.url_consulter, kwargs={'pk': self.kwargs['pk']})


class Supprimer(Protection_verrouillage, Page, crud.Supprimer):
    pass


class Consulter(Page, TemplateView):
    """ Pointage des opérations sur un relevé """
    template_name = "comptabilite/rapprochements.html"

    def get_context_data(self, **kwargs):
        context = super(Consulter, self).get_context_data(**kwargs)
        releve = ComptaReleve.objects.select_related("compte").get(pk=self.kwargs["pk"])
        context["box_titre"] = releve.nom
        context["box_introduction"] = "Ce relevé est verrouillé : ses opérations ne sont plus modifiables." if releve.verrouille else "Cochez les opérations présentes sur le relevé de la banque. Les soldes se mettent à jour à chaque clic."
        context["releve"] = releve
        operations = ComptaOperation.objects.select_related("tiers", "mode")
        context["operations"] = list(operations.filter(releve=releve))
        if not releve.verrouille:
            # Les opérations à pointer sont affichées par tranches, en commençant par les plus récentes
            limite = self.request.GET.get("limite", "")
            limite = max(int(limite), NBRE_OPERATIONS_TRANCHE) if limite.isdecimal() and len(limite) < 7 else NBRE_OPERATIONS_TRANCHE
            a_pointer = operations.filter(releve__isnull=True, compte_id=releve.compte_id, date__lte=releve.date_fin)
            context["operations"] += a_pointer.order_by("-date", "-pk")[:limite]
            context["nbre_masquees"] = max(a_pointer.count() - limite, 0)
            context["nbre_suivantes"] = min(context["nbre_masquees"], NBRE_OPERATIONS_TRANCHE)
            context["limite_suivante"] = limite + NBRE_OPERATIONS_TRANCHE
        context["operations"].sort(key=lambda operation: (operation.date, operation.pk))
        context["stats"] = utils_rapprochements.Get_stats(releve)
        context["est_dernier"] = utils_rapprochements.Est_dernier(releve)
        return context


class Verrouiller(Page, crud.BaseView, TemplateView):
    """ Verrouille ou déverrouille un relevé """
    template_name = "comptabilite/rapprochements.html"
    verbe_action = ""

    def get(self, request, *args, **kwargs):
        return HttpResponseRedirect(reverse("rapprochements_consulter", args=[self.kwargs["pk"]]))

    def post(self, request, *args, **kwargs):
        releve = ComptaReleve.objects.get(pk=self.kwargs["pk"])
        verrouiller = request.POST.get("action") == "verrouiller"
        if verrouiller and not utils_rapprochements.Get_stats(releve)["equilibre"]:
            messages.add_message(request, messages.ERROR, "Le relevé ne peut pas être verrouillé : l'écart avec le solde de la banque doit être à 0.")
        elif releve.verrouille != verrouiller:
            if verrouiller:
                # On fige le solde de début : il ne doit plus dépendre des autres relevés
                releve.solde_debut = utils_rapprochements.Get_solde_debut(releve)
            releve.verrouille = verrouiller
            releve.save()
            self.save_historique(instance=releve, titre="Verrouillage d'un relevé bancaire" if verrouiller else "Déverrouillage d'un relevé bancaire", detail=releve.nom)
            messages.add_message(request, messages.SUCCESS, "Relevé verrouillé" if verrouiller else "Relevé déverrouillé")
        return HttpResponseRedirect(reverse("rapprochements_consulter", args=[releve.pk]))


def Pointer(request):
    """ Pointe ou dépointe des opérations """
    idreleve = int(request.POST["idreleve"])
    utils_structures.Verifier(request, ComptaReleve, [idreleve], "compte__structure")
    releve = ComptaReleve.objects.filter(pk=idreleve).first()
    if not releve or releve.verrouille:
        return JsonResponse({"erreur": "Ce relevé est verrouillé ou n'existe plus. Actualisez la page."}, status=401)
    listepk = json.loads(request.POST["operations"])
    pointer = request.POST["pointer"] == "true"

    # Une opération ne peut être pointée que sur un relevé de son compte et si elle n'est pas déjà sur un autre relevé
    operations = list(ComptaOperation.objects.filter(pk__in=listepk, compte_id=releve.compte_id).filter(Q(releve__isnull=True) | Q(releve=releve)))
    if len(operations) != len(set(listepk)):
        return JsonResponse({"erreur": "Des opérations ont été modifiées par un autre utilisateur. Actualisez la page."}, status=401)
    utils_rapprochements.Affecter_releve(operations=operations, releve=releve if pointer else None)
    return JsonResponse({"stats": utils_rapprochements.Get_stats(releve)})
