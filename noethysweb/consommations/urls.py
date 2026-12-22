# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.urls import include, path
from core.views import toc
from parametrage.views import calendrier
from consommations.forms import grille_forfaits
from consommations.views import grille, gestionnaire, suivi_consommations, etat_global, synthese_consommations, liste_attente, liste_absences, edition_liste_conso, \
                                pointeuse, pointeuse_compacte, liste_consommations, liste_repas, etat_nomin, liste_durees, consommations_traitement_lot, assistant_traitement_lot, importer_consommations, evolution_reservations, \
                                detail_consommations, liste_demandes, liste_reservations_a_payer, suivi_pointage, analyse_ia_frequentation, statistiques_consommations, frequentation_caf #, pointeuse_barcodes
from core.decorators import secure_ajax, secure_ajax_commun


urlpatterns = [

    # Table des matières
    path('consommations/', toc.Toc.as_view(menu_code="consommations_toc"), name='consommations_toc'),

    # Gestion des consommations
    path('consommations/edition_liste_conso', edition_liste_conso.View.as_view(), name='edition_liste_conso'),
    path('consommations/gestionnaire_consommations', gestionnaire.View.as_view(), name='gestionnaire_conso'),
    path('consommations/gestionnaire_consommations/<str:date>/<int:idactivite>', gestionnaire.View.as_view(), name='gestionnaire_conso'),
    path('consommations/pointeuse_consommations', pointeuse.View.as_view(), name='pointeuse_conso'),
    path('consommations/pointeuse_compacte', pointeuse_compacte.View.as_view(), name='pointeuse_compacte'),
    path('consommations/pointeuse_compacte/<str:date>/<int:idactivite>', pointeuse_compacte.View.as_view(), name='pointeuse_compacte'),
    path('consommations/pointeuse_compacte/modele_vocal/fichier/<str:nom>', pointeuse_compacte.Get_fichier_modele_vocal, name='pointeuse_compacte_modele_vocal_fichier'),
    # path('consommations/pointeuse_barcodes', pointeuse_barcodes.View.as_view(), name='pointeuse_barcodes'),
    path('consommations/suivi_consommations', suivi_consommations.View.as_view(), name='suivi_consommations'),
    path('consommations/detail_consommations/<str:donnee>', detail_consommations.View.as_view(), name='detail_consommations'),

    path('consommations/liste_consommations', liste_consommations.Liste.as_view(), name='liste_consommations'),
    path('consommations/liste_consommations/modifier/<int:pk>', liste_consommations.Modifier.as_view(), name='liste_consommations_modifier'),
    path('consommations/liste_consommations/supprimer/<int:pk>', liste_consommations.Supprimer.as_view(), name='liste_consommations_supprimer'),
    path('consommations/consommations_supprimer_plusieurs/<str:listepk>', liste_consommations.Supprimer_plusieurs.as_view(), name='consommations_supprimer_plusieurs'),

    path('consommations/consommations_traitement_lot/selection_activite', consommations_traitement_lot.Selection_activite.as_view(), name='consommations_traitement_lot'),
    path('consommations/consommations_traitement_lot/liste/<int:idactivite>', consommations_traitement_lot.Liste.as_view(), name='consommations_traitement_lot_liste'),
    path('consommations/assistant_traitement_lot', assistant_traitement_lot.View.as_view(), name='assistant_traitement_lot'),
    path('consommations/importer_consommations', importer_consommations.View.as_view(), name='importer_consommations'),

    path('consommations/suivi_pointage', suivi_pointage.View.as_view(), name='suivi_pointage'),

    # Listes par état
    path('consommations/liste_attente', liste_attente.View.as_view(etat="attente"), name='liste_attente'),
    path('consommations/liste_refus', liste_attente.View.as_view(etat="refus"), name='liste_refus'),
    path('consommations/liste_absences', liste_absences.Liste.as_view(), name='liste_absences'),
    path('consommations/traitement_automatique', secure_ajax(liste_attente.Traitement_automatique, "liste_attente"), name='liste_attente_traitement_automatique'),
    path('consommations/liste_repas', liste_repas.View.as_view(), name='liste_repas'),
    path('consommations/liste_durees', liste_durees.View.as_view(), name='liste_durees'),
    path('consommations/liste_demandes', liste_demandes.View.as_view(), name='liste_demandes'),
    path('consommations/liste_reservations_a_payer', liste_reservations_a_payer.View.as_view(), name='liste_reservations_a_payer'),
    path('consommations/statistiques', statistiques_consommations.View.as_view(), name='statistiques_consommations'),

    # Analyse
    path('consommations/etat_global', etat_global.View.as_view(), name='etat_global'),
    path('consommations/frequentation_caf', frequentation_caf.View.as_view(), name='frequentation_caf'),
    path('consommations/etat_nomin', etat_nomin.View.as_view(), name='etat_nomin'),
    path('consommations/synthese_consommations', synthese_consommations.View.as_view(), name='synthese_consommations'),
    path('consommations/evolution_reservations', evolution_reservations.View.as_view(), name='evolution_reservations'),
    path('consommations/analyse_ia_frequentation', analyse_ia_frequentation.View.as_view(), name='analyse_ia_frequentation'),

    # AJAX
    path('consommations/get_vacances', secure_ajax(calendrier.Get_vacances), name='ajax_get_vacances'),
    path('consommations/pointeuse_compacte/modele_vocal/etat', secure_ajax(pointeuse_compacte.Get_etat_modele_vocal, "pointeuse_compacte"), name='pointeuse_compacte_modele_vocal_etat'),
    path('consommations/pointeuse_compacte/modele_vocal/installer', secure_ajax(pointeuse_compacte.Installer_modele_vocal), name='pointeuse_compacte_modele_vocal_installer'),
    path('consommations/pointeuse_compacte/enregistrer_photo', secure_ajax(pointeuse_compacte.Enregistrer_photo), name='pointeuse_compacte_enregistrer_photo'),
    path('consommations/get_individus', secure_ajax(grille.Get_individus, ("gestionnaire_conso", "pointeuse_conso", "pointeuse_compacte", "famille_consommations", "individu_consommations")), name='ajax_get_individus'),
    path('consommations/get_familles', secure_ajax(grille_forfaits.Get_familles, ("gestionnaire_conso", "pointeuse_conso", "pointeuse_compacte", "famille_consommations", "individu_consommations")), name='ajax_get_familles'),
    path('consommations/get_forfaits_disponibles', secure_ajax_commun(grille_forfaits.Get_forfaits_disponibles), name='ajax_get_forfaits_disponibles'),
    path('consommations/creation_forfait', secure_ajax_commun(grille_forfaits.Creation_forfait), name='ajax_creation_forfait'),
    path('consommations/facturer', secure_ajax(grille.Facturer, ("gestionnaire_conso", "pointeuse_conso", "pointeuse_compacte", "famille_consommations", "individu_consommations")), name='ajax_facturer'),
    path('consommations/traitement_lot', secure_ajax(grille.Valider_traitement_lot, ("gestionnaire_conso", "famille_consommations", "individu_consommations")), name='ajax_traitement_lot'),
    path('consommations/impression_pdf', secure_ajax(grille.Impression_pdf, ("gestionnaire_conso", "pointeuse_conso", "pointeuse_compacte", "famille_consommations", "individu_consommations")), name='ajax_grille_impression_pdf'),
    path('consommations/grille/enregistrer_memo', secure_ajax(grille.Enregistrer_memo, ("gestionnaire_conso", "pointeuse_conso", "pointeuse_compacte")), name='ajax_grille_enregistrer_memo'),
    path('consommations/grille/get_form_questionnaire', secure_ajax_commun(grille.Get_form_questionnaire), name='ajax_grille_get_form_questionnaire'),
    path('consommations/grille/valid_form_questionnaire', secure_ajax_commun(grille.Valid_form_questionnaire), name='ajax_grille_valide_form_questionnaire'),
    path('consommations/grille/memoriser_options', secure_ajax_commun(grille.Memoriser_options), name='ajax_grille_memoriser_options'),
    path('consommations/get_suivi_consommations', secure_ajax(suivi_consommations.Get_suivi_consommations), name='ajax_get_suivi_consommations'),
    path('consommations/get_activites', secure_ajax(suivi_consommations.Get_activites), name='ajax_get_activites'),
    path('consommations/suivi_consommations/exporter_excel', secure_ajax(suivi_consommations.Exporter_excel), name='ajax_suivi_consommations_exporter_excel'),
    path('consommations/etat_global/appliquer_parametres', secure_ajax(etat_global.Appliquer_parametres, "etat_global"), name='ajax_etat_global_appliquer_parametres'),
    path('consommations/etat_global/generer_pdf', secure_ajax(etat_global.Generer_pdf, "etat_global"), name='ajax_etat_global_generer_pdf'),
    path('consommations/edition_liste_conso/generer_pdf', secure_ajax(edition_liste_conso.Generer_pdf, "edition_liste_conso"), name='ajax_edition_liste_conso_generer_pdf'),
    path('consommations/edition_liste_conso/exporter_excel', secure_ajax(edition_liste_conso.Exporter_excel, "edition_liste_conso"), name='ajax_edition_liste_conso_exporter_excel'),
    # path('consommations/pointeuse_barcodes/on_scan_individu', secure_ajax(pointeuse_barcodes.On_scan_individu), name='ajax_consommations_on_scan_individu'),
    path('consommations/consommations_traitement_lot', secure_ajax(consommations_traitement_lot.Appliquer, "consommations_traitement_lot"), name='ajax_consommations_traitement_lot'),
    path('consommations/liste_consommations/dissocier_prestation', secure_ajax(liste_consommations.Dissocier_prestation, ("liste_consommations", "famille_consommations", "famille_outils")), name='ajax_consommations_dissocier_prestation'),
    path('consommations/attribution_manuelle', secure_ajax(liste_attente.Attribution_manuelle, "liste_attente"), name='liste_attente_attribution_manuelle'),
    path('consommations/liste_demandes/get_detail_demande', secure_ajax(liste_demandes.Get_detail_demande, "liste_demandes"), name='ajax_liste_demandes_get_detail_demande'),
    path('consommations/liste_demandes/valider_demande', secure_ajax(liste_demandes.Valider_demande, "liste_demandes"), name='ajax_liste_demandes_valider_demande'),
    path('consommations/liste_reservations_a_payer/prolonger', secure_ajax(liste_reservations_a_payer.Prolonger, "liste_reservations_a_payer"), name='ajax_liste_reservations_a_payer_prolonger'),
    path('consommations/liste_reservations_a_payer/rappel', secure_ajax(liste_reservations_a_payer.Envoyer_rappel, "liste_reservations_a_payer"), name='ajax_liste_reservations_a_payer_rappel'),
    path('consommations/liste_reservations_a_payer/ventiler', secure_ajax(liste_reservations_a_payer.Ventiler, "liste_reservations_a_payer"), name='ajax_liste_reservations_a_payer_ventiler'),
    path('consommations/liste_attente/get_form_modifier_reservation', secure_ajax(liste_attente.Get_form_modifier_reservation, "liste_attente"), name='ajax_liste_attente_modifier_reservation'),
    path('consommations/liste_attente/valider_form_modifier_reservation', secure_ajax(liste_attente.Valider_form_modifier_reservation, "liste_attente"), name='ajax_liste_attente_valider_modifier_reservation'),
    path('consommations/liste_attente/exporter_excel', secure_ajax(liste_attente.Exporter_excel, "liste_attente"), name='ajax_liste_attente_exporter_excel'),
    path('consommations/liste_attente/exporter_pdf', secure_ajax(liste_attente.Exporter_pdf, "liste_attente"), name='ajax_liste_attente_exporter_pdf'),
    path('consommations/liste_attente/exporter_pdf_individu', secure_ajax(liste_attente.Exporter_pdf_individu, "liste_attente"), name='ajax_liste_attente_exporter_pdf_individu'),
    path('consommations/suivi_pointage_get_form_parametres', secure_ajax(suivi_pointage.Get_form_parametres), name='ajax_suivi_pointage_get_form_parametres'),
    path('consommations/suivi_pointage_valider_form_parametres', secure_ajax(suivi_pointage.Valider_form_parametres), name='ajax_suivi_pointage_valider_form_parametres'),
    path('consommations/analyse_ia_frequentation/exporter', secure_ajax(analyse_ia_frequentation.Exporter, "analyse_ia_frequentation"), name='ajax_analyse_ia_frequentation_exporter'),


    # AJAX assistant de traitement par lot
    path('consommations/assistant_traitement_lot/infos', secure_ajax(assistant_traitement_lot.Get_infos_activite), name='ajax_assistant_traitement_lot_infos'),
    path('consommations/assistant_traitement_lot/calendrier', secure_ajax(assistant_traitement_lot.Get_calendrier), name='ajax_assistant_traitement_lot_calendrier'),
    path('consommations/assistant_traitement_lot/compter', secure_ajax(assistant_traitement_lot.Compter), name='ajax_assistant_traitement_lot_compter'),
    path('consommations/assistant_traitement_lot/rechercher', secure_ajax(assistant_traitement_lot.Rechercher), name='ajax_assistant_traitement_lot_rechercher'),
    path('consommations/assistant_traitement_lot/simuler', secure_ajax(assistant_traitement_lot.Simuler), name='ajax_assistant_traitement_lot_simuler'),
    path('consommations/assistant_traitement_lot/appliquer', secure_ajax(assistant_traitement_lot.Appliquer), name='ajax_assistant_traitement_lot_appliquer'),
    path('consommations/assistant_traitement_lot/annuler', secure_ajax(assistant_traitement_lot.Annuler), name='ajax_assistant_traitement_lot_annuler'),
    path('consommations/assistant_traitement_lot/exporter_excel', secure_ajax(assistant_traitement_lot.Exporter_excel), name='ajax_assistant_traitement_lot_exporter_excel'),
    path('consommations/importer_consommations/infos', secure_ajax(importer_consommations.Get_infos_activite), name='ajax_importer_consommations_infos'),
    path('consommations/importer_consommations/supprimer_modele', secure_ajax(importer_consommations.Supprimer_modele), name='ajax_importer_consommations_supprimer_modele'),
    path('consommations/importer_consommations/fichier', secure_ajax(importer_consommations.Lire_fichier), name='ajax_importer_consommations_fichier'),
    path('consommations/importer_consommations/structure', secure_ajax(importer_consommations.Get_structure), name='ajax_importer_consommations_structure'),
    path('consommations/importer_consommations/correspondances', secure_ajax(importer_consommations.Get_correspondances), name='ajax_importer_consommations_correspondances'),
    path('consommations/importer_consommations/individus', secure_ajax(importer_consommations.Get_individus), name='ajax_importer_consommations_individus'),
    path('consommations/importer_consommations/rechercher', secure_ajax(importer_consommations.Rechercher), name='ajax_importer_consommations_rechercher'),
    path('consommations/importer_consommations/simuler', secure_ajax(importer_consommations.Simuler), name='ajax_importer_consommations_simuler'),
    path('consommations/importer_consommations/appliquer', secure_ajax(importer_consommations.Appliquer), name='ajax_importer_consommations_appliquer'),
    path('consommations/importer_consommations/annuler', secure_ajax(importer_consommations.Annuler), name='ajax_importer_consommations_annuler'),
    path('consommations/importer_consommations/exporter_excel', secure_ajax(importer_consommations.Exporter_excel), name='ajax_importer_consommations_exporter_excel'),

    # AJAX fréquentation CAF
    path('consommations/frequentation_caf/get_unites', secure_ajax(frequentation_caf.Get_unites), name='ajax_frequentation_caf_get_unites'),
    path('consommations/frequentation_caf/compter', secure_ajax(frequentation_caf.Compter_population), name='ajax_frequentation_caf_compter'),
    path('consommations/frequentation_caf/exemple', secure_ajax(frequentation_caf.Get_exemple), name='ajax_frequentation_caf_exemple'),
    path('consommations/frequentation_caf/calculer', secure_ajax(frequentation_caf.Calculer), name='ajax_frequentation_caf_calculer'),
    path('consommations/frequentation_caf/exporter_excel', secure_ajax(frequentation_caf.Exporter_excel), name='ajax_frequentation_caf_exporter_excel'),
    path('consommations/frequentation_caf/generer_pdf', secure_ajax(frequentation_caf.Generer_pdf), name='ajax_frequentation_caf_generer_pdf'),
    path('consommations/frequentation_caf/get_profil', secure_ajax(frequentation_caf.Get_profil), name='ajax_frequentation_caf_get_profil'),

    # AJAX statistiques des consommations
    path('consommations/statistiques/exporter_excel', secure_ajax(statistiques_consommations.Exporter_excel), name='ajax_statistiques_consommations_exporter_excel'),
    path('consommations/statistiques/generer_pdf', secure_ajax(statistiques_consommations.Generer_pdf), name='ajax_statistiques_consommations_generer_pdf'),

]
