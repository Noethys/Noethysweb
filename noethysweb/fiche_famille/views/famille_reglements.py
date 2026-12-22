# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json
from decimal import Decimal
from django.urls import reverse_lazy, reverse
from django.http import JsonResponse
from django.shortcuts import render
from django.db import transaction
from django.db.models import Sum, Q
from core.views.mydatatableview import MyDatatable, columns, helpers
from core.views import crud
from core.models import Famille, Reglement, Payeur, Emetteur, ModeReglement, Prestation, Ventilation, Mandat, Facture
from core.utils import utils_dates, utils_texte
from fiche_famille.forms.famille_remboursement import Get_situation_famille
from facturation.utils import utils_factures
from fiche_famille.forms.famille_reglements import Formulaire
from fiche_famille.views.famille import Onglet


def Regler_facture(request):
    """ Régler une facture selon son numéro """
    numero_facture = request.POST.get("numero_facture")
    idfamille = int(request.POST.get("idfamille"))

    # Recherche la facture à régler
    try:
        conditions = Q(numero=numero_facture, etat__isnull=True)
        if idfamille:
            conditions &= Q(famille=idfamille)
        facture = Facture.objects.get(conditions)
    except:
        return JsonResponse({"erreur": "Aucune facture valide ne correspond à ce numéro"}, status=401)

    # Si facture déjà réglée
    if not facture.solde_actuel:
        return JsonResponse({"erreur": "Cette facture a déjà été intégralement réglée"}, status=401)

    return JsonResponse({"url": reverse_lazy("famille_reglements_ajouter", kwargs={"idfamille": facture.famille_id, "idfacture": facture.pk})})


def Get_ventilation(request):
    """ Renvoie une liste d'activités """
    mode_regroupement = request.POST.get("regroupement", "mois")
    idfamille = request.POST.get("idfamille", 0)
    idreglement = request.POST.get("idreglement", 0)

    # Importation de la ventilation antérieure
    ventilations_anterieures = Ventilation.objects.values('prestation').filter(famille_id=idfamille).exclude(reglement_id=idreglement).annotate(total=Sum("montant"))
    dict_ventilations_anterieures = {x["prestation"]: x["total"] for x in ventilations_anterieures}

    # Importation de la ventilation du règlement
    ventilations_reglement = Ventilation.objects.values('prestation').filter(reglement_id=idreglement).annotate(total=Sum("montant"))
    dict_ventilations_reglement = {x["prestation"]: x["total"] for x in ventilations_reglement}

    # Importation des prestations de la famille
    prestations = Prestation.objects.select_related('individu', 'facture').filter(famille_id=idfamille).order_by("date")
    liste_prestations = []
    for prestation in prestations:
        ventilation_anterieure = dict_ventilations_anterieures.get(prestation.pk, Decimal(0))
        ventilation_reglement = dict_ventilations_reglement.get(prestation.pk, Decimal(0))
        montant_ventile = ventilation_anterieure + ventilation_reglement

        if (prestation.montant >= Decimal(0) and montant_ventile < prestation.montant) or (prestation.montant < Decimal(0) and montant_ventile > prestation.montant) or ventilation_reglement != Decimal(0):
            prestation.ventilation_anterieure = ventilation_anterieure
            prestation.ventilation_reglement = ventilation_reglement
            prestation.reste_ventilation = prestation.montant - ventilation_reglement - ventilation_anterieure
            liste_prestations.append(prestation)

    context = {"prestations": liste_prestations, "mode_regroupement": mode_regroupement}
    return render(request, "fiche_famille/widgets/ventilation_ajax.html", context)


def On_selection_mode_reglement(request):
    idmode = request.POST.get("idmode")
    if not idmode or idmode == "None":
        return JsonResponse({"numero_piece": None, "emetteurs": []})
    mode = ModeReglement.objects.get(pk=int(idmode))
    emetteurs = Emetteur.objects.filter(mode_id=int(idmode)).order_by("nom")
    return JsonResponse({"numero_piece": mode.numero_piece, "emetteurs": [{"id": emetteur.pk, "text": emetteur.nom, "image": emetteur.image.name} for emetteur in emetteurs]})


def Modifier_payeur(request):
    action = request.POST.get("action")
    idpayeur = request.POST.get("id")
    nom = request.POST.get("valeur")
    donnees_extra = json.loads(request.POST.get("donnees_extra"))

    # Ajouter un payeur
    if action == "ajouter":
        payeur = Payeur.objects.create(famille_id=int(donnees_extra["idfamille"]), nom=nom)
        return JsonResponse({"action": action, "id": payeur.pk, "valeur": payeur.nom})

    # Modifier un payeur
    if action == "modifier":
        payeur = Payeur.objects.get(idpayeur=int(idpayeur))
        payeur.nom = nom
        payeur.save()
        return JsonResponse({"action": action, "id": payeur.pk, "valeur": payeur.nom})

    # Supprimer un payeur
    if action == "supprimer":
        try:
            payeur = Payeur.objects.get(idpayeur=int(idpayeur))
            payeur.delete()
            return JsonResponse({"action": action, "id": int(idpayeur)})
        except:
            return JsonResponse({"erreur": "Vous ne pouvez pas supprimer cette donnée"}, status=401)

    return JsonResponse({"erreur": "Erreur !"}, status=401)


class Page(Onglet):
    model = Reglement
    url_liste = "famille_reglements_liste"
    url_ajouter = "famille_reglements_ajouter"
    url_modifier = "famille_reglements_modifier"
    url_supprimer = "famille_reglements_supprimer"
    url_supprimer_plusieurs = "famille_reglements_supprimer_plusieurs"
    description_liste = "Retrouvez ici les règlements de la famille. Chaque règlement est ventilé sur les prestations qu'il paie."
    description_saisie = "Renseignez le règlement (date, mode, payeur, montant), vérifiez sa ventilation sur les prestations puis cliquez sur le bouton Enregistrer."
    objet_singulier = "un règlement"
    objet_pluriel = "des règlements"
    format_historique = "Règlement ID{0.pk} Date={0.date} Mode={0.mode} Numéro={0.numero_piece} Montant={0.montant}"

    def get_context_data(self, **kwargs):
        """ Context data spécial pour onglet """
        context = super(Page, self).get_context_data(**kwargs)
        if not hasattr(self, "verbe_action"):
            context['box_titre'] = "Règlements"
        context['onglet_actif'] = "reglements"
        context['bouton_supprimer'] = self.request.user.has_perm("core.famille_reglements_modifier")
        # Ajout l'idfamille à l'URL de suppression groupée
        context['url_supprimer_plusieurs'] = reverse_lazy(self.url_supprimer_plusieurs, kwargs={'idfamille': self.kwargs.get('idfamille', None), "listepk": "xxx"})
        # Vérifie si le prélèvement est actif
        context['nbre_mandats_actifs'] = Mandat.objects.filter(famille_id=self.kwargs['idfamille'], actif=True).count()
        return context

    def test_func_page(self):
        if getattr(self, "verbe_action", None) in ("Ajouter", "Modifier", "Supprimer") and not self.request.user.has_perm("core.famille_reglements_modifier"):
            return False
        return True

    def get_form_kwargs(self, **kwargs):
        """ Envoie l'idindividu au formulaire """
        form_kwargs = super(Page, self).get_form_kwargs(**kwargs)
        form_kwargs["idfamille"] = self.Get_idfamille()
        form_kwargs["idfacture"] = self.kwargs.get("idfacture", None)
        return form_kwargs

    def get_success_url(self):
        """ Renvoie vers la liste après le formulaire """
        url = self.url_liste
        if "SaveAndNew" in self.request.POST:
            url = self.url_ajouter
        return reverse_lazy(url, kwargs={'idfamille': self.kwargs.get('idfamille', None)})



class Liste(Page, crud.Liste):
    model = Reglement
    template_name = "fiche_famille/famille_reglements.html"

    def get_queryset(self):
        return Reglement.objects.select_related('mode', 'emetteur', 'payeur', 'depot').annotate(ventile=Sum("ventilation__montant")).filter(Q(famille__pk=self.Get_idfamille()) & self.Get_filtres("Q"))

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)
        context['impression_introduction'] = ""
        context['impression_conclusion'] = ""
        context['active_checkbox'] = True
        context['totaux'] = json.dumps(["montant", "ventile"])
        context['credit_remboursable'] = Get_situation_famille(self.Get_idfamille())["credit"]
        return context

    class datatable_class(MyDatatable):
        filtres = ['idreglement', 'date', 'mode__label', 'emetteur__nom', 'numero_piece', 'payeur__nom', 'montant', 'depot__date']

        check = columns.CheckBoxSelectColumn(label="")
        actions = columns.TextColumn("Actions", sources=None, processor='Get_actions_speciales')
        mode = columns.TextColumn("Mode", sources=['mode__label'])
        emetteur = columns.TextColumn("Emetteur", sources=['emetteur__nom'])
        payeur = columns.TextColumn("Payeur", sources=['payeur__nom'])
        depot = columns.TextColumn("Dépôt", sources=['depot__date'], processor='Get_date_depot')
        ventile = columns.TextColumn("Ventilé", sources=None, processor='Formate_ventile')

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ['check', 'idreglement', 'date', 'mode', 'emetteur', 'numero_piece', 'payeur', 'montant', 'ventile', 'depot']
            hidden_columns = ["emetteur",]
            processors = {
                'date': helpers.format_date('%d/%m/%Y'),
                'depot': helpers.format_date('%d/%m/%Y'),
                'montant': "Formate_montant_standard",
            }
            ordering = ['date']
            footer = True

        def Formate_ventile(self, instance, **kwargs):
            if not instance.ventile:
                instance.ventile = Decimal(0)
            if instance.ventile == Decimal(0):
                classe = "text-red"
            elif instance.ventile == instance.montant:
                classe = "text-green"
            else:
                classe = "text-orange"
            return "<span class='%s'>%s</span>" % (classe, utils_texte.Formate_montant(instance.ventile, avec_symbole=False))

        def Get_date_depot(self, instance, *args, **kwargs):
            if instance.depot:
                return utils_dates.ConvertDateToFR(instance.depot.date)
            return ""

        def Get_actions_speciales(self, instance, *args, **kwargs):
            """ Inclut l'idindividu dans les boutons d'actions """
            view = kwargs["view"]
            if not view.request.user.has_perm("core.famille_reglements_modifier"):
                return "<span class='text-red' title='Accès interdit'><i class='fa fa-lock'></i></span>"
            kwargs = view.kwargs
            kwargs["pk"] = instance.pk
            html = [
                self.Create_bouton_modifier(url=reverse(view.url_modifier, kwargs=kwargs)),
                self.Create_bouton_supprimer(url=reverse(view.url_supprimer, kwargs=kwargs)),
                self.Create_bouton_imprimer(url=reverse("famille_recus_ajouter", kwargs={"idfamille": kwargs["idfamille"], "idreglement": instance.pk}), title="Editer un reçu"),
            ]
            return self.Create_boutons_actions(html)


class ClasseCommune(Page):
    form_class = Formulaire
    template_name = "fiche_famille/famille_reglements.html"

    def get_context_data(self, *args, **kwargs):
        context_data = super(ClasseCommune, self).get_context_data(**kwargs)
        return context_data

    def form_valid(self, form):
        # Enregistrement du règlement
        reglement = form.save(commit=True)

        # Enregistrement de la ventilation
        liste_ventilations = json.loads(self.request.POST.get("ventilation"))

        with transaction.atomic():
            # Verrouille le règlement pour éviter les doublons en cas d'enregistrements simultanés
            Reglement.objects.select_for_update().get(pk=reglement.pk)

            # Importe les ventilations existantes (plusieurs lignes possibles pour une même prestation)
            dict_ventilations = {}
            for ventilation in Ventilation.objects.filter(reglement_id=reglement.pk).order_by("pk"):
                dict_ventilations.setdefault(ventilation.prestation_id, []).append(ventilation)
            liste_ID_prestations = list(dict_ventilations.keys())

            # Enregistre les ventilations
            liste_IDtraitees = []
            liste_ID_obsoletes = []
            for dict_temp in liste_ventilations:
                idprestation = int(dict_temp["idprestation"])
                existantes = dict_ventilations.pop(idprestation, [])
                ventilation = existantes[0] if existantes else Ventilation(reglement=reglement, prestation_id=idprestation)
                ventilation.famille = reglement.famille
                ventilation.montant = Decimal(dict_temp["montant"])
                ventilation.save()
                liste_IDtraitees.append(idprestation)

                # Le montant saisi est le total de la prestation : les doublons éventuels sont supprimés
                liste_ID_obsoletes += [doublon.pk for doublon in existantes[1:]]

            # Supprime les ventilations obsolètes
            for ventilations in dict_ventilations.values():
                liste_ID_obsoletes += [ventilation.pk for ventilation in ventilations]
            Ventilation.objects.filter(pk__in=liste_ID_obsoletes).delete()

        # Recalcule le solde des factures associées
        utils_factures.Maj_solde_actuel(liste_idprestation=liste_ID_prestations + liste_IDtraitees)

        # Confirmation des réservations à payer désormais réglées
        from consommations.utils import utils_reservations_a_payer
        utils_reservations_a_payer.Confirmer(idfamilles=[reglement.famille_id])

        return super().form_valid(form)



class Ajouter(ClasseCommune, crud.Ajouter):
    form_class = Formulaire
    template_name = "fiche_famille/famille_edit.html"

    def get_success_url(self):
        """ Renvoie vers la liste après le formulaire """
        famille = Famille.objects.get(pk=self.kwargs.get('idfamille', None))
        if famille.email_recus and self.object:
            # Si famille abonnée à l'envoi des reçus par email
            return reverse_lazy("reglement_recu_auto", kwargs={"idfamille": famille.pk, "idreglement": self.object.pk if self.object else 0})
        url = self.url_ajouter if "SaveAndNew" in self.request.POST else self.url_liste
        return reverse_lazy(url, kwargs={"idfamille": famille.pk})


class Modifier(ClasseCommune, crud.Modifier):
    form_class = Formulaire
    template_name = "fiche_famille/famille_edit.html"


class Supprimer(Page, crud.Supprimer):
    template_name = "fiche_famille/famille_delete.html"
    liste_idprestation = []

    def Avant_suppression(self, objet=None):
        # Met à jour le solde des factures associées aux prestations du règlement
        self.liste_idprestation = [ventilation.prestation_id for ventilation in Ventilation.objects.filter(reglement=objet)]
        return True

    def Apres_suppression(self, objet=None):
        utils_factures.Maj_solde_actuel(liste_idprestation=self.liste_idprestation)

    # def delete(self, request, *args, **kwargs):
    #     """ Empêche la suppression de règlement déjà inclus dans dépôt """
    #     if self.get_object().depot:
    #         messages.add_message(request, messages.ERROR, "La suppression est impossible car ce règlement est déjà inclus dans un dépôt")
    #         return HttpResponseRedirect(self.get_success_url(), status=303)
    #     reponse = super(Supprimer, self).delete(request, *args, **kwargs)
    #     return reponse


class Supprimer_plusieurs(Page, crud.Supprimer_plusieurs):
    template_name = "fiche_famille/famille_delete.html"
    liste_idprestation = []

    def Avant_suppression(self, objets=[]):
        # Met à jour le solde des factures associées aux prestations du règlement
        for reglement in objets:
            self.liste_idprestation += [ventilation.prestation_id for ventilation in Ventilation.objects.filter(reglement=reglement)]
        return True

    def Apres_suppression(self, objets=[]):
        utils_factures.Maj_solde_actuel(liste_idprestation=self.liste_idprestation)
