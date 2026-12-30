# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db.models import Q
from django.http import JsonResponse
from django.urls import reverse, reverse_lazy
from django.utils.html import format_html, format_html_join
from core.models import Activite, AdresseMail, Structure, Utilisateur
from core.utils import utils_portail
from core.views import crud
from core.views.mydatatableview import MyDatatable, columns
from outils.utils import utils_email
from parametrage.forms.adresses_mail import Formulaire, MOTEURS


ICONES = {moteur["code"]: moteur["icone"] for moteur in MOTEURS}

# Paramètres du portail qui utilisent une adresse d'expédition
PARAMETRES_PORTAIL = (("connexion_adresse_exp", "Portail : connexion"), ("reservations_adresse_exp", "Portail : réservations"), ("collaborateurs_adresse_exp", "Portail : collaborateurs"))


def Get_adresses_accessibles(utilisateur):
    """ Adresses des structures de l'utilisateur et adresses sans structure. Une adresse associée à plusieurs structures n'apparaît qu'une fois """
    structures = utilisateur.structures.all()
    return AdresseMail.objects.filter(pk__in=AdresseMail.objects.filter(Q(structure__in=structures) | Q(structure__isnull=True)).values("pk"))


def Get_utilisations(utilisateur):
    """ Renvoie un dict {idadresse: [utilisation, ...]}. Les structures auxquelles l'utilisateur n'a pas accès ne sont pas nommées """
    utilisations, autres, utilisateurs, activites = {}, {}, {}, {}
    idstructures = set(utilisateur.structures.values_list("pk", flat=True))
    for structure in Structure.objects.filter(adresse_exp__isnull=False).order_by("nom"):
        if structure.pk in idstructures:
            utilisations.setdefault(structure.adresse_exp_id, []).append(structure.nom)
        else:
            autres[structure.adresse_exp_id] = autres.get(structure.adresse_exp_id, 0) + 1

    parametres = utils_portail.Get_dict_parametres()
    for code, label in PARAMETRES_PORTAIL:
        valeur = str(parametres.get(code) or "")
        if valeur.isdigit():
            utilisations.setdefault(int(valeur), []).append(label)

    for idadresse in Utilisateur.objects.filter(adresse_exp__isnull=False, is_active=True).values_list("adresse_exp", flat=True):
        utilisateurs[idadresse] = utilisateurs.get(idadresse, 0) + 1
    for idadresse in Activite.objects.filter(reattribution_adresse_exp__isnull=False).values_list("reattribution_adresse_exp", flat=True):
        activites[idadresse] = activites.get(idadresse, 0) + 1

    for nombres, singulier, pluriel in ((autres, "autre structure", "autres structures"), (utilisateurs, "utilisateur", "utilisateurs"), (activites, "activité", "activités")):
        for idadresse, nbre in nombres.items():
            utilisations.setdefault(idadresse, []).append("%d %s" % (nbre, pluriel if nbre > 1 else singulier))
    return utilisations


def Envoyer_mail_test(request):
    """ Envoie un email de test avec les paramètres affichés dans le formulaire, sans les enregistrer """
    instance = None
    idadresse = request.POST.get("idadresse")
    if idadresse:
        adresses = AdresseMail.objects.all() if request.user.is_superuser else Get_adresses_accessibles(request.user)
        instance = adresses.filter(pk=idadresse).first() if idadresse.isdigit() else None
        if not instance:
            return JsonResponse({"succes": False, "message": "Cette adresse d'expédition n'existe plus."})

    form = Formulaire(json.loads(request.POST.get("form_adresse") or "{}"), instance=instance, request=request)
    if not form.is_valid():
        erreurs = ["%s : %s" % (form.fields[champ].label or champ, " ".join(messages)) if champ in form.fields else " ".join(messages) for champ, messages in form.errors.items()]
        return JsonResponse({"succes": False, "message": "Paramètres à compléter. %s" % " - ".join(erreurs)})

    destination = (request.POST.get("adresse_destination") or "").strip()
    try:
        validate_email(destination)
    except ValidationError:
        return JsonResponse({"succes": False, "message": "Vous devez saisir une adresse de destination valide."})

    succes, message = utils_email.Envoyer_mail_test(adresse_exp=form.instance, destination=destination)
    return JsonResponse({"succes": succes, "message": message})


class Page(crud.Page):
    model = AdresseMail
    url_liste = "adresses_mail_liste"
    url_ajouter = "adresses_mail_ajouter"
    url_modifier = "adresses_mail_modifier"
    url_supprimer = "adresses_mail_supprimer"
    description_liste = "Les adresses d'expédition sont les comptes de messagerie utilisés par l'application pour envoyer des emails (factures, confirmations du portail, notifications...). Associez chaque adresse à une structure ou à un utilisateur pour qu'elle soit proposée lors des envois."
    description_saisie = "Choisissez le moteur d'expédition, renseignez les paramètres fournis par votre messagerie, puis envoyez un email de test avant de cliquer sur le bouton Enregistrer."
    objet_singulier = "une adresse d'expédition"
    objet_pluriel = "des adresses d'expédition"
    boutons_liste = [
        {"label": "Ajouter", "classe": "btn btn-success", "href": reverse_lazy(url_ajouter), "icone": "fa fa-plus"},
    ]
    compatible_demo = False


class Liste(Page, crud.Liste):
    model = AdresseMail
    template_name = "parametrage/adresses_mail_liste.html"

    def get_queryset(self):
        return Get_adresses_accessibles(self.request.user).filter(self.Get_filtres("Q"))

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)
        context['impression_introduction'] = ""
        context['impression_conclusion'] = ""
        context['afficher_menu_brothers'] = True
        return context

    class datatable_class(MyDatatable):
        filtres = ['idadresse', 'actif', 'adresse', 'moteur']
        adresse = columns.TextColumn("Adresse", sources=None, processor='Get_adresse')
        moteur = columns.TextColumn("Moteur", sources=["moteur"], processor='Get_moteur')
        utilisation = columns.TextColumn("Utilisée par", sources=None, processor='Get_utilisation')
        actif = columns.TextColumn("Etat", sources=["actif"], processor='Get_actif')
        actions = columns.TextColumn("Actions", sources=None, processor='Get_actions_speciales')

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ['adresse', 'moteur', 'utilisation', 'actif', 'actions']
            ordering = ['adresse']

        def Get_adresse(self, instance, **kwargs):
            return format_html('<span class="am-adresse"><i class="fa {}" aria-hidden="true"></i><span><b>{}</b> <small>{}</small></span></span>',
                               ICONES.get(instance.moteur, "fa-envelope-o"), instance.adresse, instance.nom_adresse or "Aucun nom affiché")

        def Get_moteur(self, instance, **kwargs):
            detail = ""
            if instance.moteur == "smtp":
                detail = "%s, port %s" % (instance.hote or "Serveur non renseigné", instance.port or "non renseigné")
            if instance.moteur == "microsoft365":
                detail = instance.Get_parametre("tenant_id") or ""
            return format_html('{} <small class="am-detail">{}</small>', {"microsoft365": "Microsoft 365"}.get(instance.moteur, instance.get_moteur_display()), detail)

        def Get_utilisation(self, instance, **kwargs):
            if not hasattr(self, "utilisations"):
                self.utilisations = Get_utilisations(kwargs["view"].request.user)
            utilisations = self.utilisations.get(instance.pk, [])
            if not utilisations:
                return format_html('<span class="am-inutilisee" title="{}"><i class="fa fa-exclamation-triangle" aria-hidden="true"></i> Non utilisée</span>', "Associez cette adresse à une structure ou à un utilisateur pour pouvoir l'utiliser")
            return format_html_join(" ", '<span class="pr-option"><span>{}</span></span>', ((utilisation,) for utilisation in utilisations))

        def Get_actif(self, instance, *args, **kwargs):
            return format_html('<span class="pr-etat {}">{}</span>', "pr-etat-ouverte" if instance.actif else "", "Activée" if instance.actif else "Désactivée")

        def Get_actions_speciales(self, instance, *args, **kwargs):
            view = kwargs["view"]
            url_modifier = reverse(view.url_modifier, args=[instance.pk])
            return self.Create_boutons_actions([
                self.Create_bouton_modifier(url=url_modifier),
                self.Create_bouton(url="%s#am_verification" % url_modifier, title="Tester", icone="fa-send-o"),
                self.Create_bouton_supprimer(url=reverse(view.url_supprimer, args=[instance.pk])),
            ])


class Ajouter(Page, crud.Ajouter):
    form_class = Formulaire
    template_name = "parametrage/adresse_mail_edit.html"

class Modifier(Page, crud.Modifier):
    form_class = Formulaire
    template_name = "parametrage/adresse_mail_edit.html"

class Supprimer(Page, crud.Supprimer):
    pass
