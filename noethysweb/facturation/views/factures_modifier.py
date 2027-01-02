# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, logging, datetime
logger = logging.getLogger(__name__)
from collections import Counter
from django.conf import settings
from django.core import signing
from django.db import transaction
from django.db.models import Max
from django.http import JsonResponse
from django.urls import reverse
from core.views.mydatatableview import MyDatatable, columns, helpers
from core.views import crud
from core.models import Facture, FiltreListe, LotFactures, FactureRegie, PrefixeFacture, PesPiece, Prelevements
from core.utils import utils_dates, utils_preferences, utils_historique
from facturation.forms.factures_modifier import Formulaire, CHAMPS, LABELS_CHAMPS

NBRE_MAX_FACTURES = 5000
TAILLE_PAQUET = 500
SEL_SIGNATURE = "facturation.factures_modifier"
CLASSES_LIEES = {"lot": LotFactures, "regie": FactureRegie, "prefixe": PrefixeFacture}
CHAMPS_EXPORTES = ("date_edition", "date_echeance", "prefixe", "regie")


class Erreur(Exception):
    """ Erreur affichée telle quelle à l'utilisateur """
    pass


def Gerer_erreurs(fonction):
    """ Transforme les erreurs en réponse JSON """
    def _fonction(request, *args, **kwargs):
        try:
            return fonction(request, *args, **kwargs)
        except Erreur as err:
            return JsonResponse({"erreur": str(err)}, status=400)
    return _fonction


# ---------------------------------------- Outils ----------------------------------------

def Get_factures_cochees(request, verrouiller=False):
    """ Renvoie les factures cochées, triées par numéro """
    try:
        liste_id = list({int(idfacture) for idfacture in json.loads(request.POST.get("factures_cochees") or "[]")})
    except (ValueError, TypeError):
        liste_id = []
    if not liste_id:
        raise Erreur("Veuillez cocher au moins une facture à modifier dans la liste")
    if len(liste_id) > NBRE_MAX_FACTURES:
        raise Erreur("Vous ne pouvez pas modifier plus de %d factures à la fois" % NBRE_MAX_FACTURES)
    return Importer_factures(liste_id, verrouiller)


def Importer_factures(liste_id=[], verrouiller=False):
    factures = []
    for index in range(0, len(liste_id), TAILLE_PAQUET):
        paquet = liste_id[index:index + TAILLE_PAQUET]
        if verrouiller:
            list(Facture.objects.select_for_update().filter(pk__in=paquet).values_list("pk", flat=True))
        factures.extend(Facture.objects.select_related("famille", "lot", "regie", "prefixe").filter(pk__in=paquet))
    return sorted(factures, key=lambda facture: (facture.date_edition, facture.numero, facture.pk))


def Formater_valeur(valeur=None):
    """ Renvoie la valeur d'un champ sous forme de texte, ou None si elle est vide """
    if valeur in (None, ""):
        return None
    if isinstance(valeur, datetime.date):
        return utils_dates.ConvertDateToFR(valeur)
    return str(getattr(valeur, "nom", None) or valeur)


def Get_numero(facture):
    return "%s%d" % (facture.prefixe.prefixe if facture.prefixe else "", facture.numero)


def Get_nouvelles_valeurs(facture, data={}, champs=[]):
    """ Renvoie les nouvelles valeurs d'une facture """
    valeurs = {}
    for champ in champs:
        mode = data["mode_%s" % champ]
        if mode == "VALEUR":
            valeurs[champ] = data[champ]
        elif mode == "JOURS":
            # A partir de la nouvelle date d'émission si elle est modifiée aussi
            valeurs[champ] = valeurs.get("date_edition", facture.date_edition) + datetime.timedelta(days=data["date_echeance_jours"])
        elif mode == "AJOUTER":
            valeurs[champ] = "\n".join([texte for texte in (facture.observations, data[champ]) if texte])
        else:
            valeurs[champ] = None
    return valeurs


def Get_numeros_occupes(factures=[], prefixe=None):
    """ Renvoie les clés (numéro, année) des factures qui ont déjà ce préfixe. L'année n'est prise en compte que si la numérotation recommence régulièrement. """
    numeros, occupes = list({facture.numero for facture in factures}), Counter()
    for index in range(0, len(numeros), TAILLE_PAQUET):
        for facture in Facture.objects.only("numero", "date_edition").filter(prefixe=prefixe, numero__in=numeros[index:index + TAILLE_PAQUET]):
            occupes[Get_cle_numero(facture.numero, facture.date_edition)] += 1
    return occupes


def Get_cle_numero(numero, date_edition):
    return numero, None if getattr(settings, "PROCHAIN_NUMERO_FACTURES", "MAX") == "MAX" else date_edition.year


def Analyser(factures=[], form=None):
    """ Compare les anciennes et les nouvelles valeurs de chaque facture.
        Renvoie (lignes à modifier, nombre de factures annulées, nombre de factures déjà à jour) """
    data, champs = form.cleaned_data, form.Get_champs_modifies()
    lignes, nbre_annulees, nbre_a_jour = [], 0, 0
    for facture in factures:
        if facture.etat == "annulation":
            nbre_annulees += 1
            continue
        valeurs = {champ: valeur for champ, valeur in Get_nouvelles_valeurs(facture, data, champs).items() if (getattr(facture, champ) or None) != (valeur or None)}
        if not valeurs:
            nbre_a_jour += 1
            continue
        lignes.append({"facture": facture, "valeurs": valeurs, "alertes": [], "blocage": None})

    # Factures déjà transmises
    if set(champs) & set(CHAMPS_EXPORTES):
        liste_id = [ligne["facture"].pk for ligne in lignes]
        exportees, prelevees = set(), set()
        for index in range(0, len(liste_id), TAILLE_PAQUET):
            paquet = liste_id[index:index + TAILLE_PAQUET]
            exportees.update(PesPiece.objects.filter(facture__in=paquet).values_list("facture_id", flat=True))
            prelevees.update(Prelevements.objects.filter(facture__in=paquet).values_list("facture_id", flat=True))
        for ligne in lignes:
            if set(ligne["valeurs"]) & set(CHAMPS_EXPORTES):
                if ligne["facture"].pk in exportees:
                    ligne["alertes"].append("Exportée vers le Trésor Public")
                if ligne["facture"].pk in prelevees:
                    ligne["alertes"].append("Incluse dans un lot de prélèvements")

    for ligne in lignes:
        emission = ligne["valeurs"].get("date_edition", ligne["facture"].date_edition)
        echeance = ligne["valeurs"].get("date_echeance", ligne["facture"].date_echeance)
        if echeance and echeance < emission and {"date_edition", "date_echeance"} & set(ligne["valeurs"]):
            ligne["alertes"].append("Échéance avant l'émission")

    # Deux factures ne peuvent pas avoir le même préfixe et le même numéro
    lignes_prefixe = [ligne for ligne in lignes if "prefixe" in ligne["valeurs"]]
    if lignes_prefixe:
        occupes = Get_numeros_occupes([ligne["facture"] for ligne in lignes_prefixe], lignes_prefixe[0]["valeurs"]["prefixe"])
        cles = [Get_cle_numero(ligne["facture"].numero, ligne["valeurs"].get("date_edition", ligne["facture"].date_edition)) for ligne in lignes_prefixe]
        occupes.update(cles)
        for ligne, cle in zip(lignes_prefixe, cles):
            if occupes[cle] > 1:
                ligne["blocage"] = "Numéro déjà utilisé avec ce préfixe"
    return lignes, nbre_annulees, nbre_a_jour


def Get_form(request):
    form = Formulaire(request.POST, request=request)
    if not form.is_valid():
        erreurs = {champ: [str(message) for message in messages] for champ, messages in form.errors.items()}
        return None, JsonResponse({"erreur": "Veuillez corriger les champs signalés en rouge", "erreurs": erreurs}, status=400)
    if not form.Get_champs_modifies():
        raise Erreur("Cochez au moins une information à modifier")
    return form, None


def Ajouter_historique(request, titre="", modifications=[]):
    """ modifications : liste de (facture, {champ: (ancienne valeur, nouvelle valeur)}) """
    utils_historique.Ajouter_plusieurs([{
        "titre": titre, "detail": ", ".join(["%s : %s -> %s" % (LABELS_CHAMPS[champ], Formater_valeur(ancienne) or "aucun", Formater_valeur(nouvelle) or "aucun") for champ, (ancienne, nouvelle) in valeurs.items()]),
        "utilisateur": request.user, "famille_id": facture.famille_id, "objet": "Facture", "idobjet": facture.pk, "classe": "Facture",
    } for facture, valeurs in modifications])


# ---------------------------------------- Requêtes AJAX ----------------------------------------

@Gerer_erreurs
def Get_valeurs(request):
    """ Etape 2 : valeurs actuelles des factures cochées """
    factures = [facture for facture in Get_factures_cochees(request) if facture.etat != "annulation"]
    if not factures:
        raise Erreur("Les factures cochées sont toutes annulées : elles ne peuvent pas être modifiées")
    valeurs = {}
    for champ in CHAMPS:
        compteur = Counter([Formater_valeur(getattr(facture, champ)) for facture in factures])
        valeurs[champ] = [{"valeur": valeur, "nbre": nbre} for valeur, nbre in compteur.most_common()]
    return JsonResponse({"nbre": len(factures), "valeurs": {champ: {"principales": liste[:3], "nbre_autres": len(liste) - 3} for champ, liste in valeurs.items()}})


@Gerer_erreurs
def Get_apercu(request):
    """ Etape 3 : comparaison des anciennes et des nouvelles valeurs """
    form, reponse = Get_form(request)
    if reponse:
        return reponse
    lignes, nbre_annulees, nbre_a_jour = Analyser(Get_factures_cochees(request), form)
    return JsonResponse({
        "champs": [{"code": champ, "label": LABELS_CHAMPS[champ]} for champ in form.Get_champs_modifies()],
        "nbre_annulees": nbre_annulees, "nbre_a_jour": nbre_a_jour,
        "factures": [{
            "id": ligne["facture"].pk, "numero": Get_numero(ligne["facture"]), "famille": ligne["facture"].famille.nom if ligne["facture"].famille else "",
            "total": float(ligne["facture"].total), "alertes": ligne["alertes"], "blocage": ligne["blocage"],
            "valeurs": {champ: {"ancienne": Formater_valeur(getattr(ligne["facture"], champ)), "nouvelle": Formater_valeur(ligne["valeurs"][champ]) if champ in ligne["valeurs"] else None, "modifiee": champ in ligne["valeurs"]}
                        for champ in form.Get_champs_modifies()},
        } for ligne in lignes],
    })


@Gerer_erreurs
def Appliquer(request):
    """ Enregistre les modifications """
    form, reponse = Get_form(request)
    if reponse:
        return reponse
    with transaction.atomic():
        lignes = [ligne for ligne in Analyser(Get_factures_cochees(request, verrouiller=True), form)[0] if not ligne["blocage"]]
        if not lignes:
            raise Erreur("Il n'y a plus aucune facture à modifier. Revenez aux étapes précédentes pour actualiser la liste.")
        modifications = []
        for ligne in lignes:
            facture = ligne["facture"]
            modifications.append((facture, {champ: (getattr(facture, champ), valeur) for champ, valeur in ligne["valeurs"].items()}))
            for champ, valeur in ligne["valeurs"].items():
                setattr(facture, champ, valeur)
        Facture.objects.bulk_update([facture for facture, valeurs in modifications], form.Get_champs_modifies(), batch_size=50)
        Ajouter_historique(request, "Modification d'une facture par lot", modifications)

    # Anciennes valeurs, signées et conservées par la page, pour pouvoir les rétablir
    def Simplifier(valeur):
        return str(valeur) if isinstance(valeur, datetime.date) else getattr(valeur, "pk", valeur)
    annulation = signing.dumps({"utilisateur": request.user.pk, "factures": {facture.pk: {champ: [Simplifier(valeur) for valeur in couple] for champ, couple in valeurs.items()} for facture, valeurs in modifications}}, salt=SEL_SIGNATURE, compress=True)

    # Résumé des modifications
    infos = []
    for champ in form.Get_champs_modifies():
        nouvelles = {Formater_valeur(valeurs[champ][1]) for facture, valeurs in modifications if champ in valeurs}
        if nouvelles:
            infos.append("%s : %s" % (LABELS_CHAMPS[champ], (list(nouvelles)[0] or "aucun") if len(nouvelles) == 1 else "%d valeurs différentes" % len(nouvelles)))
    return JsonResponse({"nbre": len(modifications), "infos": infos, "liste_id": [facture.pk for facture, valeurs in modifications], "annulation": annulation})


@Gerer_erreurs
def Retablir(request):
    """ Rétablit les anciennes valeurs des factures qui n'ont pas été modifiées depuis """
    try:
        donnees = signing.loads(request.POST.get("annulation", ""), salt=SEL_SIGNATURE, max_age=86400)
    except signing.BadSignature:
        raise Erreur("Les anciennes valeurs ne peuvent plus être rétablies")
    if donnees["utilisateur"] != request.user.pk:
        raise Erreur("Les anciennes valeurs ne peuvent être rétablies que par l'utilisateur qui a fait la modification")

    def Convertir(champ, valeur):
        """ Renvoie (valeur utilisable, existe encore) """
        if valeur is None or champ == "observations":
            return valeur, True
        if champ in CLASSES_LIEES:
            objet = objets[champ].get(valeur)
            return objet, objet is not None
        return utils_dates.ConvertDateENGtoDate(valeur), True

    objets = {champ: classe.objects.in_bulk({valeurs[champ][0] for valeurs in donnees["factures"].values() if valeurs.get(champ) and valeurs[champ][0]}) for champ, classe in CLASSES_LIEES.items()}
    with transaction.atomic():
        modifications = []
        for facture in Importer_factures([int(idfacture) for idfacture in donnees["factures"]], verrouiller=True):
            valeurs, possible = {}, facture.etat != "annulation"
            for champ, (ancienne, nouvelle) in donnees["factures"][str(facture.pk)].items():
                actuelle = getattr(facture, champ)
                actuelle_simple = str(actuelle) if isinstance(actuelle, datetime.date) else getattr(actuelle, "pk", actuelle)
                objet, existe = Convertir(champ, ancienne)
                possible = possible and existe and (actuelle_simple or None) == (nouvelle or None)
                valeurs[champ] = (actuelle, objet)
            # Le numéro d'origine a pu être attribué à une autre facture entre-temps
            if possible and "prefixe" in valeurs:
                date_edition = valeurs["date_edition"][1] if "date_edition" in valeurs else facture.date_edition
                possible = not Get_numeros_occupes([facture], valeurs["prefixe"][1])[Get_cle_numero(facture.numero, date_edition)]
            if possible:
                modifications.append((facture, valeurs))
                for champ, (actuelle, objet) in valeurs.items():
                    setattr(facture, champ, objet)
        champs = {champ for facture, valeurs in modifications for champ in valeurs}
        if modifications:
            Facture.objects.bulk_update([facture for facture, valeurs in modifications], list(champs), batch_size=50)
            Ajouter_historique(request, "Annulation d'une modification de facture par lot", modifications)
    return JsonResponse({"nbre": len(modifications), "nbre_ignorees": len(donnees["factures"]) - len(modifications)})


# ---------------------------------------- Page ----------------------------------------

def Get_raccourcis(request):
    """ Sélections rapides proposées au-dessus de la liste """
    factures = Facture.objects.exclude(etat="annulation").order_by("-pk")
    raccourcis = []

    # Dernières factures générées par l'utilisateur (d'après le filtre créé par la génération des factures)
    for filtre in FiltreListe.objects.filter(nom="facturation.views.lots_pes_factures", utilisateur=request.user):
        parametres = json.loads(filtre.parametres or "{}")
        if parametres.get("champ") == "idfacture" and parametres.get("condition") == "COMPRIS":
            raccourcis.append({"label": "Dernières factures générées", "icone": "fa-history", "factures": factures.filter(pk__gte=parametres["criteres"][0], pk__lte=parametres["criteres"][1])})
            break

    # Dernier lot utilisé
    lot = LotFactures.objects.annotate(derniere_facture=Max("facture__pk")).filter(derniere_facture__isnull=False).order_by("-derniere_facture").first()
    if lot:
        raccourcis.append({"label": "Lot « %s »" % lot.nom, "factures": factures.filter(lot=lot)})

    # Informations manquantes sur les factures récentes
    recentes = factures.filter(date_edition__gte=datetime.date.today() - datetime.timedelta(days=365))
    raccourcis.append({"label": "Sans date d'échéance", "aide": "Factures des 12 derniers mois sans date d'échéance", "factures": recentes.filter(date_echeance__isnull=True)})
    raccourcis.append({"label": "Sans lot", "aide": "Factures des 12 derniers mois sans lot", "factures": recentes.filter(lot__isnull=True)})

    resultats = []
    for raccourci in raccourcis:
        ids = list(raccourci.pop("factures").values_list("pk", flat=True)[:NBRE_MAX_FACTURES])
        if ids:
            resultats.append(dict(raccourci, ids=ids))
    return resultats


class Page(crud.Page):
    model = Facture
    url_liste = "factures_modifier"
    menu_code = "factures_modifier"


class Liste(Page, crud.Liste):
    template_name = "facturation/factures_modifier.html"
    model = Facture

    def get_queryset(self):
        return Facture.objects.select_related('famille', 'lot', 'prefixe', 'regie').filter(self.Get_filtres("Q"))

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)
        context["page_titre"] = "Modifier des factures par lot"
        context["impression_introduction"] = ""
        context["impression_conclusion"] = ""
        context["active_checkbox"] = True
        context["bouton_supprimer"] = False
        context["form"] = Formulaire(request=self.request)
        context["config"] = {"monnaie": utils_preferences.Get_symbole_monnaie(), "raccourcis": Get_raccourcis(self.request), "nbre_max": NBRE_MAX_FACTURES}
        context["afficher_menu_brothers"] = True
        return context

    class datatable_class(MyDatatable):
        filtres = ["fgenerique:famille", 'idfacture', 'date_edition', 'date_echeance', 'prefixe', 'numero', 'date_debut', 'date_fin', 'total', 'solde', 'solde_actuel', 'lot__nom', "regie__nom", "date_limite_paiement"]
        check = columns.CheckBoxSelectColumn(label="")
        famille = columns.TextColumn("Famille", sources=['famille__nom'])
        solde_actuel = columns.TextColumn("Solde actuel", sources=['solde_actuel'], processor='Get_solde_actuel')
        lot = columns.TextColumn("Lot", sources=['lot__nom'])
        numero = columns.CompoundColumn("Numéro", sources=['prefixe__prefixe', 'numero'])
        regie = columns.TextColumn("Régie", sources=['regie__nom'])

        class Meta:
            structure_template = MyDatatable.structure_template
            # L'ID doit rester en deuxième position : il sert à identifier les factures cochées
            columns = ['check', 'idfacture', 'numero', 'famille', 'date_edition', 'date_echeance', 'total', 'solde_actuel', 'lot', 'regie', 'date_debut', 'date_fin', 'solde', 'date_limite_paiement']
            processors = {
                'date_edition': helpers.format_date('%d/%m/%Y'),
                'date_debut': helpers.format_date('%d/%m/%Y'),
                'date_fin': helpers.format_date('%d/%m/%Y'),
                'date_echeance': helpers.format_date('%d/%m/%Y'),
                'date_limite_paiement': helpers.format_date('%d/%m/%Y'),
            }
            ordering = ["-date_edition", "numero"]
            hidden_columns = ["idfacture", "date_debut", "date_fin", "solde", "date_limite_paiement"]

        def Get_solde_actuel(self, instance, **kwargs):
            if instance.etat == "annulation":
                return "<span class='text-red'><i class='fa fa-trash'></i> Annulée</span>"
            icone = "fa-check text-green" if instance.solde_actuel == 0 else "fa-close text-red"
            return "<i class='fa %s margin-r-5'></i>  %0.2f %s" % (icone, instance.solde_actuel, utils_preferences.Get_symbole_monnaie())

        def Get_actions_speciales(self, instance, *args, **kwargs):
            html = [
                self.Create_bouton_modifier(url=reverse("famille_factures_modifier", kwargs={"idfamille": instance.famille_id, "pk": instance.pk})),
                self.Create_bouton_imprimer(url=reverse("famille_voir_facture", kwargs={"idfamille": instance.famille_id, "idfacture": instance.pk}), title="Imprimer ou envoyer par email la facture"),
            ]
            return self.Create_boutons_actions(html)
