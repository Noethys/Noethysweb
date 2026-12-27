# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.urls import include, path
from django.views.generic import RedirectView
from core.views import toc
from core.decorators import secure_ajax
from individus.views import liste_pieces_manquantes, liste_pieces_fournies, liste_regimes_caisses, liste_codes_comptables, suivi_inscriptions, \
                            importation_photos, liste_anniversaires, liste_quotients, etiquettes, etiquettes_familles, etiquettes_individus, \
                            inscriptions_scolaires, scolarites, inscriptions_liste, inscriptions_liste_attente, inscriptions_liste_refus, inscriptions_impression, inscriptions_email, liste_comptes_internet, \
                            individus_detaches_liste, liste_mandats, liste_questionnaires_familles, liste_questionnaires_individus, liste_contacts_urgence, \
                            liste_regimes_alimentaires, liste_maladies, liste_informations, individus_doublons_liste, liste_familles_sans_inscriptions, \
                            edition_contacts, edition_renseignements, edition_informations, liste_photos_manquantes, seance_photo, recherche_avancee, inscriptions_modifier, \
                            liste_titulaires_helios, inscriptions_activite_liste, effacer_familles, liste_transports, liste_progtransports, inscriptions_changer_groupe, inscriptions_fusionner, \
                            abonnes_listes_diffusion, abonnes_listes_diffusion_ajouter, liste_mails, imprimer_liste_inscrits, sondages_reponses, certifications, \
                            certifications_individus, certifications_familles, inscriptions_saisir_lot, inscriptions_assistant_lot, assistant_rentree_scolaire, importer_individus, importer_quotients, \
                            liste_vaccinations_manquantes, etat_transports, liste_assurances

urlpatterns = [

    # Table des matières
    path('individus/', toc.Toc.as_view(menu_code="individus_toc"), name='individus_toc'),

    # # Individus
    # path('individus/individus/liste', individu.Liste.as_view(), name='individu_liste'),
    # path('individus/individus/ajouter/<int:idfamille>', famille_ajouter.Ajouter_individu.as_view(), name='individu_ajouter'),
    # path('individus/individus/supprimer/<int:idfamille>/<int:idindividu>', famille_ajouter.Supprimer_individu.as_view(), name='individu_supprimer'),
    # path('individus/individus/resume/<int:idfamille>/<int:idindividu>', individu.Resume.as_view(), name='individu_resume'),

    path('individus/individus_detaches/liste', individus_detaches_liste.Liste.as_view(), name='individus_detaches_liste'),
    path('individus/individus_detaches/supprimer/<int:pk>', individus_detaches_liste.Supprimer.as_view(), name='individus_detaches_supprimer'),
    path('individus/individus_doublons/liste', individus_doublons_liste.Liste.as_view(), name='individus_doublons_liste'),
    path('individus/recherche_avancee', recherche_avancee.View.as_view(), name='individus_recherche_avancee'),
    path('individus/effacer_familles', effacer_familles.Liste.as_view(), name='effacer_familles'),
    path('individus/importer_individus', importer_individus.View.as_view(), name='importer_individus'),

    # Inscriptions
    path('individus/inscriptions', inscriptions_liste.Liste.as_view(), name='inscriptions_liste'),
    path('individus/inscriptions/liste/attente/<str:filtre>', inscriptions_liste_attente.Liste.as_view(), name='inscriptions_liste_attente'),
    path('individus/inscriptions/liste/refus/<str:filtre>', inscriptions_liste_refus.Liste.as_view(), name='inscriptions_liste_refus'),
    path('individus/inscriptions/liste/<slug:statut>/<str:filtre>', inscriptions_liste.Liste.as_view(), name='inscriptions_liste'),
    path('individus/inscriptions/ajouter', inscriptions_liste.Ajouter.as_view(), name='inscriptions_ajouter'),
    path('individus/inscriptions/modifier/<int:pk>', inscriptions_liste.Modifier.as_view(), name='inscriptions_modifier'),
    path('individus/inscriptions/supprimer/<int:pk>', inscriptions_liste.Supprimer.as_view(), name='inscriptions_supprimer'),
    path('individus/inscriptions/supprimer_plusieurs/<str:listepk>', inscriptions_liste.Supprimer_plusieurs.as_view(), name='inscriptions_supprimer_plusieurs'),

    path('individus/inscriptions_impression', inscriptions_impression.Liste.as_view(), name='inscriptions_impression'),
    path('individus/inscriptions_email', inscriptions_email.Liste.as_view(), name='inscriptions_email'),
    path('individus/imprimer_liste_inscrits', imprimer_liste_inscrits.View.as_view(), name='imprimer_liste_inscrits'),
    # Anciennes pages intégrées à la liste des inscriptions
    path('individus/liste_inscriptions_attente', RedirectView.as_view(pattern_name="inscriptions_liste_attente"), {"filtre": "0"}),
    path('individus/liste_inscriptions_refus', RedirectView.as_view(pattern_name="inscriptions_liste_refus"), {"filtre": "0"}),
    path('individus/suivi_inscriptions', suivi_inscriptions.View.as_view(), name='suivi_inscriptions'),
    path('individus/liste_familles_sans_inscriptions', liste_familles_sans_inscriptions.Liste.as_view(), name='liste_familles_sans_inscriptions'),

    path('individus/inscriptions_activite', inscriptions_activite_liste.Liste.as_view(), name='inscriptions_activite_liste'),
    path('individus/inscriptions_activite/<str:activite>', inscriptions_activite_liste.Liste.as_view(), name='inscriptions_activite_liste'),
    path('individus/inscriptions_activite/<str:activite>/<str:groupe>', inscriptions_activite_liste.Liste.as_view(), name='inscriptions_activite_liste'),
    path('individus/inscriptions_activite/ajouter/<str:activite>', inscriptions_activite_liste.Ajouter.as_view(), name='inscriptions_activite_ajouter'),
    path('individus/inscriptions_activite/modifier/<str:activite>/<int:pk>', inscriptions_activite_liste.Modifier.as_view(), name='inscriptions_activite_modifier'),
    path('individus/inscriptions_activite/supprimer/<str:activite>/<int:pk>', inscriptions_activite_liste.Supprimer.as_view(), name='inscriptions_activite_supprimer'),
    path('individus/inscriptions_activite/supprimer_plusieurs/<str:activite>/<str:listepk>', inscriptions_activite_liste.Supprimer_plusieurs.as_view(), name='inscriptions_activite_supprimer_plusieurs'),
    path('individus/inscriptions_activite/<str:activite>/<str:groupe>/<slug:statut>', inscriptions_activite_liste.Liste.as_view(), name='inscriptions_activite_liste'),

    path('individus/inscriptions_modifier/selection_activite', inscriptions_modifier.Selection_activite.as_view(), name='inscriptions_modifier'),
    path('individus/inscriptions_modifier/liste/<int:idactivite>', inscriptions_modifier.Liste.as_view(), name='inscriptions_modifier_liste'),

    path('individus/inscriptions_changer_groupe', inscriptions_changer_groupe.View.as_view(), name='inscriptions_changer_groupe'),
    path('individus/inscriptions_changer_groupe/liste/<int:idactivite>', inscriptions_changer_groupe.Ancienne_liste, name='inscriptions_changer_groupe_liste'),
    path('individus/inscriptions_fusionner', inscriptions_fusionner.View.as_view(), name='inscriptions_fusionner'),

    path('individus/inscriptions_saisir_lot/selection_activite', inscriptions_saisir_lot.Selection_activite.as_view(), name='inscriptions_saisir_lot'),
    path('individus/inscriptions_saisir_lot/liste/<int:idactivite>', inscriptions_saisir_lot.Liste.as_view(), name='inscriptions_saisir_lot_liste'),
    path('individus/inscriptions_assistant_lot', inscriptions_assistant_lot.View.as_view(), name='inscriptions_assistant_lot'),

    # Inscriptions scolaires
    path('individus/inscriptions_scolaires', inscriptions_scolaires.Liste.as_view(), name='inscriptions_scolaires_liste'),
    path('individus/inscriptions_scolaires/<int:idclasse>', inscriptions_scolaires.Liste.as_view(), name='inscriptions_scolaires_liste'),
    path('individus/assistant_rentree_scolaire', assistant_rentree_scolaire.View.as_view(), name='assistant_rentree_scolaire'),
    path('individus/inscriptions_scolaires/ajouter/<int:idclasse>', inscriptions_scolaires.Ajouter.as_view(), name='inscriptions_scolaires_ajouter'),
    path('individus/inscriptions_scolaires/ajouter_plusieurs/<int:idclasse>', inscriptions_scolaires.Ajouter_plusieurs.as_view(), name='inscriptions_scolaires_ajouter_plusieurs'),
    path('individus/inscriptions_scolaires/modifier/<int:idclasse>/<int:pk>', inscriptions_scolaires.Modifier.as_view(), name='inscriptions_scolaires_modifier'),
    path('individus/inscriptions_scolaires/supprimer/<int:idclasse>/<int:pk>', inscriptions_scolaires.Supprimer.as_view(), name='inscriptions_scolaires_supprimer'),
    path('individus/inscriptions_scolaires/supprimer_plusieurs/<int:idclasse>/<str:listepk>', inscriptions_scolaires.Supprimer_plusieurs.as_view(), name='inscriptions_scolaires_plusieurs'),

    # Etapes de scolarité
    path('individus/scolarites', scolarites.Liste.as_view(), name='scolarites_liste'),
    path('individus/scolarites/ajouter', scolarites.Ajouter.as_view(), name='scolarites_ajouter'),
    path('individus/scolarites/modifier/<int:pk>', scolarites.Modifier.as_view(), name='scolarites_modifier'),
    path('individus/scolarites/supprimer/<int:pk>', scolarites.Supprimer.as_view(), name='scolarites_supprimer'),

    # Pièces
    path('individus/liste_pieces_manquantes', liste_pieces_manquantes.Liste.as_view(), name='liste_pieces_manquantes'),
    path('individus/liste_pieces_fournies', liste_pieces_fournies.Liste.as_view(), name='liste_pieces_fournies'),
    path('individus/pieces_supprimer_plusieurs/<str:listepk>', liste_pieces_fournies.Supprimer_plusieurs.as_view(), name='pieces_supprimer_plusieurs'),
    path('individus/pieces_purger', liste_pieces_fournies.Purger.as_view(), name='pieces_purger'),

    # Informations
    path('individus/edition_renseignements', edition_renseignements.Liste.as_view(), name='edition_renseignements'),

    path('individus/liste_anniversaires', liste_anniversaires.View.as_view(), name='liste_anniversaires'),
    path('individus/liste_regimes_caisses', liste_regimes_caisses.Liste.as_view(), name='liste_regimes_caisses'),
    path('individus/liste_quotients', liste_quotients.Liste.as_view(), name='liste_quotients'),
    path('individus/importer_quotients', importer_quotients.View.as_view(), name='importer_quotients'),
    path('individus/liste_codes_comptables', liste_codes_comptables.Liste.as_view(), name='liste_codes_comptables'),
    path('individus/liste_titulaires_helios', liste_titulaires_helios.Liste.as_view(), name='liste_titulaires_helios'),

    path('individus/mandats/liste', liste_mandats.Liste.as_view(), name='mandats_liste'),
    path('individus/mandats/creer', liste_mandats.Creer.as_view(), name='mandats_creer'),
    path('individus/mandats/ajouter/<int:idfamille>', liste_mandats.Ajouter.as_view(), name='mandats_ajouter'),
    path('individus/mandats/modifier/<int:pk>', liste_mandats.Modifier.as_view(), name='mandats_modifier'),
    path('individus/mandats/supprimer/<int:pk>', liste_mandats.Supprimer.as_view(), name='mandats_supprimer'),

    path('individus/contacts/liste', liste_contacts_urgence.Liste.as_view(), name='contacts_urgence_liste'),
    path('individus/contacts/modifier/<int:pk>', liste_contacts_urgence.Modifier.as_view(), name='contacts_urgence_modifier'),
    path('individus/contacts/supprimer/<int:pk>', liste_contacts_urgence.Supprimer.as_view(), name='contacts_urgence_supprimer'),

    path('individus/edition_contacts', edition_contacts.View.as_view(), name='edition_contacts'),

    path('individus/regimes_alimentaires/liste', liste_regimes_alimentaires.Liste.as_view(), name='regimes_alimentaires_liste'),
    path('individus/regimes_alimentaires/modifier/<int:pk>', liste_regimes_alimentaires.Modifier.as_view(), name='regimes_alimentaires_modifier'),

    path('individus/maladies/liste', liste_maladies.Liste.as_view(), name='maladies_liste'),
    path('individus/maladies/modifier/<int:pk>', liste_maladies.Modifier.as_view(), name='maladies_modifier'),

    path('individus/informations/liste', liste_informations.Liste.as_view(), name='informations_liste'),
    path('individus/informations/modifier/<int:pk>', liste_informations.Modifier.as_view(), name='informations_modifier'),
    path('individus/informations/supprimer/<int:pk>', liste_informations.Supprimer.as_view(), name='informations_supprimer'),

    path('individus/liste_vaccinations_manquantes', liste_vaccinations_manquantes.Liste.as_view(), name='liste_vaccinations_manquantes'),

    path('individus/assurances/liste', liste_assurances.Liste.as_view(), name='liste_assurances'),
    path('individus/assurances/supprimer/<int:pk>', liste_assurances.Supprimer.as_view(), name='assurances_supprimer'),
    path('individus/assurances/supprimer_plusieurs/<str:listepk>', liste_assurances.Supprimer_plusieurs.as_view(), name='assurances_supprimer_plusieurs'),
    path('individus/assurances/purger', liste_assurances.Purger.as_view(), name='assurances_purger'),
    path('individus/assurances/previsualiser_purge', secure_ajax(liste_assurances.Previsualiser_purge, "liste_assurances"), name='ajax_previsualiser_purge_assurances'),

    path('individus/edition_informations', edition_informations.View.as_view(), name='edition_informations'),

    path('individus/mails/liste', liste_mails.Liste.as_view(), name='mails_liste'),

    path('individus/certifications_individus', certifications_individus.Liste.as_view(), name='certifications_individus'),
    path('individus/certifications_familles', certifications_familles.Liste.as_view(), name='certifications_familles'),

    # Abonnés aux listes de diffusion
    path('individus/abonnes_listes_diffusion/liste', abonnes_listes_diffusion.Liste.as_view(), name='abonnes_listes_diffusion_liste'),
    path('individus/abonnes_listes_diffusion/liste/<str:categorie>', abonnes_listes_diffusion.Liste.as_view(), name='abonnes_listes_diffusion_liste'),
    path('individus/abonnes_listes_diffusion/supprimer/<str:categorie>/<int:pk>', abonnes_listes_diffusion.Supprimer.as_view(), name='abonnes_listes_diffusion_supprimer'),
    path('individus/abonnes_listes_diffusion/supprimer_plusieurs/<int:idliste_diffusion>/<str:listepk>', abonnes_listes_diffusion.Supprimer_plusieurs.as_view(), name='abonnes_listes_diffusion_supprimer_plusieurs'),
    path('individus/abonnes_listes_diffusion/ajouter/<int:idliste_diffusion>', abonnes_listes_diffusion_ajouter.Liste.as_view(), name='abonnes_listes_diffusion_ajouter'),

    # photos
    path('individus/liste_photos_manquantes', liste_photos_manquantes.Liste.as_view(), name='liste_photos_manquantes'),
    path('individus/importation_photos', importation_photos.View.as_view(), name='importation_photos'),
    path('individus/importation_photos/<str:uuid_lot>', importation_photos.View.as_view(), name='importation_photos'),
    path('individus/seance_photo', seance_photo.View.as_view(), name='seance_photo'),

    path('individus/liste_comptes_internet', liste_comptes_internet.Liste.as_view(), name='liste_comptes_internet'),

    path('individus/questionnaires/familles/liste', liste_questionnaires_familles.Liste.as_view(), name='questionnaires_familles_liste'),
    path('individus/questionnaires/familles/liste/<str:categorie>', liste_questionnaires_familles.Liste.as_view(), name='questionnaires_familles_liste'),
    path('individus/questionnaires/individus/liste', liste_questionnaires_individus.Liste.as_view(), name='questionnaires_individus_liste'),
    path('individus/questionnaires/individus/liste/<str:categorie>', liste_questionnaires_individus.Liste.as_view(), name='questionnaires_individus_liste'),

    # Sondages
    path('individus/sondages/tableau', sondages_reponses.Tableau.as_view(), name='sondages_reponses_tableau'),
    path('individus/sondages/tableau/<int:idsondage>', sondages_reponses.Tableau.as_view(), name='sondages_reponses_tableau'),
    path('individus/sondages/resume', sondages_reponses.Resume.as_view(), name='sondages_reponses_resume'),
    path('individus/sondages/resume/<int:idsondage>', sondages_reponses.Resume.as_view(), name='sondages_reponses_resume'),
    path('individus/sondages/detail', sondages_reponses.Detail.as_view(), name='sondages_reponses_detail'),
    path('individus/sondages/detail/<int:idsondage>', sondages_reponses.Detail.as_view(), name='sondages_reponses_detail'),
    path('individus/sondages/detail/<int:idsondage>/<int:index>', sondages_reponses.Detail.as_view(), name='sondages_reponses_detail'),

    # Impression
    path('individus/etiquettes_individus', etiquettes_individus.Liste.as_view(), name='etiquettes_individus'),
    path('individus/etiquettes_familles', etiquettes_familles.Liste.as_view(), name='etiquettes_familles'),

    # Programmations de transports
    path('individus/prog_transports', liste_progtransports.Liste.as_view(), name='progtransports_liste'),
    path('individus/prog_transports/ajouter', liste_progtransports.Ajouter.as_view(), name='progtransports_ajouter'),
    path('individus/prog_transports/modifier/<int:pk>', liste_progtransports.Modifier.as_view(), name='progtransports_modifier'),
    path('individus/prog_transports/supprimer/<int:pk>', liste_progtransports.Supprimer.as_view(), name='progtransports_supprimer'),

    # Transports
    path('individus/transports', liste_transports.Liste.as_view(), name='transports_liste'),
    path('individus/transports/ajouter', liste_transports.Ajouter.as_view(), name='transports_ajouter'),
    path('individus/transports/modifier/<int:pk>', liste_transports.Modifier.as_view(), name='transports_modifier'),
    path('individus/transports/supprimer/<int:pk>', liste_transports.Supprimer.as_view(), name='transports_supprimer'),

    # Etat des transports
    path('individus/etat_transports', etat_transports.View.as_view(), name='etat_transports'),

    # AJAX
    path('individus/get_suivi_inscriptions', secure_ajax(suivi_inscriptions.Get_suivi_inscriptions), name='ajax_get_suivi_inscriptions'),
    path('individus/get_tarifs_activites', secure_ajax(suivi_inscriptions.Get_tarifs_activite), name='ajax_get_tarifs_activite'),
    path('individus/get_form_activites', secure_ajax(suivi_inscriptions.Get_form_activites), name='ajax_get_form_activites'),
    path('individus/valider_form_activites', secure_ajax(suivi_inscriptions.Valider_form_activites), name='ajax_valider_form_activites'),
    path('individus/suivi_inscriptions/exporter_excel', secure_ajax(suivi_inscriptions.Exporter_excel), name='ajax_suivi_inscriptions_exporter_excel'),
    path('individus/importation_photos/analyse/get_individus', secure_ajax(importation_photos.Get_individus, "importation_photos"), name='ajax_importation_photos_get_individus'),
    path('individus/liste_anniversaires/generer_pdf', secure_ajax(liste_anniversaires.Generer_pdf, "liste_anniversaires"), name='ajax_liste_anniversaires_generer_pdf'),
    path('individus/etiquettes_impression_pdf', secure_ajax(etiquettes.Impression_pdf, "etiquettes_individus"), name='ajax_etiquettes_impression_pdf'),
    path('individus/inscriptions_scolaires/get_periodes', secure_ajax(inscriptions_scolaires.Get_periodes), name='ajax_inscriptions_scolaires_get_periodes'),
    path('individus/inscriptions_scolaires/get_classes', secure_ajax(inscriptions_scolaires.Get_classes), name='ajax_inscriptions_scolaires_get_classes'),
    path('individus/inscriptions_scolaires/rechercher', secure_ajax(inscriptions_scolaires.Rechercher_eleves), name='ajax_inscriptions_scolaires_rechercher'),
    path('individus/inscriptions_scolaires/ajouter_eleves', secure_ajax(inscriptions_scolaires.Ajouter_eleves), name='ajax_inscriptions_scolaires_ajouter_eleves'),
    path('individus/inscriptions_scolaires/sans_classe', secure_ajax(inscriptions_scolaires.Get_sans_classe), name='ajax_inscriptions_scolaires_sans_classe'),
    path('individus/inscriptions_scolaires/eleves_classes', secure_ajax(inscriptions_scolaires.Get_eleves_classes), name='ajax_inscriptions_scolaires_eleves_classes'),
    path('individus/inscriptions_scolaires/changer_classe', secure_ajax(inscriptions_scolaires.Changer_classe), name='ajax_inscriptions_scolaires_changer_classe'),
    path('individus/inscriptions_scolaires/changer_niveau', secure_ajax(inscriptions_scolaires.Changer_niveau), name='ajax_inscriptions_scolaires_changer_niveau'),
    path('individus/inscriptions_scolaires/cloturer', secure_ajax(inscriptions_scolaires.Cloturer), name='ajax_inscriptions_scolaires_cloturer'),
    path('individus/inscriptions_scolaires/exporter_compte_rendu', secure_ajax(inscriptions_scolaires.Exporter_compte_rendu), name='ajax_inscriptions_scolaires_exporter_compte_rendu'),
    path('individus/inscriptions_scolaires/liste_classe', secure_ajax(inscriptions_scolaires.Liste_classe), name='ajax_inscriptions_scolaires_liste_classe'),
    path('individus/inscriptions_scolaires/liste_croisee', secure_ajax(inscriptions_scolaires.Liste_croisee), name='ajax_inscriptions_scolaires_liste_croisee'),
    path('individus/inscriptions_scolaires/trombinoscope', secure_ajax(inscriptions_scolaires.Trombinoscope), name='ajax_inscriptions_scolaires_trombinoscope'),
    path('individus/inscriptions_impression_pdf', secure_ajax(inscriptions_impression.Impression_pdf, "inscriptions_impression"), name='ajax_inscriptions_impression_pdf'),
    path('individus/inscriptions_email_pdf', secure_ajax(inscriptions_email.Impression_pdf, "inscriptions_email"), name='ajax_inscriptions_email_pdf'),
    path('individus/comptes_internet_email', secure_ajax(liste_comptes_internet.Envoyer_email), name='ajax_comptes_internet_email'),
    path('individus/comptes_internet_desactiver', secure_ajax(liste_comptes_internet.Desactiver), name='ajax_comptes_internet_desactiver'),
    path('individus/comptes_internet_activer', secure_ajax(liste_comptes_internet.Activer), name='ajax_comptes_internet_activer'),
    path('individus/comptes_internet_reinitialiser_mdp', secure_ajax(liste_comptes_internet.Reinitialiser_mdp), name='ajax_comptes_internet_reinitialiser_mdp'),
    path('individus/comptes_internet_imposer_changement_mdp', secure_ajax(liste_comptes_internet.Imposer_changement_mdp), name='ajax_comptes_internet_imposer_changement_mdp'),
    path('individus/comptes_internet_reinitialiser_identifiant', secure_ajax(liste_comptes_internet.Reinitialiser_identifiant), name='ajax_comptes_internet_reinitialiser_identifiant'),
    path('individus/informations/modifier_diffusion/', secure_ajax(liste_informations.Modifier_diffusion, "informations_liste"), name='ajax_modifier_diffusion_information'),
    path('individus/importer_photos_individus', secure_ajax(importation_photos.Importer_photos_individus), name="ajax_importer_photos_individus"),
    path('individus/seance_photo/enregistrer', secure_ajax(seance_photo.Enregistrer_photo), name="ajax_seance_photo_enregistrer"),
    path('individus/edition_contacts/generer_pdf', secure_ajax(edition_contacts.Generer_pdf, "edition_contacts"), name='ajax_edition_contacts_generer_pdf'),
    path('individus/edition_renseignements/generer_pdf', secure_ajax(edition_renseignements.Generer_pdf, "edition_renseignements"), name='ajax_edition_renseignements_generer_pdf'),
    path('individus/edition_renseignements/exporter_xlsx', secure_ajax(edition_renseignements.Exporter_xlsx, "edition_renseignements"), name='ajax_edition_renseignements_exporter_xlsx'),
    path('individus/edition_informations/generer_pdf', secure_ajax(edition_informations.Generer_pdf, "edition_informations"), name='ajax_edition_informations_generer_pdf'),
    path('individus/inscriptions_modifier', secure_ajax(inscriptions_modifier.Appliquer, "inscriptions_modifier"), name='ajax_inscriptions_modifier'),
    path('individus/inscriptions_activite_changer_statut', secure_ajax(inscriptions_activite_liste.Changer_statut, ("inscriptions_activite_liste", "inscriptions_liste")), name='ajax_inscriptions_activite_changer_statut'),
    path('individus/inscriptions_activite_ecrire_familles', secure_ajax(inscriptions_activite_liste.Ecrire_familles, ("inscriptions_activite_liste", "inscriptions_liste")), name='ajax_inscriptions_activite_ecrire_familles'),
    path('individus/liste_titulaires_helios/generer_tiers_solidaires', secure_ajax(liste_titulaires_helios.Generer_tiers_solidaires, "liste_titulaires_helios"), name='ajax_liste_titulaires_helios_generer_tiers_solidaires'),
    path('individus/effacer_familles_effacer', secure_ajax(effacer_familles.Effacer, "effacer_familles"), name='ajax_effacer_familles'),
    path('individus/inscriptions_changer_groupe/infos', secure_ajax(inscriptions_changer_groupe.Get_infos_activite), name='ajax_inscriptions_changer_groupe_infos'),
    path('individus/inscriptions_changer_groupe/apercu', secure_ajax(inscriptions_changer_groupe.Get_apercu), name='ajax_inscriptions_changer_groupe_apercu'),
    path('individus/inscriptions_changer_groupe/appliquer', secure_ajax(inscriptions_changer_groupe.Appliquer), name='ajax_inscriptions_changer_groupe'),
    path('individus/inscriptions_changer_groupe/annuler', secure_ajax(inscriptions_changer_groupe.Annuler), name='ajax_inscriptions_changer_groupe_annuler'),
    path('individus/inscriptions_fusionner/liste', secure_ajax(inscriptions_fusionner.Get_liste), name='ajax_inscriptions_fusionner_liste'),
    path('individus/inscriptions_fusionner/apercu', secure_ajax(inscriptions_fusionner.Get_apercu), name='ajax_inscriptions_fusionner_apercu'),
    path('individus/inscriptions_fusionner/appliquer', secure_ajax(inscriptions_fusionner.Appliquer), name='ajax_inscriptions_fusionner'),
    path('individus/liste_pieces_manquantes_email', secure_ajax(liste_pieces_manquantes.Envoi_emails, "liste_pieces_manquantes"), name='ajax_liste_pieces_manquantes_emails'),
    path('individus/imprimer_liste_inscrits/generer_pdf', secure_ajax(imprimer_liste_inscrits.Generer_pdf, "imprimer_liste_inscrits"), name='ajax_imprimer_liste_inscrits_generer_pdf'),
    path('individus/imprimer_liste_inscrits/exporter_xlsx', secure_ajax(imprimer_liste_inscrits.Exporter_xlsx, "imprimer_liste_inscrits"), name='ajax_imprimer_liste_inscrits_exporter_xlsx'),
    path('individus/imprimer_liste_inscrits/get_groupes', secure_ajax(imprimer_liste_inscrits.Get_groupes, "imprimer_liste_inscrits"), name='ajax_imprimer_liste_inscrits_get_groupes'),
    path('individus/certifications_reinitialiser', secure_ajax(certifications.Reinitialiser, "etiquettes_individus"), name='ajax_certifications_reinitialiser'),
    path('individus/inscriptions_saisir_lot', secure_ajax(inscriptions_saisir_lot.Appliquer, "inscriptions_saisir_lot"), name='ajax_inscriptions_saisir_lot'),
    path('individus/assistant_rentree_scolaire/ecole', secure_ajax(assistant_rentree_scolaire.Get_ecole), name='ajax_assistant_rentree_scolaire_ecole'),
    path('individus/assistant_rentree_scolaire/classes', secure_ajax(assistant_rentree_scolaire.Get_classes), name='ajax_assistant_rentree_scolaire_classes'),
    path('individus/assistant_rentree_scolaire/eleves', secure_ajax(assistant_rentree_scolaire.Get_eleves), name='ajax_assistant_rentree_scolaire_eleves'),
    path('individus/assistant_rentree_scolaire/nouveaux', secure_ajax(assistant_rentree_scolaire.Rechercher_nouveaux), name='ajax_assistant_rentree_scolaire_nouveaux'),
    path('individus/assistant_rentree_scolaire/villes', secure_ajax(assistant_rentree_scolaire.Get_villes), name='ajax_assistant_rentree_scolaire_villes'),
    path('individus/assistant_rentree_scolaire/enregistrer', secure_ajax(assistant_rentree_scolaire.Enregistrer), name='ajax_assistant_rentree_scolaire_enregistrer'),
    path('individus/assistant_rentree_scolaire/annuler', secure_ajax(assistant_rentree_scolaire.Annuler), name='ajax_assistant_rentree_scolaire_annuler'),
    path('individus/assistant_rentree_scolaire/exporter_excel', secure_ajax(assistant_rentree_scolaire.Exporter_excel), name='ajax_assistant_rentree_scolaire_exporter_excel'),
    path('individus/inscriptions_assistant_lot/infos', secure_ajax(inscriptions_assistant_lot.Get_infos_activite), name='ajax_inscriptions_assistant_lot_infos'),
    path('individus/inscriptions_assistant_lot/compter', secure_ajax(inscriptions_assistant_lot.Compter), name='ajax_inscriptions_assistant_lot_compter'),
    path('individus/inscriptions_assistant_lot/apercu', secure_ajax(inscriptions_assistant_lot.Get_apercu), name='ajax_inscriptions_assistant_lot_apercu'),
    path('individus/inscriptions_assistant_lot/rechercher', secure_ajax(inscriptions_assistant_lot.Rechercher_individus), name='ajax_inscriptions_assistant_lot_rechercher'),
    path('individus/inscriptions_assistant_lot/villes', secure_ajax(inscriptions_assistant_lot.Get_villes), name='ajax_inscriptions_assistant_lot_villes'),
    path('individus/inscriptions_assistant_lot/generer', secure_ajax(inscriptions_assistant_lot.Generer), name='ajax_inscriptions_assistant_lot_generer'),
    path('individus/inscriptions_assistant_lot/annuler', secure_ajax(inscriptions_assistant_lot.Annuler), name='ajax_inscriptions_assistant_lot_annuler'),
    path('individus/inscriptions_assistant_lot/exporter_excel', secure_ajax(inscriptions_assistant_lot.Exporter_excel), name='ajax_inscriptions_assistant_lot_exporter_excel'),
    path('individus/importer_individus/importer', secure_ajax(importer_individus.Importer, "importer_individus"), name='ajax_importer_individus_importer'),
    path('individus/pieces_fournies_modifier_lot', secure_ajax(liste_pieces_fournies.Modifier_lot, "liste_pieces_fournies"), name='ajax_pieces_fournies_modifier_lot'),
    path('individus/pieces_fournies/previsualiser_purge', secure_ajax(liste_pieces_fournies.Previsualiser_purge, "liste_pieces_fournies"), name='ajax_previsualiser_purge_pieces'),
    path('individus/importer_quotients_rechercher', secure_ajax(importer_quotients.Rechercher, "importer_quotients"), name='ajax_importer_quotients_rechercher'),
    path('individus/importer_quotients_consulter_lot', secure_ajax(importer_quotients.Consulter_lot, "importer_quotients"), name='ajax_importer_quotients_consulter_lot'),
    path('individus/importer_quotients_exporter_excel', secure_ajax(importer_quotients.Exporter_excel, "importer_quotients"), name='ajax_importer_quotients_exporter_excel'),
    path('individus/importer_quotients_enregistrer', secure_ajax(importer_quotients.Enregistrer, "importer_quotients"), name='ajax_importer_quotients_enregistrer'),
    path('individus/importer_quotients_envoyer_emails', secure_ajax(importer_quotients.Envoyer_emails, "importer_quotients"), name='ajax_importer_quotients_envoyer_emails'),
    path('individus/liste_vaccinations_manquantes_email', secure_ajax(liste_vaccinations_manquantes.Envoi_emails, "liste_vaccinations_manquantes"), name='ajax_liste_vaccinations_manquantes_emails'),
    path('individus/etat_transports/generer_pdf', secure_ajax(etat_transports.Generer_pdf, "etat_transports"), name='ajax_etat_transports_generer_pdf'),
]
