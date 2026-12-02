# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging
logger = logging.getLogger(__name__)
from django.urls import reverse_lazy, reverse
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.contrib import messages
from django.db.models import ProtectedError
from django.db import transaction
from django.contrib.admin.utils import NestedObjects
from core.views import crud
from core.models import Individu, Famille, Rattachement, Utilisateur, Inscription
from core.utils import utils_historique, utils_questionnaires
from fiche_individu.forms.individu import Formulaire
from fiche_individu.views import individu as INDIVIDU
from fiche_famille.views.famille import Onglet
from fiche_famille.utils import utils_internet, utils_doublons


def Get_individus_existants(request):
    """ Renvoie le panneau des individus existants pouvant être des doublons de la saisie en cours """
    try:
        civilite = int(request.POST.get("civilite") or 1)
    except ValueError:
        civilite = 1
    try:
        idfamille = int(request.POST.get("idfamille") or 0)
    except ValueError:
        idfamille = 0
    doublons = utils_doublons.Rechercher_doublons(nom=request.POST.get("nom", ""), prenom=request.POST.get("prenom", ""),
                                                  sans_prenom=civilite >= 6, idfamille=idfamille)
    context = {"doublons": doublons, "nbre_tres_probables": len([doublon for doublon in doublons if doublon["niveau"] == 3])}
    return render(request, "fiche_famille/individu_doublons.html", context)



class Page(Onglet):
    model = Individu
    url_liste = "famille_resume"
    description_saisie = "Renseignez les informations du nouveau membre de la famille puis cliquez sur le bouton Valider. Si l'individu existe déjà dans une autre famille, sélectionnez-le pour éviter de créer un doublon."
    objet_singulier = "un individu"
    objet_pluriel = "des individus"

    def get_context_data(self, **kwargs):
        """ Context data spécial pour onglet """
        context = super(Page, self).get_context_data(**kwargs)
        context['box_titre'] = "Ajouter un individu"
        context['onglet_actif'] = "resume"
        return context

    def get_form_kwargs(self, **kwargs):
        """ Envoie l'idfamille au formulaire """
        form_kwargs = super(Page, self).get_form_kwargs(**kwargs)
        form_kwargs["idfamille"] = self.Get_idfamille()
        return form_kwargs

    def get_success_url(self):
        """ Renvoie vers la liste après le formulaire """
        return reverse_lazy("individu_resume", kwargs={'idindividu': self.object.idindividu, 'idfamille': self.Get_idfamille()})



class Ajouter(crud.Ajouter):
    """ Classe à surcharger obligatoirement """
    # form_class = Formulaire
    # template_name = "fiche_famille/famille_edit.html"

    def form_valid(self, form):
        action = form.cleaned_data["action"]
        categorie = int(form.cleaned_data["categorie"])
        titulaire = form.cleaned_data["titulaire"]
        idfamille = int(self.request.POST["idfamille"])

        if idfamille == 0:
            famille = self.Creation_famille()
        else:
            famille = Famille.objects.get(pk=idfamille)

        if action == "CREER":
            # Sauvegarde de l'individu à créer
            self.object = form.save()

            # Création des questionnaires de type individu
            utils_questionnaires.Creation_reponses(categorie="individu", liste_instances=[self.object])

            # Recherche d'une adresse à rattacher
            if categorie in (1, 2):
                rattachements = Rattachement.objects.prefetch_related('individu').filter(famille=famille)
                for rattachement in rattachements:
                    if rattachement.individu.adresse_auto == None:
                        self.object.adresse_auto = rattachement.individu.pk
                        self.object.save()
                        self.object.Maj_infos()
                        break

            # Mémorise la création malgré un doublon très probable signalé
            if getattr(form, "doublons_ignores", None):
                utils_historique.Ajouter(titre="Création d'un individu malgré un doublon possible", utilisateur=self.request.user, famille=famille.pk, individu=self.object.pk,
                                         detail="Création de %s confirmée par l'utilisateur. Doublons signalés : %s." % (self.object.Get_nom(), ", ".join(form.doublons_ignores)))

            # Renvoie vers la fiche individuelle
            url_success = reverse_lazy("individu_resume", kwargs={'idindividu': self.object.idindividu, 'idfamille': famille.pk})

        if action == "RATTACHER":
            # Récupération de l'individu à rattacher
            self.object = form.cleaned_data["individu"]

            # Renvoie vers la fiche famille
            url_success = reverse_lazy("famille_resume", kwargs={'idfamille': famille.pk})

        # Sauvegarde du rattachement
        rattachement = Rattachement(famille=famille, individu=self.object, categorie=categorie, titulaire=titulaire)
        rattachement.save()

        # MAJ des infos de la famille
        famille.Maj_infos()

        return HttpResponseRedirect(url_success)

    @transaction.atomic
    def Creation_famille(self):
        """ Le transaction.atomic permet de faire que les enregistrements suivants soient tous effectués en même temps dans la db """
        famille = Famille.objects.create()

        # Création des questionnaires de type famille
        utils_questionnaires.Creation_reponses(categorie="famille", liste_instances=[famille])

        # Création et enregistrement des codes pour le portail
        internet_identifiant = utils_internet.CreationIdentifiant(IDfamille=famille.pk)
        internet_mdp, date_expiration_mdp = utils_internet.CreationMDP()

        # Mémorisation des codes internet dans la table familles
        famille.internet_identifiant = internet_identifiant
        famille.internet_mdp = internet_mdp

        # Création de l'utilisateur
        utilisateur = Utilisateur(username=internet_identifiant, categorie="famille", force_reset_password=True, date_expiration_mdp=date_expiration_mdp)
        utilisateur.save()
        utilisateur.set_password(internet_mdp)
        utilisateur.save()

        # Association de l'utilisateur à la famille
        famille.utilisateur = utilisateur
        famille.save()

        return famille


class Ajouter_individu(Page, Ajouter):
    """ Ajouter un individu depuis la fiche famille """
    form_class = Formulaire
    template_name = "fiche_famille/famille_edit.html"


class Creer_famille(INDIVIDU.Page, Ajouter):
    """ Créer une famille en ajoutant un individu """
    form_class = Formulaire
    template_name = "core/crud/edit.html"
    menu_code = "famille_liste"


class Supprimer_individu(Page, crud.Supprimer):
    form_class = Formulaire
    template_name = "fiche_famille/famille_delete.html"
    mode = "supprimer"

    def get_context_data(self, **kwargs):
        """ Context data spécial pour onglet """
        context = super(Page, self).get_context_data(**kwargs)
        context['box_titre'] = "Supprimer un individu"
        context['onglet_actif'] = "resume"
        context['erreurs_protection'] += self.Recherche_protections()
        return context

    def Recherche_protections(self):
        erreurs_protection = []

        famille = self.get_famille()
        individu = self.get_object()

        # Recherche si l'individu à supprimer est le dernier titulaire de la famille
        rattachements = Rattachement.objects.filter(famille=famille, titulaire=True).exclude(individu=individu)
        if not rattachements:
            # S'il reste un autre membre, on empêche la suppression du dernier titulaire
            if Rattachement.objects.filter(famille=famille).exclude(individu=individu).exists():
                erreurs_protection.append("Il est impossible de %s le dernier titulaire s'il reste au moins un autre membre dans la famille." % self.mode)

            # Si c'est le dernier membre, on essaye de supprimer la fiche famille
            collector = NestedObjects(using='default')
            collector.collect([famille])
            if collector.protected:
                erreurs_protection.append("Il est impossible de supprimer la fiche famille car elle est associée aux données suivantes : %s." % crud.Formate_liste_objets(objets=collector.protected))

        return erreurs_protection

    def form_invalid(self, form):
        """ Pour compatibilité avec Django 4 """
        response = self.delete(self.request)
        return response

    def delete(self, request, *args, **kwargs):
        """ Empêche la suppression du dernier individu si la famille ne peut être supprimée """
        famille = self.get_famille()
        individu = self.get_object()

        # Supprime la famille si besoin
        reponse = self.Supprime_famille(request=request, individu=individu, famille=famille)
        if reponse:
            return reponse

        # Suppression de l'individu
        reponse = super(Supprimer_individu, self).delete(request, *args, **kwargs)

        # MAJ des infos de la famille
        try:
            famille.Maj_infos()
        except:
            pass

        return reponse

    def Supprime_famille(self, request=None, individu=None, famille=None):
        """ Supprime la famille si besoin"""
        # Recherche si l'individu à supprimer est le dernier titulaire de la famille
        rattachements = Rattachement.objects.filter(famille=famille, titulaire=True).exclude(individu=individu)
        if not rattachements:
            # S'il reste un autre membre, on empêche la suppression du dernier titulaire
            if Rattachement.objects.filter(famille=famille).exclude(individu=individu).exists():
                messages.add_message(request, messages.ERROR, "Vous ne pouvez pas %s le dernier titulaire car il reste au moins un autre membre dans la famille" % self.mode)
                return HttpResponseRedirect(self.get_success_url(), status=303)

            # Si c'est le dernier membre, on essaye de supprimer la fiche famille
            idfamille = famille.pk
            try:
                message_erreur = famille.delete()
                if isinstance(message_erreur, str):
                    messages.add_message(request, messages.ERROR, message_erreur)
                    return HttpResponseRedirect(self.get_success_url(), status=303)
            except ProtectedError as e:
                texte_resultats = crud.Formate_liste_objets(objets=e.protected_objects)
                messages.add_message(request, messages.ERROR, "La suppression de la famille est impossible car cette famille est rattachée aux données suivantes : %s." % texte_resultats)
                return HttpResponseRedirect(self.get_success_url(), status=303)

            # Confirmation de la suppression
            messages.add_message(self.request, messages.SUCCESS, "La fiche famille a été supprimée car il s'agissait du dernier membre de la famille")

            # On supprime la famille de l'historique des recherches
            # (famille.pk vaut None après famille.delete(), d'où l'utilisation de idfamille)
            historique = request.session.get("historique_recherche", [])
            nouvel_historique = [item for item in historique if str(item.get("idfamille")) != str(idfamille)]
            if len(nouvel_historique) != len(historique):
                request.session["historique_recherche"] = nouvel_historique
                request.session.modified = True

        return None

    def get_object(self):
        if not hasattr(self, "objet"):
            self.objet = Individu.objects.get(pk=self.kwargs['idindividu'])
        return self.objet

    def get_famille(self):
        if not hasattr(self, "famille"):
            self.famille = Famille.objects.get(pk=self.Get_idfamille())
        return self.famille

    def get_success_url(self):
        """ Renvoie vers la fiche famille après la suppression """
        if not Famille.objects.filter(pk=self.kwargs['idfamille']).exists():
            return reverse_lazy("famille_liste")

        self.famille = Famille.objects.get(pk=self.Get_idfamille())
        try:
            self.famille.Maj_infos()
        except Exception:
            logger.exception("Erreur lors de la MAJ des infos de la famille %s après suppression/détachement d'un individu", self.famille.pk)
        return reverse_lazy("famille_resume", kwargs={'idfamille': self.Get_idfamille()})


class Detacher_individu(Supprimer_individu):
    form_class = Formulaire
    template_name = "fiche_famille/famille_detacher.html"
    mode = "détacher"
    check_protections = False

    def get_context_data(self, **kwargs):
        """ Context data spécial pour onglet """
        context = super(Detacher_individu, self).get_context_data(**kwargs)
        context['box_titre'] = "Détacher un individu"

        # Recherche si des protections existent sur cet individu
        collector = NestedObjects(using='default')
        collector.collect([self.get_object()])

        # Importation des inscriptions de la famille
        inscriptions = [inscription.pk for inscription in Inscription.objects.filter(famille=self.get_famille())]

        # Exclusion des objets associés à d'autres fiches famille
        liste_objets_proteges = []
        for objet in collector.protected:
            idfamille_objet = getattr(objet, "famille_id", None)

            # Exclusions particulières
            if objet._meta.model_name == "consommation" and objet.inscription_id not in inscriptions:
                idfamille_objet = "EXCLURE"
            if objet._meta.model_name == "transport":
                idfamille_objet = "EXCLURE"

            if idfamille_objet == self.get_famille().pk or not idfamille_objet:
                liste_objets_proteges.append(objet)

        # Affichage des protections trouvées
        if liste_objets_proteges:
            context['erreurs_protection'].append("Il est rattaché aux données suivantes : %s." % crud.Formate_liste_objets(objets=liste_objets_proteges))

        return context

    def delete(self, request, *args, **kwargs):
        """ Supprime le rattachement de l'individu """
        famille = self.get_famille()
        individu = self.get_object()
        idfamille = famille.pk

        # Supprime la famille si besoin
        reponse = self.Supprime_famille(request=request, individu=individu, famille=famille)
        if reponse:
            return reponse

        # Supprime le rattachement (déjà supprimé en cascade si la famille a été supprimée).
        # On filtre sur famille_id : après famille.delete(), famille.pk vaut None et Django 5
        # lève une ValueError si on passe une instance non enregistrée dans un filtre.
        Rattachement.objects.filter(famille_id=idfamille, individu=individu).delete()
        messages.add_message(self.request, messages.SUCCESS, "Détachement effectué avec succès")
        famille_existe = Famille.objects.filter(pk=idfamille).exists()
        utils_historique.Ajouter(titre="Détachement d'un individu", detail="Détachement de %s" % individu.Get_nom(), utilisateur=self.request.user, famille=idfamille if famille_existe else None)

        return HttpResponseRedirect(self.get_success_url())
