# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import decimal
from django import forms
from core.models import PortailParametre, AdresseMail, ImageFond, ModeReglement, CompteBancaire, ModeleImpression, LISTE_MOIS
from django_summernote.widgets import SummernoteInplaceWidget
from django.template.loader import render_to_string


class Parametre():
    def __init__(self, *args, **kwargs):
        self.code = kwargs.get("code", None)
        self.label = kwargs.get("label", None)
        self.type = kwargs.get("type", None)
        self.valeur = kwargs.get("valeur", None)
        self.help_text = kwargs.get("help_text", None)
        self.required = kwargs.get("required", False)
        self.choix = kwargs.get("choix", [])

    def Get_ctrl(self):
        if self.type == "boolean":
            return forms.BooleanField(label=self.label, required=self.required, help_text=self.help_text)
        if self.type == "char_1ligne":
            return forms.CharField(label=self.label, required=self.required, help_text=self.help_text)
        if self.type == "char_2lignes":
            return forms.CharField(label=self.label, required=self.required, help_text=self.help_text, widget=forms.Textarea(attrs={'rows': 2}))
        if self.type == "adresse_exp":
            return forms.ChoiceField(label=self.label, choices=[(None, "Aucune")] + [(adresse_exp.pk, "%s (%s)" % (adresse_exp.adresse, adresse_exp.get_moteur_display())) for adresse_exp in AdresseMail.objects.all().order_by("adresse")], required=self.required, help_text=self.help_text)
        if self.type == "image_fond":
            return forms.ChoiceField(label=self.label, choices=[(None, "Image par défaut")] + [(image.pk, image.titre) for image in ImageFond.objects.all().order_by("titre")], required=self.required, help_text=self.help_text)
        if self.type == "comptes_bancaires":
            return forms.ChoiceField(label=self.label, choices=[(None, "Aucun")] + [(compte.pk, compte.nom) for compte in CompteBancaire.objects.all().order_by("nom")], required=self.required, help_text=self.help_text)
        if self.type == "modes_reglements":
            return forms.ChoiceField(label=self.label, choices=[(None, "Aucun")] + [(mode.pk, mode.label) for mode in ModeReglement.objects.all().order_by("label")], required=self.required, help_text=self.help_text)
        if self.type == "modeles_impressions_factures":
            return forms.ChoiceField(label=self.label, choices=[(None, "Aucun")] + [(modele.pk, modele.nom) for modele in ModeleImpression.objects.filter(categorie="facture").order_by("nom")], required=self.required, help_text=self.help_text)
        if self.type == "modeles_impressions_attestations_fiscales":
            return forms.ChoiceField(label=self.label, choices=[(None, "Aucun")] + [(modele.pk, modele.nom) for modele in ModeleImpression.objects.filter(categorie="attestation_fiscale", modele_document__isnull=False).order_by("nom")], required=self.required, help_text=self.help_text)
        if self.type == "modeles_impressions_recus":
            return forms.ChoiceField(label=self.label, choices=[(None, "Aucun")] + [(modele.pk, modele.nom) for modele in ModeleImpression.objects.filter(categorie="reglement").order_by("nom")], required=self.required, help_text=self.help_text)
        if self.type == "choix":
            return forms.ChoiceField(label=self.label, choices=self.choix, required=self.required, help_text=self.help_text)
        if self.type == "decimal":
            return forms.DecimalField(label=self.label, max_digits=6, decimal_places=2, initial=0.0, required=self.required, help_text=self.help_text)
        if self.type == "duree_certification":
            return forms.ChoiceField(label=self.label, choices=[(None, "Illimitée"), ("DUREE_3", "3 mois"), ("DUREE_6", "6 mois"), ("DUREE_12", "12 mois"), ("DUREE_24", "24 mois"), ("DUREE_36", "36 mois")] + [("DATE_%d" % num_mois, "Jusqu'au 1er %s suivant" % label_mois.lower()) for num_mois, label_mois in LISTE_MOIS], required=self.required, help_text=self.help_text)
        if self.type == "html":
            return forms.CharField(label=self.label, required=self.required, help_text=self.help_text, widget=SummernoteInplaceWidget(
                attrs={'summernote': {'width': '100%', 'height': '200px', 'toolbar': [
                    # ['style', ['style']],
                    ['font', ['bold', 'underline', 'clear']],
                    # ['fontname', ['fontname']],
                    ['color', ['color']],
                    ['para', ['ul', 'ol', 'paragraph']],
                    ['table', ['table']],
                    # ['insert', ['link', 'picture', 'video']],
                    ['view', ['fullscreen', 'codeview', 'help']],
                ]}}))

    def From_db(self, valeur=""):
        if self.type == "boolean":
            self.valeur = valeur == "True"
        else:
            self.valeur = valeur




LISTE_PARAMETRES = [
    # Généralités
    Parametre(code="multilingue", label="Interface multilingue", type="boolean", valeur=True, help_text="Cochez cette case pour afficher le sélecteur de langues sur le portail."),

    # Connexion
    Parametre(code="connexion_adresse_exp", label="Adresse d'expédition", type="adresse_exp", valeur=None, help_text="Cette adresse mail est utilisée pour envoyer des mails de réinitialisation de mots de passe. A défaut de sélection, la fonction mot de passe oublié sera désactivée."),
    Parametre(code="connexion_texte_pas_codes", label="Texte pour la boîte de dialogue 'Pas de codes d'accès ?'", type="html", valeur="Contactez directement l'organisme pour recevoir vos codes d'accès."),
    Parametre(code="connexion_creation_compte", label="Autoriser la création autonome de comptes utilisateurs", type="boolean", valeur=False, help_text="En activant cette option, vous autorisez un usager à créer une fiche famille et les fiches individuelles directement sur le portail. Nécessite une adresse d'expédition active ci-dessus pour l'envoi de l'email d'activation."),
    Parametre(code="connexion_question_perso", label="Activer la question personnelle de sécurité lors du changement de mot de passe", type="boolean", valeur=True, help_text="L'usager doit répondre à une question personnelle lors de la personnalisation de son mot de passe."),

    # Accueil
    Parametre(code="accueil_texte_bienvenue", label="Texte de bienvenue", type="html", valeur="Bienvenue sur le portail Famille"),
    Parametre(code="accueil_url_video", label="URL vidéo", type="char_1ligne", valeur="", help_text="Saisissez l'URL d'un tutoriel vidéo que vous souhaitez voir apparaître sur la page d'accueil. Pour insérer une vidéo Youtube, saisissez l'url 'https://www.youtube.com/embed/xxxxxx' en remplaçant les x par le code youtube de la vidéo."),
    Parametre(code="accueil_titre_video", label="Titre de la vidéo", type="char_1ligne", valeur="Découvrez le portail en vidéo", help_text="Saisissez le titre qui apparaîtra dans le bouton de lecture de la vidéo."),

    # Renseignements
    Parametre(code="renseignements_afficher_page", label="Afficher la page", type="boolean", valeur=True),
    Parametre(code="renseignements_intro", label="Texte d'introduction", type="char_2lignes", valeur="Cliquez sur l'une des fiches listées ci-dessous pour consulter les renseignements et les corriger si besoin."),
    Parametre(code="renseignements_creation_individu", label="Autoriser la création autonome de fiches individuelles", type="boolean", valeur=False, help_text="En activant cette option, vous autorisez un usager à créer des fiches individuelles directement sur le portail. Notez que cette option est systématiquement active si vous avez activé la création autonome des comptes utilisateurs."),
    Parametre(code="validation_auto:famille_caisse", label="Validation automatique de la page 'Caisse'", type="boolean", valeur=True),
    Parametre(code="validation_auto:individu_identite", label="Validation automatique de la page 'Identité'", type="boolean", valeur=True),
    Parametre(code="validation_auto:individu_coords", label="Validation automatique de la page 'Coordonnées'", type="boolean", valeur=True),
    Parametre(code="validation_auto:individu_regimes_alimentaires", label="Validation automatique de la page 'Régimes alimentaires'", type="boolean", valeur=True),
    Parametre(code="validation_auto:individu_maladies", label="Validation automatique de la page 'Maladies'", type="boolean", valeur=True),
    Parametre(code="validation_auto:individu_medecin", label="Validation automatique de la page 'Médecin'", type="boolean", valeur=True),
    Parametre(code="renseignements_duree_certification", label="Durée de validité d'une certification", type="duree_certification", valeur=None, help_text="Par défaut, une certification est illimitée mais elle peut également être valable pour une durée donnée ou jusqu'à une date donnée. Une fois la certification expirée, la famille doit certifier de nouveau ses fiches de renseignements sur le portail."),

    # Documents
    Parametre(code="cotisations_afficher_page", label="Afficher la page", type="boolean", valeur=False),
    Parametre(code="cotisations_intro", label="Texte d'introduction", type="char_2lignes", valeur="Vous pouvez ici consulter les informations au sujet des adhésions."),

    # Documents
    Parametre(code="documents_afficher_page", label="Afficher la page", type="boolean", valeur=True),
    Parametre(code="documents_intro", label="Texte d'introduction", type="char_2lignes", valeur="Vous pouvez ici consulter ou transmettre des documents."),

    # Activités
    Parametre(code="activites_afficher_page", label="Afficher la page", type="boolean", valeur=True),
    Parametre(code="activites_intro", label="Texte d'introduction", type="char_2lignes", valeur="Cette page liste des activités auxquelles sont actuellement inscrits les membres de la famille."),

    # Réservations
    Parametre(code="reservations_afficher_page", label="Afficher la page", type="boolean", valeur=True),
    Parametre(code="reservations_intro", label="Texte d'introduction", type="char_2lignes", valeur="Sélectionnez une activité puis cliquez sur une des périodes disponibles pour accéder au calendrier des réservations correspondant."),
    Parametre(code="reservations_intro_planning", label="Texte d'introduction du planning", type="char_2lignes", valeur="Cliquez dans les cases pour ajouter ou supprimer des consommations avant de valider l'envoi des données."),
    Parametre(code="reservations_adresse_exp", label="Adresse d'expédition pour confirmation par email", type="adresse_exp", valeur=None, help_text="Cette adresse mail est utilisée pour envoyer des mails de confirmation des modifications effectuées dans les réservations."),
    Parametre(code="reservations_blocage_impayes", label="Blocage si impayés", type="choix", valeur=None, choix=[(None, "Désactivé")] + [(x, "Si impayés >= %d Euros" % x) for x in (1, 20, 50, 100, 200, 300, 400, 500, 1000, 1500, 2000, 3000)] + [(x+10000, "Si impayés facturés >= %d Euros" % x) for x in (1, 20, 50, 100, 200, 300, 400, 500, 1000, 1500, 2000, 3000)], help_text="Vous pouvez empêcher la famille d'accéder aux réservations en cas d'impayés."),
    Parametre(code="reservations_ventilation_auto", label="Effectuer une ventilation automatique si besoin après la modification du planning", type="boolean", valeur=False, help_text="Après la modification du planning, une ventilation automatique est effectuée si besoin afin de ventiler d'éventuels avoirs."),
    Parametre(code="reservations_afficher_facturation", label="Afficher la facturation", type="boolean", valeur=False, help_text="Comme dans la grille des consommations, le cadre Facturation apparaît à côté du planning des réservations et permet aux familles de visualiser les prestations."),
    Parametre(code="reservations_afficher_forfaits", label="Afficher la liste des forfaits-crédit", type="boolean", valeur=False, help_text="Affiche la liste des forfaits-crédit de la période et permet l'ajout, la modification et la suppression des forfaits par la famille. Ne fonctionne que si l'affichage de la facturation est activé."),

    # Facturation
    Parametre(code="facturation_afficher_page", label="Afficher la page", type="boolean", valeur=True),
    Parametre(code="facturation_intro", label="Texte d'introduction", type="char_2lignes", valeur="Vous pouvez consulter ici les données de facturation."),
    Parametre(code="facturation_afficher_solde_famille", label="Afficher le solde de la famille", type="boolean", valeur=False),
    Parametre(code="facturation_afficher_numero_facture", label="Afficher le numéro des factures", type="boolean", valeur=True),
    Parametre(code="facturation_afficher_solde_facture", label="Afficher le solde actuel des factures", type="boolean", valeur=True),
    Parametre(code="facturation_autoriser_detail_facture", label="Afficher le détail des factures", type="boolean", valeur=True),
    Parametre(code="facturation_autoriser_telechargement_facture", label="Autoriser le téléchargement des factures", type="boolean", valeur=True),
    Parametre(code="facturation_modele_impression_facture", label="Modèle d'impression des factures", type="modeles_impressions_factures", valeur=None, help_text="Vous devez au préalable créer un modèle d'impression pour la catégorie facture depuis le menu Paramétrage > Modèles d'impressions."),
    Parametre(code="facturation_autoriser_telechargement_attestation_fiscale", label="Autoriser le téléchargement des attestations fiscales", type="boolean", valeur=False, help_text="Seules les attestations fiscales publiées sont visibles par les familles. Vous pouvez les publier à la fin de leur génération ou depuis le menu Facturation > Liste des attestations fiscales."),
    Parametre(code="facturation_modele_impression_attestation_fiscale", label="Modèle d'impression des attestations fiscales", type="modeles_impressions_attestations_fiscales", valeur=None, help_text="Vous devez au préalable créer un modèle d'impression pour la catégorie attestation fiscale depuis le menu Paramétrage > Modèles d'impressions."),

    # Paiement en ligne
    Parametre(code="paiement_ligne_systeme", label="Paiement en ligne", type="choix", valeur=None, choix=[(None, "Aucun"), ("payfip", "PayFIP"), ("payzen", "Payzen"), ("helloasso", "HelloAsso"), ("demo", "Mode démo")], help_text="Sélectionnez un système de paiement en ligne."),
    Parametre(code="paiement_ligne_mode_reglement", label="Mode de règlement", type="modes_reglements", valeur=None, help_text="Sélectionnez le mode de règlement qui est associé aux paiements en ligne."),
    Parametre(code="paiement_ligne_compte_bancaire", label="Compte bancaire", type="comptes_bancaires", valeur=None, help_text="Sélectionnez le compte bancaire qui est associé aux paiements en ligne."),
    Parametre(code="paiement_ligne_montant_minimal", label="Montant minimal autorisé", type="decimal", valeur=decimal.Decimal("1.00")),
    Parametre(code="paiement_ligne_multi_factures", label="Autoriser le paiement multi factures", type="boolean", valeur=False, help_text="Cochez la case pour autoriser le paiement de plusieurs factures à la fois avec un seul paiement."),
    Parametre(code="paiement_ligne_off_si_prelevement", label="Désactiver le paiement en ligne si prélèvement auto.", type="boolean", valeur=True),
    Parametre(code="payfip_protocole", label="Protocole PayFiP", type="choix", valeur="url", choix=[("url", "Mode URL"), ("ws", "Web service (recommandé)")], help_text="Le mode web service est plus sûr : le résultat de chaque paiement est vérifié auprès de la DGFiP. Il nécessite l'option 'PayFiP régie Web Service' auprès de votre correspondant moyens de paiement DGFiP."),
    Parametre(code="payfip_contrat", label="Contrat PayFiP", type="choix", valeur="regie", choix=[("regie", "PayFiP Régie"), ("role", "PayFiP Rôle (ORMC)")], help_text="Type d'adhésion PayFiP de la collectivité. En Rôle, les factures doivent avoir été transmises à la trésorerie dans un lot PES (rôle ORMC) et le paiement utilise le mode URL."),
    Parametre(code="payfip_mode", label="Mode de fonctionnement", type="choix", valeur="test", choix=[("test", "Test"), ("validation", "Validation"), ("production", "Production")], help_text="Sélectionnez le mode de fonctionnement."),
    Parametre(code="payzen_site_id", label="Identifiant boutique", type="char_1ligne", valeur="", help_text="Saisissez l'identifiant boutique que vous trouverez sur le backoffice Payzen."),
    Parametre(code="payzen_certificat_test", label="Certificat de test", type="char_1ligne", valeur="", help_text="Saisissez le certificat de test que vous trouverez sur le backoffice Payzen."),
    Parametre(code="payzen_certificat_production", label="Certificat de production", type="char_1ligne", valeur="", help_text="Saisissez le certificat de production que vous trouverez sur le backoffice Payzen."),
    Parametre(code="payzen_mode", label="Mode de fonctionnement", type="choix", valeur="TEST", choix=[("TEST", "Test"), ("PRODUCTION", "Production")], help_text="Sélectionnez un mode de fonctionnement."),
    Parametre(code="payzen_algo", label="Algorithme de signature", type="choix", valeur="sha1", choix=[("sha1", "SHA-1"), ("hmac_sha256", "HMAC-SHA-256")], help_text="Sélectionnez l'algorithme de signature qui a été paramétré sur votre backoffice Payzen."),
    Parametre(code="payzen_echelonnement", label="Proposer le paiement en 3 fois", type="boolean", valeur=False),
    Parametre(code="helloasso_organisation_slug", label="Identifiant de l'organisation (slug)", type="char_1ligne", valeur="", help_text="Saisissez l'identifiant de votre organisation tel qu'il apparaît dans l'URL de votre page HelloAsso (ex : 'mon-association')."),
    Parametre(code="helloasso_client_id", label="Client ID", type="char_1ligne", valeur="", help_text="Saisissez le Client ID obtenu depuis votre espace HelloAsso (Mon compte > Configuration de l'API)."),
    Parametre(code="helloasso_client_secret", label="Client secret", type="char_1ligne", valeur="", help_text="Saisissez le Client secret obtenu depuis votre espace HelloAsso (Mon compte > Configuration de l'API)."),
    Parametre(code="helloasso_mode", label="Mode de fonctionnement", type="choix", valeur="sandbox", choix=[("sandbox", "Test (sandbox)"), ("production", "Production")], help_text="Sélectionnez un mode de fonctionnement. Le mode Test utilise l'environnement de test d'HelloAsso (api.helloasso-sandbox.com)."),
    Parametre(code="helloasso_cle_notification", label="Clé de sécurité des notifications", type="char_1ligne", valeur="", help_text="Saisissez une chaîne de caractères secrète et difficile à deviner (ex : 40 caractères aléatoires). Cette clé doit être incluse dans l'URL de notification configurée sur votre espace HelloAsso, sous la forme '.../notification_helloasso/VOTRE_CLE'. Elle empêche des tiers de déclencher de fausses notifications."),

    # Règlements
    Parametre(code="reglements_afficher_page", label="Afficher la page", type="boolean", valeur=True),
    Parametre(code="reglements_intro", label="Texte d'introduction", type="char_2lignes", valeur="Vous pouvez consulter ici la liste de vos règlements."),
    Parametre(code="reglements_afficher_encaissement", label="Afficher la date d'encaissement", type="boolean", valeur=True),
    Parametre(code="reglements_autoriser_telechargement_recu", label="Autoriser le téléchargement du reçu", type="boolean", valeur=True),
    Parametre(code="reglements_modele_impression_recu", label="Modèle d'impression des reçus", type="modeles_impressions_recus", valeur=None, help_text="Vous devez au préalable créer un modèle d'impression pour la catégorie reçu depuis le menu Paramétrage > Modèles d'impressions."),

    # Contact
    Parametre(code="contact_afficher_page", label="Afficher la page", type="boolean", valeur=True),
    Parametre(code="contact_intro", label="Texte d'introduction", type="char_2lignes", valeur="Vous pouvez trouver ici les moyens de correspondre avec l'organisateur."),
    Parametre(code="messagerie_intro", label="Texte d'introduction de la messagerie", type="char_2lignes", valeur="Saisissez un message et cliquez sur le bouton Envoyer."),
    Parametre(code="messagerie_envoyer_notification_famille", label="Envoyer une notification par email des messages postés à la famille", type="boolean", valeur=True),
    Parametre(code="messagerie_envoyer_notification_admin", label="Envoyer une notification par email des messages postés à l'administrateur", type="boolean", valeur=True),
    Parametre(code="contact_afficher_coords_structures", label="Afficher les coordonnées des structures", type="boolean", valeur=True),
    Parametre(code="contact_afficher_coords_organisateur", label="Afficher les coordonnées de l'organisateur", type="boolean", valeur=True),

    # Espace collaborateur
    Parametre(code="collaborateurs_espace_actif", label="Activer l'espace collaborateur", type="boolean", valeur=False, help_text="Permet aux collaborateurs disposant de codes d'accès (onglet Espace collaborateur de leur fiche) de se connecter au portail pour consulter leur planning, leurs congés et leurs documents."),
    Parametre(code="collaborateurs_texte_bienvenue", label="Texte de bienvenue", type="char_2lignes", valeur="", help_text="Texte facultatif affiché en haut de la page d'accueil de l'espace collaborateur."),
    Parametre(code="collaborateurs_demandes_absences", label="Autoriser les demandes d'absence", type="boolean", valeur=True, help_text="Le collaborateur peut demander une absence depuis son espace. La demande est ensuite traitée dans Collaborateurs > Demandes d'absence."),
    Parametre(code="collaborateurs_depot_pieces", label="Autoriser la transmission de documents", type="boolean", valeur=True, help_text="Le collaborateur peut transmettre une pièce (certificat, diplôme...). Elle reste en cours de vérification jusqu'à sa validation dans l'onglet Pièces de sa fiche."),
    Parametre(code="collaborateurs_saisie_realise", label="Autoriser la déclaration des heures réalisées", type="boolean", valeur=False, help_text="Le collaborateur peut déclarer ses horaires réels des deux dernières semaines. Une déclaration identique au planning est enregistrée directement ; un écart est soumis à validation (Collaborateurs > Heures déclarées)."),
    Parametre(code="collaborateurs_notifier_planning", label="Envoyer le récapitulatif des changements de planning", type="boolean", valeur=False, help_text="Chaque soir, les collaborateurs dont la case Notifications est cochée dans la fiche reçoivent un email récapitulant les changements de leur planning sur les 14 prochains jours. Nécessite la tâche planifiée noethysweb.cron.Envoyer_recapitulatifs_planning."),
    Parametre(code="collaborateurs_adresse_exp", label="Adresse d'expédition", type="adresse_exp", valeur=None, help_text="Adresse utilisée pour les emails de l'espace collaborateur (demandes, décisions, récapitulatifs). A défaut, aucun email n'est envoyé."),
    Parametre(code="collaborateurs_email_responsables", label="Email des responsables", type="char_1ligne", valeur="", help_text="Adresse(s) prévenue(s) des demandes et des documents à vérifier lorsque le collaborateur n'appartient à aucun groupe ayant des superviseurs. Séparez plusieurs adresses par des points-virgules."),

    # Mentions
    Parametre(code="mentions_afficher_page", label="Afficher la page", type="boolean", valeur=True),
    Parametre(code="mentions_intro", label="Texte d'introduction", type="char_2lignes", valeur="Vous pouvez consulter ici les mentions légales du portail."),
    Parametre(code="mentions_type", label="Mentions légales", type="choix", valeur="DEFAUT", choix=[("DEFAUT", "Mentions par défaut"), ("PERSO", "Mentions personnalisées")], help_text="Vous pouvez choisir d'utiliser les mentions par défaut fournies avec Noethysweb ou saisir un texte personnalisé."),
    Parametre(code="mentions_html", label="Mentions personnalisées", type="html", valeur="", help_text="Vous pouvez insérer dans le texte les mots-clés suivants : {ORGANISATEUR_NOM},  {ORGANISATEUR_RUE}, {ORGANISATEUR_CP}, {ORGANISATEUR_VILLE}, {URL_PORTAIL}."),

    # Accessibilité
    Parametre(code="accessibilite_declaration_type", label="Déclaration d'accessibilité", type="choix", valeur="DEFAUT", choix=[("DEFAUT", "Déclaration par défaut"), ("PERSO", "Déclaration personnalisée")], help_text="Vous pouvez choisir d'utiliser la déclaration d'accessibilité par défaut fournie avec Noethysweb ou saisir une déclaration personnalisée."),
    Parametre(code="accessibilite_declaration_html", label="Déclaration personnalisée", type="html", valeur="", help_text="Vous pouvez insérer dans le texte les mots-clés suivants : {ORGANISATEUR_NOM},  {ORGANISATEUR_RUE}, {ORGANISATEUR_CP}, {ORGANISATEUR_VILLE}, {URL_PORTAIL}."),

    # Application mobile (PWA)
    Parametre(code="pwa_actif", label="Permettre l'installation du portail comme une application", type="boolean", valeur=False, help_text="Les familles pourront installer le portail sur l'écran d'accueil de leur téléphone ou tablette (Android et iPhone), sans passer par un store."),
    Parametre(code="pwa_nom_court", label="Nom affiché sous l'icône", type="char_1ligne", valeur="", help_text="12 caractères maximum conseillés. A défaut, le nom de l'organisateur est utilisé."),
    Parametre(code="pwa_icone_source", label="Icône de l'application", type="choix", valeur="LOGO", choix=[("LOGO", "Logo de l'organisateur"), ("NOETHYSWEB", "Icône de Noethysweb")], help_text="Utilisée si aucune icône spécifique n'a été chargée dans le paramétrage de l'organisateur."),

]


def Get_dict_parametres():
    """ Renvoi un dict code: valeur des paramètres """
    dict_parametres = {parametre.code: parametre for parametre in LISTE_PARAMETRES}
    for parametre_db in PortailParametre.objects.all():
        if parametre_db.code in dict_parametres:
            dict_parametres[parametre_db.code].From_db(parametre_db.valeur)
    return {code: parametre.valeur for code, parametre in dict_parametres.items()}

def Get_parametre(code=""):
    parametres = Get_dict_parametres()
    return parametres.get(code, None)
