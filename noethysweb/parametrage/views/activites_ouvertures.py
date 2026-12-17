# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime, json
from django.views.generic import TemplateView
from django.contrib import messages
from django.http import JsonResponse
from django.urls import reverse
from django.utils.html import escape
from core.models import Vacance, JOURS_SEMAINE
from parametrage.forms.activites_ouvertures import Formulaire, Form_lot
from parametrage.views.activites import Onglet
from parametrage.utils import utils_calendrier_ouvertures


def Get_activite_autorisee(request):
    """ Activité envoyée en AJAX, si l'utilisateur est autorisé à la paramétrer """
    if not request.user.has_perm("core.activites_liste"):
        return None
    return utils_calendrier_ouvertures.Get_activite(request, request.POST.get("idactivite"))


def Reponse_interdite():
    return JsonResponse({"erreur": "Vous n'avez pas accès au calendrier de cette activité."}, status=403)


def Get_modifications(request):
    """ Renvoie les modifications en attente dans la page """
    resultats = []
    for nom in ("ouvertures_modifications", "remplissages_modifications"):
        valeur = json.loads(request.POST.get(nom) or "{}")
        if not isinstance(valeur, dict):
            raise ValueError("Format non valide")
        resultats.append(valeur)
    return resultats


def Get_calendrier_ouvertures(request=None):
    """ Renvoie les données d'un mois """
    activite = Get_activite_autorisee(request)
    if not activite:
        return Reponse_interdite()
    try:
        return JsonResponse(utils_calendrier_ouvertures.Get_mois(activite, int(request.POST.get("annee")), int(request.POST.get("mois"))))
    except (TypeError, ValueError, OverflowError):
        return JsonResponse({"erreur": "Le mois demandé n'est pas valide."}, status=400)


class Modifier(Onglet, TemplateView):
    template_name = "parametrage/activite_ouvertures.html"

    def test_func_page(self):
        return utils_calendrier_ouvertures.Get_activite(self.request, self.kwargs["idactivite"]) is not None

    def get_context_data(self, **kwargs):
        context = super(Modifier, self).get_context_data(**kwargs)
        activite = context["activite"]
        structure = utils_calendrier_ouvertures.Structure_activite(activite)
        context['box_titre'] = "Calendrier"
        context['box_introduction'] = "Cliquez ou glissez sur les cases des unités de consommation pour les ouvrir ou les fermer. Saisissez la capacité d'accueil maximale dans les cases des unités de remplissage : laissez une case vide pour ne pas limiter le nombre de places."
        context['onglet_actif'] = "calendrier"
        context['idactivite'] = activite.pk
        context['form'] = Formulaire()
        context['form_lot'] = Form_lot(structure=structure)
        context['media'] = context['form'].media + context['form_lot'].media
        context['structure'] = structure
        context['jours_semaine'] = JOURS_SEMAINE
        context['champs_jours'] = [("jours_scolaires", "Scolaire"), ("jours_vacances", "Vacances")]
        # Actions de la saisie par lot. Le libellé de la deuxième étape est vide si elle est inutile.
        context['actions_lot'] = [
            {"code": "OUVRIR", "label": "Ouvrir des unités", "icone": "fa-unlock", "description": "Et fixer le nombre de places si besoin", "etape": "Unités et places", "titre": "Quelles unités ouvrir ?"},
            {"code": "FERMER", "label": "Fermer des unités", "icone": "fa-lock", "description": "Sauf celles qui sont déjà utilisées", "etape": "Unités", "titre": "Quelles unités fermer ?"},
            {"code": "CAPACITES", "label": "Modifier les capacités", "icone": "fa-users", "description": "Changer seulement le nombre de places", "etape": "Places", "titre": "Combien de places ?"},
            {"code": "COPIER_DATE", "label": "Recopier une date", "icone": "fa-copy", "description": "Même organisation qu'une date modèle", "etape": "Date modèle", "titre": "Quelle date recopier ?"},
            {"code": "COPIER_SEMAINE", "label": "Recopier une semaine", "icone": "fa-calendar", "description": "Chaque jour reprend celui de la semaine modèle", "etape": "Semaine modèle", "titre": "Quelle semaine recopier ?"},
            {"code": "REINIT", "label": "Réinitialiser des dates", "icone": "fa-eraser", "description": "Tout fermer et supprimer les capacités", "etape": "", "titre": ""},
        ]

        # Raccourcis de période : fin de validité et prochaines vacances
        aujourdhui = datetime.date.today()
        raccourcis = []
        if activite.date_fin and activite.date_fin.year < 2999 and activite.date_fin >= aujourdhui:
            raccourcis.append({"label": "Fin de validité", "debut": None, "fin": activite.date_fin})
        for vacance in Vacance.objects.filter(date_fin__gte=aujourdhui).order_by("date_debut")[:5]:
            raccourcis.append({"label": "%s %d" % (vacance.nom, vacance.annee), "debut": vacance.date_debut, "fin": vacance.date_fin})
        context['raccourcis'] = raccourcis

        donnees = structure.Get_dict()
        donnees.update({
            "idactivite": activite.pk,
            "actions_lot": context['actions_lot'],
            "url_mois": reverse("ajax_get_calendrier_ouvertures"),
            "url_lot": reverse("ajax_traitement_lot_ouvertures"),
            "url_valider": reverse("ajax_valider_calendrier_ouvertures"),
            "url_retour": reverse("activites_calendrier", args=[activite.pk]),
        })
        context['donnees'] = donnees
        return context


def Traitement_lot_ouvertures(request):
    """ Calcule une saisie par lot : utilisé pour l'aperçu et pour l'application dans la page (rien n'est enregistré) """
    activite = Get_activite_autorisee(request)
    if not activite:
        return Reponse_interdite()

    # Validation du formulaire
    form = Form_lot(request.POST, structure=utils_calendrier_ouvertures.Structure_activite(activite))
    if not form.is_valid():
        erreurs = [escape(erreur) for liste_erreurs in form.errors.values() for erreur in liste_erreurs]
        return JsonResponse({"erreur": "<br>".join(erreurs)}, status=400)

    try:
        ouvertures, remplissages = Get_modifications(request)
    except ValueError:
        return JsonResponse({"erreur": "Les modifications transmises ne sont pas valides."}, status=400)
    return JsonResponse(utils_calendrier_ouvertures.Calcule_lot(activite, form.cleaned_data, ouvertures, remplissages))


def Valider_calendrier_ouvertures(request):
    """ Enregistre les modifications de la page """
    activite = Get_activite_autorisee(request)
    if not activite:
        return Reponse_interdite()
    try:
        ouvertures, remplissages = Get_modifications(request)
    except ValueError:
        return JsonResponse({"erreur": "Les modifications transmises ne sont pas valides."}, status=400)

    refus = utils_calendrier_ouvertures.Enregistre(activite, ouvertures, remplissages)
    messages.add_message(request, messages.SUCCESS, "Modification enregistrée")
    if refus:
        texte = "%d fermeture(s) refusée(s) car des consommations ou des événements existent : %s" % (len(refus), ", ".join(refus[:5]))
        messages.add_message(request, messages.WARNING, texte + ("..." if len(refus) > 5 else ""))
    return JsonResponse({"success": True})
