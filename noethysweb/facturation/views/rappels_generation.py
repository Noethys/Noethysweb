# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json
from django.db import transaction
from django.db.models import Max
from django.http import JsonResponse
from django.views.generic import TemplateView
from core.models import LotRappels, ModeleRappel, Rappel, FiltreListe, Activite, ModeleImpression, ModeleDocument, Parametre
from core.utils import utils_dates, utils_parametres, utils_preferences
from core.views.base import CustomView
from facturation.forms.rappels_generation import Formulaire
from facturation.utils import utils_rappels, utils_lots_factures

CATEGORIE_PARAMETRES = "generation_rappels"
JOURS_RELANCE_DEFAUT = 15


def Modifier_lot_rappels(request):
    action = request.POST.get("action")
    idlot = request.POST.get("id")
    nom = request.POST.get("valeur")
    donnees_extra = json.loads(request.POST.get("donnees_extra"))

    # Ajouter un lot
    if action == "ajouter":
        lot = LotRappels.objects.create(nom=nom)
        return JsonResponse({"action": action, "id": lot.pk, "valeur": lot.nom})

    # Modifier un lot
    if action == "modifier":
        lot = LotRappels.objects.get(idlot=int(idlot))
        lot.nom = nom
        lot.save()
        return JsonResponse({"action": action, "id": lot.pk, "valeur": lot.nom})

    # Supprimer un lot
    if action == "supprimer":
        try:
            lot = LotRappels.objects.get(idlot=int(idlot))
            lot.delete()
            return JsonResponse({"action": action, "id": int(idlot)})
        except:
            return JsonResponse({"erreur": "Vous ne pouvez pas supprimer cette donnée"}, status=401)

    return JsonResponse({"erreur": "Erreur !"}, status=401)


def Get_erreurs_form(form):
    """ Renvoie les erreurs du formulaire pour un affichage sous les champs concernés """
    erreurs = {champ: [str(message) for message in messages] for champ, messages in form.errors.items()}
    return JsonResponse({"erreur": "Veuillez corriger les champs signalés en rouge", "erreurs": erreurs}, status=400)


def Get_seuil(request, nom="", defaut=0):
    """ Renvoie un seuil mémorisé par l'utilisateur """
    try:
        return float(utils_parametres.Get(nom=nom, categorie=CATEGORIE_PARAMETRES, utilisateur=request.user, valeur=str(defaut)))
    except (ValueError, TypeError):
        return float(defaut)


def Get_impayes(data={}):
    """ Recherche les familles à relancer """
    # Sélection familles
    selection_familles = None
    if data["selection_familles"] == "FAMILLE":
        selection_familles = {"filtre": "FAMILLE", "famille": data["famille"]}
    if data["selection_familles"] == "SANS_PRESTATION":
        date_debut, date_fin = data["periode"].split(";")
        selection_familles = {"filtre": "SANS_PRESTATION", "date_debut": utils_dates.ConvertDateENGtoDate(date_debut), "date_fin": utils_dates.ConvertDateENGtoDate(date_fin)}
    if data["selection_familles"] == "ABSENT_LOT_FACTURES":
        selection_familles = {"filtre": "ABSENT_LOT_FACTURES", "lot_factures": data["lot_factures"]}

    return utils_rappels.Facturation().Get_impayes(liste_activites=Get_liste_activites(data), date_reference=data["date_reference"], date_emission=data["date_emission"],
                                                   categories_prestations=data["categories"], selection_familles=selection_familles, impayes=data["impayes"])


def Get_liste_activites(data={}):
    """ Renvoie les ID des activités sélectionnées directement ou par groupes d'activités """
    selection = json.loads(data.get("activites") or "{}")
    if selection.get("type") == "groupes_activites":
        return list(Activite.objects.filter(groupes_activites__in=selection["ids"]).values_list("pk", flat=True).distinct())
    return selection.get("ids", [])


def Get_resume(request):
    """ Résumé des impayés à relancer, affiché à côté des paramètres """
    form = Formulaire(request.POST, request=request)
    valide = form.is_valid()
    data = form.cleaned_data

    # Lots proposés et nombre de lettres déjà présentes dans le lot sélectionné
    infos_lot = {"propositions": [], "nbre": 0}
    if data.get("date_emission"):
        infos_lot["propositions"] = utils_lots_factures.Get_propositions_rappels(data["date_emission"])
    if data.get("lot_rappels"):
        infos_lot["nbre"] = Rappel.objects.filter(lot=data["lot_rappels"]).count()

    if not valide:
        return JsonResponse({"incomplet": "Complétez les paramètres.", "lot": infos_lot})

    impayes = Get_impayes(data)
    jours_relance = Get_seuil(request, "jours_relance", JOURS_RELANCE_DEFAUT)
    lettres = {}
    for resultat in impayes:
        if resultat["modele"]:
            lettres[resultat["modele"].pk] = lettres.get(resultat["modele"].pk, 0) + 1
    return JsonResponse({
        "lot": infos_lot, "nbre": len(impayes), "total": float(sum(resultat["solde"] for resultat in impayes)),
        "lettres": [{"nom": modele.label, "couleur": modele.couleur, "nbre": lettres[modele.pk]} for modele in utils_rappels.Get_modeles_rappels() if modele.pk in lettres],
        "nbre_recents": len([resultat for resultat in impayes if Get_jours_dernier_rappel(resultat, data["date_emission"]) < jours_relance]), "jours_relance": int(jours_relance),
    })


def Get_jours_dernier_rappel(resultat={}, date_emission=None):
    """ Renvoie le nombre de jours depuis le dernier rappel """
    if not resultat["dernier_rappel"]:
        return float("inf")
    return (date_emission - resultat["dernier_rappel"].date_edition).days


def Recherche_rappels(request):
    """ Etape 2 : Liste des lettres à générer """
    form = Formulaire(request.POST, request=request)
    if not form.is_valid():
        return Get_erreurs_form(form)
    data = form.cleaned_data

    modeles = utils_rappels.Get_modeles_rappels()
    if not modeles:
        return JsonResponse({"erreur": "Vous devez au préalable créer un modèle de lettre de rappel depuis le menu Paramétrage > Modèles de lettres de rappel"}, status=400)

    # Mémorisation des impayés à prendre en compte
    utils_parametres.Set(nom="impayes", categorie=CATEGORIE_PARAMETRES, utilisateur=request.user, valeur=data["impayes"])

    rappels = []
    for resultat in Get_impayes(data):
        dernier_rappel = resultat["dernier_rappel"]
        rappels.append({
            "idfamille": resultat["idfamille"], "famille": resultat["famille"].nom, "email": bool(resultat["famille"].mail),
            "solde": float(resultat["solde"]), "retard": resultat["retard"], "modele": resultat["modele"].pk,
            "dernier_rappel": {"date": utils_dates.ConvertDateToFR(dernier_rappel.date_edition), "modele": dernier_rappel.modele.label, "nbre": resultat["nbre_rappels"],
                               "jours": Get_jours_dernier_rappel(resultat, data["date_emission"])} if dernier_rappel else None,
            "detail": [{
                "numero": "%s%d" % (ligne["facture"].prefixe.prefixe if ligne["facture"].prefixe else "", ligne["facture"].numero) if ligne["facture"] else None,
                "periode": "du %s au %s" % (utils_dates.ConvertDateToFR(ligne["date_debut"]), utils_dates.ConvertDateToFR(ligne["date_fin"])),
                "echeance": utils_dates.ConvertDateToFR(ligne["facture"].date_echeance) if ligne["facture"] and ligne["facture"].date_echeance else None,
                "retard": ligne["retard"], "total": float(ligne["total"]), "reste": float(ligne["reste"]),
            } for ligne in resultat["detail"]],
        })
    return JsonResponse({"rappels": rappels, "modeles": [{"id": modele.pk, "nom": modele.label, "couleur": modele.couleur} for modele in modeles]})


def Get_lettres_cochees(request):
    """ Renvoie un dictionnaire {idfamille: idmodele} des lettres cochées """
    try:
        return {int(idfamille): int(idmodele) for idfamille, idmodele in json.loads(request.POST.get("liste_rappels_json") or "[]")}
    except (ValueError, TypeError):
        return {}


def Creer_rappels(data={}, lettres={}, numero=1):
    """ Prépare les rappels cochés, sans les enregistrer """
    modeles = ModeleRappel.objects.in_bulk(set(lettres.values()))
    rappels = []
    for resultat in Get_impayes(data):
        modele = modeles.get(lettres.get(resultat["idfamille"]))
        if modele:
            rappels.append(Rappel(
                numero=numero + len(rappels),
                famille=resultat["famille"],
                date_edition=data["date_emission"],
                activites=";".join([str(idactivite) for idactivite in Get_liste_activites(data)])[:200],
                modele=modele,
                date_reference=data["date_reference"],
                solde=-resultat["solde"],
                lot=data["lot_rappels"],
                date_min=resultat["date_min"],
                date_max=resultat["date_max"],
                prestations=";".join(data["categories"]),
            ))
    return rappels


def Get_numero_suivant():
    return (Rappel.objects.aggregate(Max('numero'))['numero__max'] or 0) + 1


def Previsualisation_pdf(request):
    """ Aperçu PDF des lettres cochées avant leur génération """
    form = Formulaire(request.POST, request=request)
    if not form.is_valid():
        return Get_erreurs_form(form)
    rappels = Creer_rappels(form.cleaned_data, Get_lettres_cochees(request), Get_numero_suivant())
    if not rappels:
        return JsonResponse({"erreur": "Aucune lettre à afficher. Cochez au moins une famille ou revenez aux paramètres pour actualiser la liste."}, status=400)

    # Modèle d'impression par défaut, sinon modèle de document par défaut
    modele_impression = ModeleImpression.objects.select_related("modele_document").filter(categorie="rappel", defaut=True, modele_document__isnull=False).first()
    if modele_impression:
        dict_options = json.loads(modele_impression.options or "{}")
        dict_options["modele"] = modele_impression.modele_document
    else:
        dict_options = {"afficher_coupon_reponse": True, "afficher_codes_barres": True, "modele": ModeleDocument.objects.filter(categorie="rappel", defaut=True).first()}
    if not dict_options["modele"]:
        return JsonResponse({"erreur": "Vous devez au préalable créer un modèle de document par défaut pour les lettres de rappel depuis le menu Paramétrage > Modèles de documents"}, status=400)

    # Les rappels ne sont pas enregistrés : l'ID de la famille sert d'identifiant dans le PDF
    for rappel in rappels:
        rappel.pk = rappel.famille_id
    resultat = utils_rappels.Facturation().Impression(dict_options=dict_options, rappels=rappels)
    return JsonResponse({"nom_fichier": resultat["nom_fichier"]})


def Generation_rappels(request):
    """ Etape 3 : Enregistrement des lettres cochées """
    form = Formulaire(request.POST, request=request)
    if not form.is_valid():
        return Get_erreurs_form(form)
    lettres = Get_lettres_cochees(request)
    if not lettres:
        return JsonResponse({"erreur": "Vous devez cocher au moins une lettre dans la liste !"}, status=400)

    # Mémorisation des seuils
    for nom in ("montant_minimum", "jours_relance"):
        try:
            utils_parametres.Set(nom=nom, categorie=CATEGORIE_PARAMETRES, utilisateur=request.user, valeur=str(float(request.POST.get(nom) or 0)))
        except ValueError:
            pass

    # Les lettres sont toutes enregistrées ou aucune ne l'est. Le verrou évite que deux générations simultanées utilisent les mêmes numéros.
    conditions_verrou = {"nom": "verrou", "categorie": CATEGORIE_PARAMETRES, "utilisateur": None}
    if not Parametre.objects.filter(**conditions_verrou).exists():
        Parametre.objects.create(**conditions_verrou)
    with transaction.atomic():
        list(Parametre.objects.select_for_update().filter(**conditions_verrou))
        rappels = Creer_rappels(form.cleaned_data, lettres, Get_numero_suivant())
        for rappel in rappels:
            rappel.save()
        if rappels:
            # Sélectionne les lettres générées dans les pages des étapes suivantes
            liste_id = [rappel.pk for rappel in rappels]
            filtre = {"champ": "idrappel", "criteres": [str(min(liste_id)), str(max(liste_id))], "condition": "COMPRIS", "label_filtre": "Rappel : Derniers rappels générés"}
            for nom in ("facturation.views.rappels_impression", "facturation.views.rappels_email"):
                FiltreListe.objects.filter(nom=nom, utilisateur=request.user).delete()
                FiltreListe.objects.create(nom=nom, parametres=json.dumps(filtre, ensure_ascii=False), utilisateur=request.user)
    if not rappels:
        return JsonResponse({"erreur": "Aucune lettre n'a été générée car les impayés ont été réglés entre-temps. Revenez aux paramètres pour actualiser la liste."}, status=400)

    return JsonResponse({
        "rappels": [{"numero": rappel.numero, "famille": rappel.famille.nom, "email": bool(rappel.famille.mail), "solde": float(-rappel.solde), "modele": rappel.modele.label, "couleur": rappel.modele.couleur} for rappel in rappels],
        "nbre_ecartees": len(lettres) - len(rappels),
        "lot": form.cleaned_data["lot_rappels"].nom if form.cleaned_data["lot_rappels"] else None,
    })


class View(CustomView, TemplateView):
    menu_code = "rappels_generation"
    template_name = "facturation/rappels_generation.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context['page_titre'] = "Génération des lettres de rappel"
        idfamille = kwargs.get("idfamille", None)
        context['form'] = kwargs.get("form", Formulaire(request=self.request, idfamille=idfamille))
        context['aucun_modele'] = not ModeleRappel.objects.exists()
        context['choix_impayes'] = [
            {"code": code, "label": label, "description": {
                "ECHEANCE": "Sans date d'échéance, c'est la date de la facture qui compte",
                "FACTUREES": "Y compris les factures qui ne sont pas encore à échéance",
                "TOUTES": "Y compris celles qui n'ont pas encore été facturées"}[code]}
            for code, label in utils_rappels.CHOIX_IMPAYES]
        context['config'] = {"monnaie": utils_preferences.Get_symbole_monnaie(), "montant_minimum": Get_seuil(self.request, "montant_minimum", 0),
                             "jours_relance": int(Get_seuil(self.request, "jours_relance", JOURS_RELANCE_DEFAUT))}
        return context
