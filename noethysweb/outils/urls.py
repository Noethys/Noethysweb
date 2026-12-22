# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.urls import include, path
from core.views import toc
from core.decorators import secure_ajax
from outils.views import editeur_emails, editeur_emails_express, historique, update, sauvegarde_creer, statistiques, contacts, \
                        editeur_emails_familles, editeur_emails_individus, editeur_emails_collaborateurs, editeur_emails_contacts, editeur_emails_listes_diffusion, \
                        editeur_emails_saisie_libre, emails, notes_versions, messages_portail, messagerie_portail, notes, calendrier_annuel, \
                        demandes_portail, liste_conso_sans_presta, statistiques_portail, correcteur, editeur_sms, editeur_sms_familles, \
                        editeur_sms_individus, editeur_sms_collaborateurs, editeur_sms_saisie_libre, sms, utilisateurs_bloques, procedures, editeur_sms_express, taches, \
                        suivi_reservations, commandes, desk_creer, rapport_activite, nettoyeur, mdp_impose

urlpatterns = [

    # Table des matières
    path('outils/', toc.Toc.as_view(menu_code="outils_toc"), name='outils_toc'),

    # Statistiques
    path('outils/statistiques', statistiques.View.as_view(), name='statistiques'),
    path('outils/statistiques/exporter_excel', secure_ajax(statistiques.Exporter_excel), name='ajax_statistiques_exporter_excel'),
    path('outils/statistiques/generer_pdf', secure_ajax(statistiques.Generer_pdf), name='ajax_statistiques_generer_pdf'),
    path('outils/statistiques_portail', statistiques_portail.View.as_view(), name='statistiques_portail'),

    # Rapport d'activité
    path('outils/rapport_activite', rapport_activite.View.as_view(), name='rapport_activite'),

    # Carnets de contacts
    path('outils/contacts/liste', contacts.Liste.as_view(), name='contacts_liste'),
    path('outils/contacts/ajouter', contacts.Ajouter.as_view(), name='contacts_ajouter'),
    path('outils/contacts/modifier/<int:pk>', contacts.Modifier.as_view(), name='contacts_modifier'),
    path('outils/contacts/supprimer/<int:pk>', contacts.Supprimer.as_view(), name='contacts_supprimer'),

    # Editeur d'emails
    path('outils/editeur_emails', editeur_emails.Ajouter.as_view(), name='editeur_emails'),
    path('outils/editeur_emails/<int:pk>', editeur_emails.Modifier.as_view(), name='editeur_emails'),
    path('outils/editeur_emails/familles/<int:idmail>', editeur_emails_familles.Liste.as_view(), name='editeur_emails_familles'),
    path('outils/editeur_emails/individus/<int:idmail>', editeur_emails_individus.Liste.as_view(), name='editeur_emails_individus'),
    path('outils/editeur_emails/collaborateurs/<int:idmail>', editeur_emails_collaborateurs.Liste.as_view(), name='editeur_emails_collaborateurs'),
    path('outils/editeur_emails/contacts/<int:idmail>', editeur_emails_contacts.Liste.as_view(), name='editeur_emails_contacts'),
    path('outils/editeur_emails/listes_diffusion/<int:idmail>', editeur_emails_listes_diffusion.Liste.as_view(), name='editeur_emails_listes_diffusion'),
    path('outils/editeur_emails/saisie_libre/<int:idmail>', editeur_emails_saisie_libre.Liste.as_view(), name='editeur_emails_saisie_libre'),
    path('outils/editeur_emails/exporter_excel', secure_ajax(editeur_emails.Exporter_excel, "editeur_emails"), name='ajax_editeur_emails_exporter_excel'),

    path('outils/emails/liste', emails.Liste.as_view(), name='emails_liste'),
    path('outils/emails/supprimer/<int:pk>', emails.Supprimer.as_view(), name='emails_supprimer'),
    path('outils/emails/supprimer_plusieurs/<str:listepk>', emails.Supprimer_plusieurs.as_view(), name='emails_supprimer_plusieurs'),

    # Editeur de SMS
    path('outils/editeur_sms', editeur_sms.Ajouter.as_view(), name='editeur_sms'),
    path('outils/editeur_sms/<int:pk>', editeur_sms.Modifier.as_view(), name='editeur_sms'),
    path('outils/editeur_sms/familles/<int:idsms>', editeur_sms_familles.Liste.as_view(), name='editeur_sms_familles'),
    path('outils/editeur_sms/individus/<int:idsms>', editeur_sms_individus.Liste.as_view(), name='editeur_sms_individus'),
    path('outils/editeur_sms/collaborateurs/<int:idsms>', editeur_sms_collaborateurs.Liste.as_view(), name='editeur_sms_collaborateurs'),
    path('outils/editeur_sms/saisie_libre/<int:idsms>', editeur_sms_saisie_libre.Liste.as_view(), name='editeur_sms_saisie_libre'),

    path('outils/sms/liste', sms.Liste.as_view(), name='sms_liste'),
    path('outils/sms/supprimer/<int:pk>', sms.Supprimer.as_view(), name='sms_supprimer'),
    path('outils/sms/supprimer_plusieurs/<str:listepk>', sms.Supprimer_plusieurs.as_view(), name='sms_supprimer_plusieurs'),

    path('outils/historique', historique.Liste.as_view(), name='historique'),

    # Maintenance
    path('outils/update', update.View.as_view(), name='update'),
    path('outils/notes_versions', notes_versions.View.as_view(), name='notes_versions'),
    path('outils/utilisateurs_bloques/liste', utilisateurs_bloques.Liste.as_view(), name='utilisateurs_bloques_liste'),
    path('outils/utilisateurs_bloques/supprimer/<int:pk>', utilisateurs_bloques.Supprimer.as_view(), name='utilisateurs_bloques_supprimer'),
    path('outils/utilisateurs_bloques/supprimer_plusieurs/<str:listepk>', utilisateurs_bloques.Supprimer_plusieurs.as_view(), name='utilisateurs_bloques_supprimer_plusieurs'),

    # Calendrier annuel
    path('outils/calendrier_annuel', calendrier_annuel.View.as_view(), name='calendrier_annuel'),

    # Notes
    path('outils/notes/liste', notes.Liste.as_view(), name='notes_liste'),
    path('outils/notes/ajouter', notes.Ajouter.as_view(), name='notes_ajouter'),
    path('outils/notes/modifier/<int:pk>', notes.Modifier.as_view(), name='notes_modifier'),
    path('outils/notes/supprimer/<int:pk>', notes.Supprimer.as_view(), name='notes_supprimer'),

    # Tâches
    path('outils/taches/liste', taches.Liste.as_view(), name='taches_liste'),
    path('outils/taches/ajouter', taches.Ajouter.as_view(), name='taches_ajouter'),
    path('outils/taches/modifier/<int:pk>', taches.Modifier.as_view(), name='taches_modifier'),
    path('outils/taches/supprimer/<int:pk>', taches.Supprimer.as_view(), name='taches_supprimer'),

    # Sauvegarde
    path('outils/sauvegarde/creer', sauvegarde_creer.View.as_view(), name='sauvegarde_creer'),
    path('outils/desk/creer', desk_creer.View.as_view(), name='desk_creer'),

    # Commandes
    path('outils/commandes/liste', commandes.Liste.as_view(), name='commandes_liste'),
    path('outils/commandes/ajouter', commandes.Ajouter.as_view(), name='commandes_ajouter'),
    path('outils/commandes/modifier/<int:pk>', commandes.Modifier.as_view(), name='commandes_modifier'),
    path('outils/commandes/supprimer/<int:pk>', commandes.Supprimer.as_view(), name='commandes_supprimer'),
    path('outils/commandes/consulter/<int:pk>', commandes.Consulter.as_view(), name='commandes_consulter'),
    path('outils/commandes/consulter/<int:pk>/<int:idversion>', commandes.Consulter.as_view(), name='commandes_consulter'),

    # Portail
    path('outils/portail/messages/liste', messages_portail.Liste.as_view(), name='messages_portail_liste'),
    path('outils/portail/messages/supprimer/<int:pk>', messages_portail.Supprimer.as_view(), name='messages_portail_supprimer'),

    path('outils/portail/messagerie', messagerie_portail.Ajouter.as_view(), name='messagerie_portail'),
    path('outils/portail/messagerie/<int:idstructure>/<int:idfamille>', messagerie_portail.Ajouter.as_view(), name='messagerie_portail'),

    path('outils/portail/renseignements/liste', demandes_portail.Liste.as_view(), name='demandes_portail_liste'),

    path('individus/suivi_reservations', suivi_reservations.View.as_view(), name='suivi_reservations'),

    # Dépannage
    path('outils/correcteur', correcteur.View.as_view(), name='correcteur'),

    # Nettoyeur
    path('outils/nettoyeur', nettoyeur.View.as_view(), name='nettoyeur'),
    path('outils/mdp_impose', mdp_impose.View.as_view(), name='mdp_impose'),
    path('outils/nettoyeur/registre', nettoyeur.Registre.as_view(), name='nettoyeur_registre'),
    path('outils/liste_conso_sans_presta', liste_conso_sans_presta.Liste.as_view(), name='liste_conso_sans_presta'),
    path('outils/liste_conso_sans_presta_supprimer_plusieurs/<str:listepk>', liste_conso_sans_presta.Supprimer_plusieurs.as_view(), name='liste_conso_sans_presta_supprimer_plusieurs'),

    # Utilitaires
    path('outils/procedures', procedures.View.as_view(), name='procedures'),

    # AJAX
    path('outils/rapport_activite/generer_pdf', secure_ajax(rapport_activite.Generer_pdf), name='ajax_rapport_activite_generer_pdf'),
    path('outils/get_modele_email', secure_ajax(editeur_emails.Get_modele_email), name='ajax_get_modele_email'),
    path('outils/get_signature_email', secure_ajax(editeur_emails.Get_signature_email), name='ajax_get_signature_email'),
    path('outils/get_view_editeur_email', secure_ajax(editeur_emails_express.Get_view_editeur_email), name='ajax_get_view_editeur_email'),
    path('outils/envoyer_email_express', secure_ajax(editeur_emails_express.Envoyer_email), name='ajax_envoyer_email_express'),
    path('outils/get_view_editeur_sms', secure_ajax(editeur_sms_express.Get_view_editeur_sms), name='ajax_get_view_editeur_sms'),
    path('outils/envoyer_sms_express', secure_ajax(editeur_sms_express.Envoyer_sms), name='ajax_envoyer_sms_express'),
    path('outils/get_modele_sms', secure_ajax(editeur_sms.Get_modele_sms), name='ajax_get_modele_sms'),
    path('outils/get_calendrier_annuel', secure_ajax(calendrier_annuel.Get_calendrier_annuel), name='ajax_get_calendrier_annuel'),
    path('outils/imprimer_calendrier_annuel', secure_ajax(calendrier_annuel.Imprimer_calendrier_annuel), name='ajax_imprimer_calendrier_annuel'),
    path('outils/portail/demandes/', secure_ajax(demandes_portail.Appliquer_modification, "demandes_portail_liste"), name='ajax_appliquer_modification_portail'),
    path('outils/portail/tout_valider/', secure_ajax(demandes_portail.Tout_valider, "demandes_portail_liste"), name='ajax_tout_valider_portail'),
    path('outils/sauvegarder_db/', secure_ajax(sauvegarde_creer.Sauvegarder_db, "sauvegarde_creer"), name='ajax_sauvegarder_db'),
    path('outils/mdp_impose/imposer', secure_ajax(mdp_impose.Imposer), name='ajax_mdp_impose_imposer'),
    path('outils/mdp_impose/lever', secure_ajax(mdp_impose.Lever), name='ajax_mdp_impose_lever'),
    path('outils/nettoyeur/analyser', secure_ajax(nettoyeur.Analyser), name='ajax_nettoyeur_analyser'),
    path('outils/nettoyeur/nettoyer', secure_ajax(nettoyeur.Nettoyer), name='ajax_nettoyeur_nettoyer'),
    path('outils/nettoyeur/alerte_accueil', secure_ajax(nettoyeur.Get_alerte_accueil), name='ajax_nettoyeur_alerte_accueil'),
    path('outils/nettoyeur/masquer_alerte', secure_ajax(nettoyeur.Masquer_alerte_accueil), name='ajax_nettoyeur_masquer_alerte'),
    path('outils/update/masquer_alerte', secure_ajax(update.Masquer_alerte_accueil, "update"), name='ajax_update_masquer_alerte'),
    path('outils/nettoyeur/memoriser_delais', secure_ajax(nettoyeur.Memoriser_delais), name='ajax_nettoyeur_memoriser_delais'),
    path('outils/sauvegarder_media/', secure_ajax(sauvegarde_creer.Sauvegarder_media, "sauvegarde_creer"), name='ajax_sauvegarder_media'),
    path('outils/sauvegarder_liste/', secure_ajax(sauvegarde_creer.Get_liste_sauvegardes, "sauvegarde_creer"), name='ajax_get_liste_sauvegardes'),
    path('outils/messages/marquer_lu/', secure_ajax(messagerie_portail.Marquer_lu, ("messagerie_portail", "messages_portail_liste", "famille_outils", "famille_resume")), name='ajax_message_marquer_lu'),
    path('outils/get_suivi_reservations', secure_ajax(suivi_reservations.Get_suivi_reservations), name='ajax_get_suivi_reservations'),
    path('outils/reservations_get_form_activites', secure_ajax(suivi_reservations.Get_form_activites), name='ajax_reservations_get_form_activites'),
    path('outils/reservations_get_form_periode', secure_ajax(suivi_reservations.Get_form_periode), name='ajax_reservations_get_form_periode'),
    path('outils/reservations_valider_form_activites', secure_ajax(suivi_reservations.Valider_form_activites), name='ajax_reservations_valider_form_activites'),
    path('outils/reservations_valider_form_periode', secure_ajax(suivi_reservations.Valider_form_periode), name='ajax_reservations_valider_form_periode'),
    path('outils/commandes/generer_pdf', secure_ajax(commandes.Generer_pdf, "commandes_liste"), name='ajax_commandes_generer_pdf'),
    path('outils/desk_creer/', secure_ajax(desk_creer.Generer), name='ajax_desk_generer'),
]
