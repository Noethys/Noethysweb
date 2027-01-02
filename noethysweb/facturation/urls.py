# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.urls import include, path
from core.views import toc
from core.decorators import Verifie_ventilation
from core.decorators import secure_ajax
from facturation.views import factures_generation, liste_prestations, liste_factures, liste_deductions, liste_soldes, synthese_impayes, \
                                synthese_prestations, statistiques_prestations, liste_tarifs, rappels_generation, liste_rappels, factures_impression, factures_email, \
                                rappels_impression, rappels_email, lots_pes, lots_pes_factures, recalculer_prestations, edition_prestations, \
                                lots_prelevements, lots_prelevements_factures, attestations_fiscales_generation, attestations_fiscales_impression, \
                                attestations_fiscales_email, liste_attestations_fiscales, liste_aides, solder_impayes, edition_recap_factures, \
                                factures_modifier, export_ecritures_cloe, saisie_lot_forfaits_credits, synthese_deductions, export_ecritures_cwe, saisie_lot_deductions, \
                                liste_factures_detaillees, export_ecritures_ebp, export_ecritures_quadra, export_ecritures_sage, export_ecritures_controle, \
                                export_ecritures_generique

urlpatterns = [

    # Table des matières
    path('facturation/', toc.Toc.as_view(menu_code="facturation_toc"), name='facturation_toc'),

    # Factures
    path('facturation/factures_generation', Verifie_ventilation(factures_generation.View.as_view()), name='factures_generation'),
    path('facturation/factures_generation/<int:idfamille>', factures_generation.View.as_view(), name='factures_generation'),
    path('facturation/liste_factures', liste_factures.Liste.as_view(), name='liste_factures'),
    path('facturation/liste_factures_detaillees', liste_factures_detaillees.Liste.as_view(), name='liste_factures_detaillees'),
    path('facturation/liste_factures/supprimer/<int:pk>', liste_factures.Supprimer.as_view(), name='liste_factures_supprimer'),
    path('facturation/liste_factures/supprimer_plusieurs/<str:listepk>', liste_factures.Supprimer_plusieurs.as_view(), name='liste_factures_supprimer_plusieurs'),
    path('facturation/liste_factures/annuler/<int:pk>', liste_factures.Annuler.as_view(), name='liste_factures_annuler'),
    path('facturation/liste_factures/annuler_plusieurs/<str:listepk>', liste_factures.Annuler_plusieurs.as_view(), name='liste_factures_annuler_plusieurs'),
    path('facturation/factures_impression', factures_impression.Liste.as_view(), name='factures_impression'),
    path('facturation/factures_email', factures_email.Liste.as_view(), name='factures_email'),
    path('facturation/edition_recap_factures', edition_recap_factures.View.as_view(), name='edition_recap_factures'),
    path('facturation/factures_modifier', factures_modifier.Liste.as_view(), name='factures_modifier'),

    # Rappels
    path('facturation/rappels_generation', Verifie_ventilation(rappels_generation.View.as_view()), name='rappels_generation'),
    path('facturation/rappels_generation/<int:idfamille>', rappels_generation.View.as_view(), name='rappels_generation'),
    path('facturation/liste_rappels', liste_rappels.Liste.as_view(), name='liste_rappels'),
    path('facturation/rappels_impression', rappels_impression.Liste.as_view(), name='rappels_impression'),
    path('facturation/rappels_email', rappels_email.Liste.as_view(), name='rappels_email'),
    path('facturation/rappels/supprimer/<int:pk>', liste_rappels.Supprimer.as_view(), name='rappels_supprimer'),
    path('facturation/rappels/<str:listepk>', liste_rappels.Supprimer_plusieurs.as_view(), name='rappels_supprimer_plusieurs'),

    # Attestations fiscales
    path('facturation/attestations_fiscales_generation', Verifie_ventilation(attestations_fiscales_generation.View.as_view()), name='attestations_fiscales_generation'),
    path('facturation/attestations_fiscales_generation/<int:idfamille>', attestations_fiscales_generation.View.as_view(), name='attestations_fiscales_generation'),
    path('facturation/liste_attestations_fiscales', liste_attestations_fiscales.Liste.as_view(), name='liste_attestations_fiscales'),
    path('facturation/attestations_fiscales_impression', attestations_fiscales_impression.Liste.as_view(), name='attestations_fiscales_impression'),
    path('facturation/attestations_fiscales_email', attestations_fiscales_email.Liste.as_view(), name='attestations_fiscales_email'),
    path('facturation/attestations_fiscales_email/supprimer/<int:pk>', liste_attestations_fiscales.Supprimer.as_view(), name='attestations_fiscales_supprimer'),
    path('facturation/attestations_fiscales_supprimer_plusieurs/<str:listepk>', liste_attestations_fiscales.Supprimer_plusieurs.as_view(), name='attestations_fiscales_supprimer_plusieurs'),

    # Lots PES
    path('facturation/lots_pes/liste', lots_pes.Liste.as_view(), name='lots_pes_liste'),
    path('facturation/lots_pes/creer', lots_pes.Creer.as_view(), name='lots_pes_creer'),
    path('facturation/lots_pes/ajouter/<int:idmodele>/<int:assistant>', lots_pes.Ajouter.as_view(), name='lots_pes_ajouter'),
    path('facturation/lots_pes/modifier/<int:pk>', lots_pes.Modifier.as_view(), name='lots_pes_modifier'),
    path('facturation/lots_pes/supprimer/<int:pk>', lots_pes.Supprimer.as_view(), name='lots_pes_supprimer'),
    path('facturation/lots_pes/consulter/<int:pk>', lots_pes.Consulter.as_view(), name='lots_pes_consulter'),
    path('facturation/lots_pes/pieces/ajouter/<int:idlot>', lots_pes_factures.Liste.as_view(), name='lots_pes_ajouter_piece'),
    path('facturation/lots_pes/pieces/modifier/<int:idlot>/<int:pk>', lots_pes.Modifier_piece.as_view(), name='lots_pes_modifier_piece'),
    path('facturation/lots_pes/pieces/supprimer/<int:idlot>/<int:pk>', lots_pes.Supprimer_piece.as_view(), name='lots_pes_supprimer_piece'),
    path('facturation/lots_pes/pieces/supprimer_plusieurs/<int:idlot>/<str:listepk>', lots_pes.Supprimer_plusieurs_pieces.as_view(), name='lots_pes_supprimer_plusieurs_pieces'),

    # Lots prélèvements
    path('facturation/lots_prelevements/liste', lots_prelevements.Liste.as_view(), name='lots_prelevements_liste'),
    path('facturation/lots_prelevements/creer', lots_prelevements.Creer.as_view(), name='lots_prelevements_creer'),
    path('facturation/lots_prelevements/ajouter/<int:idmodele>/<int:assistant>', lots_prelevements.Ajouter.as_view(), name='lots_prelevements_ajouter'),
    path('facturation/lots_prelevements/modifier/<int:pk>', lots_prelevements.Modifier.as_view(), name='lots_prelevements_modifier'),
    path('facturation/lots_prelevements/supprimer/<int:pk>', lots_prelevements.Supprimer.as_view(), name='lots_prelevements_supprimer'),
    path('facturation/lots_prelevements/consulter/<int:pk>', lots_prelevements.Consulter.as_view(), name='lots_prelevements_consulter'),
    path('facturation/lots_prelevements/pieces/ajouter/<int:idlot>', lots_prelevements_factures.Liste.as_view(), name='lots_prelevements_ajouter_piece'),
    path('facturation/lots_prelevements/pieces/ajouter_manuel/<int:idlot>', lots_prelevements.Ajouter_piece_manuelle.as_view(), name='lots_prelevements_ajouter_piece_manuelle'),
    path('facturation/lots_prelevements/pieces/modifier/<int:idlot>/<int:pk>', lots_prelevements.Modifier_piece.as_view(), name='lots_prelevements_modifier_piece'),
    path('facturation/lots_prelevements/pieces/supprimer/<int:idlot>/<int:pk>', lots_prelevements.Supprimer_piece.as_view(), name='lots_prelevements_supprimer_piece'),
    path('facturation/lots_prelevements/pieces/supprimer_plusieurs/<int:idlot>/<str:listepk>', lots_prelevements.Supprimer_plusieurs_pieces.as_view(), name='lots_prelevements_supprimer_plusieurs_pieces'),

    # Tarifs
    path('facturation/liste_tarifs', liste_tarifs.View.as_view(), name='liste_tarifs'),

    # Prestations
    path('facturation/liste_prestations', liste_prestations.Liste.as_view(), name='liste_prestations'),
    path('facturation/prestations_supprimer_plusieurs/<str:listepk>', liste_prestations.Supprimer_plusieurs.as_view(), name='prestations_supprimer_plusieurs'),
    path('facturation/liste_soldes', liste_soldes.View.as_view(), name='liste_soldes'),
    path('facturation/synthese_prestations', synthese_prestations.View.as_view(), name='synthese_prestations'),
    path('facturation/statistiques_prestations', statistiques_prestations.View.as_view(), name='statistiques_prestations'),
    path('facturation/edition_prestations', edition_prestations.View.as_view(), name='edition_prestations'),
    path('facturation/recalculer_prestations', recalculer_prestations.View.as_view(), name='recalculer_prestations'),
    path('facturation/saisie_lot_forfaits_credits', saisie_lot_forfaits_credits.View.as_view(), name='saisie_lot_forfaits_credits'),

    # Déductions
    path('facturation/liste_deductions', liste_deductions.Liste.as_view(), name='liste_deductions'),
    path('facturation/synthese_deductions', synthese_deductions.View.as_view(), name='synthese_deductions'),
    path('facturation/saisie_lot_deductions', saisie_lot_deductions.View.as_view(), name='saisie_lot_deductions'),

    # Aides
    path('facturation/aides/liste', liste_aides.Liste.as_view(), name='aides_liste'),

    # Impayés
    path('facturation/synthese_impayes', Verifie_ventilation(synthese_impayes.View.as_view()), name='synthese_impayes'),
    path('facturation/solder_impayes', solder_impayes.View.as_view(), name='solder_impayes'),

    # Export des écritures
    path('facturation/export_ecritures_ebp', export_ecritures_ebp.View.as_view(), name='export_ecritures_ebp'),
    path('facturation/export_ecritures_cloe', export_ecritures_cloe.View.as_view(), name='export_ecritures_cloe'),
    path('facturation/export_ecritures_cwe', export_ecritures_cwe.View.as_view(), name='export_ecritures_cwe'),
    path('facturation/export_ecritures_quadra', export_ecritures_quadra.View.as_view(), name='export_ecritures_quadra'),
    path('facturation/export_ecritures_sage', export_ecritures_sage.View.as_view(), name='export_ecritures_sage'),
    path('facturation/export_ecritures_generique', export_ecritures_generique.View.as_view(), name='export_ecritures_generique'),

    # AJAX
    path('facturation/modifier_lot_factures', secure_ajax(factures_generation.Modifier_lot_factures, ("lots_factures_liste", "factures_generation", "factures_modifier", "liste_factures", "famille_factures_modifier")), name='ajax_modifier_lot_factures'),
    path('facturation/generation_factures_resume', secure_ajax(factures_generation.Get_resume, "factures_generation"), name='ajax_generation_factures_resume'),
    path('facturation/recherche_factures', secure_ajax(factures_generation.Recherche_factures, "factures_generation"), name='ajax_recherche_factures'),
    path('facturation/generation_factures', secure_ajax(factures_generation.Generation_factures, "factures_generation"), name='ajax_generation_factures'),
    path('facturation/generation_factures_previsualisation', secure_ajax(factures_generation.Previsualisation_pdf, "factures_generation"), name='ajax_generation_factures_previsualisation'),
    path('facturation/generation_factures_numero', secure_ajax(factures_generation.Get_prochain_numero, "factures_generation"), name='ajax_generation_factures_numero'),
    path('facturation/modifier_lot_rappels', secure_ajax(rappels_generation.Modifier_lot_rappels, "rappels_generation"), name='ajax_modifier_lot_rappels'),
    path('facturation/generation_rappels_resume', secure_ajax(rappels_generation.Get_resume, "rappels_generation"), name='ajax_generation_rappels_resume'),
    path('facturation/generation_rappels_previsualisation', secure_ajax(rappels_generation.Previsualisation_pdf, "rappels_generation"), name='ajax_generation_rappels_previsualisation'),
    path('facturation/recherche_rappels', secure_ajax(rappels_generation.Recherche_rappels, "rappels_generation"), name='ajax_recherche_rappels'),
    path('facturation/generation_rappels', secure_ajax(rappels_generation.Generation_rappels, "rappels_generation"), name='ajax_generation_rappels'),
    path('facturation/factures_impression_pdf', secure_ajax(factures_impression.Impression_pdf, "factures_impression"), name='ajax_factures_impression_pdf'),
    path('facturation/factures_email_pdf', secure_ajax(factures_email.Impression_pdf, "factures_email"), name='ajax_factures_email_pdf'),
    path('facturation/edition_recap_factures/generer_pdf', secure_ajax(edition_recap_factures.Generer_pdf, "edition_recap_factures"), name='ajax_edition_recap_factures_generer_pdf'),
    path('facturation/rappels_impression_pdf', secure_ajax(rappels_impression.Impression_pdf, "rappels_impression"), name='ajax_rappels_impression_pdf'),
    path('facturation/rappels_email_pdf', secure_ajax(rappels_email.Impression_pdf, "rappels_email"), name='ajax_rappels_email_pdf'),
    path('facturation/lots_pes_exporter', secure_ajax(lots_pes.Exporter, "lots_pes_liste"), name='ajax_lots_pes_exporter'),
    path('facturation/lots_pes_impression_pdf', secure_ajax(lots_pes.Impression_pdf, "lots_pes_liste"), name='ajax_lots_pes_impression_pdf'),
    path('facturation/lots_pes_actions', secure_ajax(lots_pes.Actions, "lots_pes_liste"), name='ajax_lots_pes_actions'),
    path('facturation/lots_prelevements_exporter', secure_ajax(lots_prelevements.Exporter, "lots_prelevements_liste"), name='ajax_lots_prelevements_exporter'),
    path('facturation/lots_prelevements_adresses', secure_ajax(lots_prelevements.Adresses, "lots_prelevements_liste"), name='ajax_lots_prelevements_adresses'),
    path('facturation/lots_prelevements_impression_pdf', secure_ajax(lots_prelevements.Impression_pdf, "lots_prelevements_liste"), name='ajax_lots_prelevements_impression_pdf'),
    path('facturation/lots_prelevements_actions', secure_ajax(lots_prelevements.Actions, "lots_prelevements_liste"), name='ajax_lots_prelevements_actions'),
    path('facturation/ajax_recalculer_prestations_resume', secure_ajax(recalculer_prestations.Get_resume, "recalculer_prestations"), name='ajax_recalculer_prestations_resume'),
    path('facturation/ajax_recalculer_prestations_simuler', secure_ajax(recalculer_prestations.Simuler, "recalculer_prestations"), name='ajax_recalculer_prestations_simuler'),
    path('facturation/ajax_recalculer_prestations_exporter_excel', secure_ajax(recalculer_prestations.Exporter_excel, "recalculer_prestations"), name='ajax_recalculer_prestations_exporter_excel'),
    path('facturation/ajax_recalculer_prestations', secure_ajax(recalculer_prestations.Recalculer, "recalculer_prestations"), name='ajax_recalculer_prestations'),
    path('facturation/edition_prestations/generer_pdf', secure_ajax(edition_prestations.Generer_pdf, "edition_prestations"), name='ajax_edition_prestations_generer_pdf'),
    path('facturation/modifier_lot_attestations_fiscales', secure_ajax(attestations_fiscales_generation.Modifier_lot_attestations_fiscales, "attestations_fiscales_generation"), name='ajax_modifier_lot_attestations_fiscales'),
    path('facturation/ajuster_attestations_fiscales', secure_ajax(attestations_fiscales_generation.Ajuster_attestations_fiscales, "attestations_fiscales_generation"), name='ajax_ajuster_attestations_fiscales'),
    path('facturation/recherche_attestations_fiscales', secure_ajax(attestations_fiscales_generation.Recherche_attestations_fiscales, "attestations_fiscales_generation"), name='ajax_recherche_attestations_fiscales'),
    path('facturation/generation_attestations_fiscales', secure_ajax(attestations_fiscales_generation.Generation_attestations_fiscales, "attestations_fiscales_generation"), name='ajax_generation_attestations_fiscales'),
    path('facturation/generation_attestations_fiscales_resume', secure_ajax(attestations_fiscales_generation.Get_resume, "attestations_fiscales_generation"), name='ajax_generation_attestations_fiscales_resume'),
    path('facturation/generation_attestations_fiscales_previsualisation', secure_ajax(attestations_fiscales_generation.Previsualisation_pdf, "attestations_fiscales_generation"), name='ajax_generation_attestations_fiscales_previsualisation'),
    path('facturation/attestations_fiscales_controler_publication', secure_ajax(liste_attestations_fiscales.Controler_publication, ("attestations_fiscales_generation", "liste_attestations_fiscales")), name='ajax_attestations_fiscales_controler_publication'),
    path('facturation/attestations_fiscales_publier', secure_ajax(liste_attestations_fiscales.Publier, ("attestations_fiscales_generation", "liste_attestations_fiscales")), name='ajax_attestations_fiscales_publier'),
    path('facturation/attestations_fiscales_retirer', secure_ajax(liste_attestations_fiscales.Retirer, "liste_attestations_fiscales"), name='ajax_attestations_fiscales_retirer'),
    path('facturation/attestations_fiscales_impression_pdf', secure_ajax(attestations_fiscales_impression.Impression_pdf, "attestations_fiscales_impression"), name='ajax_attestations_fiscales_impression_pdf'),
    path('facturation/attestations_fiscales_email_pdf', secure_ajax(attestations_fiscales_email.Impression_pdf, "attestations_fiscales_email"), name='ajax_attestations_fiscales_email_pdf'),
    path('facturation/ajax_solder_impayes', secure_ajax(solder_impayes.Solder, "solder_impayes"), name='ajax_solder_impayes'),
    path('facturation/saisie_lot_deductions/compter', secure_ajax(saisie_lot_deductions.Compter), name='ajax_saisie_lot_deductions_compter'),
    path('facturation/saisie_lot_deductions/apercu', secure_ajax(saisie_lot_deductions.Apercu), name='ajax_saisie_lot_deductions_apercu'),
    path('facturation/saisie_lot_deductions/rechercher', secure_ajax(saisie_lot_deductions.Rechercher), name='ajax_saisie_lot_deductions_rechercher'),
    path('facturation/saisie_lot_deductions/enregistrer', secure_ajax(saisie_lot_deductions.Enregistrer_lot), name='ajax_saisie_lot_deductions_enregistrer'),
    path('facturation/saisie_lot_deductions/exporter_excel', secure_ajax(saisie_lot_deductions.Exporter_excel), name='ajax_saisie_lot_deductions_exporter_excel'),
    path('facturation/ajax_factures_modifier_valeurs', secure_ajax(factures_modifier.Get_valeurs, "factures_modifier"), name='ajax_factures_modifier_valeurs'),
    path('facturation/ajax_factures_modifier_apercu', secure_ajax(factures_modifier.Get_apercu, "factures_modifier"), name='ajax_factures_modifier_apercu'),
    path('facturation/ajax_factures_modifier_retablir', secure_ajax(factures_modifier.Retablir, "factures_modifier"), name='ajax_factures_modifier_retablir'),
    path('facturation/ajax_factures_modifier', secure_ajax(factures_modifier.Appliquer, "factures_modifier"), name='ajax_factures_modifier'),
    path('facturation/export_ecritures_ebp/exporter', secure_ajax(export_ecritures_ebp.Exporter, "export_ecritures_ebp"), name='ajax_export_ecritures_ebp_exporter'),
    path('facturation/export_ecritures_cloe/exporter', secure_ajax(export_ecritures_cloe.Exporter, "export_ecritures_cloe"), name='ajax_export_ecritures_cloe_exporter'),
    path('facturation/export_ecritures_cwe/exporter', secure_ajax(export_ecritures_cwe.Exporter, "export_ecritures_cwe"), name='ajax_export_ecritures_cwe_exporter'),
    path('facturation/export_ecritures_quadra/exporter', secure_ajax(export_ecritures_quadra.Exporter, "export_ecritures_quadra"), name='ajax_export_ecritures_quadra_exporter'),
    path('facturation/export_ecritures_sage/exporter', secure_ajax(export_ecritures_sage.Exporter, "export_ecritures_sage"), name='ajax_export_ecritures_sage_exporter'),
    path('facturation/export_ecritures_generique/exporter', secure_ajax(export_ecritures_generique.Exporter, "export_ecritures_generique"), name='ajax_export_ecritures_generique_exporter'),
    path('facturation/export_ecritures_generique/apercu', secure_ajax(export_ecritures_generique.Apercu, "export_ecritures_generique"), name='ajax_export_ecritures_generique_apercu'),
    path('facturation/liste_prestations/modifier_codes', secure_ajax(liste_prestations.Modifier_codes), name='ajax_liste_prestations_modifier_codes'),
    path('facturation/export_ecritures/verifier_codes', secure_ajax(export_ecritures_controle.Verifier, ("export_ecritures_cloe", "export_ecritures_cwe", "export_ecritures_ebp", "export_ecritures_generique", "export_ecritures_quadra", "export_ecritures_sage")), name='ajax_export_ecritures_verifier_codes'),
    path('facturation/export_ecritures/corriger_codes', secure_ajax(export_ecritures_controle.Corriger, ("export_ecritures_cloe", "export_ecritures_cwe", "export_ecritures_ebp", "export_ecritures_generique", "export_ecritures_quadra", "export_ecritures_sage")), name='ajax_export_ecritures_corriger_codes'),
    path('facturation/ajax_saisie_lot_forfaits_credits_get_tarifs', secure_ajax(saisie_lot_forfaits_credits.Get_tarifs, "saisie_lot_forfaits_credits"), name='ajax_saisie_lot_forfaits_credits_get_tarifs'),
    path('facturation/ajax_saisie_lot_forfaits_credits_appliquer', secure_ajax(saisie_lot_forfaits_credits.Appliquer, "saisie_lot_forfaits_credits"), name='ajax_saisie_lot_forfaits_credits_appliquer'),


    # AJAX statistiques des prestations
    path('facturation/statistiques_prestations/exporter_excel', secure_ajax(statistiques_prestations.Exporter_excel), name='ajax_statistiques_prestations_exporter_excel'),
    path('facturation/statistiques_prestations/generer_pdf', secure_ajax(statistiques_prestations.Generer_pdf), name='ajax_statistiques_prestations_generer_pdf'),

]
