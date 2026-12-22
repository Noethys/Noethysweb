# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.urls import include, path
from core.views import toc
from core.decorators import secure_ajax
from locations.views import liste_locations, locations_impression, locations_email, planning_locations, synthese_locations, statistiques_locations, saisie_location, accueil_widget

urlpatterns = [

    # Table des matières
    path('locations/', toc.Toc.as_view(menu_code="locations_toc"), name='locations_toc'),

    # Etat des locations
    path('locations/liste', liste_locations.Liste.as_view(), name='locations_liste'),
    path('locations/locations_impression', locations_impression.Liste.as_view(), name='locations_impression'),
    path('locations/locations_email', locations_email.Liste.as_view(), name='locations_email'),
    path('locations/supprimer_plusieurs/<str:listepk>', liste_locations.Supprimer_plusieurs.as_view(), name='locations_supprimer_plusieurs'),

    # Gestion des locations
    path('locations/planning_locations', planning_locations.View.as_view(), name='planning_locations'),

    # Analyse
    path('locations/synthese_locations', synthese_locations.View.as_view(), name='synthese_locations'),
    path('locations/statistiques_locations', statistiques_locations.View.as_view(), name='statistiques_locations'),

    # AJAX
    path('locations/locations_impression_pdf', secure_ajax(locations_impression.Impression_pdf, "locations_impression"), name='ajax_locations_impression_pdf'),
    path('locations/locations_email_pdf', secure_ajax(locations_email.Impression_pdf, "locations_email"), name='ajax_locations_email_pdf'),
    path('locations/saisie/apercu', secure_ajax(saisie_location.Apercu), name='ajax_location_apercu'),
    path('locations/planning/get_donnees', secure_ajax(planning_locations.Get_donnees), name='ajax_planning_locations_get_donnees'),
    path('locations/planning/get_reperes', secure_ajax(planning_locations.Get_reperes), name='ajax_planning_locations_get_reperes'),
    path('locations/planning/get_disponibilites', secure_ajax(planning_locations.Get_disponibilites), name='ajax_planning_locations_get_disponibilites'),
    path('locations/planning/get_familles', secure_ajax(planning_locations.Get_familles), name='ajax_planning_locations_get_familles'),
    path('locations/planning/get_infos_creation', secure_ajax(planning_locations.Get_infos_creation), name='ajax_planning_locations_get_infos_creation'),
    path('locations/planning/creer_location', secure_ajax(planning_locations.Creer_location), name='ajax_planning_locations_creer_location'),
    path('locations/planning/modifier_location', secure_ajax(planning_locations.Modifier_location), name='ajax_planning_locations_modifier_location'),
    path('locations/planning/get_form_detail_location', secure_ajax(planning_locations.Get_form_detail_location), name='ajax_planning_locations_get_form_detail_location'),
    path('locations/planning/valid_form_detail_location', secure_ajax(planning_locations.Valid_form_detail_location), name='ajax_planning_locations_valid_form_detail_location'),
    path('locations/planning/supprimer_location', secure_ajax(planning_locations.Supprimer_location), name='ajax_planning_locations_supprimer_location'),
    path('locations/planning/supprimer_occurences', secure_ajax(planning_locations.Supprimer_occurences), name='ajax_planning_locations_supprimer_occurences'),
    path('locations/planning/get_form_etat', secure_ajax(planning_locations.Get_form_etat), name='ajax_planning_locations_get_form_etat'),
    path('locations/planning/valid_form_etat', secure_ajax(planning_locations.Valid_form_etat), name='ajax_planning_locations_valid_form_etat'),
    path('locations/planning/get_form_indisponibilite', secure_ajax(planning_locations.Get_form_indisponibilite), name='ajax_planning_locations_get_form_indisponibilite'),
    path('locations/planning/apercu_indisponibilite', secure_ajax(planning_locations.Apercu_indisponibilite), name='ajax_planning_locations_apercu_indisponibilite'),
    path('locations/planning/valid_form_indisponibilite', secure_ajax(planning_locations.Valid_form_indisponibilite), name='ajax_planning_locations_valid_form_indisponibilite'),
    path('locations/planning/supprimer_indisponibilite', secure_ajax(planning_locations.Supprimer_indisponibilite), name='ajax_planning_locations_supprimer_indisponibilite'),
    path('locations/planning/memoriser', secure_ajax(planning_locations.Memoriser), name='ajax_planning_locations_memoriser'),
    path('locations/planning/get_form_parametres', secure_ajax(planning_locations.Get_form_parametres), name='ajax_planning_locations_get_form_parametres'),
    path('locations/planning/valid_form_parametres', secure_ajax(planning_locations.Valid_form_parametres), name='ajax_planning_locations_valid_form_parametres'),
    path('locations/planning/imprimer', secure_ajax(planning_locations.Imprimer), name='ajax_planning_locations_imprimer'),
    path('locations/planning/exporter_excel', secure_ajax(planning_locations.Exporter_excel), name='ajax_planning_locations_exporter_excel'),

    # AJAX widget de la page d'accueil
    path('locations/accueil/contenu', secure_ajax(accueil_widget.Get_contenu), name='ajax_accueil_locations_contenu'),

    # AJAX statistiques des locations
    path('locations/statistiques_locations/exporter_excel', secure_ajax(statistiques_locations.Exporter_excel), name='ajax_statistiques_locations_exporter_excel'),
    path('locations/statistiques_locations/generer_pdf', secure_ajax(statistiques_locations.Generer_pdf), name='ajax_statistiques_locations_generer_pdf'),
]
