# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging, json, time
logger = logging.getLogger(__name__)
from django.urls import reverse_lazy, reverse
from django.http import JsonResponse
from django.contrib import messages
from django.db.models import Max, OuterRef, Subquery
from core.views.mydatatableview import MyDatatable, columns, helpers
from core.views import crud
from core.models import Famille, Mail, Utilisateur, Destinataire, ModeleEmail, Historique
from fiche_famille.utils import utils_internet
from core.utils import utils_mdp_impose
from individus.utils import utils_anonymisation


def secure_comptes_internet(function):
    """ Réserve les actions de la liste aux utilisateurs ayant accès à la liste des comptes internet
        et valide la liste des familles cochées """
    def _function(request, *args, **kwargs):
        if not request.user.has_perm("core.liste_comptes_internet"):
            return JsonResponse({"erreur": "Vous n'avez pas l'autorisation d'effectuer cette action"}, status=403)
        try:
            coches = json.loads(request.POST.get("coches", "[]"))
            if not isinstance(coches, list) or not all(isinstance(idfamille, int) and not isinstance(idfamille, bool) for idfamille in coches):
                raise ValueError
        except (TypeError, ValueError):
            return JsonResponse({"erreur": "Sélection invalide"}, status=400)
        return function(request, *args, **kwargs)
    return _function


@secure_comptes_internet
def Envoyer_email(request):
    time.sleep(1)

    # Récupération des comptes cochés
    coches = json.loads(request.POST.get("coches"))
    if not coches:
        return JsonResponse({"erreur": "Veuillez cocher au moins un compte internet dans la liste"}, status=401)

    # Création du mail
    logger.debug("Création d'un nouveau mail...")
    modele_email = ModeleEmail.objects.filter(categorie="portail", defaut=True).first()
    mail = Mail.objects.create(
        categorie="portail",
        objet=modele_email.objet if modele_email else "",
        html=modele_email.html if modele_email else "",
        adresse_exp=request.user.Get_adresse_exp_defaut(),
        selection="NON_ENVOYE",
        verrouillage_destinataires=True,
        utilisateur=request.user,
    )

    # Importation des comptes internet
    familles = Famille.objects.select_related("utilisateur").filter(pk__in=coches)

    # Recherche le dernier ID de la table Destinataires
    dernier_destinataire = Destinataire.objects.last()
    idmax = dernier_destinataire.pk if dernier_destinataire else 0

    # Création des destinataires et des documents joints
    logger.debug("Enregistrement des destinataires et documents joints...")
    liste_anomalies = []
    liste_ajouts = []
    for famille in familles:
        if famille.mail:
            valeurs = {
                "{NOM_FAMILLE}": famille.nom,
                "{IDENTIFIANT_INTERNET}": famille.internet_identifiant,
                "{MOTDEPASSE_INTERNET}": famille.internet_mdp,
                "{DATE_EXPIRATION_MOTDEPASSE}": famille.utilisateur.date_expiration_mdp.strftime("%d/%m/%Y") if famille.utilisateur.date_expiration_mdp else "",
                }
            liste_ajouts.append(Destinataire(categorie="famille", famille=famille, adresse=famille.mail, valeurs=json.dumps(valeurs)))
        else:
            liste_anomalies.append(famille.nom)

    if liste_ajouts:
        # Enregistre les destinataires
        Destinataire.objects.bulk_create(liste_ajouts)
        # Associe les destinataires au mail
        destinataires = Destinataire.objects.filter(pk__gt=idmax)
        ThroughModel = Mail.destinataires.through
        ThroughModel.objects.bulk_create([ThroughModel(mail_id=mail.pk, destinataire_id=destinataire.pk) for destinataire in destinataires])

    if liste_anomalies:
        texte_anomalies = "%d adresses mail manquantes : %s" % (len(liste_anomalies), ", ".join(liste_anomalies))
        messages.add_message(request, messages.ERROR, texte_anomalies)
        logger.debug(texte_anomalies)

    # Création de l'URL pour ouvrir l'éditeur d'emails
    logger.debug("Redirection vers l'éditeur d'emails...")
    url = reverse_lazy("editeur_emails", kwargs={'pk': mail.pk})
    return JsonResponse({"url": url})


@secure_comptes_internet
def Desactiver(request):
    time.sleep(1)

    # Récupération des comptes cochés
    coches = json.loads(request.POST.get("coches"))
    if not coches:
        return JsonResponse({"erreur": "Veuillez cocher au moins un compte internet dans la liste"}, status=401)

    # Désactivation des comptes dans la DB
    for famille in Famille.objects.all():
        if famille.pk in coches:
            famille.internet_actif = False
            famille.save()

    # Réactualisation de la page
    messages.add_message(request, messages.SUCCESS, "%d comptes ont été désactivés avec succès" % len(coches))
    return JsonResponse({"url": reverse_lazy("liste_comptes_internet")})


@secure_comptes_internet
def Activer(request):
    time.sleep(1)

    # Récupération des comptes cochés
    coches = json.loads(request.POST.get("coches"))
    if not coches:
        return JsonResponse({"erreur": "Veuillez cocher au moins un compte internet dans la liste"}, status=401)

    # Activation des comptes dans la DB
    for famille in Famille.objects.all():
        if famille.pk in coches:
            famille.internet_actif = True
            famille.save()

    # Réactualisation de la page
    messages.add_message(request, messages.SUCCESS, "%d comptes ont été activés avec succès" % len(coches))
    return JsonResponse({"url": reverse_lazy("liste_comptes_internet")})


@secure_comptes_internet
def Reinitialiser_mdp(request):
    time.sleep(1)

    # Récupération des comptes cochés
    coches = json.loads(request.POST.get("coches"))
    if not coches:
        return JsonResponse({"erreur": "Veuillez cocher au moins un compte internet dans la liste"}, status=401)

    # Reinitialisation des comptes dans la DB
    for famille in Famille.objects.select_related("utilisateur").all():
        if famille.pk in coches:
            internet_mdp, date_expiration_mdp = utils_internet.CreationMDP()
            famille.internet_mdp = internet_mdp
            if not famille.utilisateur:
                utilisateur = Utilisateur(username=famille.internet_identifiant, categorie="famille", force_reset_password=True, date_expiration_mdp=date_expiration_mdp)
                utilisateur.save()
                utilisateur.set_password(internet_mdp)
                utilisateur.save()
                famille.utilisateur = utilisateur
            else:
                famille.utilisateur.set_password(internet_mdp)
                famille.utilisateur.force_reset_password = True
                famille.utilisateur.date_expiration_mdp = date_expiration_mdp
                famille.utilisateur.save()
            famille.save()

    # Réactualisation de la page
    messages.add_message(request, messages.SUCCESS, "%d mots de passe ont été réinitialisés avec succès" % len(coches))
    return JsonResponse({"url": reverse_lazy("liste_comptes_internet")})


@secure_comptes_internet
def Imposer_changement_mdp(request):
    time.sleep(1)

    # Récupération des comptes cochés
    coches = json.loads(request.POST.get("coches"))
    if not coches:
        return JsonResponse({"erreur": "Veuillez cocher au moins un compte internet dans la liste"}, status=401)

    # Le mot de passe actuel reste valable pour se connecter, mais la famille doit en choisir un nouveau
    comptes = utils_mdp_impose.Get_comptes("famille").filter(famille__pk__in=coches)
    nbre = utils_mdp_impose.Imposer(comptes=comptes, utilisateur=request.user)

    # Réactualisation de la page
    nbre_ignores = len(coches) - nbre
    texte = "Le changement de mot de passe a été imposé à %d comptes" % nbre
    if nbre_ignores:
        texte += " (%d comptes ignorés : compte désactivé, sans mot de passe ou changement déjà demandé)" % nbre_ignores
    messages.add_message(request, messages.SUCCESS, texte)
    return JsonResponse({"url": reverse_lazy("liste_comptes_internet")})


@secure_comptes_internet
def Reinitialiser_identifiant(request):
    time.sleep(1)

    # Récupération des comptes cochés
    coches = json.loads(request.POST.get("coches"))
    if not coches:
        return JsonResponse({"erreur": "Veuillez cocher au moins un compte internet dans la liste"}, status=401)

    # Reinitialisation des comptes dans la DB
    for famille in Famille.objects.select_related("utilisateur").all():
        if famille.pk in coches:
            internet_identifiant = utils_internet.CreationIdentifiant(IDfamille=famille.pk)
            famille.internet_identifiant = internet_identifiant
            famille.utilisateur.username = internet_identifiant
            if not famille.utilisateur:
                utilisateur = Utilisateur(username=internet_identifiant, categorie="famille", force_reset_password=True)
                utilisateur.save()
                utilisateur.set_password(famille.internet_mdp)
                utilisateur.save()
                famille.utilisateur = utilisateur
            famille.save()
            famille.utilisateur.save()

    # Réactualisation de la page
    messages.add_message(request, messages.SUCCESS, "%d identifiants ont été réinitialisés avec succès" % len(coches))
    return JsonResponse({"url": reverse_lazy("liste_comptes_internet")})



class Page(crud.Page):
    model = Famille
    url_liste = "liste_comptes_internet"
    menu_code = "liste_comptes_internet"


class Liste(Page, crud.Liste):
    template_name = "individus/liste_comptes_internet.html"
    model = Famille

    def get_queryset(self):
        derniere_action = Historique.objects.filter(famille=OuterRef("pk")).order_by().values("famille").annotate(derniere=Max("horodatage")).values("derniere")
        return Famille.objects.select_related("utilisateur").annotate(derniere_action=Subquery(derniere_action)).filter(self.Get_filtres("Q")).exclude(utils_anonymisation.Conditions_familles_anonymes())

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)
        context['page_titre'] = "Comptes internet"
        context['box_titre'] = "Liste des comptes internet"
        context['box_introduction'] = "Gérez ici les comptes d'accès des familles au portail : cochez des comptes puis cliquez sur le bouton d'action souhaité pour les activer, les désactiver, les réinitialiser, leur imposer un changement de mot de passe ou envoyer les codes d'accès par email. La colonne Dernière action indique la date de la dernière action enregistrée pour la famille, ce qui permet de repérer celles qui ne fréquentent plus la structure."
        context['onglet_actif'] = "liste_comptes_internet"
        context['impression_introduction'] = ""
        context['impression_conclusion'] = ""
        context['active_checkbox'] = True
        context['bouton_supprimer'] = False
        context["hauteur_table"] = "400px"
        context['afficher_menu_brothers'] = True
        return context

    class datatable_class(MyDatatable):
        filtres = ["fgenerique:pk", "idfamille", "internet_actif", "internet_identifiant", "internet_mdp", "derniere_action"]
        check = columns.CheckBoxSelectColumn(label="")
        internet_actif = columns.TextColumn("Activation", sources=["internet_actif"], processor='Get_internet_actif')
        internet_identifiant = columns.TextColumn("Identifiant", sources=[], processor='Get_internet_identifiant')
        internet_mdp = columns.TextColumn("Mot de passe", sources=[], processor='Get_internet_mdp')
        date_expiration_mdp = columns.TextColumn("Expiration mdp", sources=["utilisateur__date_expiration_mdp"], processor=helpers.format_date("%d/%m/%Y %H:%M"))
        changement_mdp = columns.TextColumn("Changement demandé", sources=["utilisateur__force_reset_password"], processor='Get_changement_mdp')
        derniere_action = columns.TextColumn("Dernière action", sources=None, processor=helpers.format_date('%d/%m/%Y'))

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ['check', 'idfamille', 'nom', "internet_actif", "internet_identifiant", "internet_mdp", "date_expiration_mdp", "changement_mdp", "derniere_action"]
            ordering = ["nom"]

        def Get_internet_actif(self, instance, *args, **kwargs):
            return "<i class='fa fa-check margin-r-5 text-green'></i>" if instance.internet_actif else "<i class='fa fa-close margin-r-5 text-red'></i>"

        def Get_changement_mdp(self, instance, *args, **kwargs):
            if instance.utilisateur and instance.utilisateur.force_reset_password:
                return "<span class='badge text-bg-warning' title='La famille devra choisir un nouveau mot de passe à sa prochaine visite sur le portail'><i class='fa fa-lock margin-r-5'></i>En attente</span>"
            return ""

        def Get_internet_identifiant(self, instance, *args, **kwargs):
            return self.Echapper(instance.internet_identifiant)

        def Get_internet_mdp(self, instance, *args, **kwargs):
            return self.Echapper("******" if instance.internet_mdp and instance.internet_mdp.startswith("custom") else instance.internet_mdp)
