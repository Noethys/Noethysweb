# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime, json
from django.db import transaction
from django.http import JsonResponse
from django.template.context_processors import csrf
from django.views.generic import TemplateView
from crispy_forms.utils import render_crispy_form
from core.models import Produit, Location, Famille, Prestation, IndisponibiliteProduit
from core.views.base import CustomView
from core.utils import utils_preferences, utils_historique
from locations.forms.planning_locations_parametres import Formulaire as Formulaire_parametres
from locations.forms.planning_locations_dispo import Formulaire as Formulaire_dispo
from locations.forms.supprimer_occurences import Formulaire as Form_supprimer_occurences
from locations.forms.etat_location import Formulaire as Formulaire_etat
from locations.forms.indisponibilite_produit import Formulaire as Formulaire_indisponibilite
from locations.utils import utils_locations, utils_planning_locations, utils_etats_locations, utils_indisponibilites
from fiche_famille.forms.famille_locations import Formulaire, FORMSET_PRESTATIONS
from fiche_famille.views.famille_locations import Form_valid_ajouter, Form_valid_modifier, Supprime_occurences, Get_tarifs_produit, Historise_location


class Erreur_planning(Exception):
    """ Erreur à afficher à l'utilisateur """


def Verifie_permission(function):
    """ Les requêtes AJAX exigent la même permission que la page, et renvoient les erreurs de saisie au format attendu """
    def _function(request, *args, **kwargs):
        if not request.user.has_perm(utils_planning_locations.PERMISSION):
            return JsonResponse({"erreur": "Vous n'avez pas la permission d'accéder au planning des locations"}, status=403)
        try:
            return function(request, *args, **kwargs)
        except (Erreur_planning, utils_etats_locations.Erreur_etat) as err:
            return JsonResponse({"erreur": str(err)}, status=401)
        except (Location.DoesNotExist, Produit.DoesNotExist, Famille.DoesNotExist, IndisponibiliteProduit.DoesNotExist):
            return JsonResponse({"erreur": "Cet élément n'existe plus. Actualisez la page."}, status=404)
    return _function


# ------------------------------------------------- Lecture des paramètres -------------------------------------------------

def Lire_date(texte=None, obligatoire=True):
    if not texte and not obligatoire:
        return None
    try:
        return datetime.datetime.strptime(texte, "%Y-%m-%dT%H:%M")
    except (TypeError, ValueError):
        raise Erreur_planning("La date saisie semble erronée")


def Lire_entier(valeur=None, defaut=None):
    try:
        return int(valeur)
    except (TypeError, ValueError):
        if defaut is not None:
            return defaut
        raise Erreur_planning("Les paramètres transmis ne sont pas valides")


def Lire_periode(request, obligatoire=True):
    """ Période [date_debut, date_fin[. La date de fin est vide pour une location sans fin. """
    date_debut, date_fin = Lire_date(request.POST.get("date_debut")), Lire_date(request.POST.get("date_fin"), obligatoire=obligatoire)
    if date_fin and date_fin <= date_debut:
        raise Erreur_planning("La date de fin doit être supérieure à la date de début")
    return date_debut, date_fin


def Lire_filtres(request):
    try:
        masques = [int(idproduit) for idproduit in json.loads(request.POST.get("produits_masques") or "[]")]
    except (TypeError, ValueError):
        masques = []
    # Sans précision, les locations annulées sont masquées
    etats = [etat for etat in request.POST.get("etats", "CONFIRMEE,OPTION").split(",") if etat in dict(Location.choix_etat)]
    return {"produits_masques": masques, "idfamille": Lire_entier(request.POST.get("idfamille"), 0) or None, "etats": etats}


def Liste_erreurs(form=None):
    textes = []
    for field, erreurs in form.errors.as_data().items():
        for erreur in erreurs:
            textes.extend(erreur.messages)
    if len(textes) > 5:
        textes = textes[:5] + ["... et %d autres anomalies" % (len(textes) - 5)]
    return ", ".join(textes) or "Vérifiez les prestations saisies"


# ------------------------------------------------- Consultation -------------------------------------------------

@Verifie_permission
def Get_donnees(request):
    """ Toutes les locations et les indisponibilités de la période affichée. Les filtres sont appliqués dans la page, car le stock restant dépend de toutes les locations. """
    date_debut, date_fin = Lire_periode(request)
    return JsonResponse({
        "locations": [utils_planning_locations.Formate_location(location) for location in utils_planning_locations.Get_locations(date_debut, date_fin)] + utils_planning_locations.Formate_indisponibilites(date_debut, date_fin),
        "options": utils_planning_locations.Formate_options(),
    })


@Verifie_permission
def Get_reperes(request):
    """ Nombre de locations de chaque période du cadre Dates (jours, mois ou années) """
    try:
        bornes = [Lire_date(valeur) for valeur in json.loads(request.POST.get("bornes") or "[]")][:60]
    except (TypeError, ValueError):
        bornes = []
    if len(bornes) < 2 or bornes != sorted(bornes):
        raise Erreur_planning("Les paramètres transmis ne sont pas valides")
    filtres = Lire_filtres(request)
    conditions = utils_planning_locations.Condition_periode(bornes[0], bornes[-1]) & utils_planning_locations.Q(etat__in=filtres["etats"])
    if filtres["idfamille"]:
        conditions &= utils_planning_locations.Q(famille_id=filtres["idfamille"])
    nombres = [0] * (len(bornes) - 1)
    for debut, fin in Location.objects.filter(conditions).exclude(produit_id__in=filtres["produits_masques"]).values_list("date_debut", "date_fin"):
        for index in range(len(nombres)):
            if debut < bornes[index + 1] and (not fin or fin > bornes[index] or debut >= bornes[index]):
                nombres[index] += 1
    return JsonResponse({"nombres": nombres})


@Verifie_permission
def Get_disponibilites(request):
    """ Quantité restante de chaque produit sur une période """
    date_debut, date_fin = Lire_periode(request)
    locations = utils_locations.Get_occupations(date_debut, date_fin)
    return JsonResponse({"restes": {produit.pk: utils_locations.Calcule_reste(produit.quantite, locations.get(produit.pk, []), date_debut, date_fin) for produit in Produit.objects.all()}})


@Verifie_permission
def Get_familles(request):
    """ Recherche de familles pour la saisie rapide et le filtre """
    familles = Famille.objects.filter(nom__icontains=request.POST.get("recherche", "").strip()).order_by("nom")
    if request.POST.get("avec_locations") == "true":
        familles = familles.filter(pk__in=Location.objects.values("famille_id"))
    return JsonResponse({"results": [{"id": pk, "text": nom} for pk, nom in familles.values_list("pk", "nom")[:50]]})


# ------------------------------------------------- Saisie -------------------------------------------------

@Verifie_permission
def Get_infos_creation(request):
    """ Stock et tarifs proposés dans la fiche de saisie rapide """
    date_debut, date_fin = Lire_periode(request)
    produit = Produit.objects.get(pk=Lire_entier(request.POST.get("produit")))
    quantite = max(1, Lire_entier(request.POST.get("quantite"), 1))
    locations = utils_locations.Get_occupations(date_debut, date_fin, produits=[produit]).get(produit.pk, [])
    tarifs = Get_tarifs_produit(produit, date_debut.date(), quantite)
    return JsonResponse({
        "reste": utils_locations.Calcule_reste(produit.quantite, locations, date_debut, date_fin),
        "indisponible": next((occupation.indisponibilite.motif for occupation in locations if occupation.indisponibilite), ""),
        "tarifs": ["%s : %.2f %s" % (tarif["label"], tarif["montant"] or 0, utils_preferences.Get_symbole_monnaie()) for tarif in tarifs],
    })


@Verifie_permission
def Creer_location(request):
    """ Saisie rapide : une location et, si un tarif est choisi, sa prestation """
    date_debut, date_fin = Lire_periode(request)
    quantite = Lire_entier(request.POST.get("quantite"), 0)
    if quantite < 1:
        raise Erreur_planning("La quantité doit être supérieure à zéro")
    if not request.POST.get("famille"):
        raise Erreur_planning("Vous devez sélectionner une famille")
    famille = Famille.objects.get(pk=Lire_entier(request.POST.get("famille")))

    with transaction.atomic():
        # Le produit est verrouillé pour éviter deux réservations simultanées
        produit = Produit.objects.select_for_update().get(pk=Lire_entier(request.POST.get("produit")))
        anomalies = utils_locations.Verifie_dispo_produit(produit=produit, date_debut=date_debut, date_fin=date_fin, quantite=quantite)
        if anomalies:
            raise Erreur_planning(" ".join(anomalies))
        tarif = None
        if request.POST.get("tarif"):
            tarifs, index = Get_tarifs_produit(produit, date_debut.date(), quantite), Lire_entier(request.POST.get("tarif"))
            if not 0 <= index < len(tarifs):
                raise Erreur_planning("Le tarif sélectionné n'est plus disponible")
            tarif = tarifs[index]
        location = Location.objects.create(famille=famille, produit=produit, date_debut=date_debut, date_fin=date_fin, quantite=quantite)
        if tarif:
            utils_etats_locations.Cree_prestation(location, tarif)
    Historise_location(request, "Ajout d'une location", location)
    return JsonResponse({"succes": True})


def Get_position(location=None):
    """ Produit et dates d'une location, pour pouvoir annuler un déplacement """
    position = {"produit": location.produit_id, "date_debut": location.date_debut.strftime("%Y-%m-%dT%H:%M"), "date_fin": location.date_fin.strftime("%Y-%m-%dT%H:%M") if location.date_fin else ""}
    return dict(position, position="%(produit)s|%(date_debut)s|%(date_fin)s" % position)


@Verifie_permission
def Modifier_location(request):
    """ Déplacement ou redimensionnement d'une barre, ou annulation de ce déplacement """
    date_debut, date_fin = Lire_periode(request, obligatoire=False)
    with transaction.atomic():
        location = Location.objects.select_related("famille", "produit").get(pk=Lire_entier(request.POST.get("idlocation")))
        produit = Produit.objects.select_for_update().get(pk=Lire_entier(request.POST.get("produit")))
        if utils_locations.Est_facturee(location):
            raise Erreur_planning("Cette location est déjà facturée : elle ne peut plus être déplacée")
        if location.etat == "ANNULEE":
            raise Erreur_planning("Cette location est annulée : elle ne peut plus être déplacée")
        # Pour annuler un déplacement, la location doit être encore là où il l'a placée
        if request.POST.get("position") and request.POST["position"] != Get_position(location)["position"]:
            raise Erreur_planning("Cette location a été modifiée entre-temps : le déplacement ne peut plus être annulé")
        # Une option expirée ne réserve plus le produit
        anomalies = [] if location.Est_expiree() else utils_locations.Verifie_dispo_produit(produit=produit, date_debut=date_debut, date_fin=date_fin, location_exclue=location, quantite=location.quantite)
        if anomalies:
            raise Erreur_planning(" ".join(anomalies))
        ancien_texte, ancien_produit = utils_locations.Texte_location(location), location.produit
        ancienne_position = Get_position(location)
        location.produit, location.date_debut, location.date_fin = produit, date_debut, date_fin
        location.save()

        # La prestation suit la date de la location, et son libellé suit le produit s'il n'a pas été personnalisé
        prestations = Prestation.objects.filter(location=location)
        prestations.update(date=date_debut.date())
        a_verifier = False
        if produit.pk != ancien_produit.pk:
            prestations.filter(label=ancien_produit.nom).update(label=produit.nom)
            a_verifier = prestations.exists()
    Historise_location(request, "Modification d'une location", location, "%s -> %s" % (ancien_texte, utils_locations.Texte_location(location)))
    return JsonResponse({"succes": True, "avertissement": "Le produit a changé : vérifiez le montant de la prestation, il n'a pas été recalculé." if a_verifier else "",
                         "retour": {"produit": ancienne_position["produit"], "date_debut": ancienne_position["date_debut"], "date_fin": ancienne_position["date_fin"], "position": Get_position(location)["position"]}})


@Verifie_permission
def Get_form_detail_location(request):
    """ Formulaire complet : modification, duplication ou ajout """
    idlocation = Lire_entier(request.POST.get("idlocation"), 0)
    location = Location.objects.get(pk=idlocation) if idlocation else None

    # Valeurs par défaut si c'est un ajout
    data_initial = {}
    if not location:
        iddupliquer = Lire_entier(request.POST.get("dupliquer"), 0)
        if iddupliquer:
            modele = Location.objects.get(pk=iddupliquer)
            data_initial = {"famille": modele.famille_id, "produit": modele.produit_id, "observations": modele.observations, "quantite": modele.quantite, "date_debut": modele.date_debut, "date_fin": modele.date_fin, "etat": "OPTION" if modele.etat == "OPTION" else "CONFIRMEE"}
        else:
            data_initial["date_debut"], data_initial["date_fin"] = Lire_periode(request)
            data_initial["etat"] = "OPTION" if request.POST.get("etat") == "OPTION" else "CONFIRMEE"
            for champ in ("produit", "famille", "quantite"):
                if Lire_entier(request.POST.get(champ), 0):
                    data_initial[champ] = Lire_entier(request.POST.get(champ))

    # Rendu du form en html
    context = {"formset_prestations": FORMSET_PRESTATIONS(instance=location)}
    context.update(csrf(request))
    form = Formulaire(instance=location, request=request, initial=data_initial)
    return JsonResponse({"form_html": render_crispy_form(form, context=context), "titre": "Modifier une location" if location else "Ajouter une option" if data_initial["etat"] == "OPTION" else "Ajouter une location"})


@Verifie_permission
def Valid_form_detail_location(request):
    # Importation de la location si c'est une modification
    idlocation = Lire_entier(request.POST.get("idlocation"), 0)
    location = Location.objects.get(pk=idlocation) if idlocation else None
    form = Formulaire(request.POST, request=request, instance=location)

    # Validation du form
    if location:
        resultat = Form_valid_modifier(form=form, request=request, object=form.instance)
    else:
        resultat = Form_valid_ajouter(form=form, request=request, object=form.instance)
    if resultat is not True and not isinstance(resultat, Location):
        return JsonResponse({"erreur": Liste_erreurs(resultat)}, status=401)
    return JsonResponse({"succes": True, "message": form.message_resultat})


@Verifie_permission
def Supprimer_location(request):
    location = Location.objects.select_related("famille", "produit").get(pk=Lire_entier(request.POST.get("idlocation")))
    if location.serie:
        form = Form_supprimer_occurences(request=request, mode="planning_locations", idlocation=location.pk)
        return JsonResponse({"form_html": render_crispy_form(form, context=csrf(request))})
    resultat = Supprime_occurences(idlocation=location.pk, donnees="OCCURENCE")
    if resultat != True:
        raise Erreur_planning(resultat)
    Historise_location(request, "Suppression d'une location", location)
    return JsonResponse({"succes": True})


@Verifie_permission
def Supprimer_occurences(request):
    location = Location.objects.select_related("famille", "produit").get(pk=Lire_entier(request.POST.get("idlocation")))
    form = Form_supprimer_occurences(request.POST, request=request, mode="planning_locations")
    if not form.is_valid():
        raise Erreur_planning(Liste_erreurs(form))

    # Supprime les occurences
    nbre_avant = Location.objects.filter(serie=location.serie).count()
    resultat = Supprime_occurences(idlocation=location.pk, donnees=form.cleaned_data["donnees"], periode=form.cleaned_data["periode"])
    if resultat != True:
        raise Erreur_planning(resultat)
    nbre = nbre_avant - Location.objects.filter(serie=location.serie).count()
    Historise_location(request, "Suppression de locations", location, "%d occurence(s) de la série : %s" % (nbre, utils_locations.Texte_location(location)))
    return JsonResponse({"succes": True})


# ------------------------------------------------- Options et annulations -------------------------------------------------

def Get_formulaire_etat(request, data=None):
    if request.POST.get("action") not in utils_etats_locations.ETATS:
        raise Erreur_planning("Les paramètres transmis ne sont pas valides")
    location = Location.objects.select_related("famille", "produit").get(pk=Lire_entier(request.POST.get("idlocation")))
    if location.etat not in utils_etats_locations.ETATS[request.POST["action"]]:
        raise Erreur_planning("L'état de cette location a changé entre-temps. Actualisez la page.")
    return Formulaire_etat(data, request=request, location=location, action=request.POST["action"])


@Verifie_permission
def Get_form_etat(request):
    """ Confirmer une option, annuler ou rétablir une location """
    form = Get_formulaire_etat(request)
    return JsonResponse({"form_html": render_crispy_form(form, context=csrf(request)), "titre": form.titre})


@Verifie_permission
def Valid_form_etat(request):
    form = Get_formulaire_etat(request, request.POST)
    if not form.is_valid():
        raise Erreur_planning(Liste_erreurs(form))
    return JsonResponse({"succes": True, "message": utils_etats_locations.Change_etat(form, request.user)})


# ------------------------------------------------- Indisponibilités -------------------------------------------------

def Get_indisponibilite(request):
    idindisponibilite = Lire_entier(request.POST.get("idindisponibilite"), 0)
    return IndisponibiliteProduit.objects.get(pk=idindisponibilite) if idindisponibilite else None


@Verifie_permission
def Get_form_indisponibilite(request):
    indisponibilite = Get_indisponibilite(request)
    initial = {}
    if not indisponibilite:
        initial["indispo_debut"], initial["indispo_fin"] = Lire_periode(request)
    form = Formulaire_indisponibilite(instance=indisponibilite, request=request, initial=initial)
    return JsonResponse({"form_html": render_crispy_form(form, context=csrf(request)), "titre": "Modifier une indisponibilité" if indisponibilite else "Ajouter une indisponibilité"})


@Verifie_permission
def Apercu_indisponibilite(request):
    """ Conséquences de l'indisponibilité en cours de saisie """
    form = Formulaire_indisponibilite(request.POST, instance=Get_indisponibilite(request), request=request)
    form.is_valid()
    return JsonResponse(utils_indisponibilites.Apercu(form))


@Verifie_permission
def Valid_form_indisponibilite(request):
    indisponibilite = Get_indisponibilite(request)
    form = Formulaire_indisponibilite(request.POST, instance=indisponibilite, request=request)
    if not form.is_valid():
        raise Erreur_planning(Liste_erreurs(form))
    with transaction.atomic():
        instance = form.save()
        Historise_indisponibilite(request, "Modification d'une indisponibilité de produit" if indisponibilite else "Ajout d'une indisponibilité de produit", instance)
    return JsonResponse({"succes": True})


@Verifie_permission
def Supprimer_indisponibilite(request):
    indisponibilite = IndisponibiliteProduit.objects.get(pk=Lire_entier(request.POST.get("idindisponibilite")))
    Historise_indisponibilite(request, "Suppression d'une indisponibilité de produit", indisponibilite)
    indisponibilite.delete()
    return JsonResponse({"succes": True})


def Historise_indisponibilite(request, titre="", indisponibilite=None):
    utils_historique.Ajouter(titre=titre, detail=utils_indisponibilites.Texte_indisponibilite(indisponibilite), utilisateur=request.user, objet="Indisponibilité de produit", idobjet=indisponibilite.pk, classe="IndisponibiliteProduit")


# ------------------------------------------------- Affichage et éditions -------------------------------------------------

@Verifie_permission
def Memoriser(request):
    """ Mémorise les réglages de la barre d'outils """
    valeurs = {}
    if request.POST.get("couleur") in dict(utils_planning_locations.COULEURS):
        valeurs["couleur"] = request.POST["couleur"]
    for nom in ("stock", "scolaire"):
        if nom in request.POST:
            valeurs[nom] = request.POST[nom] == "true"
    utils_planning_locations.Set_parametres(request.user, valeurs)
    return JsonResponse({"succes": True})


@Verifie_permission
def Get_form_parametres(request):
    form = Formulaire_parametres(request=request, initial=utils_planning_locations.Get_parametres(request.user))
    return JsonResponse({"form_html": render_crispy_form(form, context=csrf(request))})


@Verifie_permission
def Valid_form_parametres(request):
    form = Formulaire_parametres(request.POST, request=request)
    if not form.is_valid():
        raise Erreur_planning(Liste_erreurs(form))
    utils_planning_locations.Set_parametres(request.user, form.cleaned_data)
    return JsonResponse({"succes": True})


@Verifie_permission
def Imprimer(request):
    date_debut, date_fin = Lire_periode(request)
    vue = request.POST.get("vue")
    if vue not in dict(utils_planning_locations.VUES):
        raise Erreur_planning("Les paramètres transmis ne sont pas valides")
    filtres = Lire_filtres(request)
    from locations.utils import utils_impression_planning_locations
    impression = utils_impression_planning_locations.Impression(titre="Planning des locations", taille_page=utils_impression_planning_locations.Get_taille_page(request.POST.get("type")), dict_donnees={
        "type": request.POST.get("type"), "vue": vue, "date_debut": date_debut, "date_fin": date_fin, "produits_masques": filtres["produits_masques"], "idfamille": filtres["idfamille"],
        "etats": filtres["etats"], "indisponibilites": request.POST.get("indisponibilites") != "false",
        "parametres": utils_planning_locations.Get_parametres(request.user)})
    if impression.erreurs:
        raise Erreur_planning(impression.erreurs[0])
    return JsonResponse({"nom_fichier": impression.Get_nom_fichier()})


@Verifie_permission
def Exporter_excel(request):
    date_debut, date_fin = Lire_periode(request)
    locations = utils_planning_locations.Get_locations(date_debut, date_fin, **Lire_filtres(request))
    if not locations:
        raise Erreur_planning("Il n'y a aucune location à exporter sur cette période")
    titre = "du %s au %s" % (date_debut.strftime("%d/%m/%Y"), (date_fin - datetime.timedelta(days=1)).strftime("%d/%m/%Y"))
    return JsonResponse({"url": utils_planning_locations.Exporter_excel(date_debut, date_fin, titre, locations)})


class View(CustomView, TemplateView):
    menu_code = "planning_locations"
    template_name = "locations/planning_locations.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context["page_titre"] = "Planning des locations"
        context["form_dispo"] = Formulaire_dispo(request=self.request)
        context["donnees"] = dict(utils_planning_locations.Get_donnees_page(), parametres=utils_planning_locations.Get_parametres(self.request.user), monnaie=utils_preferences.Get_symbole_monnaie())
        return context
