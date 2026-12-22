# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime, uuid
from django.urls import reverse_lazy, reverse
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.db.models import Q, ProtectedError
from django.contrib import messages
from django.views.generic import FormView
from core.views.mydatatableview import MyDatatable, columns, helpers
from core.views import crud
from core.models import Location, Vacance, Ferie, Produit, Prestation
from core.utils import utils_dates, utils_historique
from locations.utils import utils_locations, utils_serie_locations, utils_etats_locations
from locations.utils.utils_locations import Get_tarifs_produit
from locations.forms.etat_location import Formulaire as Formulaire_etat
from locations.forms.supprimer_occurences import Formulaire as Formulaire_supprimer_occurences
from fiche_famille.forms.famille_locations import Formulaire, FORMSET_PRESTATIONS
from fiche_famille.views.famille import Onglet


class Page(Onglet):
    model = Location
    url_liste = "famille_locations_liste"
    url_ajouter = "famille_locations_ajouter"
    url_modifier = "famille_locations_modifier"
    url_supprimer = "famille_locations_supprimer"
    url_supprimer_plusieurs = "famille_locations_supprimer_plusieurs"
    description_liste = "Retrouvez ici les locations de produits (salles, matériel...) réservées par la famille."
    description_saisie = "Renseignez le produit loué, la période et le tarif puis cliquez sur le bouton Enregistrer."
    objet_singulier = "une location"
    objet_pluriel = "des locations"

    def get_context_data(self, **kwargs):
        """ Context data spécial pour onglet """
        context = super(Page, self).get_context_data(**kwargs)
        if not hasattr(self, "verbe_action"):
            context['box_titre'] = "Locations"
        context['onglet_actif'] = "locations"
        if self.request.user.has_perm("core.famille_locations_modifier"):
            context['boutons_liste'] = [
                {"label": "Ajouter", "classe": "btn btn-success", "href": reverse_lazy(self.url_ajouter, kwargs={'idfamille': self.kwargs.get('idfamille', None)}), "icone": "fa fa-plus"},
            ]
        context['bouton_supprimer'] = self.request.user.has_perm("core.famille_locations_modifier")
        # Ajout l'idfamille à l'URL de suppression groupée
        context['url_supprimer_plusieurs'] = reverse_lazy(self.url_supprimer_plusieurs, kwargs={'idfamille': self.kwargs.get('idfamille', None), "listepk": "xxx"})
        return context

    def test_func_page(self):
        if getattr(self, "verbe_action", None) in ("Ajouter", "Modifier", "Supprimer") and not self.request.user.has_perm("core.famille_locations_modifier"):
            return False
        return True

    def get_form_kwargs(self, **kwargs):
        """ Envoie l'idfamille au formulaire """
        form_kwargs = super(Page, self).get_form_kwargs(**kwargs)
        form_kwargs["idfamille"] = self.Get_idfamille()
        return form_kwargs

    def get_success_url(self):
        url = self.url_liste
        if "SaveAndNew" in self.request.POST:
            url = self.url_ajouter
        return reverse_lazy(url, kwargs={'idfamille': self.kwargs.get('idfamille', None)})


class Liste(Page, crud.Liste):
    model = Location
    template_name = "fiche_famille/famille_liste.html"

    def get_queryset(self):
        return Location.objects.select_related("produit").filter(Q(famille=self.Get_idfamille()) & self.Get_filtres("Q"))

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)
        context['impression_introduction'] = ""
        context['impression_conclusion'] = ""
        context['active_checkbox'] = True
        return context

    class datatable_class(MyDatatable):
        filtres = ["idlocation", "date_debut", "date_fin", "etat"]
        check = columns.CheckBoxSelectColumn(label="")
        actions = columns.TextColumn("Actions", sources=None, processor='Get_actions_speciales')
        nom_produit = columns.TextColumn("Nom", sources=["produit__nom"], processor='Get_nom_produit')
        etat = columns.TextColumn("Etat", sources=["etat"], processor="Get_etat")

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ["check", "idlocation", "nom_produit", "date_debut", "date_fin", "etat", "actions"]
            processors = {
                'date_debut': helpers.format_date('%d/%m/%Y %H:%M'),
                'date_fin': helpers.format_date('%d/%m/%Y %H:%M'),
            }
            ordering = ['date_debut']

        def Get_etat(self, instance, *args, **kwargs):
            return utils_locations.Formate_etat(instance)

        def Get_nom_produit(self, instance, *args, **kwargs):
            return self.Echapper(instance.produit.nom)

        def Get_actions_speciales(self, instance, *args, **kwargs):
            view = kwargs["view"]
            if not view.request.user.has_perm("core.famille_locations_modifier"):
                return "<span class='text-red' title='Accès interdit'><i class='fa fa-lock'></i></span>"
            kwargs = view.kwargs
            kwargs["pk"] = instance.pk
            url_supprimer = view.url_supprimer if not instance.serie else "famille_locations_supprimer_occurence"
            actions_etat = {"ANNULEE": [("retablir", "fa-undo", "Rétablir")], "OPTION": [("confirmer", "fa-check", "Confirmer l'option"), ("annuler", "fa-ban", "Annuler l'option")], "CONFIRMEE": [("annuler", "fa-ban", "Annuler la location")]}
            html = [
                self.Create_bouton_modifier(url=reverse(view.url_modifier, kwargs=kwargs)),
                *[self.Create_bouton(url=reverse("famille_locations_etat", kwargs=dict(kwargs, action=action)), title=titre, icone=icone) for action, icone, titre in actions_etat[instance.etat]],
                self.Create_bouton_supprimer(url=reverse(url_supprimer, kwargs=kwargs)),
                self.Create_bouton_imprimer(url=reverse("famille_voir_location", kwargs={"idfamille": kwargs["idfamille"], "idlocation": instance.pk}), title="Imprimer ou envoyer par email la location"),
            ]
            return self.Create_boutons_actions(html)


class Ajouter(Page, crud.Ajouter):
    form_class = Formulaire
    template_name = "fiche_famille/famille_locations.html"

    def get_context_data(self, **kwargs):
        """ Context data spécial pour onglet """
        context = super(Page, self).get_context_data(**kwargs)
        if self.request.POST:
            context["formset_prestations"] = FORMSET_PRESTATIONS(self.request.POST, instance=self.object)
        else:
            context["formset_prestations"] = FORMSET_PRESTATIONS(instance=self.object)
        return context

    def form_valid(self, form):
        resultat = Form_valid_ajouter(form=form, request=self.request, object=self.object)
        if resultat is True:
            messages.add_message(self.request, messages.SUCCESS, form.message_resultat)
            return HttpResponseRedirect(self.get_success_url())
        else:
            return self.render_to_response(self.get_context_data(form=resultat))


class Modifier(Page, crud.Modifier):
    form_class = Formulaire
    template_name = "fiche_famille/famille_locations.html"

    def get_context_data(self, **kwargs):
        """ Context data spécial pour onglet """
        context = super(Page, self).get_context_data(**kwargs)
        if self.request.POST:
            context["formset_prestations"] = FORMSET_PRESTATIONS(self.request.POST, instance=self.object)
        else:
            context["formset_prestations"] = FORMSET_PRESTATIONS(instance=self.object)
        return context

    def form_valid(self, form):
        resultat = Form_valid_modifier(form=form, request=self.request, object=self.object)
        if isinstance(resultat, Location):
            self.object = resultat
            messages.add_message(self.request, messages.SUCCESS, form.message_resultat)
            return HttpResponseRedirect(self.get_success_url())
        else:
            return self.render_to_response(self.get_context_data(form=resultat))


class Changer_etat(Page, FormView):
    """ Confirmer une option, annuler ou rétablir une location """
    form_class = Formulaire_etat
    template_name = "fiche_famille/famille_locations_etat.html"

    def test_func_page(self):
        return self.request.user.has_perm("core.famille_locations_modifier")

    def dispatch(self, request, *args, **kwargs):
        location = get_object_or_404(Location, pk=kwargs["pk"], famille_id=kwargs["idfamille"])
        if location.etat not in utils_etats_locations.ETATS[kwargs["action"]]:
            messages.add_message(request, messages.ERROR, "L'état de cette location a changé entre-temps")
            return HttpResponseRedirect(self.get_success_url())
        return super(Changer_etat, self).dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super(Changer_etat, self).get_context_data(**kwargs)
        context["box_titre"] = context["form"].titre
        return context

    def get_form_kwargs(self, **kwargs):
        form_kwargs = super(Page, self).get_form_kwargs(**kwargs)
        location = get_object_or_404(Location.objects.select_related("famille", "produit"), pk=self.kwargs["pk"], famille_id=self.Get_idfamille())
        form_kwargs.update({"location": location, "action": self.kwargs["action"], "request": self.request, "annuler_url": self.get_success_url()})
        return form_kwargs

    def form_valid(self, form):
        try:
            message = utils_etats_locations.Change_etat(form, self.request.user)
        except utils_etats_locations.Erreur_etat as err:
            form.add_error(None, str(err))
            return self.form_invalid(form)
        messages.add_message(self.request, messages.SUCCESS, message)
        return HttpResponseRedirect(self.get_success_url())


class Supprimer(Page, crud.Supprimer):
    template_name = "fiche_famille/famille_delete.html"

    def Check_protections(self, objet=None):
        protections = []
        if Prestation.objects.filter(location=objet, facture__isnull=False):
            protections.append("Vous ne pouvez pas supprimer cette location car au moins une prestation facturée y est associée")
        return protections


class Supprimer_occurence(Page, crud.Supprimer):
    template_name = "fiche_famille/famille_locations_delete.html"

    def get_context_data(self, **kwargs):
        context = super(Page, self).get_context_data(**kwargs)
        context["nbre_occurences"] = Location.objects.filter(serie=self.object.serie).count()
        context["form_supprimer"] = Formulaire_supprimer_occurences()
        return context

    def post(self, request, **kwargs):
        form = Formulaire_supprimer_occurences(request.POST)
        form.is_valid()
        
        # Suppression des occurences
        resultat = Supprime_occurences(idlocation=kwargs["pk"], donnees=form.cleaned_data["donnees"], periode=form.cleaned_data["periode"], self=self)
        if resultat != True:
            messages.add_message(request, messages.ERROR, resultat)
            return HttpResponseRedirect(self.get_success_url(), status=303)

        # Confirmation de la suppression
        messages.add_message(self.request, messages.SUCCESS, 'Suppressions effectuées avec succès')

        return HttpResponseRedirect(self.get_success_url())


class Supprimer_plusieurs(Page, crud.Supprimer_plusieurs):
    template_name = "fiche_famille/famille_delete.html"

    def Check_protections(self, objets=[]):
        protections = []
        prestations_facturees = {}
        for prestation in Prestation.objects.filter(location__in=objets, facture__isnull=False):
            prestations_facturees[prestation.location_id] = True
        for location in objets:
            if location.pk in prestations_facturees:
                protections.append("La location ID%d est déjà facturée" % location.pk)
        return protections


def Lire_prestations(formset=None):
    """ Lignes de prestations à enregistrer, sans les lignes supprimées ni les lignes laissées vides """
    return [ligne for ligne in formset.forms if ligne.cleaned_data and not ligne.cleaned_data.get("DELETE")]


def Enregistre_prestation(ligne=None, location=None, nouvelle=False):
    prestation = ligne.save(commit=False)
    if nouvelle:
        prestation.pk = None
    prestation.location = location
    prestation.date = location.date_debut.date()
    prestation.famille = location.famille
    prestation.montant_initial = prestation.montant
    prestation.categorie = "location"
    prestation.save()


def Historise_location(request=None, titre="", location=None, detail=None):
    utils_historique.Ajouter(titre=titre, detail=detail or utils_locations.Texte_location(location), utilisateur=request.user, famille=location.famille_id, objet="Location", idobjet=location.pk, classe="Location")


@transaction.atomic
def Form_valid_ajouter(form=None, request=None, object=None):
    """ Renvoie True ou le formulaire contenant les erreurs. Le message de confirmation est dans form.message_resultat. """
    # Vérification du formulaire et des prestations
    formset_prestations = FORMSET_PRESTATIONS(request.POST, instance=object)
    if not form.is_valid():
        return form
    option = form.cleaned_data["etat"] == "OPTION"
    if not option and not formset_prestations.is_valid():
        form.add_error(None, "Vérifiez les prestations : chaque ligne doit avoir un libellé et un montant")
        return form
    # La prestation d'une option est créée lors de sa confirmation
    prestations = Lire_prestations(formset_prestations) if not option else []

    # Le produit est verrouillé pour éviter deux réservations simultanées
    donnees = form.cleaned_data
    produit = Produit.objects.select_for_update().get(pk=donnees["produit"].pk)

    # Période unique ou sans fin
    if donnees["selection_periode"] != "RECURRENCE":
        anomalies = utils_locations.Verifie_dispo_produit(produit=produit, date_debut=donnees["date_debut"], date_fin=donnees["date_fin"], quantite=donnees["quantite"])
        if anomalies:
            for anomalie in anomalies:
                form.add_error("date_debut", anomalie)
            return form
        location = form.save()
        for ligne in prestations:
            Enregistre_prestation(ligne, location, nouvelle=True)
        Historise_location(request, "Ajout d'une option de location" if option else "Ajout d'une location", location)
        form.message_resultat = "Option enregistrée" if option else "Location enregistrée"
        return True

    # Récurrence
    occurences, ignorees = utils_locations.Verifie_occurences(produit, Calcule_occurences(donnees), donnees["quantite"])
    if ignorees and not donnees["recurrence_ignorer"]:
        dates = ", ".join([occurence["date_debut"].strftime("%d/%m/%Y") for occurence in ignorees[:10]]) + ("..." if len(ignorees) > 10 else "")
        form.add_error("recurrence_date_debut", "Le produit est indisponible à %d date(s) : %s" % (len(ignorees), dates))
        return form
    if not occurences:
        form.add_error("recurrence_date_debut", "Aucune location à créer : aucune date disponible ne correspond à cette récurrence")
        return form

    serie = str(uuid.uuid4())
    for occurence in occurences:
        location = Location.objects.create(famille=donnees["famille"], produit=produit, observations=donnees["observations"], date_debut=occurence["date_debut"], date_fin=occurence["date_fin"], quantite=donnees["quantite"], serie=serie, etat=donnees["etat"], option_limite=donnees["option_limite"])
        form.Enregistre_questionnaire(location)
        for ligne in prestations:
            Enregistre_prestation(ligne, location, nouvelle=True)
    Historise_location(request, "Ajout d'une série de locations", location, "%d %s(s) : %s du %s au %s" % (len(occurences), "option" if option else "location", produit.nom, occurences[0]["date_debut"].strftime("%d/%m/%Y"), occurences[-1]["date_debut"].strftime("%d/%m/%Y")))
    form.message_resultat = "%d %s%s enregistrée%s" % (len(occurences), "option" if option else "location", "s" if len(occurences) > 1 else "", "s" if len(occurences) > 1 else "")
    if ignorees:
        form.message_resultat += ", %d date%s ignorée%s" % (len(ignorees), "s" if len(ignorees) > 1 else "", "s" if len(ignorees) > 1 else "")
    return True


@transaction.atomic
def Form_valid_modifier(form=None, request=None, object=None):
    """ Renvoie la location ou le formulaire contenant les erreurs. Le message de confirmation est dans form.message_resultat. """
    # Vérification du formulaire
    if not form.is_valid():
        return form

    # Une location facturée ne peut plus changer de produit, de dates ni de quantité. Ses prestations sont également verrouillées.
    # Une location annulée est verrouillée de la même façon.
    facturee = utils_locations.Est_facturee(object) or object.etat == "ANNULEE"
    if facturee and {"produit", "date_debut", "date_fin", "quantite"} & set(form.changed_data):
        form.add_error("date_debut", "Cette location est %s : le produit, les dates et la quantité ne peuvent plus être modifiés" % ("annulée" if object.etat == "ANNULEE" else "déjà facturée"))
        return form
    if facturee and form.Get_champs_etat():
        form.add_error("etat", "Cette location est déjà facturée : son état ne peut plus être modifié ici")
        return form
    option = object.etat == "OPTION"

    if not facturee:
        # Vérification du formset des prestations
        formset_prestations = FORMSET_PRESTATIONS(request.POST, instance=object)
        if not formset_prestations.is_valid() and not option:
            form.add_error(None, "Vérifiez les prestations : chaque ligne doit avoir un libellé et un montant")
            return form

        # Recherche dispo produit
        donnees = form.cleaned_data
        produit = Produit.objects.select_for_update().get(pk=donnees["produit"].pk)
        if form.Get_portee() != "OCCURENCE":
            return Modifie_serie(form, request, object, formset_prestations)
        anomalies = []
        if form.Reservation_modifiee():
            anomalies = utils_locations.Verifie_dispo_produit(produit=produit, date_debut=donnees["date_debut"], date_fin=donnees["date_fin"], location_exclue=object, quantite=donnees["quantite"])
        if anomalies:
            for anomalie in anomalies:
                form.add_error("date_debut", anomalie)
            return form

    # Sauvegarde de la location
    object = form.save()

    # Sauvegarde des prestations
    if not facturee and option:
        Prestation.objects.filter(location=object).delete()
    elif not facturee:
        for ligne in formset_prestations.forms:
            if ligne.cleaned_data.get("DELETE") and ligne.instance.pk:
                ligne.instance.delete()
        for ligne in Lire_prestations(formset_prestations):
            Enregistre_prestation(ligne, object)

    Historise_location(request, "Modification d'une location", object)
    form.message_resultat = "Option enregistrée" if option else "Location enregistrée"
    return object


def Modifie_serie(form=None, request=None, object=None, formset_prestations=None):
    """ Applique les champs modifiés aux autres locations de la série """
    option = form.cleaned_data["etat"] == "OPTION"
    plan = utils_serie_locations.Prepare_modification(form, formset_prestations.has_changed())
    if plan["erreur"]:
        form.add_error("date_debut", plan["erreur"])
        return form
    if plan["indisponibles"] and not form.cleaned_data["recurrence_ignorer"]:
        dates = ", ".join([utils_serie_locations.Texte_date(element) for element in plan["indisponibles"][:10]]) + ("..." if len(plan["indisponibles"]) > 10 else "")
        form.add_error("date_debut", "Modification impossible à %d date(s), car le produit y est indisponible : %s" % (len(plan["indisponibles"]), dates))
        return form

    # Location affichée
    object = form.save()
    if option:
        Prestation.objects.filter(location=object).delete()
    else:
        for ligne in formset_prestations.forms:
            if ligne.cleaned_data.get("DELETE") and ligne.instance.pk:
                ligne.instance.delete()
        for ligne in Lire_prestations(formset_prestations):
            Enregistre_prestation(ligne, object)

    # Autres locations de la série
    modeles = list(Prestation.objects.filter(location=object).order_by("pk"))
    for element in plan["modifiees"]:
        location = element["location"]
        if location.pk == object.pk:
            continue
        ancien_produit = location.produit
        location.produit, location.date_debut, location.date_fin, location.quantite = element["produit"], element["date_debut"], element["date_fin"], element["quantite"]
        location.etat, location.option_limite = element["etat"], element["option_limite"]
        if "observations" in plan["champs"]:
            location.observations = form.cleaned_data["observations"]
        location.save()
        prestations = Prestation.objects.filter(location=location)
        if location.etat == "OPTION":
            prestations.delete()
        elif "prestation" in plan["champs"]:
            # Les prestations sont remplacées par celles de la location affichée
            prestations.delete()
            for modele in modeles:
                Prestation.objects.create(date=location.date_debut.date(), categorie="location", label=modele.label, montant_initial=modele.montant, montant=modele.montant, tva=modele.tva, famille=location.famille, location=location)
        else:
            prestations.update(date=location.date_debut.date())
            if location.produit_id != ancien_produit.pk:
                prestations.filter(label=ancien_produit.nom).update(label=location.produit.nom)

    form.message_resultat = utils_serie_locations.Texte_resultat(plan)
    Historise_location(request, "Modification d'une série de locations", object, "%s (%s) : %s" % (form.message_resultat, ", ".join(plan["textes_champs"]) or "aucun champ", utils_locations.Texte_location(object)))
    return object


def Calcule_occurences(cleaned_data={}):
    """ Calcule les occurences """
    liste_resultats = []

    liste_vacances = Vacance.objects.all()
    liste_feries = Ferie.objects.all()

    # Liste dates
    listeDates = [cleaned_data["recurrence_date_debut"],]
    tmp = cleaned_data["recurrence_date_debut"]
    while tmp < cleaned_data["recurrence_date_fin"]:
        tmp += datetime.timedelta(days=1)
        listeDates.append(tmp)

    date = cleaned_data["recurrence_date_debut"]
    frequence_type = int(cleaned_data["recurrence_frequence_type"])
    numSemaine = int(cleaned_data["recurrence_frequence_type"])
    dateTemp = date
    for date in listeDates:

        # Vérifie période et jour
        valide = False
        if utils_dates.EstEnVacances(date=date, liste_vacances=liste_vacances):
            if date.weekday() in cleaned_data["recurrence_jours_vacances"]:
                valide = True
        else:
            if date.weekday() in cleaned_data["recurrence_jours_scolaires"]:
                valide = True

        # Calcul le numéro de semaine
        if len(listeDates) > 0:
            if date.weekday() < dateTemp.weekday():
                numSemaine += 1

        # Fréquence semaines
        if frequence_type in (2, 3, 4):
            if numSemaine % frequence_type != 0:
                valide = False

        # Semaines paires et impaires
        if valide == True and frequence_type in (5, 6):
            numSemaineAnnee = date.isocalendar()[1]
            if numSemaineAnnee % 2 == 0 and frequence_type == 6:
                valide = False
            if numSemaineAnnee % 2 != 0 and frequence_type == 5:
                valide = False

        # Vérifie si férié
        if not cleaned_data["recurrence_feries"] and utils_dates.EstFerie(date, liste_feries):
            valide = False

        # Application
        if valide:
            date_debut_final = datetime.datetime(year=date.year, month=date.month, day=date.day, hour=cleaned_data["recurrence_heure_debut"].hour, minute=cleaned_data["recurrence_heure_debut"].minute)
            date_fin_final = datetime.datetime(year=date.year, month=date.month, day=date.day, hour=cleaned_data["recurrence_heure_fin"].hour, minute=cleaned_data["recurrence_heure_fin"].minute)
            liste_resultats.append({"date_debut": date_debut_final, "date_fin": date_fin_final})

        dateTemp = date
    return liste_resultats


def Supprime_occurences(idlocation=None, donnees=None, periode=None, self=None):
    # Importation des objets à supprimer
    objet_selection = Location.objects.get(pk=idlocation)
    if donnees == "OCCURENCE":
        objets = [objet_selection,]
    elif donnees == "PERIODE":
        date_debut, date_fin = utils_dates.ConvertDateRangePicker(periode)
        objets = Location.objects.filter(serie=objet_selection.serie, date_debut__date__gte=date_debut, date_fin__date__lte=date_fin)
    else:
        objets = Location.objects.filter(serie=objet_selection.serie)

    # Check protections
    protections = []
    prestations_facturees = {}
    for prestation in Prestation.objects.filter(location__in=objets, facture__isnull=False):
        prestations_facturees[prestation.location_id] = True
    for location in objets:
        if location.pk in prestations_facturees:
            protections.append("La location ID%d est déjà facturée" % location.pk)
    if protections:
        return "Suppression impossible : " + ". ".join(protections)

    # Suppression des objets
    for objet in objets:
        pk = objet.pk
        try:
            message_erreur = objet.delete()
            if isinstance(message_erreur, str):
                return message_erreur
        except ProtectedError as e:
            texte_resultats = crud.Formate_liste_objets(objets=e.protected_objects)
            return "La suppression de '%s' est impossible car cet élément est rattaché aux données suivantes : %s." % (objet, texte_resultats)

        # Enregistrement dans l'historique
        objet.pk = pk
        if self:
            self.save_historique(objet)

    return True
