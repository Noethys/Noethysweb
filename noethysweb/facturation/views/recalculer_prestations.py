# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, logging, os, time, uuid
logger = logging.getLogger(__name__)
from django.conf import settings
from django.db import connection
from django.db.models import Sum, Count, Q
from django.http import JsonResponse
from django.views.generic import TemplateView
from core.views.base import CustomView
from core.utils import utils_dates, utils_preferences
from core.models import Prestation, Tarif, Individu, Famille, Ventilation
from facturation.forms.recalculer_prestations import Formulaire
from facturation.utils import utils_recalculer_prestations

NBRE_MAX_FAMILLES = 50   # Nombre maximal de familles transmises par requête
DUREE_MAX = 5            # Durée au-delà de laquelle une requête rend la main (en secondes)


def Get_parametres(request):
    """ Renvoie (activite, date_debut, date_fin), ou None si le formulaire est incomplet """
    form = Formulaire(request.POST, request=request)
    if not form.is_valid():
        return None
    date_debut, date_fin = [utils_dates.ConvertDateENGtoDate(date) for date in form.cleaned_data["periode"].split(";")]
    return form.cleaned_data["activite"], date_debut, date_fin


def Get_resume(request):
    """ Etape 1 : résumé de ce qui sera recalculé, et liste des individus par famille """
    parametres = Get_parametres(request)
    if not parametres:
        return JsonResponse({"incomplet": "Sélectionnez une période et une activité."})
    activite, date_debut, date_fin = parametres
    consommations = utils_recalculer_prestations.Get_consommations(activite, date_debut, date_fin)
    familles = {}
    for idfamille, idindividu in consommations.order_by("inscription__famille__nom", "individu__nom", "individu__prenom").values_list("inscription__famille_id", "individu_id"):
        individus = familles.setdefault(idfamille, [])
        if idindividu not in individus:
            individus.append(idindividu)
    prestations = Prestation.objects.filter(activite=activite, date__gte=date_debut, date__lte=date_fin, categorie="consommation", individu__isnull=False)
    totaux = prestations.aggregate(nbre=Count("pk"), total=Sum("montant"), facturees=Count("pk", filter=Q(facture__isnull=False)), total_facturees=Sum("montant", filter=Q(facture__isnull=False)))
    return JsonResponse({
        "familles": [[idfamille, individus] for idfamille, individus in familles.items()],
        "nbre_individus": sum([len(individus) for individus in familles.values()]),
        "nbre": totaux["nbre"], "total": float(totaux["total"] or 0),
        "facturees": totaux["facturees"], "total_facturees": float(totaux["total_facturees"] or 0),
        "sans_prestation": consommations.filter(prestation__isnull=True, etat__in=("reservation", "present", "apayer")).count(),
        "reglees": Ventilation.objects.filter(prestation__in=prestations.filter(facture__isnull=True)).values("prestation").distinct().count(),
        "fratries": Tarif.objects.filter(activite=activite, methode__contains="nbre_ind").exists(),
    })


def Traiter_familles(request, simulation=True):
    """ Traite les premières familles de la liste transmise. La page renvoie ensuite les familles restantes,
        ce qui évite l'expiration de la requête et permet d'afficher la progression. """
    parametres = Get_parametres(request)
    if not parametres:
        return JsonResponse({"erreur": "Sélectionnez une période et une activité"}, status=400)
    activite, date_debut, date_fin = parametres
    try:
        selection = [(int(idfamille), [int(idindividu) for idindividu in individus]) for idfamille, individus in json.loads(request.POST.get("familles") or "[]")][:NBRE_MAX_FAMILLES]
    except (ValueError, TypeError):
        selection = []
    if not selection:
        return JsonResponse({"erreur": "Cochez au moins un individu dans la liste"}, status=400)
    if simulation and not connection.features.supports_transactions:
        return JsonResponse({"erreur": "La base de données ne gère pas les transactions : la simulation est impossible"}, status=400)

    # Uniquement les individus qui ont des consommations sur la période
    valides = set(utils_recalculer_prestations.Get_consommations(activite, date_debut, date_fin).filter(inscription__famille__in=[idfamille for idfamille, individus in selection])
                  .values_list("inscription__famille_id", "individu_id"))
    noms = {individu.pk: individu.Get_nom() for individu in Individu.objects.filter(pk__in={idindividu for idfamille, individus in selection for idindividu in individus})}
    noms_familles = dict(Famille.objects.filter(pk__in=[idfamille for idfamille, individus in selection]).values_list("pk", "nom"))

    debut, nbre_familles, lignes = time.time(), 0, []
    for idfamille, individus in selection:
        individus = [idindividu for idindividu in individus if (idfamille, idindividu) in valides]
        resultats, erreurs = utils_recalculer_prestations.Traiter_famille(request, activite, idfamille, individus, date_debut, date_fin, simulation)
        # Un frère ou une soeur non coché peut aussi être modifié par un tarif selon la fratrie
        for idindividu in individus + [idindividu for idindividu, ligne in resultats.items() if idindividu not in individus and ligne["detail"]]:
            ligne = resultats.get(idindividu, {"nbre": 0, "nbre_facturees": 0, "actuel": 0, "ecart": 0, "regle": 0, "detail": []})
            if idindividu not in noms:
                noms[idindividu] = Individu.objects.get(pk=idindividu).Get_nom()
            lignes.append(dict(ligne, idfamille=idfamille, idindividu=idindividu, nom=noms.get(idindividu, ""), famille=noms_familles.get(idfamille) or "", erreur=erreurs.get(idindividu)))
        nbre_familles += 1
        if time.time() - debut > DUREE_MAX:
            break
    return JsonResponse({"nbre_familles": nbre_familles, "lignes": lignes})


def Simuler(request):
    """ Etape 2 : calcul à blanc, rien n'est enregistré """
    return Traiter_familles(request, simulation=True)


def Recalculer(request):
    """ Etape 3 : recalcul des individus cochés """
    return Traiter_familles(request, simulation=False)


def Exporter_excel(request):
    """ Export du bilan au format Excel : une feuille par individu et une feuille par prestation """
    # Transmis comme un fichier car il peut dépasser la taille maximale des données de formulaire (DATA_UPLOAD_MAX_MEMORY_SIZE)
    try:
        bilan = json.loads(request.FILES["bilan"].read())
        individus = [{
            "nom": str(ligne["nom"]), "famille": str(ligne["famille"]), "nbre": len(ligne["detail"]), "actuel": float(ligne["actuel"]), "apres": float(ligne["actuel"]) + float(ligne["ecart"]),
            "ecart": float(ligne["ecart"]), "regle": float(ligne["regle"]), "erreur": str(ligne["erreur"] or ""), "detail": ligne["detail"],
        } for ligne in bilan["lignes"]]
        prestations = [{
            "nom": individu["nom"], "famille": individu["famille"], "date": utils_dates.ConvertDateFRtoDate(detail["date"]),
            "ancien_label": str(detail["ancien_label"] or ""), "label": str(detail["label"] or ""),
            "ancien_montant": None if detail["ancien_montant"] is None else float(detail["ancien_montant"]), "montant": None if detail["montant"] is None else float(detail["montant"]),
            "ecart": float(detail["montant"] or 0) - float(detail["ancien_montant"] or 0),
        } for individu in individus for detail in individu["detail"]]
        titre = "Recalcul des prestations : %s - %s" % (str(bilan["activite"])[:200], str(bilan["periode"])[:50])
    except (ValueError, TypeError, KeyError):
        return JsonResponse({"erreur": "Le bilan n'est pas valide"}, status=400)

    rep_temp = os.path.join("temp", str(uuid.uuid4()))
    rep_destination = os.path.join(settings.MEDIA_ROOT, rep_temp)
    os.makedirs(rep_destination, exist_ok=True)
    nom_fichier = "recalcul_prestations.xlsx"

    import xlsxwriter
    classeur = xlsxwriter.Workbook(os.path.join(rep_destination, nom_fichier))
    format_titre = classeur.add_format({"bold": True, "font_size": 14})
    format_entete = classeur.add_format({"bold": True, "bg_color": "#efefef", "border": 1})
    formats = {
        "texte": classeur.add_format({"border": 1}), "nombre": classeur.add_format({"border": 1}), "date": classeur.add_format({"border": 1, "num_format": "dd/mm/yyyy"}),
        "montant": classeur.add_format({"border": 1, "num_format": '#,##0.00 "%s"' % utils_preferences.Get_symbole_monnaie()}),
    }

    def Ajouter_feuille(nom, colonnes, lignes):
        feuille = classeur.add_worksheet(nom)
        feuille.write_string(0, 0, titre, format_titre)
        for colonne, (label, cle, genre, largeur) in enumerate(colonnes):
            feuille.write_string(2, colonne, label, format_entete)
            feuille.set_column(colonne, colonne, largeur)
        for index, ligne in enumerate(lignes, 3):
            for colonne, (label, cle, genre, largeur) in enumerate(colonnes):
                valeur = ligne[cle]
                if valeur in (None, ""):
                    feuille.write_blank(index, colonne, None, formats[genre])
                elif genre == "texte":
                    feuille.write_string(index, colonne, valeur, formats[genre])
                elif genre == "date":
                    feuille.write_datetime(index, colonne, valeur, formats[genre])
                else:
                    feuille.write_number(index, colonne, round(valeur, 2), formats[genre])
        feuille.freeze_panes(3, 0)
        if lignes:
            feuille.autofilter(2, 0, 2 + len(lignes), len(colonnes) - 1)

    Ajouter_feuille("Individus", (
        ("Individu", "nom", "texte", 30), ("Famille", "famille", "texte", 34), ("Prestations mises à jour", "nbre", "nombre", 25), ("Ancien montant", "actuel", "montant", 17),
        ("Nouveau montant", "apres", "montant", 18), ("Écart", "ecart", "montant", 12), ("Règlements à ventiler", "regle", "montant", 22), ("Erreur", "erreur", "texte", 40)), individus)
    Ajouter_feuille("Prestations", (
        ("Date", "date", "date", 12), ("Individu", "nom", "texte", 30), ("Famille", "famille", "texte", 34), ("Ancienne prestation", "ancien_label", "texte", 34), ("Ancien montant", "ancien_montant", "montant", 17),
        ("Nouvelle prestation", "label", "texte", 34), ("Nouveau montant", "montant", "montant", 18), ("Écart", "ecart", "montant", 12)), prestations)
    classeur.close()
    return JsonResponse({"nom_fichier": os.path.join(settings.MEDIA_URL, rep_temp, nom_fichier)})


class View(CustomView, TemplateView):
    menu_code = "recalculer_prestations"
    template_name = "facturation/recalculer_prestations.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context['page_titre'] = "Recalculer des prestations"
        context['form'] = Formulaire(request=self.request)
        context['config'] = {"monnaie": utils_preferences.Get_symbole_monnaie(), "nbre_max_familles": NBRE_MAX_FAMILLES}
        return context
