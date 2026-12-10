# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging, json, datetime
logger = logging.getLogger(__name__)
from django.urls import reverse_lazy
from django.views.generic import TemplateView
from django.shortcuts import redirect
from django.utils.translation import gettext as _
from django.http import HttpResponseRedirect, JsonResponse, Http404
from django.contrib import messages
from core.models import Individu, Inscription, PortailPeriode, Vacance, Ferie, Activite, JOURS_COMPLETS_SEMAINE, AdresseMail, ModeleEmail, Mail, Destinataire, Rattachement, Unite, Consommation
from core.utils import utils_portail, utils_dates, utils_texte
from outils.utils import utils_email
from consommations.views.grille import Get_periode, Get_generic_data, Save_grille, Preparer_dict_donnees_reservations, GrilleObsolete, MESSAGE_GRILLE_OBSOLETE
from django.db import IntegrityError
from consommations.forms.grille_forfaits import Formulaire as form_forfaits
from portail.forms.appliquer_semaine_type import Formulaire as form_appliquer_semaine_type
from portail.templatetags.planning import is_ajout_allowed
from portail.utils import utils_approbations
from portail.utils import utils_securite_grille
from portail.views.base import CustomView
from portail.views.reservations import Is_blocage_impayes
from reglements.utils import utils_ventilation
from consommations.utils import utils_reservations_a_payer


class View(CustomView, TemplateView):
    menu_code = "portail_reservations"
    template_name = "portail/planning.html"

    def dispatch(self, request, *args, **kwargs):
        """ Vérifie si des approbations sont requises """
        if not request.user.is_authenticated:
            logger.debug("dispatch : Utilisateur non authentifié. Retour à la page de connexion.")
            return redirect("portail_connexion")
        if request.user.categorie != "famille":
            return super(View, self).dispatch(request, *args, **kwargs)
        activite = Activite.objects.prefetch_related("types_consentements").filter(pk=kwargs["idactivite"]).first()
        if not activite:
            raise Http404
        # Validation à réception du règlement : traitement des réservations dont l'échéance est dépassée (si la tâche de nuit n'est pas encore passée)
        if Consommation.objects.filter(inscription__famille=request.user.famille, activite=activite, etat="apayer").exists():
            try:
                utils_reservations_a_payer.Expirer(idfamilles=[request.user.famille.pk])
            except Exception as err:
                logger.exception("Réservations à payer : erreur pendant l'expiration au chargement du planning : %s" % err)
        approbations_requises = utils_approbations.Get_approbations_requises(famille=request.user.famille, activites=[activite,], idindividu=kwargs["idindividu"])
        if approbations_requises["nbre_total"] > 0:
            messages.add_message(request, messages.ERROR, "L'accès à ces réservations nécessite au moins une approbation. Veuillez valider les approbations en attente.")
            return redirect("portail_renseignements")
        return super(View, self).dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """ Sauvegarde de la grille """
        # Contrôle des données envoyées par le navigateur et recalcul de la facturation côté serveur
        donnees = utils_securite_grille.Securiser_donnees_save(request, json.loads(self.request.POST.get("donnees", "{}")), self.Get_data_planning())
        try:
            resultat = Save_grille(request=request, donnees=donnees, proteger_conso_fantomes=True)
        except (GrilleObsolete, IntegrityError):
            messages.add_message(request, messages.ERROR, "Le planning a été modifié entre-temps. Veuillez recommencer votre saisie.")
            return HttpResponseRedirect(reverse_lazy("portail_planning", kwargs=self.kwargs))

        # Ventilation auto si besoin
        if utils_portail.Get_parametre(code="reservations_ventilation_auto") and utils_ventilation.GetAnomaliesVentilation(idfamille=self.request.user.famille.pk):
            utils_ventilation.Ventilation_auto(IDfamille=self.request.user.famille.pk)

        # Validation à réception du règlement : confirmation immédiate des réservations déjà réglées ou gratuites
        activite = Activite.objects.filter(pk=donnees["activite"], validation_type="PAIEMENT").first() if donnees["activite"] else None
        if activite:
            utils_reservations_a_payer.Confirmer(idfamilles=[self.request.user.famille.pk])
            infos = utils_reservations_a_payer.Get_infos_famille(famille=self.request.user.famille, activite=activite)
            if infos and infos["echeance"]:
                messages.add_message(request, messages.WARNING, _("Vos réservations sont enregistrées. Elles seront confirmées dès réception de votre règlement (%(montant)s), à effectuer avant le %(date)s inclus.") % {
                    "montant": utils_texte.Formate_montant(infos["montant"]), "date": utils_dates.DateComplete(infos["echeance"])})

        # Envoi d'un mail de confirmation des modifications
        idadresse_exp = utils_portail.Get_parametre(code="reservations_adresse_exp")
        if idadresse_exp:
            self.Envoi_mail_confirmation(request=request, resultat=resultat, idadresse_exp=idadresse_exp)

        # Annulations hors délai d'annulation sans frais : réservations conservées en absence injustifiée
        if donnees.get("annulations_tardives"):
            textes = self.Get_textes_mises_en_attente([{"date": date, "unite": idunite} for date, idunite in donnees["annulations_tardives"]])
            messages.add_message(request, messages.WARNING, _("Annulation hors délai : les réservations suivantes ont été enregistrées en absence injustifiée : %(liste)s.") % {"liste": ", ".join(textes)}, fail_silently=True)

        # Si des réservations ont été refusées car elles dépassent une limitation de catégorie d'événements
        if donnees.get("limitations_depassees"):
            request.session["reservations_limitations_depassees"] = donnees["limitations_depassees"]
            return HttpResponseRedirect(reverse_lazy("portail_planning", kwargs=self.kwargs))

        # Si des réservations ont été placées sur liste d'attente (séance devenue complète), on réaffiche le planning avec un avertissement
        if donnees.get("mises_en_attente"):
            request.session["reservations_mises_en_attente"] = self.Get_textes_mises_en_attente(donnees["mises_en_attente"])
            return HttpResponseRedirect(reverse_lazy("portail_planning", kwargs=self.kwargs))

        return HttpResponseRedirect(reverse_lazy("portail_reservations"))

    def Get_textes_mises_en_attente(self, mises_en_attente=[]):
        """ Renvoie une ligne de texte par réservation placée sur liste d'attente. Ex : mercredi 18 novembre 2026 (Journée) """
        dict_unites = {unite.pk: unite.nom for unite in Unite.objects.filter(pk__in=[item["unite"] for item in mises_en_attente])}
        return ["%s (%s)" % (utils_dates.DateComplete(datetime.date.fromisoformat(item["date"])), dict_unites.get(item["unite"], "")) for item in sorted(mises_en_attente, key=lambda item: item["date"])]

    def test_func(self):
        """ Vérifie que l'utilisateur peut se connecter à cette page """
        if not super(View, self).test_func():
            return False
        famille = self.request.user.famille
        if not self.Get_inscriptions_autorisees().exists():
            logger.debug("test_func False : Pas d'inscription valide avec réservations autorisées.")
            return False
        if not Rattachement.objects.filter(famille=famille, individu_id=self.kwargs.get('idindividu'), individu__deces=False).exists() \
                or famille.individus_masques.filter(pk=self.kwargs.get('idindividu')).exists():
            logger.debug("test_func False : individu non rattaché, masqué ou décédé.")
            return False
        if not self.request.user.famille.internet_reservations:
            logger.debug("test_func False : la case internet_reservations est décochée sur cette fiche famille.")
            return False
        periode = PortailPeriode.objects.select_related("activite").prefetch_related("categories").filter(pk=self.kwargs.get('idperiode'), activite_id=self.kwargs["idactivite"]).first()
        if not periode or not periode.Is_active_today():
            logger.debug("test_func False : Pas de période active disponible pour cette activité.")
            return False
        if not periode.Is_famille_authorized(famille=self.request.user.famille):
            logger.debug("test_func False : Famille non autorisée.")
            return False
        if Is_blocage_impayes(famille=famille, parametres_portail=utils_portail.Get_dict_parametres()):
            logger.debug("test_func False : réservations bloquées pour cause d'impayés.")
            return False
        return True

    def Get_inscriptions_autorisees(self):
        """ Inscriptions de l'individu pour lesquelles la famille a le droit de réserver (mêmes conditions que la page Réservations) """
        return Inscription.objects.filter(famille=self.request.user.famille, individu_id=self.kwargs.get('idindividu'), activite_id=self.kwargs["idactivite"],
                                          statut="ok", internet_reservations=True)

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context['page_titre'] = _("Planning")
        context['form_appliquer_semaine_type'] = form_appliquer_semaine_type
        context['jours_complets_semaine'] = JOURS_COMPLETS_SEMAINE
        context['data'] = self.Get_data_planning()
        context['reservations_mises_en_attente'] = self.request.session.pop("reservations_mises_en_attente", None)
        context['reservations_limitations_depassees'] = self.request.session.pop("reservations_limitations_depassees", None)
        if Consommation.objects.filter(inscription__famille=self.request.user.famille, activite=context['data']["selection_activite"], etat="apayer").exists():
            context['reservations_a_payer'] = utils_reservations_a_payer.Get_infos_famille(famille=self.request.user.famille, activite=context['data']["selection_activite"])
        if context['data']["tarifs_credits_exists"]:
            context['form_forfaits'] = form_forfaits(inscriptions=context['data']["liste_inscriptions"], is_portail=True)
        return context

    def Get_data_planning(self):
        data = {"mode": "portail", "idfamille": self.request.user.famille.pk, "consommations": {}, "prestations": {}, "memos": {}, "options": {"afficher_quantites": False}}
        data["dict_suppressions"] = {"consommations": [], "prestations": [], "memos": []}

        # Importation de l'individu
        individu = Individu.objects.get(pk=self.kwargs.get('idindividu'))
        data['individu'] = individu

        # Importation de la période
        periode_reservation = PortailPeriode.objects.select_related("activite").prefetch_related("unites").get(pk=self.kwargs.get('idperiode'))
        data['periode_reservation'] = periode_reservation

        # Dates de la période
        afficher_dates_passees = int(periode_reservation.activite.portail_afficher_dates_passees)
        if afficher_dates_passees == 9999:
            data["date_min"] = periode_reservation.date_debut
        else:
            data["date_min"] = max([periode_reservation.date_debut, datetime.date.today() - datetime.timedelta(days=afficher_dates_passees)])
        data["date_max"] = periode_reservation.date_fin
        data["selection_activite"] = periode_reservation.activite
        data["liste_vacances"] = Vacance.objects.filter(date_fin__gte=data["date_min"], date_debut__lte=data["date_max"]).order_by("date_debut")
        data["liste_feries"] = Ferie.objects.all()

        # Création des périodes à afficher
        data["periode"] = {'mode': 'dates', 'selections': {}, 'periodes': ['%s;%s' % (data["date_min"], data["date_max"])]}

        if periode_reservation.type_date == "VACANCES":
            data["periode"]["periodes"] = []
            for vacance in data["liste_vacances"]:
                vac_date_debut = vacance.date_debut if vacance.date_debut > data["date_min"] else data["date_min"]
                vac_date_fin = vacance.date_fin if vacance.date_fin < data["date_max"] else data["date_max"]
                data["periode"]["periodes"].append("%s;%s" % (vac_date_debut, vac_date_fin))

        if periode_reservation.type_date == "SCOLAIRES":
            data["periode"]["periodes"] = []
            dates_scolaires = [[data["date_min"], None]]
            for vacance in data["liste_vacances"]:
                dates_scolaires[-1][1] = vacance.date_debut - datetime.timedelta(days=1)
                if dates_scolaires[-1][1] < dates_scolaires[-1][0]:
                    dates_scolaires[-1][0] = vacance.date_fin + datetime.timedelta(days=1)
                else:
                    dates_scolaires.append([vacance.date_fin + datetime.timedelta(days=1), None])
                if dates_scolaires[-1][0] > data["date_max"]:
                    dates_scolaires.pop(-1)
                else:
                    dates_scolaires[-1][1] = data["date_max"]
            if dates_scolaires and not dates_scolaires[-1][1]:
                dates_scolaires[-1][1] = data["date_max"]
            data["periode"]["periodes"] = ["%s;%s" % (periode[0], periode[1]) for periode in dates_scolaires]

        # Créatio de la condition des périodes
        data = Get_periode(data)

        # Importation de toutes les inscriptions de l'individu
        data['liste_inscriptions'] = []
        for inscription in self.Get_inscriptions_autorisees().select_related('individu', 'activite', 'groupe', 'famille', 'categorie_tarif'):
            if inscription.Is_inscription_in_periode(data["date_min"], data["date_max"]):
                data['liste_inscriptions'].append(inscription)

        # Incorpore les données génériques
        data.update(Get_generic_data(data))

        # Liste des dates modifiables
        data["dates_modifiables"] = [date for date in data["liste_dates"] if is_ajout_allowed(date, data)]
        if data["dates_modifiables"]:
            data["date_modifiable_min"] = min(data["dates_modifiables"]) if data["dates_modifiables"] else None
            data["date_modifiable_max"] = max(data["dates_modifiables"]) if data["dates_modifiables"] else None

        # Liste des jours de la semaine modifiables
        jours = {date.weekday(): True for date in data["dates_modifiables"]}
        data["jours_semaine_modifiables"] = list(jours.keys())

        # Filtre des unités à afficher
        if periode_reservation.unites.all():
            liste_unites_temp = [unite for unite in data["liste_unites_visibles"] if unite in periode_reservation.unites.all()]
            data["liste_unites_visibles"] = liste_unites_temp

        return data

    def Envoi_mail_confirmation(self, request=None, resultat=None, idadresse_exp=None):
        """ Envoi d'un mail de confirmation des modifications """
        # Importation des données
        liste_historique = resultat["liste_historique"]
        detail_evenements = resultat["detail_evenements"]
        periode = PortailPeriode.objects.select_related("activite").prefetch_related("categories").get(pk=self.kwargs.get('idperiode'))
        individu = Individu.objects.get(pk=self.kwargs.get('idindividu'))

        # Création du texte des modifications
        dict_historique = {"ajouts": [], "suppressions": []}
        for idx, historique in enumerate(liste_historique):
            label_ajout = historique["detail"]
            if idx in detail_evenements and detail_evenements[idx]:
                label_ajout += " : %s" % detail_evenements[idx]
            if historique["titre"] == "Ajout d'une consommation": dict_historique["ajouts"].append(label_ajout)
            if historique["titre"] == "Suppression d'une consommation": dict_historique["suppressions"].append(historique["detail"])

        items_identiques = list(set(dict_historique["ajouts"]).intersection(dict_historique["suppressions"]))
        for item in items_identiques:
            dict_historique["ajouts"].remove(item)
            dict_historique["suppressions"].remove(item)

        texte_detail = ""
        for type_action in ("ajouts", "suppressions"):
            if dict_historique[type_action]:
                if type_action == "suppressions" and dict_historique["ajouts"]: texte_detail += "<br>"
                texte_detail += "<b>%s de consommations :</b><br>" % type_action.capitalize()
                texte_detail += "".join([" - %s<br>" % detail for detail in dict_historique[type_action]])

        if not texte_detail:
            return False

        # Recherche de l'adresse d'expédition du mail
        adresse_exp = None
        if idadresse_exp:
            adresse_exp = AdresseMail.objects.get(pk=idadresse_exp, actif=True)
        if not adresse_exp:
            logger.error("Aucune adresse d'expédition paramétrée pour l'envoi d'un mail de confirmation des réservations.")
            return

        # Création du mail
        logger.debug("Création du mail de confirmation des modifications...")
        modele_email = ModeleEmail.objects.filter(categorie="portail_confirmation_reservations", defaut=True).first()
        if not modele_email:
            logger.error("Erreur : Aucune modèle d'email de catégorie 'portail_confirmation_reservations' n'a été paramétré !")
            return

        mail = Mail.objects.create(
            categorie="portail_confirmation_reservations",
            objet=modele_email.objet if modele_email else "",
            html=modele_email.html if modele_email else "",
            adresse_exp=adresse_exp,
            selection="NON_ENVOYE",
            utilisateur=request.user if request else None,
        )

        # Fusion des valeurs
        valeurs_fusion = {"{DETAIL_MODIFICATIONS}": texte_detail, "{ACTIVITE_NOM}": periode.activite.nom, "{PERIODE_NOM}": periode.nom,
                          "{INDIVIDU_NOM}": individu.nom, "{INDIVIDU_PRENOM}": individu.prenom, "{INDIVIDU_NOM_COMPLET}": individu.Get_nom()}

        # Création du destinataire
        destinataire = Destinataire.objects.create(categorie="famille", famille=self.request.user.famille, adresse=self.request.user.famille.mail, valeurs=json.dumps(valeurs_fusion))
        mail.destinataires.add(destinataire)

        # Envoi du mail
        logger.debug("Envoi du mail de confirmation des modifications de réservations.")
        utils_email.Envoyer_model_mail(idmail=mail.pk, request=request)


def imprimer_reservations(request):
    """ Génère le PDF de la liste des réservations affichées dans le planning du portail famille """
    liste_conso = json.loads(request.POST.get("consommations", "[]"))
    dict_prestations = json.loads(request.POST.get("prestations", "{}"))

    # Sécurité : ne conserve que les consommations des individus rattachés à la famille connectée
    liste_idindividus_famille = list(Rattachement.objects.filter(famille=request.user.famille).values_list("individu_id", flat=True))
    liste_conso = [conso for conso in liste_conso if conso.get("individu") in liste_idindividus_famille]

    if not liste_conso:
        return JsonResponse({"erreur": "Aucune réservation à imprimer."}, status=400)

    # Préparation des données et création du PDF
    dict_donnees = Preparer_dict_donnees_reservations(liste_conso=liste_conso, dict_prestations=dict_prestations)
    from consommations.utils import utils_impression_reservations
    impression = utils_impression_reservations.Impression(titre="Réservations", dict_donnees=dict_donnees, dict_options={"afficher_prestations": False})

    return JsonResponse({"nom_fichier": impression.Get_nom_fichier()})
