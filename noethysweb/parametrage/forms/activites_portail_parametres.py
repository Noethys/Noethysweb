# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime, copy
from django import forms
from django.forms import ModelForm
from core.forms.base import FormulaireBase
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, HTML, Fieldset, Div
from crispy_forms.bootstrap import Field, InlineCheckboxes
from core.utils.utils_commandes import Commandes
from core.utils.utils_texte import Creation_tout_cocher
from core.models import Activite, ModeleEmail, JOURS_SEMAINE, JOURS_COMPLETS_SEMAINE
from core.widgets import DateTimePickerWidget, DatePickerWidget


class Formulaire(FormulaireBase, ModelForm):
    portail_inscriptions_date_debut = forms.DateTimeField(label="Date de début*", required=False, widget=DateTimePickerWidget(), help_text="Saisissez la date et l'heure à partir desquelles les usagers peuvent demander une inscription depuis le portail.")
    portail_inscriptions_date_fin = forms.DateTimeField(label="Date de fin*", required=False, widget=DateTimePickerWidget(), help_text="Saisissez la date et l'heure jusqu'auxquelles les usagers peuvent demander une inscription depuis le portail.")

    # Limite de modification
    liste_choix = [(None, "Aucun"),]
    liste_choix.extend([(1000 + num_jour, "%s précédent" % label_jour) for num_jour, label_jour in JOURS_COMPLETS_SEMAINE])
    liste_choix.extend([(2000 + num_jour, "%s de la semaine précédente" % label_jour) for num_jour, label_jour in JOURS_COMPLETS_SEMAINE])
    liste_choix.extend([(3000 + num_jour, "%s de la semaine S-2" % label_jour) for num_jour, label_jour in JOURS_COMPLETS_SEMAINE])
    liste_choix.append((0, "Jour J"))
    for x in range(1, 31):
        liste_choix.append((x, "Jour J-%d" % x))
    liste_choix.append((60, "Jour J-60"))
    liste_choix.append((90, "Jour J-90"))
    liste_choix.append((120, "Jour J-120"))
    liste_choix.append((150, "Jour J-150"))
    liste_choix.append((180, "Jour J-180"))
    liste_choix.append((365, "Jour J-365"))
    liste_choix.extend([(4000 + x, "%d du mois précédent" % x) for x in range(1, 31)])

    limite_delai_ajout = forms.TypedChoiceField(label="Délai d'ajout", choices=liste_choix, initial=None, required=False, help_text="Une réservation peut être ajoutée jusqu'à...")
    limite_heure_ajout = forms.TimeField(label="Heure limite", required=False, widget=forms.TimeInput(attrs={'type': 'time'}), help_text="Saisissez l'heure limite du jour sélectionné ci-dessus. Exemple : avec 'Jour J-2' et 09:30, une réservation pour un jeudi pourra être ajoutée jusqu'au mardi à 9h30.")
    exclure_weekends_ajout = forms.BooleanField(label="Exclure les weeks-ends", required=False, initial=False, help_text="Cochez cette case pour que les samedis et dimanches ne soient pas comptés dans le délai. Uniquement pour les délais de type 'Jour J-x'.")
    exclure_feries_ajout = forms.BooleanField(label="Exclure les jours fériés", required=False, initial=False, help_text="Cochez cette case pour que les jours fériés ne soient pas comptés dans le délai. Uniquement pour les délais de type 'Jour J-x'.")
    exclure_jours_ajout = forms.MultipleChoiceField(label="Exclure les jours", required=False, widget=forms.CheckboxSelectMultiple, choices=JOURS_SEMAINE, help_text=Creation_tout_cocher("exclure_jours"))

    liste_choix_suppr = copy.copy(liste_choix)
    liste_choix_suppr[0] = (None, "Identique au délai d'ajout")
    liste_choix_suppr.insert(1, (-1, "Aucun"))
    limite_delai_suppr = forms.TypedChoiceField(label="Délai de suppression", choices=liste_choix_suppr, initial=None, required=False, help_text="Une réservation peut être supprimée jusqu'à...")
    limite_heure_suppr = forms.TimeField(label="Heure limite", required=False, widget=forms.TimeInput(attrs={'type': 'time'}), help_text="Saisissez l'heure limite du jour sélectionné ci-dessus. Exemple : avec 'Jour J-2' et 09:30, une réservation pour un jeudi pourra être supprimée jusqu'au mardi à 9h30.")
    exclure_weekends_suppr = forms.BooleanField(label="Exclure les weeks-ends", required=False, initial=False, help_text="Cochez cette case pour que les samedis et dimanches ne soient pas comptés dans le délai. Uniquement pour les délais de type 'Jour J-x'.")
    exclure_feries_suppr = forms.BooleanField(label="Exclure les jours fériés", required=False, initial=False, help_text="Cochez cette case pour que les jours fériés ne soient pas comptés dans le délai. Uniquement pour les délais de type 'Jour J-x'.")
    exclure_jours_suppr = forms.MultipleChoiceField(label="Exclure les jours", required=False, widget=forms.CheckboxSelectMultiple, choices=JOURS_SEMAINE, help_text=Creation_tout_cocher("exclure_jours"))

    # Délai de transformation en absence injustifiée
    limite_delai_absenti = forms.TypedChoiceField(label="Délai d'annulation sans frais", choices=liste_choix, initial=None, required=False, help_text="Une réservation peut être supprimée sans conséquence jusqu'à... Au-delà, et tant que le délai de suppression n'est pas dépassé, la réservation supprimée par la famille est conservée en absence injustifiée (et facturée selon le paramétrage des tarifs). Ce délai doit donc être plus long que le délai de suppression.")
    limite_heure_absenti = forms.TimeField(label="Heure limite", required=False, widget=forms.TimeInput(attrs={'type': 'time'}), help_text="Saisissez l'heure limite du jour sélectionné ci-dessus. Exemple : avec 'Jour J-4' et 12:00, une réservation pour un lundi pourra être annulée sans frais jusqu'au mercredi précédent à 12h (week-ends exclus).")
    exclure_weekends_absenti = forms.BooleanField(label="Exclure les weeks-ends", required=False, initial=False, help_text="Cochez cette case pour que les samedis et dimanches ne soient pas comptés dans le délai. Uniquement pour les délais de type 'Jour J-x'.")
    exclure_feries_absenti = forms.BooleanField(label="Exclure les jours fériés", required=False, initial=False, help_text="Cochez cette case pour que les jours fériés ne soient pas comptés dans le délai. Uniquement pour les délais de type 'Jour J-x'.")

    # Délais spécifiques par jour de la semaine
    delais_jours_ajout = forms.BooleanField(label="Définir un délai différent selon le jour de la semaine", required=False, initial=False, help_text="Cochez cette case si le délai d'ajout dépend du jour réservé. Exemple : réservation des lundis jusqu'au jeudi précédent et des vendredis jusqu'au mardi. Les jours laissés sur 'Identique au délai général' utilisent le délai ci-dessus.")
    delais_jours_suppr = forms.BooleanField(label="Définir un délai différent selon le jour de la semaine", required=False, initial=False, help_text="Cochez cette case si le délai de suppression dépend du jour réservé. Les jours laissés sur 'Identique au délai général' utilisent le délai ci-dessus.")
    liste_choix_jour = [(None, "Identique au délai général"), (-1, "Aucun délai")] + liste_choix[1:]

    class Meta:
        model = Activite
        fields = ["portail_inscriptions_affichage", "portail_inscriptions_date_debut", "portail_inscriptions_date_fin", "portail_reservations_affichage",
                  "portail_reservations_limite", "portail_reservations_limite_suppr", "portail_reservations_limite_absenti", "portail_afficher_dates_passees", "portail_masquer_capacite", "portail_inscriptions_bloquer_si_complet", "portail_inscriptions_imposer_pieces",
                  "portail_inscriptions_categories", "portail_inscriptions_age_min", "portail_inscriptions_age_max", "portail_inscriptions_age_date",
                  "portail_inscriptions_age_date_specifique", "portail_inscriptions_non_eligibles",
                  "reattribution_auto", "reattribution_adresse_exp", "reattribution_delai", "reattribution_modele_email",
                  "validation_type", "validation_modele_email",
                  "paiement_delai", "paiement_action", "paiement_modes", "paiement_texte", "paiement_confirmer_prelevement", "paiement_rappel",
                  ]
        widgets = {
            "portail_inscriptions_categories": forms.CheckboxSelectMultiple,
            "portail_inscriptions_age_date_specifique": DatePickerWidget(),
            "portail_inscriptions_age_min": forms.NumberInput(attrs={"min": 0, "max": 120, "placeholder": "Aucun"}),
            "portail_inscriptions_age_max": forms.NumberInput(attrs={"min": 0, "max": 120, "placeholder": "Aucun"}),
            "paiement_delai": forms.NumberInput(attrs={"min": 0, "max": 60}),
            "paiement_modes": forms.CheckboxSelectMultiple,
            "paiement_texte": forms.Textarea(attrs={"rows": 2}),
        }
        help_texts = {
            "portail_inscriptions_categories": "Seuls les membres rattachés à la famille dans les catégories cochées pourront être sélectionnés. Aucune case cochée = pas de restriction.",
            "portail_inscriptions_age_min": "Laissez vide pour ne pas limiter. Âge inclus.",
            "portail_inscriptions_age_max": "Laissez vide pour ne pas limiter. Âge inclus.",
            "portail_inscriptions_age_date": "Sélectionnez la date à laquelle l'âge de l'individu est calculé. Si l'activité n'a pas de date de début, la date de la demande est utilisée.",
            "portail_inscriptions_age_date_specifique": "Saisissez la date à laquelle l'âge est calculé.",
            "portail_inscriptions_non_eligibles": "Sélectionnez si les membres de la famille qui ne remplissent pas les conditions doivent apparaître grisés avec le motif ou ne pas apparaître du tout.",
            "portail_inscriptions_affichage": "Sélectionnez Autoriser pour permettre aux usagers de demander une inscription à cette activité depuis le portail. Cette demande devra être validée par un utilisateur.",
            "portail_reservations_affichage": "Sélectionnez Autoriser pour permettre aux usagers de gérer leurs réservations pour cette activité sur le portail.",
            "portail_inscriptions_bloquer_si_complet": "L'usager ne peut pas envoyer sa demande d'inscription si l'activité est complète.",
            "portail_inscriptions_imposer_pieces": "Cochez cette case si vous souhaitez que l'usager fournisse obligatoirement les pièces manquantes depuis le portail pour valider sa demande d'inscription.",
            "portail_afficher_dates_passees": "Vous pouvez sélectionner la période passée que l'usager pourra visualiser dans le planning des réservations sur le portail. Ces dates passées seront bien-sûr uniquement en mode lecture.",
            "portail_masquer_capacite": "Cochez cette case pour ne pas afficher, dans le planning du portail famille, les couleurs indiquant la capacité d'accueil (disponible, dernières places, complet) ni les mentions associées. Les cases resteront blanches.",
            "reattribution_adresse_exp": "Sélectionnez l'adresse d'expédition d'emails qui sera utilisée pour envoyer des notifications par email aux familles (réattributions de places, validations manuelles de réservations, réservations à régler).",
            "reattribution_modele_email": "Sélectionnez le modèle d'email qui sera utilisé pour notifier les familles par email de la réattribution. Si aucun modèle n'est disponible, vous devez le créer dans le menu Paramétrage > Modèles d'emails > Catégorie = Attribution de places disponibles. N'oubliez pas de sélectionner également au bas de cette page l'adresse d'expédition souhaitée.",
            "validation_type": "Sélectionnez Automatique pour que la réservation soit instantanée, Manuelle pour effectuer vous-même la validation manuelle de chaque réservation ou À réception du règlement pour que la réservation ne soit confirmée qu'une fois réglée (en ligne ou par tout autre mode de règlement). Dans ce dernier cas, les réservations non réglées à l'échéance sont traitées chaque nuit. Pensez à activer la préfacturation sur les périodes de réservation pour permettre le paiement en ligne.",
            "validation_modele_email": "Sélectionnez le modèle d'email qui sera utilisé pour notifier les familles par email du traitement de la demande. Uniquement utile si la validation des réservations est manuelle. Si aucun modèle n'est disponible, vous devez le créer dans le menu Paramétrage > Modèles d'emails > Catégorie = Demande d'une réservation. N'oubliez pas de sélectionner également au bas de cette page l'adresse d'expédition souhaitée.",
        }

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = 'activites_portail_parametres_form'
        self.helper.form_method = 'post'
        self.helper.use_custom_control = False

        self.helper.form_class = 'form-horizontal'
        self.helper.label_class = 'col-md-3 col-form-label'
        self.helper.field_class = 'col-md-9'

        # Délai ajout
        if self.instance.portail_reservations_limite:
            parametres_limite = self.instance.portail_reservations_limite.split("#")
            self.fields["limite_delai_ajout"].initial = int(parametres_limite[0])
            self.fields["limite_heure_ajout"].initial = datetime.datetime.strptime(parametres_limite[1], '%H:%M')
            self.fields["exclure_weekends_ajout"].initial = "exclure_weekends" in self.instance.portail_reservations_limite
            self.fields["exclure_feries_ajout"].initial = "exclure_feries" in self.instance.portail_reservations_limite
            if "exclure_jours" in self.instance.portail_reservations_limite:
                for chaine in self.instance.portail_reservations_limite.split("#"):
                    if "exclure_jours" in chaine:
                        self.fields["exclure_jours_ajout"].initial = [int(num_jour) for num_jour in chaine.replace("exclure_jours", "")]

        # Délai suppression
        if self.instance.portail_reservations_limite_suppr == "-1":
            self.fields["limite_delai_suppr"].initial = -1
        elif self.instance.portail_reservations_limite_suppr:
            parametres_limite = self.instance.portail_reservations_limite_suppr.split("#")
            self.fields["limite_delai_suppr"].initial = int(parametres_limite[0])
            self.fields["limite_heure_suppr"].initial = datetime.datetime.strptime(parametres_limite[1], '%H:%M')
            self.fields["exclure_weekends_suppr"].initial = "exclure_weekends" in self.instance.portail_reservations_limite_suppr
            self.fields["exclure_feries_suppr"].initial = "exclure_feries" in self.instance.portail_reservations_limite_suppr
            if "exclure_jours" in self.instance.portail_reservations_limite_suppr:
                for chaine in self.instance.portail_reservations_limite_suppr.split("#"):
                    if "exclure_jours" in chaine:
                        self.fields["exclure_jours_suppr"].initial = [int(num_jour) for num_jour in chaine.replace("exclure_jours", "")]

        # Délai de transformation en absence injustifiée
        if self.instance.portail_reservations_limite_absenti:
            parametres_limite = self.instance.portail_reservations_limite_absenti.split("#")
            self.fields["limite_delai_absenti"].initial = int(parametres_limite[0])
            self.fields["limite_heure_absenti"].initial = datetime.datetime.strptime(parametres_limite[1], '%H:%M')
            self.fields["exclure_weekends_absenti"].initial = "exclure_weekends" in self.instance.portail_reservations_limite_absenti
            self.fields["exclure_feries_absenti"].initial = "exclure_feries" in self.instance.portail_reservations_limite_absenti

        # Délais spécifiques par jour de la semaine
        for action, valeur in (("ajout", self.instance.portail_reservations_limite), ("suppr", self.instance.portail_reservations_limite_suppr)):
            for num_jour, label_jour in JOURS_COMPLETS_SEMAINE:
                self.fields["delai_jour%d_%s" % (num_jour, action)] = forms.TypedChoiceField(label=label_jour, choices=self.liste_choix_jour, initial=None, required=False, widget=forms.Select(attrs={"class": "form-control form-control-sm"}))
                self.fields["heure_jour%d_%s" % (num_jour, action)] = forms.TimeField(label="Heure limite", required=False, widget=forms.TimeInput(attrs={"type": "time", "class": "form-control form-control-sm"}))
            if valeur and valeur != "-1":
                for chaine in valeur.split("#")[2:]:
                    if chaine.startswith("jour") and "=" in chaine:
                        num_jour = int(chaine[4])
                        delai_jour, heure_jour = chaine.split("=")[1].split("@")
                        self.fields["delais_jours_%s" % action].initial = True
                        self.fields["delai_jour%d_%s" % (num_jour, action)].initial = int(delai_jour)
                        if heure_jour:
                            self.fields["heure_jour%d_%s" % (num_jour, action)].initial = datetime.datetime.strptime(heure_jour, "%H:%M")

        # Modèle d'email de validation
        self.fields["validation_modele_email"].queryset = ModeleEmail.objects.filter(categorie="portail_demande_reservation")

        # Modèle d'email de réattribution
        self.fields["reattribution_modele_email"].queryset = ModeleEmail.objects.filter(categorie="portail_places_disponibles")

        # Création des boutons de commande
        if self.mode == "CONSULTATION":
            commandes = Commandes(modifier_url="activites_portail_parametres_modifier", modifier_args="idactivite=activite.idactivite", modifier=True, enregistrer=False, annuler=False, ajouter=False)
            self.Set_mode_consultation()
        else:
            commandes = Commandes(annuler_url="{% url 'activites_portail_parametres' idactivite=activite.idactivite %}", ajouter=False)

        # Affichage
        self.helper.layout = Layout(
            commandes,
            Fieldset("Inscriptions",
                Field("portail_inscriptions_affichage"),
                Div(
                    Field("portail_inscriptions_date_debut"),
                    Field("portail_inscriptions_date_fin"),
                    id="bloc_inscriptions_periode"
                ),
                Field("portail_inscriptions_bloquer_si_complet"),
                Field("portail_inscriptions_imposer_pieces"),
            ),
            Fieldset("Individus autorisés à l'inscription",
                InlineCheckboxes("portail_inscriptions_categories"),
                Field("portail_inscriptions_age_min"),
                Field("portail_inscriptions_age_max"),
                Field("portail_inscriptions_age_date"),
                Div(
                    Field("portail_inscriptions_age_date_specifique"),
                    id="bloc_age_date_specifique"
                ),
                Field("portail_inscriptions_non_eligibles"),
            ),
            Fieldset("Réservations",
                Field("portail_reservations_affichage"),

                Field("portail_afficher_dates_passees"),
                Field("portail_masquer_capacite"),
                ),
            Fieldset("Délai d'ajout d'une réservation",
                Field("limite_delai_ajout"),
                Div(
                Field("limite_heure_ajout"),
                    Field("exclure_weekends_ajout"),
                    Field("exclure_feries_ajout"),
                    InlineCheckboxes("exclure_jours_ajout"),
                    Field("delais_jours_ajout"),
                    HTML(Get_html_delais_jours("ajout")),
                    id="bloc_limite_ajout"
                ),
            ),
            Fieldset("Délai de suppression d'une réservation",
                Field("limite_delai_suppr"),
                Div(
                    Field("limite_heure_suppr"),
                    Field("exclure_weekends_suppr"),
                    Field("exclure_feries_suppr"),
                    InlineCheckboxes("exclure_jours_suppr"),
                    Field("delais_jours_suppr"),
                    HTML(Get_html_delais_jours("suppr")),
                    id="bloc_limite_suppr"
                ),
            ),
            Fieldset("Annulation tardive (absence injustifiée)",
                Field("limite_delai_absenti"),
                Div(
                    Field("limite_heure_absenti"),
                    Field("exclure_weekends_absenti"),
                    Field("exclure_feries_absenti"),
                    id="bloc_limite_absenti"
                ),
            ),
            Fieldset("Validation des réservations",
                Field("validation_type"),
                Div(
                    Field("validation_modele_email"),
                    id="bloc_validation_manuelle"
                ),
                Div(
                    Field("paiement_delai"),
                    Field("paiement_action"),
                    InlineCheckboxes("paiement_modes"),
                    Field("paiement_texte"),
                    Field("paiement_confirmer_prelevement"),
                    Field("paiement_rappel"),
                    id="bloc_validation_paiement"
                ),
            ),
            Fieldset("Réattribution des places en attente",
                Field("reattribution_auto"),
                Field("reattribution_delai"),
                Field("reattribution_modele_email"),
            ),
            Fieldset("Expédition d'emails",
                Field("reattribution_adresse_exp"),
            ),
            HTML(EXTRA_SCRIPT),
        )

    def clean(self):
        # Individus autorisés à l'inscription
        age_min, age_max = self.cleaned_data.get("portail_inscriptions_age_min"), self.cleaned_data.get("portail_inscriptions_age_max")
        if age_min is not None and age_max is not None and age_min > age_max:
            self.add_error("portail_inscriptions_age_max", "L'âge maximal doit être supérieur ou égal à l'âge minimal")
            return
        if self.cleaned_data.get("portail_inscriptions_age_date") == "DATE":
            if not self.cleaned_data.get("portail_inscriptions_age_date_specifique"):
                self.add_error("portail_inscriptions_age_date_specifique", "Vous devez saisir la date de calcul de l'âge")
                return
        else:
            self.cleaned_data["portail_inscriptions_age_date_specifique"] = None

        # Inscriptions
        if self.cleaned_data["portail_inscriptions_affichage"] == "PERIODE":
            if not self.cleaned_data["portail_inscriptions_date_debut"]:
                self.add_error('portail_inscriptions_date_debut', "Vous devez sélectionner une date de début d'affichage")
                return
            if not self.cleaned_data["portail_inscriptions_date_fin"]:
                self.add_error('portail_inscriptions_date_fin', "Vous devez sélectionner une date de fin d'affichage")
                return
            if self.cleaned_data["portail_inscriptions_date_debut"] > self.cleaned_data["portail_inscriptions_date_fin"] :
                self.add_error('portail_inscriptions_date_fin', "La date de fin d'affichage doit être supérieure à la date de début")
                return
        else:
            self.cleaned_data["portail_inscriptions_date_debut"] = None
            self.cleaned_data["portail_inscriptions_date_fin"] = None

        # Délai ajout réservation
        if self.cleaned_data["limite_delai_ajout"]:
            if not self.cleaned_data["limite_heure_ajout"]:
                self.add_error("limite_heure_ajout", "Vous devez spécifier une heure limite pour le délai d'ajout")
                return
            parametres_limite = [self.cleaned_data["limite_delai_ajout"], self.cleaned_data["limite_heure_ajout"].strftime('%H:%M')]
            if self.cleaned_data["exclure_weekends_ajout"]: parametres_limite.append("exclure_weekends")
            if self.cleaned_data["exclure_feries_ajout"]: parametres_limite.append("exclure_feries")
            if self.cleaned_data["exclure_jours_ajout"]: parametres_limite.append("exclure_jours%s" % "".join(str(num_jour) for num_jour in self.cleaned_data["exclure_jours_ajout"]))
            if not self.Ajouter_delais_jours(parametres_limite, "ajout"):
                return
            self.cleaned_data["portail_reservations_limite"] = "#".join(parametres_limite)
        else:
            self.cleaned_data["portail_reservations_limite"] = None

        # Délai suppression réservation
        if self.cleaned_data["limite_delai_suppr"] == "-1":
            self.cleaned_data["portail_reservations_limite_suppr"] = "-1"
        elif self.cleaned_data["limite_delai_suppr"]:
            if not self.cleaned_data["limite_heure_suppr"]:
                self.add_error("limite_heure_suppr", "Vous devez spécifier une heure limite pour le délai de suppression")
                return
            parametres_limite = [self.cleaned_data["limite_delai_suppr"], self.cleaned_data["limite_heure_suppr"].strftime('%H:%M')]
            if self.cleaned_data["exclure_weekends_suppr"]: parametres_limite.append("exclure_weekends")
            if self.cleaned_data["exclure_feries_suppr"]: parametres_limite.append("exclure_feries")
            if self.cleaned_data["exclure_jours_suppr"]: parametres_limite.append("exclure_jours%s" % "".join(str(num_jour) for num_jour in self.cleaned_data["exclure_jours_suppr"]))
            if not self.Ajouter_delais_jours(parametres_limite, "suppr"):
                return
            self.cleaned_data["portail_reservations_limite_suppr"] = "#".join(parametres_limite)
        else:
            self.cleaned_data["portail_reservations_limite_suppr"] = None

        # Délai de transformation en absence injustifiée
        if self.cleaned_data["limite_delai_absenti"]:
            if not self.cleaned_data["limite_heure_absenti"]:
                self.add_error("limite_heure_absenti", "Vous devez spécifier une heure limite pour le délai d'annulation sans frais")
                return
            # Cohérence avec le délai de suppression (comparable uniquement pour deux délais de type 'Jour J-x')
            delai_suppr = self.cleaned_data["portail_reservations_limite_suppr"]
            if delai_suppr is None:
                delai_suppr = self.cleaned_data["portail_reservations_limite"]
            if delai_suppr and delai_suppr != "-1":
                jours_suppr, heure_suppr = int(delai_suppr.split("#")[0]), delai_suppr.split("#")[1]
                jours_absenti, heure_absenti = int(self.cleaned_data["limite_delai_absenti"]), self.cleaned_data["limite_heure_absenti"].strftime('%H:%M')
                if jours_suppr < 1000 and jours_absenti < 1000 and (jours_absenti < jours_suppr or (jours_absenti == jours_suppr and heure_absenti >= heure_suppr)):
                    self.add_error("limite_delai_absenti", "Le délai d'annulation sans frais doit se terminer avant le délai de suppression. Sinon, il n'aura aucun effet")
                    return
            parametres_limite = [self.cleaned_data["limite_delai_absenti"], self.cleaned_data["limite_heure_absenti"].strftime('%H:%M')]
            if self.cleaned_data["exclure_weekends_absenti"]: parametres_limite.append("exclure_weekends")
            if self.cleaned_data["exclure_feries_absenti"]: parametres_limite.append("exclure_feries")
            self.cleaned_data["portail_reservations_limite_absenti"] = "#".join(parametres_limite)
        else:
            self.cleaned_data["portail_reservations_limite_absenti"] = None

        # Validation à réception du règlement : les familles doivent être informées par email (rappel, annulation)
        if self.cleaned_data["validation_type"] == "PAIEMENT":
            if self.cleaned_data["paiement_delai"] is None:
                self.add_error("paiement_delai", "Vous devez saisir un délai de règlement")
                return
            if not self.cleaned_data["reattribution_adresse_exp"]:
                self.add_error("reattribution_adresse_exp", "Vous devez sélectionner une adresse d'expédition d'emails pour informer les familles des réservations à régler")
                return

        # Réattribution de places disponibles
        if self.cleaned_data["reattribution_auto"]:
            if not self.cleaned_data["reattribution_adresse_exp"]:
                self.add_error("reattribution_adresse_exp", "Vous devez sélectionner une adresse d'expédition d'emails")
                return
            if not self.cleaned_data["reattribution_modele_email"]:
                self.add_error("reattribution_modele_email", "Vous devez sélectionner un modèle d'emails")
                return

        return self.cleaned_data

    def Ajouter_delais_jours(self, parametres_limite, action="ajout"):
        """ Ajoute les délais spécifiques par jour de la semaine sous la forme jour4=3@09:30 """
        if not self.cleaned_data["delais_jours_%s" % action]:
            return True
        for num_jour, label_jour in JOURS_COMPLETS_SEMAINE:
            delai_jour = self.cleaned_data["delai_jour%d_%s" % (num_jour, action)]
            if not delai_jour:
                continue
            heure_jour = self.cleaned_data["heure_jour%d_%s" % (num_jour, action)]
            if delai_jour != "-1" and not heure_jour:
                self.add_error("heure_jour%d_%s" % (num_jour, action), "Vous devez spécifier une heure limite pour le %s" % label_jour.lower())
                return False
            parametres_limite.append("jour%d=%s@%s" % (num_jour, delai_jour, heure_jour.strftime("%H:%M") if heure_jour and delai_jour != "-1" else ""))
        return True


def Get_html_delais_jours(action="ajout"):
    """ Tableau des délais spécifiques par jour de la semaine """
    lignes = "".join("""
        <tr>
            <td class="align-middle">%s</td>
            <td>{{ form.delai_jour%d_%s }}</td>
            <td>{{ form.heure_jour%d_%s }}{%% for error in form.heure_jour%d_%s.errors %%}<div class="text-danger small">{{ error }}</div>{%% endfor %%}</td>
        </tr>""" % (label_jour, num_jour, action, num_jour, action, num_jour, action) for num_jour, label_jour in JOURS_COMPLETS_SEMAINE)
    return """
    <div class="form-group row" id="bloc_delais_jours_%s">
        <div class="col-md-3"></div>
        <div class="col-md-9">
            <table class="table table-sm table-bordered mb-1" style="max-width: 650px;">
                <thead class="thead-light"><tr><th style="width: 110px;">Jour</th><th>Délai</th><th style="width: 140px;">Heure limite</th></tr></thead>
                <tbody>%s</tbody>
            </table>
            <small class="form-text text-muted">Les exclusions ci-dessus (week-ends, fériés, jours) s'appliquent également aux délais spécifiques.</small>
        </div>
    </div>""" % (action, lignes)


EXTRA_SCRIPT = """
<script>

// Inscriptions
function On_change_affichage_inscriptions() {
    $('#bloc_inscriptions_periode').hide();
    if($(this).val() == 'PERIODE') {
        $('#bloc_inscriptions_periode').show();
    }
}
$(document).ready(function() {
    $('#id_portail_inscriptions_affichage').change(On_change_affichage_inscriptions);
    On_change_affichage_inscriptions.call($('#id_portail_inscriptions_affichage').get(0));
});

// Date de calcul de l'âge
function On_change_age_date() {
    $('#bloc_age_date_specifique').toggle($(this).val() == 'DATE');
}
$(document).ready(function() {
    $('#id_portail_inscriptions_age_date').change(On_change_age_date);
    On_change_age_date.call($('#id_portail_inscriptions_age_date').get(0));
});

// Type de validation
function On_change_validation_type() {
    $('#bloc_validation_manuelle').toggle($(this).val() == 'MANUELLE');
    $('#bloc_validation_paiement').toggle($(this).val() == 'PAIEMENT');
}
$(document).ready(function() {
    $('#id_validation_type').change(On_change_validation_type);
    On_change_validation_type.call($('#id_validation_type').get(0));
});

// Délai ajout
function On_change_limite_reservations_ajout() {
    $('#bloc_limite_ajout').hide();
    if($(this).val()) {
        $('#bloc_limite_ajout').show();
    }
}
$(document).ready(function() {
    $('#id_limite_delai_ajout').change(On_change_limite_reservations_ajout);
    On_change_limite_reservations_ajout.call($('#id_limite_delai_ajout').get(0));
});

// Délai annulation sans frais (absence injustifiée)
function On_change_limite_reservations_absenti() {
    $('#bloc_limite_absenti').hide();
    if ($(this).val()) {
        $('#bloc_limite_absenti').show();
    };
}
$(document).ready(function() {
    $('#id_limite_delai_absenti').change(On_change_limite_reservations_absenti);
    On_change_limite_reservations_absenti.call($('#id_limite_delai_absenti').get(0));
});

// Délai suppression
function On_change_limite_reservations_suppr() {
    $('#bloc_limite_suppr').hide();
    if (($(this).val()) && ($(this).val() != -1)) {
        $('#bloc_limite_suppr').show();
    }
}
$(document).ready(function() {
    $('#id_limite_delai_suppr').change(On_change_limite_reservations_suppr);
    On_change_limite_reservations_suppr.call($('#id_limite_delai_suppr').get(0));
});

// Délais par jour
function On_change_delais_jours() {
    var action = this.id.replace('id_delais_jours_', '');
    $('#bloc_delais_jours_' + action).toggle($(this).prop('checked'));
}
$(document).ready(function() {
    $('#id_delais_jours_ajout, #id_delais_jours_suppr').change(On_change_delais_jours).each(On_change_delais_jours);
});

</script>
"""
