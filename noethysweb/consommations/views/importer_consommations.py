# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, logging, os, uuid
logger = logging.getLogger(__name__)
from django.conf import settings
from django.http import JsonResponse
from django.views.generic import TemplateView
from core.models import ModeleImportConso
from core.views.base import CustomView
from consommations.forms.importer_consommations import Formulaire_activite
from consommations.utils import utils_import_consommations as moteur

PERMISSION = "core.importer_consommations"
ERREUR_PERMISSION = "Vous n'avez pas la permission d'accéder à cette fonctionnalité"


def Verifier_permission(fonction):
    """ Vérifie la permission puis transforme les erreurs du moteur en réponse JSON """
    def _fonction(request, *args, **kwargs):
        if not request.user.has_perm(PERMISSION):
            return JsonResponse({"erreur": ERREUR_PERMISSION}, status=401)
        try:
            return JsonResponse(fonction(request, *args, **kwargs))
        except moteur.Erreur as err:
            return JsonResponse({"erreur": str(err)}, status=401)
    return _fonction


# ---------------------------------------- AJAX ----------------------------------------

@Verifier_permission
def Get_infos_activite(request):
    return {"activite": moteur.Get_infos_activite(moteur.Get_activite(request.POST.get("idactivite"), request))}


@Verifier_permission
def Supprimer_modele(request):
    activite = moteur.Get_activite(request.POST.get("idactivite"), request)
    ModeleImportConso.objects.filter(pk=moteur.Get_entier(request.POST.get("idmodele")), activite=activite).delete()
    return {"modeles": moteur.Get_modeles(activite)}


@Verifier_permission
def Lire_fichier(request):
    return moteur.Lire_fichier(request)


@Verifier_permission
def Get_structure(request):
    return moteur.Get_structure(request.POST.get("parametres"), request)


@Verifier_permission
def Get_correspondances(request):
    return moteur.Get_correspondances(request.POST.get("parametres"), request)


@Verifier_permission
def Get_individus(request):
    return moteur.Get_individus(request.POST.get("parametres"), request)


@Verifier_permission
def Rechercher(request):
    activite = moteur.Get_activite(request.POST.get("idactivite"), request)
    return {"resultats": moteur.Rechercher_inscrits(activite, request.POST.get("texte", ""))}


@Verifier_permission
def Simuler(request):
    return moteur.Simulation(request.POST.get("parametres"), request).Get_resultats()


@Verifier_permission
def Appliquer(request):
    return moteur.Appliquer_paquet(request.POST.get("parametres"), request.POST.get("individus"), premier=request.POST.get("premier") == "true",
                                   dernier=request.POST.get("dernier") == "true", request=request)


@Verifier_permission
def Annuler(request):
    return moteur.Annuler_paquet(request)


@Verifier_permission
def Exporter_excel(request):
    """ Export du compte rendu au format Excel """
    try:
        compte_rendu = json.loads(request.POST.get("compte_rendu", "{}"))
        lignes = [[str(valeur or "")[:300] for valeur in ligne[:5]] for ligne in compte_rendu.get("lignes", [])]
        titre = str(compte_rendu.get("titre", moteur.LIBELLE_FONCTION))[:250]
    except (ValueError, AttributeError, TypeError):
        raise moteur.Erreur("Le compte rendu n'est pas valide")

    rep_temp = os.path.join("temp", str(uuid.uuid4()))
    rep_destination = os.path.join(settings.MEDIA_ROOT, rep_temp)
    os.makedirs(rep_destination, exist_ok=True)
    nom_fichier = "import_consommations.xlsx"

    import xlsxwriter
    classeur = xlsxwriter.Workbook(os.path.join(rep_destination, nom_fichier))
    feuille = classeur.add_worksheet("Compte rendu")
    format_titre = classeur.add_format({"bold": True, "font_size": 14})
    format_entete = classeur.add_format({"bold": True, "bg_color": "#efefef", "border": 1})
    format_cellule = classeur.add_format({"border": 1})
    feuille.write_string(0, 0, titre, format_titre)
    for colonne, (entete, largeur) in enumerate([("Individu", 34), ("Date", 14), ("Unité", 24), ("Résultat", 48), ("Détail", 24)]):
        feuille.write_string(2, colonne, entete, format_entete)
        feuille.set_column(colonne, colonne, largeur)
    for index, ligne in enumerate(lignes):
        for colonne, valeur in enumerate(ligne):
            feuille.write_string(3 + index, colonne, valeur, format_cellule)
    feuille.autofilter(2, 0, 2 + len(lignes), 4)
    classeur.close()
    return {"nom_fichier": os.path.join(settings.MEDIA_URL, rep_temp, nom_fichier)}


# ---------------------------------------- Vue ----------------------------------------

class View(CustomView, TemplateView):
    menu_code = "importer_consommations"
    template_name = "consommations/importer_consommations.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context["page_titre"] = moteur.LIBELLE_FONCTION
        context["form_activite"] = Formulaire_activite(request=self.request)
        context["config"] = {
            "taille_paquet": moteur.TAILLE_PAQUET, "contenus": moteur.CONTENUS,
            "actions_absente": moteur.ACTIONS_ABSENTE, "actions_reservation": moteur.ACTIONS_RESERVATION,
        }
        context["lot_precedent"] = bool(moteur.Get_lot(self.request))
        return context
