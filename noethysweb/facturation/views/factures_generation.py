# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, logging, datetime
logger = logging.getLogger(__name__)
from decimal import Decimal
from django.views.generic import TemplateView
from django.http import JsonResponse
from django.db import transaction
from django.db.models import Q, Sum, Count, Min
from django.conf import settings
from core.models import Activite, Facture, Prestation, LotFactures, FiltreListe, ModeleImpression, PrefixeFacture, Parametre, TypeGroupeActivite
from core.views.base import CustomView
from core.utils import utils_dates, utils_parametres, utils_preferences
from facturation.utils import utils_facturation, utils_impression_facture, utils_lots_factures
from facturation.forms.factures_generation import Formulaire, Calc_prochain_numero


def Get_prochain_numero(request):
    """ Renvoie le prochain numéro de facture """
    idprefixe = request.POST.get("idprefixe", None)
    if idprefixe:
        prefixe = PrefixeFacture.objects.get(pk=idprefixe)
    else:
        prefixe = None
    numero = Calc_prochain_numero(prefixe)
    return JsonResponse({"numero": numero})


def Modifier_lot_factures(request):
    action = request.POST.get("action")
    idlot = request.POST.get("id")
    nom = request.POST.get("valeur")
    donnees_extra = json.loads(request.POST.get("donnees_extra"))

    # Ajouter un lot
    if action == "ajouter":
        lot = LotFactures.objects.create(nom=nom)
        return JsonResponse({"action": action, "id": lot.pk, "valeur": lot.nom})

    # Modifier un lot
    if action == "modifier":
        lot = LotFactures.objects.get(idlot=int(idlot))
        lot.nom = nom
        lot.save()
        return JsonResponse({"action": action, "id": lot.pk, "valeur": lot.nom})

    # Supprimer un lot
    if action == "supprimer":
        try:
            lot = LotFactures.objects.get(idlot=int(idlot))
            lot.delete()
            return JsonResponse({"action": action, "id": int(idlot)})
        except:
            return JsonResponse({"erreur": "Vous ne pouvez pas supprimer cette donnée"}, status=401)

    return JsonResponse({"erreur": "Erreur !"}, status=401)


def Get_erreurs_form(form):
    """ Renvoie les erreurs du formulaire pour un affichage sous les champs concernés """
    erreurs = {champ: [str(message) for message in messages] for champ, messages in form.errors.items()}
    return JsonResponse({"erreur": "Veuillez corriger les champs signalés en rouge", "erreurs": erreurs}, status=400)


def Get_familles_cochees(request):
    """ Renvoie les ID des familles cochées dans la liste """
    try:
        return {int(idfamille) for idfamille in json.loads(request.POST.get("liste_factures_json") or "[]")}
    except (ValueError, TypeError):
        return set()


def Previsualisation_pdf(request):
    """ Aperçu PDF de la facture d'une famille (idfamille) ou de toutes les factures cochées """
    form = Formulaire(request.POST, request=request)
    if not form.is_valid():
        return Get_erreurs_form(form)

    idfamille = int(request.POST.get("idfamille") or 0) or None
    familles_cochees = Get_familles_cochees(request)
    if not idfamille and not familles_cochees:
        return JsonResponse({"erreur": "Vous devez cocher au moins une facture dans la liste"}, status=400)

    # Récupération du modèle d'impression par défaut
    modele_impression = ModeleImpression.objects.filter(categorie="facture", defaut=True).first()
    if not modele_impression:
        return JsonResponse({"erreur": "Vous devez au préalable créer un modèle d'impression par défaut depuis le menu Paramétrage > Modèles d'impression"}, status=400)
    dict_options = json.loads(modele_impression.options)

    # Recherche des données des factures
    liste_factures = Get_factures(form.cleaned_data, IDfamille=idfamille)
    if not idfamille:
        liste_factures = [dict_facture for dict_facture in liste_factures if dict_facture["IDfamille"] in familles_cochees]
    if not liste_factures:
        return JsonResponse({"erreur": "Il n'y a plus aucune prestation à facturer. Revenez aux paramètres pour actualiser la liste."}, status=400)

    # Génération du PDF
    impression = utils_impression_facture.Impression(dict_donnees={item["idfamille"]: item for item in liste_factures}, dict_options=dict_options, IDmodele=modele_impression.modele_document_id)
    nom_fichier = impression.Get_nom_fichier()
    return JsonResponse({"nom_fichier": nom_fichier})


def Get_periode(data={}):
    """ Renvoie les dates de début et de fin de la période """
    date_debut, date_fin = data["periode"].split(";")
    return utils_dates.ConvertDateENGtoDate(date_debut), utils_dates.ConvertDateENGtoDate(date_fin)


def Get_liste_activites(data={}):
    """ Renvoie les ID des activités sélectionnées directement ou par groupes d'activités """
    selection = json.loads(data.get("activites") or "{}")
    if selection.get("type") == "groupes_activites":
        return list(Activite.objects.filter(groupes_activites__in=selection["ids"]).values_list("pk", flat=True).distinct())
    return selection.get("ids", [])


def Get_factures(data={}, IDfamille=None):
    """ Calcule les factures à générer """
    date_debut, date_fin = Get_periode(data)

    # Sélection familles
    if not IDfamille and data["selection_familles"] == "FAMILLE":
        IDfamille = data["famille"].pk

    # Calcul des factures
    facturation = utils_facturation.Facturation()
    dict_factures = facturation.GetDonnees(liste_activites=Get_liste_activites(data), date_debut=date_debut, date_fin=date_fin, date_edition=data["date_emission"],
                                           date_echeance=data["date_echeance"], categories_prestations=data["categories"], IDfamille=IDfamille,
                                           date_anterieure=data["prestations_anterieures"], inclure_cotisations_si_conso=data["inclure_cotisations_si_conso"])
    return facturation.GetListeTriee(dict_factures)


def Get_infos_lot(data={}):
    """ Renvoie les noms de lots proposés et le nombre de factures déjà présentes dans le lot sélectionné """
    infos = {"propositions": [], "nbre_factures": 0}
    if data.get("lot_factures"):
        infos["nbre_factures"] = Facture.objects.filter(lot=data["lot_factures"]).count()
    if data.get("periode"):
        # Nom de l'activité ou du groupe d'activités si un seul est coché
        nom_selection = None
        selection = json.loads(data.get("activites") or "{}")
        if len(selection.get("ids", [])) == 1:
            classe = TypeGroupeActivite if selection["type"] == "groupes_activites" else Activite
            nom_selection = classe.objects.filter(pk=selection["ids"][0]).values_list("nom", flat=True).first()
        date_debut, date_fin = Get_periode(data)
        infos["propositions"] = utils_lots_factures.Get_propositions(date_debut, date_fin, activites=Get_liste_activites(data), nom_selection=nom_selection)
    return infos


def Get_resume(request):
    """ Résumé rapide des prestations à facturer, affiché à côté des paramètres """
    form = Formulaire(request.POST, request=request)
    form.is_valid()
    data = form.cleaned_data
    infos_lot = Get_infos_lot(data)

    if not data.get("periode") or not data.get("categories"):
        return JsonResponse({"incomplet": "Renseignez la période et les catégories de prestations.", "lot": infos_lot})
    if data.get("selection_familles") == "FAMILLE" and not data.get("famille"):
        return JsonResponse({"incomplet": "Sélectionnez une famille.", "lot": infos_lot})

    date_debut, date_fin = Get_periode(data)
    date_debut = data.get("prestations_anterieures") or date_debut

    # Mêmes conditions que dans utils_facturation.Facturation.GetDonnees
    conditions = (Q(activite__in=Get_liste_activites(data)) | Q(activite=None)) & Q(facture=None, categorie__in=data["categories"])
    if data.get("selection_familles") == "FAMILLE":
        conditions &= Q(famille=data["famille"])
    prestations = Prestation.objects.filter(conditions, date__gte=date_debut, date__lte=date_fin)
    if data.get("inclure_cotisations_si_conso"):
        familles_conso = set(prestations.filter(categorie="consommation").values_list("famille_id", flat=True))
        prestations = prestations.exclude(Q(categorie="cotisation") & ~Q(famille_id__in=familles_conso))

    totaux = prestations.aggregate(nbre=Count("pk"), nbre_factures=Count("famille", distinct=True), total=Sum("montant"))
    activites = [{"nom": ligne["activite__nom"] or "Sans activité", "total": float(ligne["total"] or 0)}
                 for ligne in prestations.values("activite", "activite__nom").annotate(total=Sum("montant")).order_by("-total")]

    # Prestations des 12 mois précédents qui n'ont pas été facturées
    anterieures = Prestation.objects.filter(conditions, date__gte=date_debut - datetime.timedelta(days=365), date__lt=date_debut).exclude(montant=0)
    oublis = anterieures.aggregate(nbre=Count("pk"), nbre_familles=Count("famille", distinct=True), total=Sum("montant"), date=Min("date"))

    return JsonResponse({
        "lot": infos_lot,
        "nbre": totaux["nbre"], "nbre_factures": totaux["nbre_factures"], "total": float(totaux["total"] or 0), "activites": activites,
        "anterieures": {"nbre": oublis["nbre"], "nbre_familles": oublis["nbre_familles"], "total": float(oublis["total"] or 0),
                        "date": utils_dates.ConvertDateToFR(oublis["date"]) if oublis["date"] else None},
    })


def Get_regie_facture(dict_facture={}, dict_regies={}):
    """ Renvoie la régie de l'activité au montant le plus élevé et le nombre de régies différentes de la facture """
    montants = {}
    for prestation in dict_facture["listePrestations"]:
        if prestation.activite_id in dict_regies:
            montants[prestation.activite_id] = montants.get(prestation.activite_id, Decimal(0)) + prestation.montant
    if not montants:
        return None, 0
    idactivite = max(montants, key=lambda idactivite: (montants[idactivite], -idactivite))
    return dict_regies[idactivite], len({dict_regies[idactivite].pk for idactivite in montants})


def Get_dict_regies():
    return {activite.pk: activite.regie for activite in Activite.objects.select_related("regie").filter(regie__isnull=False)}


def Get_detail_facture(dict_facture={}):
    """ Détail d'une facture par individu et par activité """
    lignes = {}
    for prestation in dict_facture["listePrestations"]:
        key = (prestation.individu_id, prestation.activite_id)
        if key not in lignes:
            lignes[key] = {"individu": dict_facture["individus"][prestation.individu_id or 0]["nom"],
                           "activite": prestation.activite.nom if prestation.activite else "Sans activité", "nbre": 0, "total": Decimal(0)}
        lignes[key]["nbre"] += 1
        lignes[key]["total"] += prestation.montant
    return [dict(ligne, total=float(ligne["total"])) for ligne in sorted(lignes.values(), key=lambda x: (x["individu"], x["activite"]))]


def Recherche_factures(request):
    """ Etape 2 : Liste des factures à générer """
    form = Formulaire(request.POST, request=request)
    if not form.is_valid():
        return Get_erreurs_form(form)

    # Mémorisation de la date prestations antérieures
    prestations_anterieures = form.cleaned_data.get("prestations_anterieures")
    utils_parametres.Set(nom="prestations_anterieures", categorie="generation_factures", utilisateur=request.user, valeur=str(prestations_anterieures) if prestations_anterieures else None)

    # Recherche des factures à générer
    liste_factures = Get_factures(form.cleaned_data)
    dict_regies = {} if form.cleaned_data.get("regie") else Get_dict_regies()

    factures = []
    for dict_facture in liste_factures:
        regie, nbre_regies = Get_regie_facture(dict_facture, dict_regies)
        factures.append({
            "idfamille": dict_facture["IDfamille"], "famille": dict_facture["nomSansCivilite"], "alertes": dict_facture["alertes"],
            "regie_retenue": regie.nom if nbre_regies > 1 else None,
            "email": dict_facture["listePrestations"][0].famille.email_factures,
            "total": float(dict_facture["total"]), "regle": float(dict_facture["ventilation"]), "solde": float(dict_facture["solde"]),
            "reports": float(dict_facture["total_reports"]), "solde_total": float(dict_facture["solde_avec_reports"]),
            "detail": Get_detail_facture(dict_facture),
        })

    # Numérotation
    prefixe = form.cleaned_data["prefixe"]
    numero = Get_numero_depart(request, form)
    numeros_utilises = 0
    if getattr(settings, "PROCHAIN_NUMERO_FACTURES", "MAX") == "MAX":
        numeros_utilises = Facture.objects.filter(prefixe=prefixe, numero__gte=numero, numero__lt=numero + len(factures)).count()

    return JsonResponse({"factures": factures, "numero": numero, "prefixe": prefixe.prefixe if prefixe else "", "numeros_utilises": numeros_utilises})


def Get_numero_depart(request, form):
    """ Renvoie le premier numéro à attribuer, recalculé si la numérotation est automatique """
    if request.POST.get("checkbox_prochain_numero") == "true":
        return Calc_prochain_numero(form.cleaned_data["prefixe"])
    return int(form.cleaned_data["prochain_numero"])


def Get_montant_minimum(request):
    """ Renvoie le montant minimum mémorisé par l'utilisateur """
    try:
        return float(utils_parametres.Get(nom="montant_minimum", categorie="generation_factures", utilisateur=request.user, valeur=0.0) or 0.0)
    except ValueError:
        return 0.0


def Generation_factures(request):
    """ Etape 3 : Enregistrement des factures cochées """
    form = Formulaire(request.POST, request=request)
    if not form.is_valid():
        return Get_erreurs_form(form)

    # Mémorisation du montant minimum à facturer
    try:
        montant_minimum = float(request.POST.get("montant_minimum") or 0.0)
    except ValueError:
        montant_minimum = 0.0
    utils_parametres.Set(nom="montant_minimum", categorie="generation_factures", utilisateur=request.user, valeur=montant_minimum or None)

    familles_cochees = Get_familles_cochees(request)
    if not familles_cochees:
        return JsonResponse({"erreur": "Vous devez cocher au moins une facture dans la liste !"}, status=400)

    # Les factures sont toutes enregistrées ou aucune ne l'est. Le verrou fait patienter une éventuelle autre génération
    # lancée au même moment, afin que les mêmes prestations et les mêmes numéros ne soient pas utilisés deux fois.
    conditions_verrou = {"nom": "verrou", "categorie": "generation_factures", "utilisateur": None}
    if not Parametre.objects.filter(**conditions_verrou).exists():
        Parametre.objects.create(**conditions_verrou)
    with transaction.atomic():
        list(Parametre.objects.select_for_update().filter(**conditions_verrou))
        resultats = Enregistrer_factures(request, form, familles_cochees)
    if not resultats:
        return JsonResponse({"erreur": "Aucune facture n'a été générée car les prestations ont été facturées ou supprimées entre-temps. Revenez aux paramètres pour actualiser la liste."}, status=400)
    return JsonResponse(resultats)


def Enregistrer_factures(request, form, familles_cochees):
    """ Enregistre les factures et prépare les filtres des étapes suivantes. A exécuter dans une transaction. """
    data = form.cleaned_data
    liste_factures = [dict_facture for dict_facture in Get_factures(data) if dict_facture["IDfamille"] in familles_cochees]
    if not liste_factures:
        return None

    date_debut, date_fin = Get_periode(data)
    numero = Get_numero_depart(request, form)
    dict_regies = Get_dict_regies()

    factures = []
    for dict_facture in liste_factures:
        # Enregistrement de la facture
        facture = Facture.objects.create(
            prefixe=data["prefixe"],
            numero=numero,
            famille_id=dict_facture["IDfamille"],
            date_edition=data["date_emission"],
            date_echeance=data["date_echeance"],
            activites=";".join([str(x) for x in dict_facture["liste_activites"]])[:200],
            individus=";".join([str(x) for x in dict_facture["individus"].keys()]),
            date_debut=date_debut,
            date_fin=date_fin,
            total=dict_facture["total"],
            regle=dict_facture["ventilation"],
            solde=dict_facture["solde"],
            solde_actuel=dict_facture["solde"],
            lot=data["lot_factures"],
            prestations=";".join(data["categories"]),
            regie=data["regie"] or Get_regie_facture(dict_facture, dict_regies)[0],
            date_limite_paiement=data["date_limite_paiement"],
            observations=data["observations"],
        )
        numero += 1

        # Insertion du IDfacture dans les prestations
        for prestation in dict_facture["listePrestations"]:
            prestation.facture = facture
        Prestation.objects.bulk_update(dict_facture["listePrestations"], ["facture"])

        factures.append({
            "idfacture": facture.pk, "numero": "%s%d" % (data["prefixe"].prefixe if data["prefixe"] else "", facture.numero),
            "famille": dict_facture["nomSansCivilite"], "email": dict_facture["listePrestations"][0].famille.email_factures,
            "total": float(dict_facture["total"]), "regle": float(dict_facture["ventilation"]), "solde": float(dict_facture["solde"]),
            "reports": float(dict_facture["total_reports"]), "solde_total": float(dict_facture["solde_avec_reports"]),
        })

    # Sélectionne les factures générées dans les pages des étapes suivantes
    liste_id = [facture["idfacture"] for facture in factures]
    filtre_factures = {"champ": "idfacture", "criteres": [str(min(liste_id)), str(max(liste_id))], "condition": "COMPRIS", "label_filtre": "Facture : Dernières factures générées"}
    filtre_papier = {"champ": "famille__email_factures", "criteres": [], "condition": "FAUX", "label_filtre": "Famille : Activation de l'envoi des factures par Email est faux"}
    filtre_email = {"champ": "famille__email_factures", "criteres": [], "condition": "VRAI", "label_filtre": "Famille : Activation de l'envoi des factures par Email est vrai"}
    for nom, filtres in (("facturation.views.lots_pes_factures", [filtre_factures]),
                         ("facturation.views.factures_impression", [filtre_factures, filtre_papier]),
                         ("facturation.views.factures_email", [filtre_factures, filtre_email])):
        FiltreListe.objects.filter(nom=nom, utilisateur=request.user).delete()
        for filtre in filtres:
            FiltreListe.objects.create(nom=nom, parametres=json.dumps(filtre, ensure_ascii=False), utilisateur=request.user)

    return {
        "factures": factures,
        "nbre_ecartees": len(familles_cochees) - len(factures),
        "lot": data["lot_factures"].nom if data["lot_factures"] else None,
        "date_echeance": utils_dates.ConvertDateToFR(data["date_echeance"]) if data["date_echeance"] else None,
    }


class View(CustomView, TemplateView):
    menu_code = "factures_generation"
    template_name = "facturation/factures_generation.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context['page_titre'] = "Génération des factures"
        idfamille = kwargs.get("idfamille", None)
        context['form'] = kwargs.get("form", Formulaire(request=self.request, idfamille=idfamille))
        context['config'] = {"monnaie": utils_preferences.Get_symbole_monnaie(), "montant_minimum": Get_montant_minimum(self.request)}
        return context
