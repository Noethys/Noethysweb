# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, decimal
from django.db import transaction
from django.db.models import Max, Q, Sum
from django.http import JsonResponse
from django.urls import reverse
from django.views.generic import TemplateView
from core.models import LotAttestationsFiscales, AttestationFiscale, FiltreListe, Activite, Prestation, Ventilation, Famille, Individu, ModeleImpression, ModeleDocument, Parametre
from core.utils import utils_dates, utils_parametres, utils_preferences
from core.views.base import CustomView
from facturation.forms.attestations_fiscales_generation import Formulaire, Calc_prochain_numero
from facturation.forms.attestations_fiscales_options_impression import Formulaire as Form_parametres
from facturation.utils import utils_attestations_fiscales, utils_lots_factures

CATEGORIE_PARAMETRES = "generation_attestations_fiscales"
ZERO = decimal.Decimal(0)
CENTIME = decimal.Decimal("0.01")


def Modifier_lot_attestations_fiscales(request):
    action = request.POST.get("action")
    idlot = request.POST.get("id")
    nom = request.POST.get("valeur")
    donnees_extra = json.loads(request.POST.get("donnees_extra"))

    # Ajouter un lot
    if action == "ajouter":
        lot = LotAttestationsFiscales.objects.create(nom=nom)
        return JsonResponse({"action": action, "id": lot.pk, "valeur": lot.nom})

    # Modifier un lot
    if action == "modifier":
        lot = LotAttestationsFiscales.objects.get(idlot=int(idlot))
        lot.nom = nom
        lot.save()
        return JsonResponse({"action": action, "id": lot.pk, "valeur": lot.nom})

    # Supprimer un lot
    if action == "supprimer":
        try:
            lot = LotAttestationsFiscales.objects.get(idlot=int(idlot))
            lot.delete()
            return JsonResponse({"action": action, "id": int(idlot)})
        except:
            return JsonResponse({"erreur": "Vous ne pouvez pas supprimer cette donnée"}, status=401)

    return JsonResponse({"erreur": "Erreur !"}, status=401)


def Get_erreurs_form(form):
    """ Renvoie les erreurs du formulaire pour un affichage sous les champs concernés """
    erreurs = {champ: [str(message) for message in messages] for champ, messages in form.errors.items()}
    return JsonResponse({"erreur": "Veuillez corriger les champs signalés en rouge", "erreurs": erreurs}, status=400)


def Get_periode(data={}):
    """ Renvoie les dates de début et de fin de la période """
    date_debut, date_fin = data["periode"].split(";")
    return utils_dates.ConvertDateENGtoDate(date_debut), utils_dates.ConvertDateENGtoDate(date_fin)


def Get_conditions(data={}, prefixe="", individuelles=True):
    """ Filtre des prestations, hors critères de date. prefixe = "prestation__" pour une requête sur les ventilations. """
    conditions = Q(**{prefixe + "individu__isnull": not individuelles, prefixe + "famille__isnull": False})
    if data["selection_prestations"] == "ACTIVITES":
        selection = json.loads(data.get("activites") or "{}")
        liste_activites = selection.get("ids", [])
        if selection.get("type") == "groupes_activites":
            liste_activites = list(Activite.objects.filter(groupes_activites__in=liste_activites).values_list("pk", flat=True).distinct())
        conditions &= Q(**{prefixe + "activite__in": liste_activites})
    if data["selection_familles"] == "FAMILLE":
        conditions &= Q(**{prefixe + "famille": data["famille"]})
    return conditions


def Get_prestations(data={}):
    """ Renvoie les prestations individuelles concernées et les individus ignorés faute de date de naissance : {idindividu: (individu, idfamille)}.
        La clé "base" contient le montant à attester avant ajustement. """
    date_debut, date_fin = Get_periode(data)
    champs = ("label", "montant", "famille_id", "individu_id", "activite_id")

    if data["type_donnee"] == "REGLE_PERIODE":
        # Sommes réglées pendant la période, quelle que soit la date de la prestation
        ventilations = Ventilation.objects.filter(Get_conditions(data, "prestation__"), reglement__date__gte=date_debut, reglement__date__lte=date_fin)
        lignes = ventilations.values("prestation_id", *["prestation__" + champ for champ in champs]).annotate(regle=Sum("montant")).order_by()
        prestations = [{**{champ: ligne["prestation__" + champ] for champ in champs}, "regle": ligne["regle"], "base": ligne["regle"]} for ligne in lignes]
    else:
        # Prestations de la période
        ventilations = Ventilation.objects.filter(Get_conditions(data, "prestation__"), prestation__date__gte=date_debut, prestation__date__lte=date_fin)
        regles = {ligne["prestation_id"]: ligne["regle"] for ligne in ventilations.values("prestation_id").annotate(regle=Sum("montant")).order_by()}
        prestations = []
        for ligne in Prestation.objects.filter(Get_conditions(data), date__gte=date_debut, date__lte=date_fin).values("pk", *champs):
            ligne["regle"] = regles.get(ligne["pk"], ZERO)
            ligne["base"] = ligne["montant"] if data["type_donnee"] == "FACTURE" else ligne["regle"]
            prestations.append(ligne)

    # Le filtre sur l'âge est appliqué ici car les dates de naissance peuvent être cryptées dans la base de données
    individus = Individu.objects.only("nom", "prenom", "date_naiss").in_bulk({prestation["individu_id"] for prestation in prestations})
    sans_date_naiss, resultats = {}, []
    for prestation in prestations:
        individu = individus[prestation["individu_id"]]
        if data["date_naiss_min"]:
            if not individu.date_naiss:
                sans_date_naiss.setdefault(individu.pk, (individu, prestation["famille_id"]))
                continue
            if individu.date_naiss < data["date_naiss_min"]:
                continue
        prestation["individu"] = individu
        resultats.append(prestation)
    return resultats, sans_date_naiss


def Calc_montant(prestation={}, ajustement=ZERO, ajustement_type="valeur"):
    """ Calcule le montant à attester d'une prestation. Un ajustement en valeur est appliqué au prorata de la part
        réglée et le résultat n'est jamais négatif. Le même calcul est effectué dans attestations_fiscales_generation.html. """
    base, montant = prestation["base"], prestation["montant"]
    # Pas d'ajustement sur un impayé ou sur une déduction
    if not ajustement or base <= 0 or montant <= 0:
        return base
    if ajustement_type == "pourcentage":
        resultat = base * (100 + ajustement) / 100
    else:
        resultat = (base * montant + ajustement * min(base, montant)) / montant
    return max(resultat, ZERO).quantize(CENTIME, rounding=decimal.ROUND_HALF_UP)


def Get_cle(idactivite=None, label=""):
    """ Deux activités peuvent avoir des prestations de même nom """
    return "%s|%s" % (idactivite or "", label)


def Get_choix_prestations(request):
    """ Renvoie les choix de l'étape 2 : {cle: (coche, ajustement, type)} """
    choix = {}
    try:
        for cle, coche, ajustement, ajustement_type in json.loads(request.POST.get("liste_prestations_json") or "[]"):
            ajustement = decimal.Decimal(str(ajustement or 0))
            ajustement = ajustement.quantize(CENTIME) if ajustement.is_finite() else ZERO
            choix[cle] = (bool(coche), ajustement, "pourcentage" if ajustement_type == "pourcentage" else "valeur")
    except (ValueError, TypeError, decimal.InvalidOperation):
        return {}
    return choix


def Get_attestations(data={}, choix={}):
    """ Regroupe les prestations cochées par famille et par enfant """
    familles = {}
    for prestation in Get_prestations(data)[0]:
        cle = Get_cle(prestation["activite_id"], prestation["label"])
        coche, ajustement, ajustement_type = choix.get(cle, (False, ZERO, "valeur"))
        if not coche:
            continue
        montant = Calc_montant(prestation, ajustement, ajustement_type)
        famille = familles.setdefault(prestation["famille_id"], {"base": ZERO, "montant": ZERO, "reste": ZERO, "activites": set(), "individus": {}})
        famille["base"] += prestation["base"]
        famille["montant"] += montant
        famille["reste"] += prestation["montant"] - prestation["regle"]
        if prestation["activite_id"]:
            famille["activites"].add(prestation["activite_id"])
        individu = famille["individus"].setdefault(prestation["individu_id"], {"individu": prestation["individu"], "montant": ZERO, "lignes": {}})
        individu["montant"] += montant
        ligne = individu["lignes"].setdefault(cle, {"label": prestation["label"], "idactivite": prestation["activite_id"], "nbre": 0, "montant": ZERO})
        ligne["nbre"] += 1
        ligne["montant"] += montant

    objets = Famille.objects.in_bulk(familles.keys())
    attestations = [{"famille": objets[idfamille], **famille} for idfamille, famille in familles.items()]
    return sorted(attestations, key=lambda attestation: (attestation["famille"].nom or "", attestation["famille"].pk))


def Get_attestations_existantes(data={}):
    """ Attestations déjà générées sur tout ou partie de la période """
    date_debut, date_fin = Get_periode(data)
    return AttestationFiscale.objects.filter(date_debut__lte=date_fin, date_fin__gte=date_debut)


def Get_resume(request):
    """ Résumé des montants à attester, affiché à côté des paramètres """
    form = Formulaire(request.POST, request=request)
    valide = form.is_valid()
    data = form.cleaned_data

    # Lots proposés et nombre d'attestations déjà présentes dans le lot sélectionné
    infos_lot = {"propositions": [], "nbre": 0}
    if data.get("periode"):
        infos_lot["propositions"] = utils_lots_factures.Get_propositions_attestations(*Get_periode(data))
    if data.get("lot_attestations_fiscales"):
        infos_lot["nbre"] = AttestationFiscale.objects.filter(lot=data["lot_attestations_fiscales"]).count()
    if not valide:
        return JsonResponse({"incomplet": "Cochez les activités concernées." if "activites" in form.errors else "Complétez les paramètres.", "lot": infos_lot})

    prestations, sans_date_naiss = Get_prestations(data)
    familles, activites = {}, {}
    for prestation in prestations:
        familles[prestation["famille_id"]] = familles.get(prestation["famille_id"], ZERO) + prestation["base"]
        activites[prestation["activite_id"]] = activites.get(prestation["activite_id"], ZERO) + prestation["base"]
    familles = {idfamille for idfamille, total in familles.items() if total > 0}
    noms_activites = dict(Activite.objects.values_list("pk", "nom"))

    # Montants écartés car ils ne sont pas rattachés à un enfant
    date_debut, date_fin = Get_periode(data)
    if data["type_donnee"] == "FACTURE":
        total_familial = Prestation.objects.filter(Get_conditions(data, individuelles=False), date__gte=date_debut, date__lte=date_fin).aggregate(total=Sum("montant"))["total"]
    else:
        champ = "reglement__date" if data["type_donnee"] == "REGLE_PERIODE" else "prestation__date"
        total_familial = Ventilation.objects.filter(Get_conditions(data, "prestation__", individuelles=False), **{champ + "__gte": date_debut, champ + "__lte": date_fin}).aggregate(total=Sum("montant"))["total"]

    return JsonResponse({
        "lot": infos_lot, "nbre": len(familles), "total": float(sum(activites.values())),
        "nbre_enfants": len({prestation["individu_id"] for prestation in prestations if prestation["famille_id"] in familles}),
        "activites": [{"nom": noms_activites.get(idactivite, "Sans activité"), "montant": float(montant)} for idactivite, montant in sorted(activites.items(), key=lambda x: -x[1]) if montant],
        "sans_date_naiss": sorted([{"nom": individu.Get_nom(), "url": reverse("individu_identite_modifier", kwargs={"idfamille": idfamille, "idindividu": individu.pk})} for individu, idfamille in sans_date_naiss.values()], key=lambda individu: individu["nom"]),
        "total_familial": float(total_familial or 0),
        "nbre_existantes": len(familles & set(Get_attestations_existantes(data).values_list("famille_id", flat=True))),
    })


def Ajuster_attestations_fiscales(request):
    """ Etape 2 : Liste des prestations à cocher et à ajuster """
    form = Formulaire(request.POST, request=request)
    if not form.is_valid():
        return Get_erreurs_form(form)

    # Regroupement des prestations par activité et par nom. Les tarifs permettent de recalculer les montants dans la page.
    groupes = {}
    for prestation in Get_prestations(form.cleaned_data)[0]:
        cle = Get_cle(prestation["activite_id"], prestation["label"])
        groupe = groupes.setdefault(cle, {"cle": cle, "label": prestation["label"], "idactivite": prestation["activite_id"], "nbre": 0, "base": ZERO, "tarifs": {}})
        groupe["nbre"] += 1
        groupe["base"] += prestation["base"]
        tarif = (int(round(prestation["montant"] * 100)), int(round(prestation["base"] * 100)))
        groupe["tarifs"][tarif] = groupe["tarifs"].get(tarif, 0) + 1

    # Récupération des choix de la dernière génération
    memoire = utils_parametres.Get(nom="prestations", categorie=CATEGORIE_PARAMETRES, utilisateur=request.user, valeur={}) or {}
    noms_activites = dict(Activite.objects.values_list("pk", "nom"))
    prestations = []
    for groupe in groupes.values():
        coche, ajustement, ajustement_type = memoire.get(groupe["cle"], (True, 0, "valeur"))
        prestations.append({
            **groupe, "activite": noms_activites.get(groupe["idactivite"], "Sans activité"), "base": float(groupe["base"]),
            "tarifs": [[montant, base, nbre] for (montant, base), nbre in groupe["tarifs"].items()],
            "coche": coche, "ajustement": float(ajustement), "type": ajustement_type, "memorise": groupe["cle"] in memoire,
        })
    prestations.sort(key=lambda prestation: (prestation["activite"], prestation["idactivite"] or 0, prestation["label"]))
    return JsonResponse({"prestations": prestations})


def Recherche_attestations_fiscales(request):
    """ Etape 3 : Liste des attestations à générer """
    form = Formulaire(request.POST, request=request)
    if not form.is_valid():
        return Get_erreurs_form(form)
    data = form.cleaned_data

    # Mémorise l'ID de la dernière attestation avant la recherche, pour détecter celles qui seraient générées entre-temps
    dernier_id = AttestationFiscale.objects.aggregate(Max("pk"))["pk__max"] or 0
    existantes = {attestation.famille_id: attestation for attestation in Get_attestations_existantes(data).order_by("date_edition", "pk")}
    noms_activites = dict(Activite.objects.values_list("pk", "nom"))

    attestations = []
    for attestation in Get_attestations(data, Get_choix_prestations(request)):
        famille, existante = attestation["famille"], existantes.get(attestation["famille"].pk)
        attestations.append({
            "idfamille": famille.pk, "famille": famille.nom, "email": bool(famille.mail),
            "base": float(attestation["base"]), "montant": float(attestation["montant"]),
            "reste": float(attestation["reste"]) if data["type_donnee"] != "REGLE_PERIODE" else 0,
            "existante": {"date": utils_dates.ConvertDateToFR(existante.date_edition), "numero": existante.numero, "total": float(existante.total)} if existante else None,
            "enfants": [{
                "prenom": individu["individu"].prenom or individu["individu"].nom, "montant": float(individu["montant"]),
                "date_naiss": utils_dates.ConvertDateToFR(individu["individu"].date_naiss) if individu["individu"].date_naiss else None,
                "lignes": [{"label": ligne["label"], "activite": noms_activites.get(ligne["idactivite"], ""), "nbre": ligne["nbre"], "montant": float(ligne["montant"])} for ligne in individu["lignes"].values()],
            } for individu in attestation["individus"].values()],
        })

    # Numéros manuels déjà utilisés
    numero, numeros_utilises = Get_numero_depart(request, form), 0
    if request.POST.get("checkbox_prochain_numero") != "true":
        numeros_utilises = AttestationFiscale.objects.filter(numero__gte=numero, numero__lt=numero + len(attestations)).count()
    return JsonResponse({"attestations": attestations, "numero": numero, "numeros_utilises": numeros_utilises, "dernier_id": dernier_id})


def Get_numero_depart(request, form):
    """ Renvoie le numéro de la première attestation. En mode automatique, il est recalculé au dernier moment. """
    if request.POST.get("checkbox_prochain_numero") == "true":
        return Calc_prochain_numero()
    return int(form.cleaned_data["prochain_numero"])


def Get_familles_cochees(request):
    try:
        return {int(idfamille) for idfamille in json.loads(request.POST.get("liste_attestations_fiscales_json") or "[]")}
    except (ValueError, TypeError):
        return set()


def Creer_attestations(data={}, choix={}, familles=set(), numero=1):
    """ Prépare les attestations cochées, sans les enregistrer """
    date_debut, date_fin = Get_periode(data)
    attestations = []
    for resultat in Get_attestations(data, choix):
        # Une attestation dont le montant est nul n'a pas d'utilité
        if resultat["famille"].pk not in familles or resultat["montant"] <= 0:
            continue
        individus = {idindividu: individu["montant"] for idindividu, individu in resultat["individus"].items() if individu["montant"]}
        attestations.append(AttestationFiscale(
            numero=numero + len(attestations),
            famille=resultat["famille"],
            date_edition=data["date_emission"],
            date_debut=date_debut,
            date_fin=date_fin,
            lot=data["lot_attestations_fiscales"],
            total=resultat["montant"],
            activites=";".join([str(idactivite) for idactivite in sorted(resultat["activites"])])[:200],
            individus=";".join([str(idindividu) for idindividu in individus])[:200],
            detail=json.dumps([{"idindividu": idindividu, "montant": float(montant)} for idindividu, montant in individus.items()]),
        ))
    return attestations


def Previsualisation_pdf(request):
    """ Aperçu PDF des attestations cochées avant leur génération """
    form = Formulaire(request.POST, request=request)
    if not form.is_valid():
        return Get_erreurs_form(form)
    attestations = Creer_attestations(form.cleaned_data, Get_choix_prestations(request), Get_familles_cochees(request), Get_numero_depart(request, form))
    if not attestations:
        return JsonResponse({"erreur": "Aucune attestation à afficher. Cochez au moins une famille dont le montant n'est pas nul."}, status=400)

    # Modèle d'impression par défaut, sinon modèle de document par défaut avec les options mémorisées par l'utilisateur
    modele_impression = ModeleImpression.objects.select_related("modele_document").filter(categorie="attestation_fiscale", defaut=True, modele_document__isnull=False).first()
    if modele_impression:
        dict_options = json.loads(modele_impression.options or "{}")
        dict_options["modele"] = modele_impression.modele_document
    else:
        dict_options = {nom: field.initial for nom, field in Form_parametres(request=request).fields.items()}
        dict_options["modele"] = ModeleDocument.objects.filter(categorie="attestation_fiscale", defaut=True).first()
    if not dict_options["modele"]:
        return JsonResponse({"erreur": "Vous devez au préalable créer un modèle de document par défaut pour les attestations fiscales depuis le menu Paramétrage > Modèles de documents"}, status=400)

    # Les attestations ne sont pas enregistrées : l'ID de la famille sert d'identifiant dans le PDF
    for attestation in attestations:
        attestation.pk = attestation.famille_id
    resultat = utils_attestations_fiscales.Facturation().Impression(dict_options=dict_options, attestations_fiscales=attestations)
    return JsonResponse({"nom_fichier": resultat["nom_fichier"]})


def Memoriser_choix(request, choix={}):
    """ Mémorise les prestations décochées ou ajustées, pour les proposer à la prochaine génération """
    memoire = utils_parametres.Get(nom="prestations", categorie=CATEGORIE_PARAMETRES, utilisateur=request.user, valeur={}) or {}
    for cle, (coche, ajustement, ajustement_type) in choix.items():
        if coche and not ajustement:
            memoire.pop(cle, None)
        else:
            memoire[cle] = [coche, float(ajustement), ajustement_type]
    utils_parametres.Set(nom="prestations", categorie=CATEGORIE_PARAMETRES, utilisateur=request.user, valeur=memoire)
    try:
        montant_minimum = decimal.Decimal(request.POST.get("montant_minimum") or 0)
    except decimal.InvalidOperation:
        return
    if montant_minimum.is_finite():
        utils_parametres.Set(nom="montant_minimum", categorie=CATEGORIE_PARAMETRES, utilisateur=request.user, valeur=float(montant_minimum))


def Generation_attestations_fiscales(request):
    """ Etape 4 : Enregistrement des attestations cochées """
    form = Formulaire(request.POST, request=request)
    if not form.is_valid():
        return Get_erreurs_form(form)
    data, choix, familles = form.cleaned_data, Get_choix_prestations(request), Get_familles_cochees(request)
    if not familles:
        return JsonResponse({"erreur": "Vous devez cocher au moins une attestation dans la liste !"}, status=400)
    try:
        dernier_id = int(request.POST.get("dernier_id"))
    except (ValueError, TypeError):
        return JsonResponse({"erreur": "La liste des attestations n'est plus à jour. Revenez aux prestations pour l'actualiser."}, status=400)

    # Les attestations sont toutes enregistrées ou aucune ne l'est. Le verrou évite que deux générations simultanées
    # utilisent les mêmes numéros ou créent des attestations en double.
    conditions_verrou = {"nom": "verrou", "categorie": CATEGORIE_PARAMETRES, "utilisateur": None}
    if not Parametre.objects.filter(**conditions_verrou).exists():
        Parametre.objects.create(**conditions_verrou)
    with transaction.atomic():
        list(Parametre.objects.select_for_update().filter(**conditions_verrou))
        recentes = set(Get_attestations_existantes(data).filter(pk__gt=dernier_id).values_list("famille_id", flat=True))
        if recentes & familles:
            return JsonResponse({"erreur": "Des attestations viennent d'être générées pour certaines de ces familles. Revenez aux prestations pour actualiser la liste."}, status=400)
        attestations = Creer_attestations(data, choix, familles, Get_numero_depart(request, form))
        for attestation in attestations:
            attestation.save()
        if attestations:
            Memoriser_choix(request, choix)
            # Sélectionne les attestations générées dans les pages des étapes suivantes
            liste_id = [attestation.pk for attestation in attestations]
            filtre = {"champ": "idattestation", "criteres": [str(min(liste_id)), str(max(liste_id))], "condition": "COMPRIS", "label_filtre": "Attestation fiscale : Dernières attestations fiscales générées"}
            for nom in ("facturation.views.attestations_fiscales_impression", "facturation.views.attestations_fiscales_email"):
                FiltreListe.objects.filter(nom=nom, utilisateur=request.user).delete()
                FiltreListe.objects.create(nom=nom, parametres=json.dumps(filtre, ensure_ascii=False), utilisateur=request.user)
    if not attestations:
        return JsonResponse({"erreur": "Aucune attestation n'a été générée car les montants ont été modifiés entre-temps. Revenez aux prestations pour actualiser la liste."}, status=400)

    date_debut, date_fin = Get_periode(data)
    return JsonResponse({
        "attestations": [{"idattestation": attestation.pk, "numero": attestation.numero, "famille": attestation.famille.nom, "email": bool(attestation.famille.mail), "montant": float(attestation.total)} for attestation in attestations],
        "nbre_ecartees": len(familles) - len(attestations),
        "periode": utils_lots_factures.Get_nom_periode(date_debut, date_fin),
        "lot": data["lot_attestations_fiscales"].nom if data["lot_attestations_fiscales"] else None,
    })


class View(CustomView, TemplateView):
    menu_code = "attestations_fiscales_generation"
    template_name = "facturation/attestations_fiscales_generation.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context['page_titre'] = "Génération des attestations fiscales"
        idfamille = kwargs.get("idfamille", None)
        context['form'] = kwargs.get("form", Formulaire(request=self.request, idfamille=idfamille))
        context['choix_type_donnee'] = [
            {"code": code, "label": label, "description": {
                "REGLE_PERIODE": "Quelle que soit la date de la prestation. C'est la règle du crédit d'impôt pour frais de garde",
                "REGLE": "Quelle que soit la date du règlement",
                "FACTURE": "Inclut les impayés : à éviter pour une attestation fiscale"}[code]}
            for code, label in context['form'].fields["type_donnee"].choices]
        context['config'] = {
            "monnaie": utils_preferences.Get_symbole_monnaie(), "numero": context['form'].fields["prochain_numero"].initial,
            "montant_minimum": utils_parametres.Get(nom="montant_minimum", categorie=CATEGORIE_PARAMETRES, utilisateur=self.request.user, valeur=0.0) or 0}
        return context
