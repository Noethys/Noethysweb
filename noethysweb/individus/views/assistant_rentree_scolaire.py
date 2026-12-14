# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, logging, os, uuid
logger = logging.getLogger(__name__)
from django.conf import settings
from django import forms
from django.http import JsonResponse
from django.views.generic import TemplateView
from core.views.base import CustomView
from core.models import Ecole, Activite
from core.widgets import DatePickerWidget
from django.urls import reverse
from core.utils import utils_parametres
from individus.utils import utils_assistant_rentree_scolaire as moteur
from individus.utils import utils_inscriptions_scolaires

PERMISSION = "core.assistant_rentree_scolaire"
ERREUR_PERMISSION = "Vous n'avez pas la permission d'accéder à cette fonctionnalité"


def Verifier_permission(fonction):
    """ Vérifie la permission puis transforme les erreurs du moteur en réponse JSON """
    def _fonction(request, *args, **kwargs):
        if not request.user.has_perm(PERMISSION):
            return JsonResponse({"erreur": ERREUR_PERMISSION}, status=401)
        try:
            return fonction(request, *args, **kwargs)
        except moteur.Erreur as err:
            return JsonResponse({"erreur": str(err)}, status=401)
    return _fonction


# ---------------------------------------- AJAX ----------------------------------------

@Verifier_permission
def Get_ecole(request):
    return JsonResponse(moteur.Get_infos_ecole(request.POST.get("idecole")))


@Verifier_permission
def Get_classes(request):
    return JsonResponse(moteur.Get_classes(request.POST.get("parametres")))


@Verifier_permission
def Get_eleves(request):
    return JsonResponse(moteur.Get_eleves(request.POST.get("parametres")))


@Verifier_permission
def Rechercher_nouveaux(request):
    return JsonResponse(moteur.Rechercher_nouveaux(request.POST.get("parametres"), request))


@Verifier_permission
def Get_villes(request):
    return JsonResponse({"villes": moteur.Get_villes()})


@Verifier_permission
def Enregistrer(request):
    resultat = moteur.Enregistrer(request.POST.get("parametres"), request)
    logger.debug("Assistant de rentrée scolaire : %d étapes de scolarité créées." % resultat["nbre"])
    return JsonResponse(resultat)


@Verifier_permission
def Annuler(request):
    return JsonResponse(moteur.Annuler(request))


@Verifier_permission
def Exporter_excel(request):
    """ Export du compte rendu au format Excel """
    try:
        compte_rendu = json.loads(request.POST.get("compte_rendu", "{}"))
        lignes = compte_rendu.get("lignes", [])
    except (ValueError, AttributeError):
        return JsonResponse({"erreur": "Le compte rendu n'est pas valide"}, status=401)

    rep_temp = os.path.join("temp", str(uuid.uuid4()))
    rep_destination = os.path.join(settings.MEDIA_ROOT, rep_temp)
    os.makedirs(rep_destination, exist_ok=True)
    nom_fichier = "rentree_scolaire.xlsx"

    import xlsxwriter
    classeur = xlsxwriter.Workbook(os.path.join(rep_destination, nom_fichier))
    feuille = classeur.add_worksheet("Rentrée scolaire")
    format_titre = classeur.add_format({"bold": True, "font_size": 14})
    format_entete = classeur.add_format({"bold": True, "bg_color": "#efefef", "border": 1})
    format_cellule = classeur.add_format({"border": 1})
    feuille.write(0, 0, "Rentrée scolaire %s : %s" % (str(compte_rendu.get("annee", ""))[:50], str(compte_rendu.get("ecole", ""))[:200]), format_titre)
    for colonne, (titre, largeur) in enumerate((("Élève", 34), ("Classe", 24), ("Niveau", 14), ("Origine", 16))):
        feuille.write(2, colonne, titre, format_entete)
        feuille.set_column(colonne, colonne, largeur)
    for index, ligne in enumerate(lignes):
        for colonne, cle in enumerate(("nom", "classe", "niveau", "origine")):
            feuille.write_string(3 + index, colonne, str(ligne.get(cle, ""))[:300], format_cellule)
    feuille.autofilter(2, 0, 2 + len(lignes), 3)
    classeur.close()
    return JsonResponse({"nom_fichier": os.path.join(settings.MEDIA_URL, rep_temp, nom_fichier)})


# ---------------------------------------- Vue ----------------------------------------

class Formulaire_dates(forms.Form):
    """ Champs de date de la nouvelle année (sélecteurs de dates habituels de Noethysweb) """
    date_debut = forms.DateField(label="Date de début", required=False, widget=DatePickerWidget(attrs={"afficher_fleches": False, "class": "form-control"}))
    date_fin = forms.DateField(label="Date de fin", required=False, widget=DatePickerWidget(attrs={"afficher_fleches": False, "class": "form-control"}))


class View(CustomView, TemplateView):
    menu_code = "assistant_rentree_scolaire"

    def Get_config_editions(self):
        """ Éditions proposées à la fin de l'assistant (celles de la page Inscriptions scolaires) """
        if not self.request.user.has_perm(utils_inscriptions_scolaires.PERMISSION):
            return None
        memo = utils_parametres.Get(nom="liste_classe", categorie="inscriptions_scolaires", utilisateur=self.request.user, valeur="")
        try:
            memo = json.loads(memo) if memo else {}
        except ValueError:
            memo = {}
        colonnes = utils_inscriptions_scolaires.Get_colonnes_autorisees(self.request)
        codes = [colonne["code"] for colonne in colonnes]
        cochees = [code for code in (memo.get("colonnes") or []) if code in codes] if isinstance(memo, dict) else []
        return {
            "colonnes": colonnes, "cochees": cochees or utils_inscriptions_scolaires.COLONNES_DEFAUT,
            "url_liste_classe": reverse("ajax_inscriptions_scolaires_liste_classe"),
            "url_trombinoscope": reverse("ajax_inscriptions_scolaires_trombinoscope"),
            "url_liste": reverse("inscriptions_scolaires_liste"),
        }
    template_name = "individus/assistant_rentree_scolaire.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context["page_titre"] = moteur.LIBELLE_FONCTION
        context["form"] = Formulaire_dates()
        context["ecoles"] = Ecole.objects.all().order_by("nom")
        activites = Activite.objects.filter(structure__in=self.request.user.structures.all()).order_by("-date_fin", "nom")
        context["activites"] = [(activite.pk, activite.nom, activite.Is_active()) for activite in activites]
        context["config"] = {"niveaux": moteur.Get_niveaux(), "editions": self.Get_config_editions()}
        lot = self.request.session.get(moteur.CLE_SESSION)
        context["lot_precedent"] = bool(lot and (lot.get("scolarites") or lot.get("classes")))
        return context
