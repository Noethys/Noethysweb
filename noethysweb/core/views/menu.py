# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import copy, importlib
from django.urls import reverse_lazy
from django.conf import settings
from core.views import menu_infos


def GetMenuPrincipal(organisateur=None, user=None, force_permissions=False):
    menu = Menu(titre="Menu principal", user=user, force_permissions=force_permissions)

    # ------------------------------------ Accueil ------------------------------------
    menu.Add(code="accueil", titre="Accueil", icone="home", toujours_afficher=True)

    # ------------------------------------ Paramétrage ------------------------------------
    menu_parametrage = menu.Add(code="parametrage_toc", titre="Paramétrage", icone="gear")

    menu_structure = menu_parametrage.Add(titre="Généralités")
    if organisateur:
        menu_structure.Add(code="organisateur_modifier", titre="Organisateur", icone="file-text-o", compatible_demo=False, args="1")
    else:
        menu_structure.Add(code="organisateur_ajouter", titre="Organisateur", icone="file-text-o", compatible_demo=False)
    menu_structure.Add(code="structures_liste", titre="Structures", icone="file-text-o", compatible_demo=False)

    # Connexion
    menu_connexion = menu_parametrage.Add(titre="Connexion")
    menu_connexion.Add(code="page_connexion", titre="Page de connexion", icone="file-text-o", compatible_demo=False, superutilisateur_only=True)
    menu_connexion.Add(code="double_authentification", titre="Double authentification", icone="file-text-o", compatible_demo=False, superutilisateur_only=True)

    # Activités
    menu_activites = menu_parametrage.Add(titre="Activités")
    menu_activites.Add(code="types_groupes_activites_liste", titre="Groupes d'activités", icone="file-text-o")
    menu_activites.Add(code="activites_liste", titre="Activités", icone="file-text-o")

    # Cotisations
    menu_cotisations = menu_parametrage.Add(titre="Adhésions")
    menu_cotisations.Add(code="types_cotisations_liste", titre="Types d'adhésions", icone="file-text-o")
    menu_cotisations.Add(code="unites_cotisations_liste", titre="Unités d'adhésions", icone="file-text-o")

    # Questionnaires
    menu_questionnaires = menu_parametrage.Add(titre="Questionnaires")
    menu_questionnaires.Add(code="questions_liste", titre="Questionnaires", icone="file-text-o")

    # Modèles
    menu_modeles = menu_parametrage.Add(titre="Modèles")
    menu_modeles.Add(code="modeles_documents_liste", titre="Modèles de documents", icone="file-text-o")
    menu_modeles.Add(code="modeles_impressions_liste", titre="Modèles d'impressions", icone="file-text-o")
    menu_modeles.Add(code="modeles_word_liste", titre="Modèles de documents Word", icone="file-text-o")
    menu_modeles.Add(code="modeles_emails_liste", titre="Modèles d'emails", icone="file-text-o")
    menu_modeles.Add(code="modeles_sms_liste", titre="Modèles de SMS", icone="file-text-o")
    menu_modeles.Add(code="modeles_rappels_liste", titre="Modèles de lettres de rappel", icone="file-text-o")
    menu_modeles.Add(code="modeles_pes_liste", titre="Modèles d'exports vers le Trésor Public", icone="file-text-o")
    menu_modeles.Add(code="modeles_prestations_liste", titre="Modèles de prestations", icone="file-text-o")
    menu_modeles.Add(code="modeles_tableau_bord_liste", titre="Modèles de tableau de bord", icone="file-text-o")
    menu_modeles.Add(code="modeles_prelevements_liste", titre="Modèles de prélèvements", icone="file-text-o")
    menu_modeles.Add(code="modeles_aides_liste", titre="Modèles d'aides", icone="file-text-o")

    # Comptabilité
    menu_comptabilite = menu_parametrage.Add(titre="Comptabilité")
    menu_comptabilite.Add(code="comptes_bancaires_liste", titre="Comptes bancaires", icone="file-text-o")
    menu_comptabilite.Add(code="modes_reglements_liste", titre="Modes de règlements", icone="file-text-o")
    menu_comptabilite.Add(code="emetteurs_liste", titre="Emetteurs de règlements", icone="file-text-o")
    menu_comptabilite.Add(code="postes_analytiques_liste", titre="Postes analytiques", icone="file-text-o")
    menu_comptabilite.Add(code="comptes_comptables_liste", titre="Comptes comptables", icone="file-text-o")
    menu_comptabilite.Add(code="categories_comptables_liste", titre="Catégories comptables", icone="file-text-o")
    menu_comptabilite.Add(code="tiers_liste", titre="Tiers", icone="file-text-o")
    menu_comptabilite.Add(code="budgets_liste", titre="Budgets", icone="file-text-o")
    menu_comptabilite.Add(code="recettes_familles", titre="Recettes familles", icone="file-text-o")
    menu_comptabilite.Add(code="releves_bancaires_liste", titre="Relevés bancaires", icone="file-text-o")

    # Achats
    menu_achats = menu_parametrage.Add(titre="Achats")
    menu_achats.Add(code="achats_categories_liste", titre="Catégories d'articles", icone="file-text-o")
    menu_achats.Add(code="achats_fournisseurs_liste", titre="Fournisseurs", icone="file-text-o")

    # Renseignements
    menu_renseignements = menu_parametrage.Add(titre="Renseignements")
    menu_renseignements.Add(code="types_pieces_liste", titre="Types de pièces", icone="file-text-o")
    menu_renseignements.Add(code="regimes_liste", titre="Régimes sociaux", icone="file-text-o")
    menu_renseignements.Add(code="caisses_liste", titre="Caisses", icone="file-text-o")
    menu_renseignements.Add(code="types_quotients_liste", titre="Types de quotients", icone="file-text-o")
    menu_renseignements.Add(code="api_particulier_parametrer", titre="API Particulier", icone="file-text-o")
    menu_renseignements.Add(code="categories_travail_liste", titre="Catégories socio-professionnelles", icone="file-text-o")
    menu_renseignements.Add(code="secteurs_liste", titre="Secteurs géographiques", icone="file-text-o")
    menu_renseignements.Add(code="types_sieste_liste", titre="Types de sieste", icone="file-text-o")
    menu_renseignements.Add(code="types_regimes_alimentaires_liste", titre="Types de régimes alimentaires", icone="file-text-o")
    menu_renseignements.Add(code="categories_informations_liste", titre="Catégories d'infos personnelles", icone="file-text-o")
    menu_renseignements.Add(code="types_maladies_liste", titre="Types de maladies", icone="file-text-o")
    menu_renseignements.Add(code="types_vaccins_liste", titre="Types de vaccins", icone="file-text-o")
    menu_renseignements.Add(code="medecins_liste", titre="Médecins", icone="file-text-o")
    menu_renseignements.Add(code="assureurs_liste", titre="Assureurs", icone="file-text-o")

    # Facturation
    menu_facturation = menu_parametrage.Add(titre="Facturation")
    menu_facturation.Add(code="lots_factures_liste", titre="Lots de factures", icone="file-text-o")
    menu_facturation.Add(code="prefixes_factures_liste", titre="Préfixes de factures", icone="file-text-o")
    menu_facturation.Add(code="messages_factures_liste", titre="Messages de factures", icone="file-text-o")
    menu_facturation.Add(code="regies_liste", titre="Régies", icone="file-text-o")
    menu_facturation.Add(code="perceptions_liste", titre="Perceptions", icone="file-text-o")

    # Scolarité
    menu_scolarite = menu_parametrage.Add(titre="Scolarité")
    menu_scolarite.Add(code="niveaux_scolaires_liste", titre="Niveaux scolaires", icone="file-text-o")
    menu_scolarite.Add(code="ecoles_liste", titre="Ecoles", icone="file-text-o")
    menu_scolarite.Add(code="classes_liste", titre="Classes", icone="file-text-o")

    # Restauration
    menu_restauration = menu_parametrage.Add(titre="Restauration")
    menu_restauration.Add(code="restaurateurs_liste", titre="Restaurateurs", icone="file-text-o")
    menu_restauration.Add(code="menus_categories_liste", titre="Catégories de menus", icone="file-text-o")
    menu_restauration.Add(code="menus_legendes_liste", titre="Légendes de menus", icone="file-text-o")
    menu_restauration.Add(code="modeles_commandes_liste", titre="Modèles de commandes", icone="file-text-o")
    menu_restauration.Add(code="modeles_commandes_colonnes_liste", titre="Colonnes des modèles de commandes", icone="file-text-o")

    # Organisation
    menu_notes = menu_parametrage.Add(titre="Organisation")
    menu_notes.Add(code="notes_categories_liste", titre="Catégories de notes", icone="file-text-o")
    menu_notes.Add(code="taches_recurrentes_liste", titre="Tâches récurrentes", icone="file-text-o")

    # Communication
    menu_emails = menu_parametrage.Add(titre="Communication")
    menu_emails.Add(code="adresses_mail_liste", titre="Adresses d'expédition d'emails", icone="file-text-o", compatible_demo=False)
    menu_emails.Add(code="signatures_emails_liste", titre="Signatures d'emails", icone="file-text-o")
    menu_emails.Add(code="listes_diffusion_liste", titre="Listes de diffusion", icone="file-text-o")
    menu_emails.Add(code="configurations_sms_liste", titre="Configurations SMS", icone="file-text-o", compatible_demo=False)

    # Calendrier
    menu_calendrier = menu_parametrage.Add(titre="Calendrier")
    menu_calendrier.Add(code="vacances_liste", titre="Périodes de vacances", icone="file-text-o")
    menu_calendrier.Add(code="feries_fixes_liste", titre="Jours fériés fixes", icone="file-text-o")
    menu_calendrier.Add(code="feries_variables_liste", titre="Jours fériés variables", icone="file-text-o")

    # Portail
    menu_portail = menu_parametrage.Add(titre="Portail")
    menu_portail.Add(code="portail_parametres_modifier", titre="Paramètres généraux", icone="file-text-o", compatible_demo=False)
    menu_portail.Add(code="portail_parametres_renseignements_modifier", titre="Paramètres des renseignements", icone="file-text-o", compatible_demo=False)
    menu_portail.Add(code="categories_compte_internet_liste", titre="Catégories de compte internet", icone="file-text-o")
    menu_portail.Add(code="types_consentements_liste", titre="Types de consentements", icone="file-text-o")
    menu_portail.Add(code="unites_consentements_liste", titre="Unités de consentements", icone="file-text-o")
    menu_portail.Add(code="albums_liste", titre="Albums photos", icone="file-text-o")
    menu_portail.Add(code="sondages_liste", titre="Formulaires", icone="file-text-o")
    menu_portail.Add(code="images_articles_liste", titre="Banque d'images des articles", icone="file-text-o")
    menu_portail.Add(code="articles_liste", titre="Articles", icone="file-text-o")
    menu_portail.Add(code="images_fond_liste", titre="Banque d'images de fond", icone="file-text-o")
    menu_portail.Add(code="portail_documents_liste", titre="Documents à télécharger", icone="file-text-o")

    # Locations
    menu_locations = menu_parametrage.Add(titre="Locations")
    menu_locations.Add(code="categories_produits_liste", titre="Catégories de produits", icone="file-text-o")
    menu_locations.Add(code="produits_liste", titre="Produits", icone="file-text-o")

    # Collaborateurs
    menu_collaborateurs = menu_parametrage.Add(titre="Collaborateurs")
    menu_collaborateurs.Add(code="types_contrats_collaborateurs_liste", titre="Types de contrats", icone="file-text-o")
    menu_collaborateurs.Add(code="types_qualifications_collaborateurs_liste", titre="Types de qualifications", icone="file-text-o")
    menu_collaborateurs.Add(code="types_pieces_collaborateurs_liste", titre="Types de pièces", icone="file-text-o")
    menu_collaborateurs.Add(code="types_evenements_collaborateurs_liste", titre="Catégories d'évènements", icone="file-text-o")
    menu_collaborateurs.Add(code="affectations_collaborateurs_liste", titre="Affectations", icone="file-text-o")
    menu_collaborateurs.Add(code="types_postes_collaborateurs_liste", titre="Types de postes", icone="file-text-o")
    menu_collaborateurs.Add(code="modeles_plannings_collaborateurs_liste", titre="Modèles de plannings", icone="file-text-o")
    menu_collaborateurs.Add(code="groupes_collaborateurs_liste", titre="Groupes de collaborateurs", icone="file-text-o")
    menu_collaborateurs.Add(code="profils_reglementaires_collaborateurs_liste", titre="Profils réglementaires", icone="file-text-o")
    menu_collaborateurs.Add(code="types_conges_collaborateurs_liste", titre="Types de congés", icone="file-text-o")

    # Transports
    menu_parametrage_transports = menu_parametrage.Add(titre="Transports")
    menu_parametrage_transports.Add(code="parametrage_transports", titre="Paramètres des transports", icone="file-text-o")


    # ------------------------------------ Outils ------------------------------------
    menu_outils = menu.Add(code="outils_toc", titre="Outils", icone="wrench")

    # Portail
    menu_portail = menu_outils.Add(titre="Portail")
    menu_portail.Add(code="messagerie_portail", titre="Messages non lus à traiter", icone="file-text-o")
    menu_portail.Add(code="messages_portail_liste", titre="Messages du portail", icone="file-text-o")
    menu_portail.Add(code="demandes_portail_liste", titre="Historique du portail", icone="file-text-o")
    menu_portail.Add(code="suivi_reservations", titre="Suivi des réservations", icone="file-text-o")
    menu_portail.Add(code="statistiques_portail", titre="Statistiques du portail", icone="file-text-o")

    # Communication
    menu_communication = menu_outils.Add(titre="Communication")
    menu_communication.Add(code="contacts_liste", titre="Carnets d'adresses", icone="file-text-o")
    menu_communication.Add(code="editeur_emails", titre="Editeur d'Emails", icone="file-text-o")
    menu_communication.Add(code="emails_liste", titre="Liste des Emails", icone="file-text-o")
    menu_communication.Add(code="editeur_sms", titre="Editeur de SMS", icone="file-text-o")
    menu_communication.Add(code="sms_liste", titre="Liste des SMS", icone="file-text-o")

    # Organisation
    menu_organisation = menu_outils.Add(titre="Organisation")
    menu_organisation.Add(code="notes_liste", titre="Notes", icone="file-text-o")
    menu_organisation.Add(code="taches_liste", titre="Tâches", icone="file-text-o")
    menu_organisation.Add(code="calendrier_annuel", titre="Calendrier annuel", icone="file-text-o")

    # Suivi de l'activité
    menu_suivi_activite = menu_outils.Add(titre="Suivi de l'activité")
    menu_suivi_activite.Add(code="statistiques", titre="Statistiques générales", icone="file-text-o")
    menu_suivi_activite.Add(code="rapport_activite", titre="Rapport d'activité", icone="file-text-o")
    menu_suivi_activite.Add(code="historique", titre="Historique", icone="file-text-o")

    # Administration
    menu_administration = menu_outils.Add(titre="Administration")
    menu_administration.Add(code="utilisateurs_bloques_liste", titre="Utilisateurs bloqués", icone="file-text-o")
    menu_administration.Add(code="mdp_impose", titre="Changement de mot de passe imposé", icone="file-text-o", compatible_demo=False, superutilisateur_only=True)
    menu_administration.Add(code="sauvegarde_creer", titre="Créer une sauvegarde", icone="file-text-o", compatible_demo=False)
    menu_administration.Add(code="desk_creer", titre="Récupérer les données", icone="file-text-o", compatible_demo=False, superutilisateur_only=True, masquer=not settings.SECRET_EXPORT_DESK)
    menu_administration.Add(code="update", titre="Mise à jour de l'application", icone="file-text-o")
    menu_administration.Add(code="notes_versions", titre="Notes de versions", icone="file-text-o")
    menu_administration.Add(code="procedures", titre="Procédures", icone="file-text-o", compatible_demo=False)
    menu_administration.Add(code="nettoyeur", titre="Nettoyeur", icone="file-text-o", compatible_demo=False, superutilisateur_only=True)

    # Dépannage
    menu_depannage = menu_outils.Add(titre="Dépannage")
    menu_depannage.Add(code="correcteur", titre="Correcteur d'anomalies", icone="file-text-o")
    menu_depannage.Add(code="liste_conso_sans_presta", titre="Liste des consommations sans prestations", icone="file-text-o")


    # ------------------------------------ Individus ------------------------------------
    menu_individus = menu.Add(code="individus_toc", titre="Individus", icone="user")

    # Liste des individus
    menu_gestion_individus = menu_individus.Add(titre="Gestion des individus")
    menu_gestion_individus.Add(code="famille_liste", titre="Liste des familles", icone="file-text-o")
    menu_gestion_individus.Add(code="individu_liste", titre="Liste des individus rattachés", icone="file-text-o")
    menu_gestion_individus.Add(code="individus_detaches_liste", titre="Liste des individus détachés", icone="file-text-o")
    menu_gestion_individus.Add(code="individus_doublons_liste", titre="Liste des individus en doublon", icone="file-text-o")
    menu_gestion_individus.Add(code="individus_recherche_avancee", titre="Recherche avancée d'individus", icone="file-text-o")
    menu_gestion_individus.Add(code="effacer_familles", titre="Effacer des fiches familles", icone="file-text-o")
    menu_gestion_individus.Add(code="importer_individus", titre="Importer des individus", icone="file-text-o")

    # Inscriptions
    menu_inscriptions = menu_individus.Add(titre="Inscriptions")
    menu_inscriptions.Add(code="inscriptions_liste", titre="Liste des inscriptions", icone="file-text-o")
    menu_inscriptions.Add(code="inscriptions_activite_liste", titre="Liste des inscriptions à une activité", icone="file-text-o")
    menu_inscriptions.Add(code="liste_familles_sans_inscriptions", titre="Liste des familles sans inscriptions", icone="file-text-o")
    menu_inscriptions.Add(code="suivi_inscriptions", titre="Suivi des inscriptions", icone="file-text-o")

    # Gestion des inscriptions
    menu_gestion_inscriptions = menu_individus.Add(titre="Gestion des inscriptions")
    menu_gestion_inscriptions.Add(code="imprimer_liste_inscrits", titre="Imprimer une liste d'inscrits", icone="file-text-o")
    menu_gestion_inscriptions.Add(code="inscriptions_impression", titre="Imprimer des inscriptions", icone="file-text-o")
    menu_gestion_inscriptions.Add(code="inscriptions_email", titre="Envoyer des inscriptions par Email", icone="file-text-o")
    menu_gestion_inscriptions.Add(code="inscriptions_saisir_lot", titre="Saisir un lot d'inscriptions", icone="file-text-o")
    menu_gestion_inscriptions.Add(code="inscriptions_assistant_lot", titre="Assistant de saisie d'inscriptions par lot", icone="file-text-o")
    menu_gestion_inscriptions.Add(code="inscriptions_modifier", titre="Modifier des inscriptions par lot", icone="file-text-o")
    menu_gestion_inscriptions.Add(code="inscriptions_changer_groupe", titre="Changer de groupe par lot", icone="file-text-o")
    menu_gestion_inscriptions.Add(code="inscriptions_fusionner", titre="Fusionner des inscriptions par lot", icone="file-text-o")

    # Inscriptions scolaires
    menu_scolarite = menu_individus.Add(titre="Scolarité")
    menu_scolarite.Add(code="inscriptions_scolaires_liste", titre="Inscriptions scolaires", icone="file-text-o")
    menu_scolarite.Add(code="assistant_rentree_scolaire", titre="Assistant de rentrée scolaire", icone="file-text-o")
    menu_scolarite.Add(code="scolarites_liste", titre="Etapes de scolarité", icone="file-text-o")

    # Renseignements
    menu_renseignements_individus = menu_individus.Add(titre="Renseignements")
    menu_renseignements_individus.Add(code="edition_renseignements", titre="Edition des fiches de renseignements", icone="file-text-o")
    menu_renseignements_individus.Add(code="certifications_individus", titre="Liste des certifications", icone="file-text-o")
    menu_renseignements_individus.Add(code="informations_liste", titre="Liste des informations personnelles", icone="file-text-o")
    menu_renseignements_individus.Add(code="edition_informations", titre="Edition des informations", icone="file-text-o")
    menu_renseignements_individus.Add(code="regimes_alimentaires_liste", titre="Liste des régimes alimentaires", icone="file-text-o")
    menu_renseignements_individus.Add(code="maladies_liste", titre="Liste des maladies", icone="file-text-o")
    menu_renseignements_individus.Add(code="liste_vaccinations_manquantes", titre="Liste des vaccinations manquantes", icone="file-text-o")

    # Données administratives
    menu_administratif_individus = menu_individus.Add(titre="Données administratives")
    menu_administratif_individus.Add(code="liste_regimes_caisses", titre="Liste des régimes et des caisses", icone="file-text-o")
    menu_administratif_individus.Add(code="liste_quotients", titre="Liste des quotients familiaux/revenus", icone="file-text-o")
    menu_administratif_individus.Add(code="importer_quotients", titre="Importer des quotients depuis l'API Particulier", icone="file-text-o")
    menu_administratif_individus.Add(code="liste_assurances", titre="Liste des assurances", icone="file-text-o")
    menu_administratif_individus.Add(code="liste_codes_comptables", titre="Liste des codes comptables", icone="file-text-o")
    menu_administratif_individus.Add(code="liste_titulaires_helios", titre="Liste des titulaires Hélios", icone="file-text-o")
    menu_administratif_individus.Add(code="mandats_liste", titre="Liste des mandats SEPA", icone="file-text-o")

    # Contacts
    menu_contacts_individus = menu_individus.Add(titre="Contacts")
    menu_contacts_individus.Add(code="contacts_urgence_liste", titre="Liste des contacts d'urgence et de sortie", icone="file-text-o")
    menu_contacts_individus.Add(code="edition_contacts", titre="Edition des contacts", icone="file-text-o")
    menu_contacts_individus.Add(code="liste_comptes_internet", titre="Liste des comptes internet", icone="file-text-o")
    menu_contacts_individus.Add(code="mails_liste", titre="Liste des adresses emails", icone="file-text-o")
    menu_contacts_individus.Add(code="abonnes_listes_diffusion_liste", titre="Gestion des abonnés", icone="file-text-o")

    # Pièces et photos
    menu_pieces_individus = menu_individus.Add(titre="Pièces et photos")
    menu_pieces_individus.Add(code="liste_pieces_manquantes", titre="Liste des pièces manquantes", icone="file-text-o")
    menu_pieces_individus.Add(code="liste_pieces_fournies", titre="Liste des pièces fournies", icone="file-text-o")
    menu_pieces_individus.Add(code="liste_photos_manquantes", titre="Liste des photos manquantes", icone="file-text-o")
    menu_pieces_individus.Add(code="importation_photos", titre="Importer des photos individuelles", icone="file-text-o")
    menu_pieces_individus.Add(code="seance_photo", titre="Séance photo", icone="file-text-o")

    # Questionnaires et formulaires
    menu_questionnaires_individus = menu_individus.Add(titre="Questionnaires et formulaires")
    menu_questionnaires_individus.Add(code="questionnaires_familles_liste", titre="Liste des questionnaires familiaux", icone="file-text-o")
    menu_questionnaires_individus.Add(code="questionnaires_individus_liste", titre="Liste des questionnaires individuels", icone="file-text-o")
    menu_questionnaires_individus.Add(code="sondages_reponses_resume", titre="Réponses", icone="file-text-o")

    # Editions
    menu_editions_individus = menu_individus.Add(titre="Editions")
    menu_editions_individus.Add(code="liste_anniversaires", titre="Edition des anniversaires", icone="file-text-o")
    menu_editions_individus.Add(code="etiquettes_individus", titre="Edition d'étiquettes et de badges", icone="file-text-o")

    # Transports
    menu_transports = menu_individus.Add(titre="Transports")
    menu_transports.Add(code="progtransports_liste", titre="Liste des programmations de transports", icone="file-text-o")
    menu_transports.Add(code="transports_liste", titre="Liste des transports", icone="file-text-o")
    menu_transports.Add(code="etat_transports", titre="Etat récapitulatif des transports", icone="file-text-o")


    # ------------------------------------ Locations ------------------------------------
    menu_locations = menu.Add(code="locations_toc", titre="Locations", icone="shopping-cart")

    # Etat
    menu_etat_locations = menu_locations.Add(titre="Etat des locations")
    menu_etat_locations.Add(code="locations_liste", titre="Liste des locations", icone="file-text-o")
    menu_etat_locations.Add(code="locations_impression", titre="Imprimer des locations", icone="file-text-o")
    menu_etat_locations.Add(code="locations_email", titre="Envoyer des locations par Email", icone="file-text-o")

    # Gestion
    menu_gestion_locations = menu_locations.Add(titre="Gestion des locations")
    menu_gestion_locations.Add(code="planning_locations", titre="Planning des locations", icone="file-text-o")

    # Analyse
    menu_analyse_locations = menu_locations.Add(titre="Analyse")
    menu_analyse_locations.Add(code="synthese_locations", titre="Synthèse des locations", icone="file-text-o")
    menu_analyse_locations.Add(code="statistiques_locations", titre="Statistiques des locations", icone="file-text-o")


    # ------------------------------------ Cotisations ------------------------------------
    menu_cotisations = menu.Add(code="cotisations_toc", titre="Adhésions", icone="folder-o")

    # Etat
    menu_etat_cotisations = menu_cotisations.Add(titre="Etat des adhésions")
    menu_etat_cotisations.Add(code="cotisations_liste", titre="Liste des adhésions", icone="file-text-o")
    menu_etat_cotisations.Add(code="cotisations_impression", titre="Imprimer des adhésions", icone="file-text-o")
    menu_etat_cotisations.Add(code="cotisations_email", titre="Envoyer des adhésions par Email", icone="file-text-o")

    menu_etat_cotisations.Add(code="liste_cotisations_manquantes", titre="Liste des adhésions manquantes", icone="file-text-o")
    menu_etat_cotisations.Add(code="liste_adherents", titre="Liste des adhérents", icone="file-text-o")

    # Gestion
    menu_gestion_cotisations = menu_cotisations.Add(titre="Gestion des adhésions")
    menu_gestion_cotisations.Add(code="saisie_lot_cotisations", titre="Saisir un lot d'adhésions", icone="file-text-o")
    menu_gestion_cotisations.Add(code="liste_cotisations_disponibles", titre="Liste des adhésions non déposées", icone="file-text-o")
    menu_gestion_cotisations.Add(code="depots_cotisations_liste", titre="Dépôts d'adhésions", icone="file-text-o")

    # Analyse
    menu_analyse_cotisations = menu_cotisations.Add(titre="Analyse")
    menu_analyse_cotisations.Add(code="statistiques_cotisations", titre="Statistiques des adhésions", icone="file-text-o")


    # ------------------------------------ Consommations ------------------------------------
    menu_consommations = menu.Add(code="consommations_toc", titre="Consommations", icone="calendar")

    # Gestion des consommations
    menu_gestion_conso = menu_consommations.Add(titre="Gestion des consommations")
    menu_gestion_conso.Add(code="edition_liste_conso", titre="Edition de la liste des consommations", icone="file-text-o")
    menu_gestion_conso.Add(code="gestionnaire_conso", titre="Gestionnaire des consommations", icone="file-text-o")
    menu_gestion_conso.Add(code="suivi_consommations", titre="Suivi des consommations", icone="file-text-o")
    menu_gestion_conso.Add(code="consommations_traitement_lot", titre="Traitement par lot", icone="file-text-o")
    menu_gestion_conso.Add(code="assistant_traitement_lot", titre="Assistant de traitement par lot", icone="file-text-o")
    menu_gestion_conso.Add(code="importer_consommations", titre="Importer des consommations", icone="file-text-o")
    menu_gestion_conso.Add(code="suivi_pointage", titre="Suivi du pointage", icone="file-text-o")

    # Pointage en temps réel
    menu_pointage = menu_consommations.Add(titre="Pointage en temps réel")
    menu_pointage.Add(code="pointeuse_conso", titre="Pointeuse classique", icone="file-text-o")
    menu_pointage.Add(code="pointeuse_compacte", titre="Pointeuse compacte", icone="file-text-o")
    # menu_pointage.Add(code="pointeuse_barcodes", titre="Pointeuse avec codes-barres", icone="file-text-o")

    # Liste par état
    menu_listes_etat = menu_consommations.Add(titre="Listes")
    menu_listes_etat.Add(code="liste_consommations", titre="Liste des consommations", icone="file-text-o")
    menu_listes_etat.Add(code="liste_attente", titre="Liste d'attente", icone="file-text-o")
    menu_listes_etat.Add(code="liste_refus", titre="Liste des places refusées", icone="file-text-o")
    menu_listes_etat.Add(code="liste_absences", titre="Liste des absences", icone="file-text-o")
    menu_listes_etat.Add(code="liste_demandes", titre="Liste des demandes de réservations", icone="file-text-o")
    menu_listes_etat.Add(code="liste_reservations_a_payer", titre="Liste des réservations à payer", icone="file-text-o")
    menu_listes_etat.Add(code="liste_durees", titre="Liste des durées", icone="file-text-o")

    # Restauration
    menu_restauration = menu_consommations.Add(titre="Restauration")
    menu_restauration.Add(code="liste_repas", titre="Liste des repas", icone="file-text-o")
    menu_restauration.Add(code="commandes_liste", titre="Commandes des repas", icone="file-text-o")

    # Analyse
    menu_analyse = menu_consommations.Add(titre="Analyse")
    menu_analyse.Add(code="etat_global", titre="Etat global", icone="file-text-o")
    menu_analyse.Add(code="frequentation_caf", titre="Fréquentation CAF", icone="file-text-o")
    menu_analyse.Add(code="etat_nomin", titre="Etat nominatif", icone="file-text-o")
    menu_analyse.Add(code="synthese_consommations", titre="Synthèse des consommations", icone="file-text-o")
    menu_analyse.Add(code="statistiques_consommations", titre="Statistiques des consommations", icone="file-text-o")
    menu_analyse.Add(code="evolution_reservations", titre="Evolution des réservations", icone="file-text-o")
    menu_analyse.Add(code="analyse_ia_frequentation", titre="Analyse IA de la fréquentation", icone="file-text-o")


    # ------------------------------------ Facturation ------------------------------------
    menu_facturation = menu.Add(code="facturation_toc", titre="Facturation", icone="euro")

    # Factures
    menu_factures = menu_facturation.Add(titre="Factures")
    menu_factures.Add(code="factures_generation", titre="Génération des factures", icone="file-text-o")
    menu_factures.Add(code="lots_pes_liste", titre="Exports vers le Trésor Public", icone="file-text-o")
    menu_factures.Add(code="lots_prelevements_liste", titre="Prélèvements", icone="file-text-o")
    menu_factures.Add(code="factures_impression", titre="Imprimer des factures", icone="file-text-o")
    menu_factures.Add(code="factures_email", titre="Envoyer des factures par Email", icone="file-text-o")
    menu_factures.Add(code="liste_factures", titre="Liste des factures", icone="file-text-o")
    menu_factures.Add(code="liste_factures_detaillees", titre="Liste des factures détaillées", icone="file-text-o")
    menu_factures.Add(code="edition_recap_factures", titre="Edition du récapitulatif des factures", icone="file-text-o")
    menu_factures.Add(code="factures_modifier", titre="Modifier des factures par lot", icone="file-text-o")

    # Rappels
    menu_rappels = menu_facturation.Add(titre="Rappels")
    menu_rappels.Add(code="rappels_generation", titre="Génération des lettres de rappel", icone="file-text-o")
    menu_rappels.Add(code="liste_rappels", titre="Liste des lettres de rappel", icone="file-text-o")
    menu_rappels.Add(code="rappels_impression", titre="Imprimer des lettres de rappel", icone="file-text-o")
    menu_rappels.Add(code="rappels_email", titre="Envoyer des lettres de rappel par Email", icone="file-text-o")

    # Attestations fiscales
    menu_attestations_fiscales = menu_facturation.Add(titre="Attestations fiscales")
    menu_attestations_fiscales.Add(code="attestations_fiscales_generation", titre="Génération des attestations fiscales", icone="file-text-o")
    menu_attestations_fiscales.Add(code="liste_attestations_fiscales", titre="Liste des attestations fiscales", icone="file-text-o")
    menu_attestations_fiscales.Add(code="attestations_fiscales_impression", titre="Imprimer des attestations fiscales", icone="file-text-o")
    menu_attestations_fiscales.Add(code="attestations_fiscales_email", titre="Envoyer des attestations fiscales par Email", icone="file-text-o")

    # Prestations
    menu_prestations = menu_facturation.Add(titre="Prestations")
    menu_prestations.Add(code="liste_prestations", titre="Liste des prestations", icone="file-text-o")
    menu_prestations.Add(code="liste_soldes", titre="Liste des soldes", icone="file-text-o")
    menu_prestations.Add(code="synthese_prestations", titre="Synthèse des prestations", icone="file-text-o")
    menu_prestations.Add(code="statistiques_prestations", titre="Statistiques des prestations", icone="file-text-o")
    menu_prestations.Add(code="edition_prestations", titre="Edition des prestations", icone="file-text-o")
    menu_prestations.Add(code="recalculer_prestations", titre="Recalculer des prestations", icone="file-text-o")
    menu_prestations.Add(code="saisie_lot_forfaits_credits", titre="Saisir un lot de forfaits-crédits", icone="file-text-o")
    menu_prestations.Add(code="liste_tarifs", titre="Liste des tarifs", icone="file-text-o")

    # Déductions et aides
    menu_deductions = menu_facturation.Add(titre="Déductions et aides")
    menu_deductions.Add(code="liste_deductions", titre="Liste des déductions", icone="file-text-o")
    menu_deductions.Add(code="synthese_deductions", titre="Synthèse des déductions", icone="file-text-o")
    menu_deductions.Add(code="saisie_lot_deductions", titre="Saisir un lot de déductions", icone="file-text-o")
    menu_deductions.Add(code="aides_liste", titre="Liste des aides", icone="file-text-o")

    # Impayés
    menu_impayes = menu_facturation.Add(titre="Impayés")
    menu_impayes.Add(code="synthese_impayes", titre="Synthèse des impayés", icone="file-text-o")
    menu_impayes.Add(code="solder_impayes", titre="Solder les impayés", icone="file-text-o")

    # Export des écritures comptables
    menu_export_ecritures = menu_facturation.Add(titre="Export des écritures comptables")
    menu_export_ecritures.Add(code="export_ecritures_ebp", titre="Exporter vers EBP Compta", icone="file-text-o")
    menu_export_ecritures.Add(code="export_ecritures_cloe", titre="Exporter vers Cloé", icone="file-text-o")
    menu_export_ecritures.Add(code="export_ecritures_cwe", titre="Exporter vers Comptabilité Web Entreprise", icone="file-text-o")
    menu_export_ecritures.Add(code="export_ecritures_quadra", titre="Exporter vers Quadra Compta", icone="file-text-o")
    menu_export_ecritures.Add(code="export_ecritures_sage", titre="Exporter vers Sage", icone="file-text-o")
    menu_export_ecritures.Add(code="export_ecritures_generique", titre="Export générique paramétrable", icone="file-text-o")


    # ------------------------------------ Règlements ------------------------------------
    menu_reglements = menu.Add(code="reglements_toc", titre="Règlements", icone="money")

    # Règlements
    menu_listes = menu_reglements.Add(titre="Règlements")
    menu_listes.Add(code="liste_reglements", titre="Liste des règlements", icone="file-text-o")
    menu_listes.Add(code="liste_detaillee_reglements", titre="Liste détaillée des règlements", icone="file-text-o")
    menu_listes.Add(code="reglements_lot_factures", titre="Liste des règlements associés à un lot de factures", icone="file-text-o")
    menu_listes.Add(code="liste_recus", titre="Liste des reçus de règlements", icone="file-text-o")
    menu_listes.Add(code="liste_paiements", titre="Liste des paiements en ligne", icone="file-text-o")

    # Ventilation
    menu_ventilation = menu_reglements.Add(titre="Ventilation")
    menu_ventilation.Add(code="detail_ventilations_reglements", titre="Détail des ventilations des règlements", icone="file-text-o")
    menu_ventilation.Add(code="edition_ventilations_reglements", titre="Edition des ventilations des règlements", icone="file-text-o")
    menu_ventilation.Add(code="corriger_ventilation", titre="Corriger la ventilation", icone="file-text-o")

    # Dépôts
    menu_depots_reglements = menu_reglements.Add(titre="Dépôts de règlements")
    menu_depots_reglements.Add(code="liste_reglements_disponibles", titre="Liste des règlements non déposés", icone="file-text-o")
    menu_depots_reglements.Add(code="depots_reglements_liste", titre="Dépôts de règlements", icone="file-text-o")
    menu_depots_reglements.Add(code="detail_prestations_depot", titre="Détail des prestations d'un dépôt", icone="file-text-o")
    menu_depots_reglements.Add(code="detail_ventilations_depots", titre="Détail des ventilations des dépôts", icone="file-text-o")

    # Analyse
    menu_analyse_reglements = menu_reglements.Add(titre="Analyse")
    menu_analyse_reglements.Add(code="synthese_modes_reglements", titre="Synthèse des modes de règlements", icone="file-text-o")
    menu_analyse_reglements.Add(code="statistiques_reglements", titre="Statistiques des règlements", icone="file-text-o")


    # ------------------------------------ Comptabilité ------------------------------------
    menu_comptabilite = menu.Add(code="comptabilite_toc", titre="Comptabilité", icone="line-chart")

    # Vue d'ensemble
    menu_comptabilite_synthese = menu_comptabilite.Add(titre="Vue d'ensemble")
    menu_comptabilite_synthese.Add(code="comptabilite_tableau_bord", titre="Synthèse comptable", icone="file-text-o")

    # Trésorerie
    menu_comptabilite_tresorerie = menu_comptabilite.Add(titre="Trésorerie")
    menu_comptabilite_tresorerie.Add(code="comptabilite_liste_comptes", titre="Liste des comptes", icone="file-text-o")
    menu_comptabilite_tresorerie.Add(code="operations_tresorerie_liste", titre="Liste des opérations de trésorerie", icone="file-text-o")
    menu_comptabilite_tresorerie.Add(code="operations_recurrentes_liste", titre="Liste des opérations récurrentes", icone="file-text-o")
    menu_comptabilite_tresorerie.Add(code="depots_tresorerie", titre="Reprise des dépôts de règlements", icone="file-text-o")
    menu_comptabilite_tresorerie.Add(code="virements_liste", titre="Liste des virements", icone="file-text-o")
    menu_comptabilite_tresorerie.Add(code="rapprochements_liste", titre="Rapprochement bancaire", icone="file-text-o")
    menu_comptabilite_tresorerie.Add(code="suivi_tresorerie", titre="Suivi de la trésorerie", icone="file-text-o")
    menu_comptabilite_tresorerie.Add(code="cloture_exercice", titre="Clôture d'exercice", icone="file-text-o")

    # Budget
    menu_comptabilite_budget = menu_comptabilite.Add(titre="Budget")
    menu_comptabilite_budget.Add(code="operations_budgetaires_liste", titre="Liste des opérations budgétaires", icone="file-text-o")
    menu_comptabilite_budget.Add(code="suivi_budget", titre="Suivi du budget", icone="file-text-o")

    # Editions
    menu_comptabilite_editions = menu_comptabilite.Add(titre="Éditions et exports")
    menu_comptabilite_editions.Add(code="editions_comptables", titre="Éditions comptables", icone="file-text-o")
    menu_comptabilite_editions.Add(code="export_ecritures_tresorerie", titre="Exporter les écritures de trésorerie", icone="file-text-o")

    # Achats
    menu_comptabilite_achats = menu_comptabilite.Add(titre="Gestion des achats")
    menu_comptabilite_achats.Add(code="achats_demandes_liste", titre="Liste des demandes", icone="file-text-o")
    menu_comptabilite_achats.Add(code="achats_articles_liste", titre="Liste des articles", icone="file-text-o")
    menu_comptabilite_achats.Add(code="edition_liste_achats", titre="Edition d'une liste d'achats", icone="file-text-o")
    menu_comptabilite_achats.Add(code="suivi_achats", titre="Suivi des achats", icone="file-text-o")
    menu_comptabilite_achats.Add(code="planning_achats", titre="Planning des achats", icone="file-text-o")


    # ------------------------------------ Collaborateurs ------------------------------------
    menu_collaborateurs = menu.Add(code="collaborateurs_toc", titre="Collaborateurs", icone="users")

    # Liste des collaborateurs
    menu_gestion_collaborateurs = menu_collaborateurs.Add(titre="Collaborateurs")
    menu_gestion_collaborateurs.Add(code="collaborateur_liste", titre="Liste des collaborateurs", icone="file-text-o")
    menu_gestion_collaborateurs.Add(code="importer_collaborateurs", titre="Importer des collaborateurs", icone="file-text-o")
    menu_gestion_collaborateurs.Add(code="pieces_manquantes_collaborateurs", titre="Pièces manquantes", icone="file-text-o")
    menu_gestion_collaborateurs.Add(code="seance_photo_collaborateurs", titre="Séance photo", icone="file-text-o")

    # Liste des collaborateurs
    menu_gestion_contrats = menu_collaborateurs.Add(titre="Contrats")
    menu_gestion_contrats.Add(code="contrats_liste", titre="Liste des contrats", icone="file-text-o")
    menu_gestion_contrats.Add(code="fusionner_contrats_word", titre="Fusionner des contrats vers Word", icone="file-text-o")

    # Gestion des évènements
    menu_gestion_evenements_collaborateurs = menu_collaborateurs.Add(titre="Evènements")
    menu_gestion_evenements_collaborateurs.Add(code="planning_equipe", titre="Planning général", icone="file-text-o")
    menu_gestion_evenements_collaborateurs.Add(code="planning_individuel", titre="Planning individuel", icone="file-text-o")
    menu_gestion_evenements_collaborateurs.Add(code="soldes_objectifs_collaborateurs", titre="Soldes et reports des objectifs", icone="file-text-o")
    menu_gestion_evenements_collaborateurs.Add(code="appliquer_modele_planning", titre="Appliquer un modèle de planning", icone="file-text-o")
    menu_gestion_evenements_collaborateurs.Add(code="releves_heures_collaborateurs", titre="Relevés mensuels d'heures", icone="file-text-o")

    # Congés et absences
    menu_conges_collaborateurs = menu_collaborateurs.Add(titre="Congés et absences")
    menu_conges_collaborateurs.Add(code="demandes_absences_collaborateurs", titre="Demandes d'absence", icone="file-text-o")
    menu_conges_collaborateurs.Add(code="planning_absences_collaborateurs", titre="Planning des absences", icone="file-text-o")
    menu_conges_collaborateurs.Add(code="compteurs_conges_collaborateurs", titre="Compteurs de congés", icone="file-text-o")
    menu_conges_collaborateurs.Add(code="attestations_conges_collaborateurs", titre="Attestations de congés", icone="file-text-o")
    menu_conges_collaborateurs.Add(code="impression_demandes_absences_collaborateurs", titre="Imprimer des demandes d'absence", icone="file-text-o")
    menu_conges_collaborateurs.Add(code="heures_declarees_collaborateurs", titre="Heures déclarées", icone="file-text-o")

    # Editions
    menu_editions_collaborateurs = menu_collaborateurs.Add(titre="Editions")
    menu_editions_collaborateurs.Add(code="edition_liste_collaborateurs", titre="Listing des collaborateurs", icone="file-text-o")
    menu_editions_collaborateurs.Add(code="fiches_collaborateurs", titre="Fiches des collaborateurs", icone="file-text-o")
    menu_editions_collaborateurs.Add(code="trombinoscope_collaborateurs", titre="Trombinoscope", icone="file-text-o")
    menu_editions_collaborateurs.Add(code="liste_telephonique_collaborateurs", titre="Liste téléphonique", icone="file-text-o")
    menu_editions_collaborateurs.Add(code="etiquettes_collaborateurs", titre="Etiquettes et badges", icone="file-text-o")
    menu_editions_collaborateurs.Add(code="registre_personnel_collaborateurs", titre="Registre unique du personnel", icone="file-text-o")
    menu_editions_collaborateurs.Add(code="etat_qualifications_collaborateurs", titre="Etat des qualifications", icone="file-text-o")

    # Analyse
    menu_analyse_collaborateurs = menu_collaborateurs.Add(titre="Analyse")
    menu_analyse_collaborateurs.Add(code="statistiques_evenements_collaborateurs", titre="Statistiques des évènements", icone="file-text-o")
    menu_analyse_collaborateurs.Add(code="encadrement_collaborateurs", titre="Taux d'encadrement", icone="file-text-o")
    menu_analyse_collaborateurs.Add(code="variables_paie_collaborateurs", titre="Éléments variables de paie", icone="file-text-o")



    # ------------------------------------ Aide ------------------------------------
    menu_aide = menu.Add(code="aide_accueil", titre="Aide", icone="support", toujours_afficher=True)


    # ---------------------------------- Plugins ----------------------------------

    for nom_plugin in settings.PLUGINS:
        module = importlib.import_module("plugins.%s.apps" % nom_plugin)
        app_config = getattr(module, nom_plugin)
        menu_plugin = menu.Add(code="%s_toc" % nom_plugin, titre=app_config.titre, icone=getattr(app_config, "icone", "puzzle-piece"), toujours_afficher=True)
        for titre_rubrique, items_rubrique in app_config.menu:
            rubrique = menu_plugin.Add(titre=titre_rubrique)
            for item in items_rubrique:
                rubrique.Add(code=item["url"], titre=item["titre"], icone=item.get("icone", "file-text-o"))


    if user:
        # Suppression des menus vides
        suppressions_rubriques = []
        for rubrique in menu.children:

            # Suppression des sous-rubriques vides
            suppressions_sousrubriques = []
            for sous_rubrique in rubrique.children:
                if not sous_rubrique.children and not sous_rubrique.toujours_afficher:
                    suppressions_sousrubriques.append(sous_rubrique)
            [rubrique.children.remove(item) for item in suppressions_sousrubriques]

            # Suppression des rubriques vides
            if not rubrique.children and not rubrique.toujours_afficher:
                suppressions_rubriques.append(rubrique)
        [menu.children.remove(item) for item in suppressions_rubriques]

    return menu




class Menu():
    def __init__(self, parent=None, code="", titre="", icone=None, url=None, user=None, toujours_afficher=False, compatible_demo=True, masquer=False, force_permissions=False, args=None):
        self.parent = parent
        self.code = code
        self.titre = titre
        self.icone = icone
        self.url = url
        self.args = args
        self.children = []
        self.user = user
        self.toujours_afficher = toujours_afficher
        self.compatible_demo = compatible_demo
        self.masquer = masquer
        self.force_permissions = force_permissions

        # Informations d'affichage (pages sommaires, favoris)
        self.nature = "a"
        self.description = menu_infos.DESCRIPTIONS_MENUS.get(code, "")
        if code in menu_infos.COMMANDES:
            self.icone, self.nature, self.description = menu_infos.COMMANDES[code]
        self.nouveau = menu_infos.Est_nouveau(code)
        if not code and titre:
            self.icone = menu_infos.ICONES_RUBRIQUES.get(titre, "folder-o")

    def __repr__(self):
        return "<Menu '%s'>" % self.titre

    def GetParent(self):
        return self.parent

    def Add(self, code="", titre="", icone="", url=None, toujours_afficher=False, compatible_demo=True, args=None, superutilisateur_only=False, masquer=False):
        # Créer l'objet menu
        menu = Menu(self, code=code, titre=titre, icone=icone, url=url, args=args, user=self.user, compatible_demo=compatible_demo, toujours_afficher=toujours_afficher, masquer=masquer, force_permissions=self.force_permissions)
        
        afficher = True # Par défaut, on affiche tout
        
        # Si on n'est pas en mode force_permissions pour générer les permissions, on vérifie si l'on doit ou non afficher le menu
        if not self.force_permissions:
            afficher = not code or not self.user or toujours_afficher or code.endswith("_toc") or self.user.has_perm("core.%s" % code)
            
            if masquer or (self.user and superutilisateur_only and not self.user.is_superuser):
                afficher = False
    
        if afficher:
            self.children.append(menu)
        return menu

    def GetUrl(self):
        if self.args:
            return reverse_lazy(self.code, args=self.args)
        return reverse_lazy(self.code)

    def GetChildren(self):
        return self.children

    def GetChildrenParts(self):
        """ Divise la liste des items en 2 colonnes """
        liste = copy.copy(self.GetChildren())
        nbre_parts = 2
        for i in range(0, nbre_parts):
            yield liste[i::nbre_parts]
        return liste

    def GetBrothers(self):
        brothers = copy.copy(self.parent.children)
        brothers.remove(self)
        return brothers

    def HasChildren(self):
        return len(self.children) > 0

    def Find(self, code=""):
        def boucle(children):
            for child in children:
                if child.code == code:
                    return child
                resultat = boucle(child.GetChildren())
                if resultat != None :
                    return resultat
        return boucle(self.GetChildren())

    def GetMenuRacine(self):
        """ Renvoie le menu de premier niveau (ex : Consommations) auquel appartient l'item """
        menu = self
        while menu.parent and menu.parent.parent:
            menu = menu.parent
        return menu

    def GetCommandes(self):
        """ Renvoie toutes les commandes (items avec code) contenues dans ce menu """
        liste = []
        for child in self.GetChildren():
            if child.code and not child.HasChildren():
                liste.append(child)
            liste.extend(child.GetCommandes())
        return liste

    def GetBreadcrumb(self):
        breadcrumb = [self,]

        def boucle(menu):
            parent = menu.GetParent()
            breadcrumb.append(parent)
            if parent.GetParent() != None:
                boucle(menu=parent)

        boucle(menu=self)
        breadcrumb.reverse()

        return breadcrumb[1:]
