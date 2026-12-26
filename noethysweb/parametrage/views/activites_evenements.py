# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime, json
from copy import deepcopy
from urllib.parse import urlencode
from django.urls import reverse_lazy, reverse
from django.views.generic import TemplateView
from django.core.files.base import ContentFile
from django.db.models import Count, Max, Q
from django.contrib import messages
from django.db import transaction
from django.http import HttpResponseRedirect, JsonResponse
from django.utils.html import format_html
from core.views.mydatatableview import MyDatatable, columns
from core.views import crud
from core.utils import utils_historique, utils_images, utils_preferences
from core.models import CategorieEvenement, Consommation, Evenement, Groupe, Ouverture, Prestation, Tarif, TarifLigne, UniteRemplissage
from parametrage.views.activites import Is_activite_autorisee, Onglet
from parametrage.forms.activites_evenements import Formulaire, Formulaire_modifier_plusieurs, Formulaire_suppression

JOURS = ("lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim.")
ETATS_PLACES = ("reservation", "present", "apayer")


def Formate_evenement(evenement):
    return "%s du %s (%s)" % (evenement.nom, evenement.date.strftime("%d/%m/%Y"), evenement.groupe)


def Copier_image(image):
    """ Copie indépendante du fichier d'une image """
    with image.storage.open(image.name, "rb") as fichier:
        return ContentFile(fichier.read(), name=image.name)


def Formate_date(date):
    return "%s %s" % (JOURS[date.weekday()], date.strftime("%d/%m/%Y"))


class Page(Onglet):
    model = Evenement
    url_liste = "activites_evenements_liste"
    url_ajouter = "activites_evenements_ajouter"
    url_modifier = "activites_evenements_modifier"
    url_modifier_plusieurs = "activites_evenements_modifier_plusieurs"
    url_supprimer = "activites_evenements_supprimer"
    url_supprimer_plusieurs = "activites_evenements_supprimer_plusieurs"
    description_liste = "Les événements sont des animations ponctuelles proposées sur une date donnée : sortie, spectacle, atelier, mini-camp... Chacun peut avoir sa propre capacité d'accueil et son propre tarif. Vous devez avoir créé au préalable au moins une unité de consommation de type 'Evénementiel'. Pour en créer plusieurs à la fois, utilisez le bouton d'importation depuis un fichier Excel."
    description_saisie = "Renseignez le nom, la ou les dates, l'unité et le groupe de l'événement, puis si besoin sa capacité d'accueil et sa tarification, et cliquez sur le bouton Enregistrer."
    objet_singulier = "un événement"
    objet_pluriel = "des événements"

    def get_context_data(self, **kwargs):
        """ Context data spécial pour onglet """
        context = super(Page, self).get_context_data(**kwargs)
        context['box_titre'] = "Événements"
        context['onglet_actif'] = "evenements"
        context['boutons_liste'] = [
            {"label": "Ajouter", "classe": "btn btn-success", "href": reverse_lazy(self.url_ajouter, kwargs={'idactivite': self.Get_idactivite()}), "icone": "fa fa-plus"},
            {"label": "Catégories d'événements", "classe": "btn btn-default", "href": reverse_lazy("activites_evenements_categories_liste", kwargs={'idactivite': self.Get_idactivite()}), "icone": "fa fa-gear"},
            {"label": "Importer depuis Excel", "classe": "btn btn-default", "href": reverse_lazy("activites_evenements_importer", kwargs={'idactivite': self.Get_idactivite()}), "icone": "fa fa-download"},
        ]
        # Ajout l'idactivite à l'URL de suppression groupée
        context["url_supprimer_plusieurs"] = reverse_lazy(self.url_supprimer_plusieurs, kwargs={"idactivite": self.kwargs.get("idactivite", None), "listepk": "xxx"})
        context["url_modifier_plusieurs"] = reverse_lazy(self.url_modifier_plusieurs, kwargs={"idactivite": self.kwargs.get("idactivite", None), "listepk": "xxx"})
        return context

    def get_form_kwargs(self, **kwargs):
        """ Envoie l'idactivite au formulaire """
        form_kwargs = super(Page, self).get_form_kwargs(**kwargs)
        form_kwargs["idactivite"] = self.Get_idactivite()
        return form_kwargs

    def get_success_url(self):
        """ Renvoie vers la liste après le formulaire """
        url = self.url_liste
        if "SaveAndTarifs" in self.request.POST and getattr(self, "object", None):
            return reverse_lazy("activites_evenements_tarifs_liste", args=[self.Get_idactivite(), self.object.pk])
        if "SaveAndNew" in self.request.POST:
            url = self.url_ajouter
        return reverse_lazy(url, kwargs={'idactivite': self.Get_idactivite()})

    def Appliquer_tarification(self, evenement=None, type_tarification=None, copie_evenement=None):
        """ Met en cohérence les tarifs avancés de l'événement avec le type de tarification choisi """
        if type_tarification == "AVANCE":
            Tarif.objects.filter(evenement=evenement).exclude(date_debut=evenement.date, date_fin=evenement.date).update(date_debut=evenement.date, date_fin=evenement.date)
            return
        Tarif.objects.filter(evenement=evenement).delete()
        if type_tarification == "EXISTANT":
            self.Copie_tarifs_evenement_existant(evenement=evenement, copie_evenement=copie_evenement)
            if copie_evenement.montant and not Tarif.objects.filter(evenement=copie_evenement).exists():
                evenement.montant = copie_evenement.montant
                evenement.save()

    def Creer_ouverture(self, evenement):
        """ Ouvre le calendrier à la date de l'événement si besoin """
        if Ouverture.objects.filter(date=evenement.date, groupe=evenement.groupe, unite=evenement.unite).exists():
            return 0
        Ouverture.objects.create(date=evenement.date, activite=evenement.activite, groupe=evenement.groupe, unite=evenement.unite)
        return 1

    def Copie_tarifs_evenement_existant(self, evenement=None, copie_evenement=None):
        for tarif in Tarif.objects.filter(evenement=copie_evenement):
            nouveau_tarif = deepcopy(tarif)

            # Duplication d'une tarif existant
            nouveau_tarif.pk = None
            nouveau_tarif.evenement = evenement
            nouveau_tarif.date_debut = evenement.date
            nouveau_tarif.date_fin = evenement.date
            nouveau_tarif.save()

            # Recopie également les champs manytomany
            nouveau_tarif.categories_tarifs.add(*tarif.categories_tarifs.all())
            groupes = list(tarif.groupes.all())
            nouveau_tarif.groupes.add(*groupes)
            if groupes and evenement.groupe not in groupes:
                # Un tarif réservé à d'autres groupes ne s'appliquerait jamais à cet événement
                nouveau_tarif.groupes.add(evenement.groupe)
            nouveau_tarif.cotisations.add(*tarif.cotisations.all())
            nouveau_tarif.caisses.add(*tarif.caisses.all())

            # Recopie les lignes de tarifs
            for ligne_tarif in TarifLigne.objects.filter(tarif=tarif):
                ligne_tarif.pk = None
                ligne_tarif.tarif = nouveau_tarif
                ligne_tarif.save()


class Liste(Page, crud.Liste):
    model = Evenement
    template_name = "parametrage/activite_evenements_liste.html"

    def Get_base(self):
        """ Evénements de l'activité selon les choix de groupe et de catégorie """
        conditions = Q(activite=self.Get_idactivite())
        for champ in ("groupe", "categorie"):
            if self.request.GET.get(champ, "").isdigit():
                conditions &= Q(**{champ: int(self.request.GET[champ])})
        return Evenement.objects.filter(conditions)

    def Get_periode(self):
        """ Période affichée : les événements à venir par défaut, ou tous s'il n'y en a aucun """
        periode = self.request.GET.get("periode")
        if periode in ("AVENIR", "PASSES", "TOUS"):
            return periode
        return "AVENIR" if self.Get_base().filter(date__gte=datetime.date.today()).exists() else "TOUS"

    def get_queryset(self):
        conditions = {"AVENIR": Q(date__gte=datetime.date.today()), "PASSES": Q(date__lt=datetime.date.today())}.get(self.Get_periode(), Q())
        return self.Get_base().filter(conditions & self.Get_filtres("Q")).select_related("groupe", "categorie").annotate(
            nbre_places=Count("consommation", filter=Q(consommation__etat__in=ETATS_PLACES)),
            nbre_attente=Count("consommation", filter=Q(consommation__etat="attente")))

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)
        context["boutons_evenements"] = context.pop("boutons_liste")
        context["active_checkbox"] = True
        context['boutons_coches'] = json.dumps([
            {"id": "bouton_modifier_plusieurs", "action": "modifier_selections()", "title": "Modifier plusieurs événements", "label": "<i class='fa fa-pencil margin-r-5'></i>Modifier par lot"},
        ])
        aujourdhui = datetime.date.today()
        nbres = self.Get_base().aggregate(AVENIR=Count("pk", filter=Q(date__gte=aujourdhui)), PASSES=Count("pk", filter=Q(date__lt=aujourdhui)), TOUS=Count("pk"))
        context["periodes"] = [{"code": code, "label": label, "nbre": nbres[code]} for code, label in (("AVENIR", "À venir"), ("PASSES", "Passés"), ("TOUS", "Tous"))]
        context["periode_active"] = self.Get_periode()
        filtres = [{"code": "groupe", "aide": "Groupe", "tous": "Tous les groupes", "objets": Groupe.objects.filter(activite=self.Get_idactivite()).order_by("ordre")},
                   {"code": "categorie", "aide": "Catégorie", "tous": "Toutes les catégories", "objets": CategorieEvenement.objects.filter(activite=self.Get_idactivite()).order_by("nom")}]
        for filtre in filtres:
            valeur = self.request.GET.get(filtre["code"], "")
            filtre["valeur"] = int(valeur) if valeur.isdigit() else None
        context["filtres_evenements"] = [filtre for filtre in filtres if len(filtre["objets"]) > 1]
        return context

    class datatable_class(MyDatatable):
        filtres = ["idevenement", "date", "groupe__nom", "nom", "unite__nom", "categorie__nom"]
        check = columns.CheckBoxSelectColumn(label="")
        date = columns.TextColumn("Date", sources=["date"], processor="Get_date")
        nom = columns.TextColumn("Nom", sources=["nom", "categorie__nom"], processor="Get_nom")
        groupe = columns.TextColumn("Groupe", sources=["groupe__nom"])
        places = columns.TextColumn("Places", sources=["nbre_places"], processor="Get_places")
        tarification = columns.TextColumn("Tarif", sources=None, processor='Get_tarification')
        portail = columns.TextColumn("Portail", sources=["visible_portail"], processor="Get_portail")
        actions = columns.TextColumn("Actions", sources=None, processor='Get_actions_speciales')

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ["check", "idevenement", "date", "nom", "groupe", "places", "tarification", "portail", "actions"]
            hidden_columns = ["idevenement"]
            ordering = ["date"]

        def Get_date(self, instance, *args, **kwargs):
            heures = [heure.strftime("%H:%M") for heure in (instance.heure_debut, instance.heure_fin) if heure]
            return format_html("<span class='ev-date'>{}</span> <span class='ev-sous'>{}</span>", Formate_date(instance.date), " - ".join(heures))

        def Get_nom(self, instance, *args, **kwargs):
            return format_html("{} <span class='ev-sous'>{}</span>", instance.nom, instance.categorie.nom if instance.categorie else "")

        def Get_places(self, instance, *args, **kwargs):
            attente = "%d en attente" % instance.nbre_attente if instance.nbre_attente else ""
            if not instance.capacite_max:
                return format_html("<span class='ev-places'>{} inscrit{} <span class='ev-sous'>{}Places illimitées</span></span>", instance.nbre_places, "s" if instance.nbre_places > 1 else "", attente + " · " if attente else "")
            # Seuil d'alerte des unités de remplissage associées à l'unité de consommation
            if not hasattr(self, "dict_seuils"):
                self.dict_seuils = dict(UniteRemplissage.objects.filter(activite=instance.activite_id, unites__isnull=False).order_by().values_list("unites").annotate(seuil=Max("seuil_alerte")))
            restantes = instance.capacite_max - instance.nbre_places
            classe = "ev-complet" if restantes <= 0 else "ev-dernieres" if restantes <= self.dict_seuils.get(instance.unite_id, 5) else ""
            return format_html("<span class='ev-places' title='{}'>{} / {}<span class='ev-jauge'><i class='{}' style='width: {}%'></i></span> <span class='ev-sous'>{}</span></span>",
                               "Complet" if restantes <= 0 else "%d place%s restante%s" % (restantes, "s" if restantes > 1 else "", "s" if restantes > 1 else ""),
                               instance.nbre_places, instance.capacite_max, classe, min(100, round(instance.nbre_places * 100 / instance.capacite_max)), attente)

        def Get_tarification(self, instance, *args, **kwargs):
            # Nombre de tarifs avancés par événement de l'activité
            if not hasattr(self, "dict_tarifs"):
                self.dict_tarifs = dict(Tarif.objects.filter(evenement__activite=instance.activite_id).order_by().values_list("evenement").annotate(nbre=Count("pk")))
            nbre = self.dict_tarifs.get(instance.pk, 0)
            # Les tarifs avancés sont prioritaires sur le montant unique lors du calcul
            if nbre:
                return format_html("<a class='ev-tarif' href='{}' title='Ajouter, modifier ou supprimer les tarifs avancés'>{} tarif{}</a>", reverse("activites_evenements_tarifs_liste", args=[instance.activite_id, instance.pk]), nbre, "s" if nbre > 1 else "")
            if instance.montant:
                return format_html("<span class='ev-tarif'>{} {}</span>", ("%.2f" % instance.montant).replace(".", ","), utils_preferences.Get_symbole_monnaie())
            return "Gratuit"

        def Get_portail(self, instance, *args, **kwargs):
            # Le texte masqué est lu par les lecteurs d'écran et repris dans les exports
            icone, label = ("fa-eye", "Visible") if instance.visible_portail else ("fa-eye-slash ev-masque", "Masqué")
            return format_html("<i class='fa {}' title='{} sur le portail' aria-hidden='true'></i><span class='visually-hidden'>{}</span>", icone, label, label)

        def Get_actions_speciales(self, instance, *args, **kwargs):
            """ Inclut l'idactivite dans les boutons d'actions """
            view, args = kwargs["view"], [instance.activite_id, instance.pk]
            html = [
                self.Create_bouton_modifier(url=reverse(view.url_modifier, args=args)),
                self.Create_bouton_supprimer(url=reverse(view.url_supprimer, args=args)),
                self.Create_bouton_dupliquer(url="%s?%s" % (reverse(view.url_ajouter, args=args[:1]), urlencode({"dupliquer": instance.pk}))),
                self.Create_bouton(url=reverse("activites_evenements_tarifs_liste", args=args), title="Tarifs avancés", icone="fa-euro"),
            ]
            return self.Create_boutons_actions(html)


class Ajouter(Page, crud.Ajouter):
    form_class = Formulaire
    template_name = "parametrage/activite_evenements_edit.html"

    def get_context_data(self, **kwargs):
        context = super(Ajouter, self).get_context_data(**kwargs)
        context["url_apercu"] = reverse("activites_evenements_apercu", args=[self.Get_idactivite()])
        return context

    def get_initial(self):
        """ Duplication d'un événement : tout est repris sauf la date et l'image """
        initial = super(Ajouter, self).get_initial()
        idevenement = self.request.GET.get("dupliquer", "")
        evenement = Evenement.objects.filter(pk=idevenement, activite=self.Get_idactivite()).first() if idevenement.isdigit() else None
        if evenement:
            initial.update({champ: getattr(evenement, champ) for champ in ("nom", "description", "categorie", "unite", "heure_debut", "heure_fin", "equiv_heures", "visible_portail", "capacite_max", "montant")})
            avances = Tarif.objects.filter(evenement=evenement).exists()
            initial.update({"groupes": [evenement.groupe_id], "type_nbre_places": "OUI" if evenement.capacite_max else "NON", "copie_evenement": evenement if avances else None,
                            "type_tarification": "EXISTANT" if avances else "SIMPLE" if evenement.montant else "GRATUIT"})
        return initial

    def form_valid(self, form):
        # Enregistre d'abord le premier événement
        redirect = super(Ajouter, self).form_valid(form)
        liste_evenements = [form.instance]

        # Puis les autres dates et groupes
        for date, groupe in [(date, groupe) for date, groupe, doublon in form.evenements if not doublon][1:]:
            nouveau_evenement = deepcopy(form.instance)
            nouveau_evenement.pk = None
            nouveau_evenement.date = date
            nouveau_evenement.groupe = groupe
            if form.instance.image:
                # Chaque événement a son propre fichier
                nouveau_evenement.image = Copier_image(form.instance.image)
            nouveau_evenement.save()
            self.save_historique(instance=nouveau_evenement)
            liste_evenements.append(nouveau_evenement)

        # Ouverture du calendrier et tarifs
        nbre_ouvertures = 0
        for evenement in liste_evenements:
            nbre_ouvertures += self.Creer_ouverture(evenement)
            self.Appliquer_tarification(evenement, form.cleaned_data["type_tarification"], form.cleaned_data.get("copie_evenement"))
        if nbre_ouvertures:
            messages.add_message(self.request, messages.INFO, "%d ouverture%s dans le calendrier" % (nbre_ouvertures, "s ont été créées automatiquement" if nbre_ouvertures > 1 else " a été créée automatiquement"))
        return redirect


def Apercu(request, idactivite=None):
    """ AJAX : événements qui seront créés selon les dates et les groupes saisis """
    if not request.user.has_perm("core.activites_liste") or not Is_activite_autorisee(request, idactivite):
        return JsonResponse({"erreur": "Vous n'avez pas accès à cette activité"}, status=401)
    form = Formulaire(request.POST, request=request, idactivite=idactivite)
    form.is_valid()
    evenements = form.evenements
    nbre_groupes = len({groupe.pk for date, groupe, doublon in evenements})
    return JsonResponse({"nbre_dates": len({date for date, groupe, doublon in evenements}), "nbre_groupes": nbre_groupes,
                         "evenements": [{"label": Formate_date(date) + (" · %s" % groupe.nom if nbre_groupes > 1 else ""), "doublon": doublon} for date, groupe, doublon in evenements]})


class Suppression_ouvertures():
    """ Propose de supprimer aussi les ouvertures du calendrier devenues inutiles """
    def Get_ouvertures_inutiles(self, evenements):
        pks = [evenement.pk for evenement in evenements]
        ouvertures = {}
        for evenement in evenements:
            cle = {"activite": evenement.activite_id, "unite": evenement.unite_id, "groupe": evenement.groupe_id, "date": evenement.date}
            if Evenement.objects.filter(**cle).exclude(pk__in=pks).exists() or Consommation.objects.filter(**cle).exists():
                continue
            ouvertures.update({ouverture.pk: ouverture for ouverture in Ouverture.objects.filter(**cle)})
        return list(ouvertures.values())

    def Ajouter_option(self, context, evenements):
        if not context["erreurs_protection"]:
            nbre = len(self.Get_ouvertures_inutiles(evenements))
            if nbre:
                context["form_suppression_extra"] = Formulaire_suppression(nbre=nbre)
        return context

    def Memoriser_ouvertures(self, evenements):
        self.ouvertures = [ouverture.pk for ouverture in self.Get_ouvertures_inutiles(evenements)] if self.request.POST.get("supprimer_ouvertures") else []
        return True

    def Supprimer_ouvertures(self):
        if self.ouvertures:
            Ouverture.objects.filter(pk__in=self.ouvertures).delete()


class Modifier(Suppression_ouvertures, Page, crud.Modifier):
    form_class = Formulaire
    template_name = "parametrage/activite_evenements_edit.html"

    def form_valid(self, form):
        ancien = Evenement.objects.get(pk=form.instance.pk)
        redirect = super(Modifier, self).form_valid(form)
        self.Creer_ouverture(form.instance)

        # Si l'événement a été déplacé, supprime l'ancienne ouverture si elle est devenue inutile
        if any(getattr(ancien, champ) != getattr(form.instance, champ) for champ in ("date", "unite_id", "groupe_id")):
            ouvertures = self.Get_ouvertures_inutiles([ancien])
            if ouvertures:
                Ouverture.objects.filter(pk__in=[ouverture.pk for ouverture in ouvertures]).delete()
                messages.add_message(self.request, messages.INFO, "L'ancienne ouverture du %s, devenue inutile, a été supprimée du calendrier" % ancien.date.strftime("%d/%m/%Y"))

        self.Appliquer_tarification(form.instance, form.cleaned_data["type_tarification"], form.cleaned_data.get("copie_evenement"))
        return redirect


class Supprimer(Suppression_ouvertures, Page, crud.Supprimer):
    template_name = "parametrage/activite_delete.html"

    def get_context_data(self, **kwargs):
        context = self.Ajouter_option(super(Supprimer, self).get_context_data(**kwargs), [self.get_object()])
        context["object"] = Formate_evenement(self.get_object())
        return context

    def Avant_suppression(self, objet=None):
        return self.Memoriser_ouvertures([objet])

    def Apres_suppression(self, objet=None):
        self.Supprimer_ouvertures()


class Supprimer_plusieurs(Suppression_ouvertures, Page, crud.Supprimer_plusieurs):
    template_name = "parametrage/activite_delete.html"

    def get_context_data(self, **kwargs):
        evenements = list(self.get_objets().select_related("groupe").order_by("date"))
        context = self.Ajouter_option(super(Supprimer_plusieurs, self).get_context_data(**kwargs), evenements)
        context["liste_objets"] = [Formate_evenement(evenement) for evenement in evenements]
        return context

    def Avant_suppression(self, objets=None):
        return self.Memoriser_ouvertures(list(objets))

    def Apres_suppression(self, objets=None):
        self.Supprimer_ouvertures()


class Modifier_plusieurs(Page, TemplateView):
    template_name = "parametrage/activite_evenements_edit.html"

    def Get_evenements(self):
        return Evenement.objects.filter(activite=self.Get_idactivite(), pk__in=[int(pk) for pk in self.kwargs["listepk"].split(";")])

    def get_context_data(self, **kwargs):
        context = super(Modifier_plusieurs, self).get_context_data(**kwargs)
        nbre = self.Get_evenements().count()
        context['box_titre'] = "Modifier %d événement%s" % (nbre, "s" if nbre > 1 else "")
        context['box_introduction'] = "Cochez les éléments à modifier et renseignez les nouvelles valeurs. Les éléments non cochés restent inchangés."
        context['onglet_actif'] = "evenements"
        context['form'] = kwargs.get("form") or Formulaire_modifier_plusieurs(idactivite=self.Get_idactivite())
        return context

    def post(self, request, **kwargs):
        form = Formulaire_modifier_plusieurs(request.POST, request.FILES, request=request, idactivite=self.Get_idactivite())
        evenements = list(self.Get_evenements().select_related("groupe").order_by("date"))
        if form.is_valid() and form.cleaned_data["modifier_tarif"]:
            # Les tarifs avancés déjà utilisés par des prestations ne peuvent pas être remplacés
            pks = {evenement.pk for evenement in evenements if evenement != form.cleaned_data.get("copie_evenement")}
            bloques = set(Prestation.objects.filter(tarif__evenement__in=pks).values_list("tarif__evenement", flat=True))
            if bloques:
                form.add_error("type_tarification", "Des prestations utilisent déjà les tarifs avancés de ces événements, qui ne peuvent pas être remplacés : %s" % ", ".join(
                    [Formate_evenement(evenement) for evenement in evenements if evenement.pk in bloques]))
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form=form))

        data = form.cleaned_data
        detail = ", ".join([label for code, label in form.LIGNES if data["modifier_%s" % code]])
        image = None
        with transaction.atomic():
            for evenement in evenements:
                for champ in ("description", "categorie", "heure_debut", "heure_fin"):
                    if data["modifier_%s" % champ]:
                        setattr(evenement, champ, data[champ])
                if data["modifier_visible_portail"]:
                    evenement.visible_portail = data["visible_portail"] != "NON"
                if data["modifier_places"]:
                    evenement.capacite_max = data["capacite_max"]
                if data["modifier_tarif"]:
                    evenement.montant = data["montant"]
                if data["modifier_image"]:
                    evenement.image = Copier_image(image) if image else data["image"]
                evenement.save()
                if data["modifier_image"] and not image:
                    # Recadrage de la première image, copiée ensuite pour les autres événements
                    if data.get("cropper_data"):
                        utils_images.Recadrer_image_form(data["cropper_data"], evenement.image)
                    image = evenement.image
                if data["modifier_tarif"] and evenement != data.get("copie_evenement"):
                    self.Appliquer_tarification(evenement, data["type_tarification"], data.get("copie_evenement"))
                utils_historique.Ajouter(titre="Modifier un lot d'événements", detail="%s : %s" % (Formate_evenement(evenement), detail), utilisateur=request.user, objet="Événement", idobjet=evenement.pk, classe="Evenement")

        messages.add_message(self.request, messages.SUCCESS, "Les événements ont été modifiés avec succès")
        return HttpResponseRedirect(reverse_lazy("activites_evenements_liste", kwargs={"idactivite": self.Get_idactivite()}))
