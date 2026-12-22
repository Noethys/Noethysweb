# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Contrôle des permissions des pages de la fiche famille et de la fiche individuelle.

Règle générale, déduite du nom de l'URL :
- consultation d'un onglet (ex : famille_factures_liste) : permission de l'onglet (famille_factures) ou de sa modification ;
- toute autre page de l'onglet (ex : famille_factures_supprimer) : permission de modification (famille_factures_modifier).
Les exceptions sont indiquées dans DROITS_PAGES : l'une au moins des permissions indiquées est nécessaire.
Les pages accessibles depuis une liste d'un menu acceptent aussi la permission de cette liste. """

from django.http import HttpResponseRedirect
from django.urls import reverse
from fiche_famille.utils.utils_famille import LISTE_ONGLETS as ONGLETS_FAMILLE
from fiche_individu.utils.utils_individu import LISTE_ONGLETS as ONGLETS_INDIVIDU


def _Onglet(code, *autres):
    """ Consultation d'un onglet """
    return (code, "%s_modifier" % code) + autres


OUTILS = ("famille_outils",)
CONSOMMATIONS = ("famille_consommations", "famille_consommations_modifier", "individu_consommations")
GESTION_INDIVIDUS = ("famille_liste", "individu_liste", "individu_identite_modifier")
RESUME_FAMILLE = ("famille_resume", "notes_liste")
RESUME_INDIVIDU = ("individu_resume", "notes_liste")

DROITS_PAGES = {
    # ---------------- Fiche famille ----------------
    "famille_resume": ("famille_resume",),
    "famille_outils": OUTILS,
    "famille_consommations": CONSOMMATIONS,

    # Composition de la famille
    "individu_ajouter": GESTION_INDIVIDUS,
    "individu_supprimer": GESTION_INDIVIDUS,
    "individu_detacher": GESTION_INDIVIDUS,

    # Notes (également accessibles depuis la page d'accueil)
    "famille_notes_ajouter": RESUME_FAMILLE,
    "famille_notes_modifier": RESUME_FAMILLE,
    "famille_notes_supprimer": RESUME_FAMILLE,

    # Onglets consultables depuis une liste
    "famille_questionnaire": _Onglet("famille_questionnaire", "demandes_portail_liste"),
    "famille_caisse": _Onglet("famille_caisse", "demandes_portail_liste", "liste_regimes_caisses"),
    "famille_quotients_liste": _Onglet("famille_quotients", "liste_quotients"),
    "famille_reglements_liste": _Onglet("famille_reglements", "corriger_ventilation"),
    "famille_divers": _Onglet("famille_divers", "liste_codes_comptables", "liste_titulaires_helios"),

    # Documents
    "famille_voir_location": _Onglet("famille_locations", "locations_liste", "locations_email", "locations_impression", "planning_locations"),
    "famille_voir_cotisation": _Onglet("famille_cotisations", "cotisations_liste", "liste_cotisations_disponibles", "cotisations_email", "cotisations_impression"),
    "famille_voir_facture": _Onglet("famille_factures", "famille_prestations", "liste_factures", "factures_modifier"),
    "famille_voir_rappel": ("famille_outils", "liste_rappels", "rappels_email", "rappels_impression"),
    "famille_voir_attestation_fiscale": ("famille_outils", "liste_attestations_fiscales", "attestations_fiscales_email", "attestations_fiscales_impression"),

    # Factures
    "famille_factures_consulter": _Onglet("famille_factures", "liste_factures"),
    "famille_factures_modifier": ("famille_factures_modifier", "factures_modifier"),
    "famille_abo_factures_email": ("famille_factures_modifier",),

    # Règlements, reçus et mandats
    "famille_abo_recus_email": ("famille_reglements_modifier",),
    "famille_abo_depots_email": ("famille_reglements_modifier",),
    "famille_remboursement_ajouter": ("famille_reglements_modifier",),
    "reglement_recu_auto": _Onglet("famille_reglements"),
    "famille_recus_liste": _Onglet("famille_reglements"),
    "famille_recus_ajouter": _Onglet("famille_reglements"),
    "famille_recus_modifier": _Onglet("famille_reglements"),
    "famille_recus_supprimer": ("famille_reglements_modifier",),
    "famille_mandats_liste": _Onglet("famille_reglements", "mandats_liste"),
    "famille_voir_mandat": _Onglet("famille_reglements", "mandats_liste"),
    "famille_mandats_ajouter": ("famille_reglements_modifier",),
    "famille_mandats_modifier": ("famille_reglements_modifier", "lots_prelevements_liste"),
    "famille_mandats_supprimer": ("famille_reglements_modifier",),

    # Pages de l'onglet Outils
    "famille_attestations_liste": OUTILS, "famille_attestations_ajouter": OUTILS, "famille_attestations_modifier": OUTILS, "famille_attestations_supprimer": OUTILS,
    "famille_devis_liste": OUTILS, "famille_devis_ajouter": OUTILS, "famille_devis_modifier": OUTILS, "famille_devis_supprimer": OUTILS,
    "famille_rappels_liste": OUTILS, "famille_rappels_supprimer": OUTILS,
    "famille_attestations_fiscales_liste": OUTILS, "famille_attestations_fiscales_supprimer": OUTILS,
    "famille_formulaires_liste": OUTILS, "famille_formulaires_supprimer": OUTILS, "famille_voir_formulaire": OUTILS,
    "famille_fusion": OUTILS, "famille_fusion_individus": OUTILS,
    "famille_historique": OUTILS, "famille_export_xml": OUTILS, "famille_edition_renseignements": OUTILS, "famille_releve_prestations": OUTILS,
    "famille_emails_ajouter": OUTILS, "famille_sms_ajouter": OUTILS,
    "famille_messagerie_portail": ("famille_outils", "famille_resume", "messagerie_portail", "messages_portail_liste"),
    "famille_liste_consommations": ("famille_outils",) + CONSOMMATIONS,
    "famille_liste_consommations_modifier": CONSOMMATIONS + ("liste_consommations",),
    "famille_liste_consommations_supprimer": CONSOMMATIONS + ("liste_consommations",),
    "famille_liste_consommations_supprimer_plusieurs": CONSOMMATIONS + ("liste_consommations",),

    # ---------------- Fiche individuelle ----------------
    "individu_resume": ("individu_resume",),
    "individu_notes_ajouter": RESUME_INDIVIDU,
    "individu_notes_modifier": RESUME_INDIVIDU,
    "individu_notes_supprimer": RESUME_INDIVIDU,

    # Onglets consultables depuis une liste
    "individu_identite": _Onglet("individu_identite", "demandes_portail_liste"),
    "individu_coords": _Onglet("individu_coords", "demandes_portail_liste"),
    "individu_questionnaire": _Onglet("individu_questionnaire", "demandes_portail_liste"),
    "individu_regimes_alimentaires": _Onglet("individu_regimes_alimentaires", "demandes_portail_liste"),
    "individu_maladies": _Onglet("individu_maladies", "demandes_portail_liste"),
    "individu_medical_liste": _Onglet("individu_medical", "demandes_portail_liste"),
    "individu_assurances_liste": _Onglet("individu_assurances", "liste_assurances"),

    # Informations et vaccinations : onglet Médical
    "individu_informations_ajouter": ("individu_medical_modifier",), "individu_informations_modifier": ("individu_medical_modifier",),
    "individu_informations_supprimer": ("individu_medical_modifier",), "individu_vaccinations_ajouter": ("individu_medical_modifier",),
    "individu_vaccinations_modifier": ("individu_medical_modifier",), "individu_vaccinations_supprimer": ("individu_medical_modifier",),

    # Programmations de transports : onglet Transports
    "individu_progtransports_ajouter": ("individu_transports_modifier",), "individu_progtransports_modifier": ("individu_transports_modifier",),
    "individu_progtransports_supprimer": ("individu_transports_modifier",),

    # Forfaits datés : onglet Inscriptions
    "individu_appliquer_forfait_date": ("individu_inscriptions_modifier",),
    "individu_appliquer_forfait_date_choix": ("individu_inscriptions_modifier", "inscriptions_assistant_lot"),
}


def Get_permissions_page(nom_url=""):
    """ Permissions dont l'une au moins est nécessaire pour ouvrir cette page. Renvoie None si la page est inconnue """
    if nom_url in DROITS_PAGES:
        return DROITS_PAGES[nom_url]
    for prefixe, onglets in (("famille_", ONGLETS_FAMILLE), ("individu_", ONGLETS_INDIVIDU)):
        if not nom_url.startswith(prefixe):
            continue
        reste = nom_url[len(prefixe):]
        for code in sorted([onglet["code"] for onglet in onglets], key=len, reverse=True):
            if reste in (code, "%s_liste" % code):
                return _Onglet(prefixe + code)
            if reste.startswith("%s_" % code):
                return ("%s%s_modifier" % (prefixe, code),)
    return None


def Page_autorisee(request, prefixe="famille"):
    """ Indique si l'utilisateur peut ouvrir la page demandée """
    nom_url = request.resolver_match.url_name if request.resolver_match else ""
    # Page inconnue (ex : onglet ajouté par un plugin) : permission d'ouvrir la fiche
    permissions = Get_permissions_page(nom_url or "") or ("%s_resume" % prefixe,)
    return any(request.user.has_perm("core.%s" % permission) for permission in permissions)


class Controle_droits_fiche():
    """ A associer aux classes Onglet des fiches. Le contrôle est fait dans test_func et non dans test_func_page,
        que la plupart des pages redéfinissent. """
    prefixe_droits = "famille"

    def test_func(self):
        return super(Controle_droits_fiche, self).test_func() and Page_autorisee(self.request, self.prefixe_droits)

    def handle_no_permission(self):
        """ Les liens vers une fiche ouvrent le résumé : si cet onglet n'est pas autorisé, ouvre le premier onglet autorisé """
        utilisateur = self.request.user
        nom_url = self.request.resolver_match.url_name if self.request.resolver_match else ""
        if utilisateur.is_authenticated and utilisateur.categorie == "utilisateur" and self.request.method == "GET" and nom_url == "%s_resume" % self.prefixe_droits:
            for onglet in {"famille": ONGLETS_FAMILLE, "individu": ONGLETS_INDIVIDU}[self.prefixe_droits]:
                if onglet["code"] != "resume" and utilisateur.has_perm("core.%s_%s" % (self.prefixe_droits, onglet["code"])):
                    return HttpResponseRedirect(reverse(onglet["url"], kwargs=self.kwargs))
        return super(Controle_droits_fiche, self).handle_no_permission()
