# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django import forms
from django.forms import ModelForm
from django.forms.models import inlineformset_factory, BaseInlineFormSet
from django_select2.forms import ModelSelect2Widget, Select2Widget
from django.db.models import Q
from django.utils.safestring import mark_safe
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Hidden, HTML, Fieldset
from crispy_forms.bootstrap import Field
from core.forms.base import FormulaireBase
from core.utils import utils_preferences
from core.utils.utils_commandes import Commandes
from core.models import Location, QuestionnaireQuestion, QuestionnaireReponse, Produit, Prestation, JOURS_SEMAINE, Famille
from core.widgets import DatePickerWidget
from locations.utils import utils_locations
from parametrage.forms import questionnaires


class PrestationForm(forms.ModelForm):
    class Meta:
        model = Prestation
        exclude = []
        widgets = {
            "label": forms.TextInput(attrs={"class": "form-control", "aria-label": "Libellé"}),
            "montant": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "aria-label": "Montant"}),
            "tva": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "aria-label": "Taux de TVA"}),
        }

    def __init__(self, *args, **kwargs):
        super(PrestationForm, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_show_labels = False

    def clean(self):
        return self.cleaned_data


class BasePrestationFormSet(BaseInlineFormSet):
    def __init__(self, *args, **kwargs):
        super(BasePrestationFormSet, self).__init__(*args, **kwargs)

    def clean(self):
        for form in self.forms:
            if not self._should_delete_form(form):
                # Vérification de la validité de la ligne
                if not form.is_valid() or len(form.cleaned_data) == 0:
                    for field, erreur in form.errors.as_data().items():
                        message = erreur[0].message
                        form.add_error(field, message)
                        return


FORMSET_PRESTATIONS = inlineformset_factory(Location, Prestation, form=PrestationForm, fk_name="location", formset=BasePrestationFormSet,
                                            fields=["label", "montant", "tva"], extra=0, min_num=0,
                                            can_delete=True, validate_max=True, can_order=False)


class Widget_date_heure(forms.MultiWidget):
    """ Sélecteur de date habituel et heure côte à côte """
    def __init__(self, attrs=None, label=""):
        self.label = label
        super(Widget_date_heure, self).__init__(attrs=attrs, widgets=[
            DatePickerWidget(attrs={"class": "form-control", "afficher_fleches": False, "aria_label": "Date de %s" % label}),
            forms.TimeInput(format="%H:%M", attrs={"type": "time", "class": "form-control", "aria-label": "Heure de %s" % label})])

    def decompress(self, value):
        return [value.date(), value.time().replace(second=0, microsecond=0)] if value else [None, None]

    def render(self, name, value, attrs=None, renderer=None):
        valeurs = value if isinstance(value, list) else self.decompress(value)
        options = {"disabled": True} if (attrs or {}).get("disabled") else {}
        return mark_safe("".join([widget.render("%s_%d" % (name, index), valeurs[index], attrs=dict(options, id="id_%s_%d" % (name, index)), renderer=renderer) for index, widget in enumerate(self.widgets)]))


class Widget_modele(ModelSelect2Widget):
    search_fields = ["nom__icontains"]

    def label_from_instance(widget, instance):
        return "%s - %s" % (instance.nom, instance.categorie.nom)


class Formulaire(FormulaireBase, ModelForm):
    # Famille
    famille = forms.ModelChoiceField(label="Famille", widget=Select2Widget({"lang": "fr", "data-width": "100%", "data-minimum-input-length": 0}),
                                     queryset=Famille.objects.all().order_by("nom"), required=True)
    # Produit
    produit = forms.ModelChoiceField(label="Produit", widget=Widget_modele({"lang": "fr", "data-width": "100%", "data-minimum-input-length": 0}),
                                     queryset=Produit.objects.select_related("categorie").all(), required=True, help_text="Produit loué (salle, matériel...). Les produits se créent dans Paramétrage > Produits.")

    # Quantité
    quantite = forms.IntegerField(label="Quantité", initial=1, min_value=1, widget=forms.NumberInput(attrs={"class": "form-control", "min": 1}))

    # Période
    choix_periode = [("UNIQUE", "Une période"), ("RECURRENCE", "Récurrence"), ("ILLIMITEE", "Sans date de fin")]
    selection_periode = forms.ChoiceField(label="Période", choices=choix_periode, initial="UNIQUE", required=False, widget=forms.HiddenInput())
    date_debut = forms.SplitDateTimeField(label="Début", required=False, widget=Widget_date_heure(label="début"))
    date_fin = forms.SplitDateTimeField(label="Fin", required=False, widget=Widget_date_heure(label="fin"))
    recurrence_date_debut = forms.DateField(label="Première date", required=False, widget=DatePickerWidget(attrs={"class": "form-control", "afficher_fleches": False, "aria_label": "Première date de la récurrence"}))
    recurrence_date_fin = forms.DateField(label="Dernière date", required=False, widget=DatePickerWidget(attrs={"class": "form-control", "afficher_fleches": False, "aria_label": "Dernière date de la récurrence"}))
    recurrence_heure_debut = forms.TimeField(label="Heure de début", required=False, widget=forms.TimeInput(format="%H:%M", attrs={"type": "time", "class": "form-control"}))
    recurrence_heure_fin = forms.TimeField(label="Heure de fin", required=False, widget=forms.TimeInput(format="%H:%M", attrs={"type": "time", "class": "form-control"}))
    recurrence_jours_scolaires = forms.TypedMultipleChoiceField(label="Jours", required=False, coerce=int, widget=forms.CheckboxSelectMultiple, choices=JOURS_SEMAINE)
    recurrence_vacances = forms.BooleanField(label="Aussi pendant les vacances scolaires", required=False)
    recurrence_jours_vacances = forms.TypedMultipleChoiceField(label="Jours de vacances", required=False, coerce=int, widget=forms.CheckboxSelectMultiple, choices=JOURS_SEMAINE)
    recurrence_feries = forms.BooleanField(label="Aussi les jours fériés", required=False)
    choix_frequence = [(1, "Toutes les semaines"), (2, "Une semaine sur deux"),
                        (3, "Une semaine sur trois"), (4, "Une semaine sur quatre"),
                        (5, "Les semaines paires"), (6, "Les semaines impaires")]
    recurrence_frequence_type = forms.TypedChoiceField(label="Fréquence", choices=choix_frequence, coerce=int, empty_value=1, initial=1, required=False, widget=forms.Select(attrs={"class": "form-control"}))
    recurrence_ignorer = forms.BooleanField(label="Ignorer les dates indisponibles", required=False)

    # Série : locations concernées par la modification
    choix_portee = [("OCCURENCE", "Cette location"), ("SUIVANTES", "Cette location et les suivantes"), ("SERIE", "Toute la série")]
    portee = forms.ChoiceField(label="Appliquer à", choices=choix_portee, initial="OCCURENCE", required=False, widget=forms.HiddenInput())

    # Etat
    etat = forms.ChoiceField(label="Etat", choices=[("CONFIRMEE", "Confirmée"), ("OPTION", "Option")], initial="CONFIRMEE", required=False, widget=forms.HiddenInput())
    option_limite = forms.DateField(label="À confirmer avant le", required=False, widget=DatePickerWidget(attrs={"class": "form-control", "afficher_fleches": False, "aria_label": "Date limite de l'option"}))

    class Meta:
        model = Location
        # Absents du formulaire, la série et le motif d'annulation seraient effacés à chaque modification
        exclude = ["serie", "motif_annulation"]
        widgets = {
            "observations": forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        self.idfamille = kwargs.pop("idfamille", None)
        super(Formulaire, self).__init__(*args, **kwargs)

        self.helper = FormHelper()
        self.helper.form_id = 'famille_locations_form'
        self.helper.form_method = 'post'

        self.helper.form_class = 'form-horizontal'
        self.helper.label_class = 'col-md-2'
        self.helper.field_class = 'col-md-10'

        if self.idfamille or self.instance.pk:
            self.fields["famille"].initial = self.idfamille
            self.fields["famille"].widget.attrs["disabled"] = "disabled"
            self.fields["famille"].disabled = True

        self.monnaie = utils_preferences.Get_symbole_monnaie()

        # Période par défaut : la journée en cours
        aujourdhui = datetime.datetime.combine(datetime.date.today(), datetime.time())
        if not self.instance.pk:
            self.fields["date_debut"].initial = aujourdhui.replace(hour=9)
            self.fields["date_fin"].initial = aujourdhui.replace(hour=18)
        else:
            self.fields["selection_periode"].initial = "UNIQUE" if self.instance.date_fin else "ILLIMITEE"

        # Une location facturée est verrouillée. Si elle a été facturée pendant la saisie, les champs reçus sont contrôlés à l'enregistrement.
        # Une location annulée est verrouillée de la même façon.
        self.annulee = bool(self.instance.pk) and self.instance.etat == "ANNULEE"
        self.facturee = self.annulee or (bool(self.instance.pk) and utils_locations.Est_facturee(self.instance))
        self.etat_initial, self.option_limite_initiale, self.bloquante_initiale = self.instance.etat, self.instance.option_limite, bool(self.instance.pk) and self.instance.Est_bloquante()
        self.date_fin_initiale = self.instance.date_fin
        if self.annulee:
            del self.fields["etat"], self.fields["option_limite"]
        if self.facturee and not (self.is_bound and "produit" in self.data):
            for nom in ("produit", "quantite", "selection_periode", "date_debut", "date_fin", "etat", "option_limite"):
                if nom in self.fields:
                    self.fields[nom].disabled = True
        if self.facturee:
            self.numeros_factures = ", ".join([str(numero) for numero in Prestation.objects.filter(location=self.instance, facture__isnull=False).values_list("facture__numero", flat=True).distinct()])

        # Série
        self.nbre_serie = Location.objects.filter(serie=self.instance.serie).exclude(etat="ANNULEE").count() if self.instance.pk and self.instance.serie and not self.facturee else 0
        if self.nbre_serie < 2:
            del self.fields["portee"]

        # Affichage
        self.helper.layout = Layout(
            Commandes(annuler_url="{{ view.get_success_url }}"),
            Hidden('idlocation', value=self.instance.pk if self.instance else None),
            HTML("{% include 'locations/location_verrou.html' %}"),
            HTML("{% include 'locations/location_serie.html' %}"),
            HTML("{% include 'locations/location_etat.html' %}"),
            Fieldset("Location",
                Field("famille"),
                Field("produit"),
                HTML("{% include 'locations/location_quantite.html' %}"),
            ),
            Fieldset("Période de location", HTML("{% include 'locations/location_periode.html' %}")),
            Fieldset("Prestation", HTML("{% include 'locations/location_prestations.html' %}")),
        )

        # Intégration des commandes pour le mode planning
        if not self.idfamille:
            commandes = Commandes(enregistrer=False, ajouter=False, annuler=False, aide=False, autres_commandes=[
                HTML("""<button type="submit" name="enregistrer" title="Enregistrer" class="btn btn-primary"><i class="fa fa-check margin-r-5"></i>Enregistrer</button> """),
                HTML("""<a class="btn btn-danger" title="Annuler" onclick="$('#modal_detail_location').modal('hide');"><i class="fa fa-ban margin-r-5"></i>Annuler</a> """),
            ],)
            if self.instance.pk:
                commandes.insert(1, HTML("""<button type="button" class="btn btn-warning" onclick="supprimer_location(%d)" %s><i class="fa fa-trash margin-r-5"></i>Supprimer</button> """ % (self.instance.pk, "disabled" if self.facturee and not self.instance.serie else "")))
            self.helper.layout[0] = commandes

        # Création des champs des questionnaires
        condition_structure = Q(structure__in=self.request.user.structures.all()) | Q(structure__isnull=True)
        questions = QuestionnaireQuestion.objects.filter(condition_structure, categorie="location", visible=True).order_by("ordre")
        liste_fields = [Field("observations")]
        if questions:
            for question in questions:
                nom_controle, ctrl = questionnaires.Get_controle(question)
                if ctrl:
                    self.fields[nom_controle] = ctrl
                    liste_fields.append(Field(nom_controle))

            # Importation des réponses
            for reponse in QuestionnaireReponse.objects.filter(donnee=self.instance.pk, question__categorie="location"):
                key = "question_%d" % reponse.question_id
                if key in self.fields:
                    self.fields[key].initial = reponse.Get_reponse_for_ctrl()
        self.helper.layout.append(Fieldset("Informations complémentaires", *liste_fields))
        self.helper.layout.append(HTML("<script nonce='{% csp_nonce %}'>$(function () {Location_saisie.init()});</script>"))

    def clean(self):
        # Questionnaires
        for key, valeur in self.cleaned_data.items():
            if key.startswith("question_"):
                if isinstance(valeur, list):
                    self.cleaned_data[key] = ";".join(valeur)

        # Etat : la date limite ne concerne que les options
        if not self.annulee:
            self.cleaned_data["etat"] = self.cleaned_data.get("etat") or self.etat_initial
            if self.cleaned_data["etat"] != "OPTION":
                self.Retire_erreurs("option_limite")
                self.cleaned_data["option_limite"] = None
            limite = self.cleaned_data.get("option_limite")
            if limite and limite < datetime.date.today() and self.Get_champs_etat():
                self.add_error("option_limite", "La date limite de l'option est déjà passée")

        # Période de location : seuls les champs du type choisi sont pris en compte
        mode = self.cleaned_data.get("selection_periode") or "UNIQUE"
        if self.instance.pk and mode == "RECURRENCE":
            mode = "UNIQUE"
        self.cleaned_data["selection_periode"] = mode
        if mode == "RECURRENCE":
            self.Retire_erreurs("date_debut", "date_fin")
            self.Clean_recurrence()
        else:
            self.Retire_erreurs(*[nom for nom in self.fields if nom.startswith("recurrence_")])
            if mode == "ILLIMITEE":
                self.Retire_erreurs("date_fin")
                self.cleaned_data["date_fin"] = None
            date_debut, date_fin = self.cleaned_data.get("date_debut"), self.cleaned_data.get("date_fin")
            if not date_debut and not self.has_error("date_debut"):
                self.add_error("date_debut", "Vous devez saisir la date et l'heure de début")
            if mode == "UNIQUE" and not date_fin and not self.has_error("date_fin"):
                self.add_error("date_fin", "Vous devez saisir la date et l'heure de fin, ou choisir 'Sans date de fin'")
            if mode == "ILLIMITEE" and self.Get_portee() != "OCCURENCE":
                self.add_error("date_fin", "Les locations d'une série doivent avoir une date de fin. Choisissez 'Cette location' pour retirer la date de fin de celle-ci uniquement.")
            if date_debut and date_fin and date_fin <= date_debut:
                self.add_error("date_fin", "La fin doit être postérieure au début")

        return self.cleaned_data

    def Get_champs_etat(self):
        """ Champs de l'état réellement modifiés """
        if self.annulee:
            return set()
        return set([nom for nom, valeur in (("etat", self.etat_initial), ("option_limite", self.option_limite_initiale)) if self.cleaned_data.get(nom) != valeur])

    def Reservation_modifiee(self):
        """ La disponibilité n'est contrôlée que si la réservation change : une location conservée malgré une indisponibilité reste modifiable """
        if not self.instance.Est_bloquante():
            return False
        return not self.bloquante_initiale or bool({"produit", "quantite", "date_debut", "date_fin"} & set(self.changed_data)) or self.cleaned_data.get("date_fin") != self.date_fin_initiale

    def Get_portee(self):
        return self.cleaned_data.get("portee") or "OCCURENCE"

    def Retire_erreurs(self, *noms):
        for nom in noms:
            if nom in self._errors:
                del self._errors[nom]

    def Clean_recurrence(self):
        data = self.cleaned_data
        for nom, label in [("date_debut", "la première date"), ("date_fin", "la dernière date"), ("heure_debut", "l'heure de début"), ("heure_fin", "l'heure de fin")]:
            if not data.get("recurrence_%s" % nom) and not self.has_error("recurrence_%s" % nom):
                self.add_error("recurrence_%s" % nom, "Vous devez saisir %s de la récurrence" % label)
        if not data.get("recurrence_vacances"):
            data["recurrence_jours_vacances"] = []
        if data.get("recurrence_date_debut") and data.get("recurrence_date_fin"):
            if data["recurrence_date_fin"] < data["recurrence_date_debut"]:
                self.add_error("recurrence_date_fin", "La dernière date doit être postérieure à la première")
            elif (data["recurrence_date_fin"] - data["recurrence_date_debut"]).days > 1100:
                self.add_error("recurrence_date_fin", "Une récurrence ne peut pas dépasser trois ans")
        if data.get("recurrence_heure_debut") and data.get("recurrence_heure_fin") and data["recurrence_heure_fin"] <= data["recurrence_heure_debut"]:
            self.add_error("recurrence_heure_fin", "L'heure de fin doit être postérieure à l'heure de début")
        if not data.get("recurrence_jours_scolaires") and not data.get("recurrence_jours_vacances"):
            self.add_error("recurrence_jours_scolaires", "Vous devez sélectionner au moins un jour")

    def save(self):
        instance = super(Formulaire, self).save()
        self.Enregistre_questionnaire(instance)
        return instance

    def Enregistre_questionnaire(self, location=None):
        """ Enregistrement des réponses du questionnaire """
        for key, valeur in self.cleaned_data.items():
            if key.startswith("question_"):
                idquestion = int(key.split("_")[1])
                QuestionnaireReponse.objects.update_or_create(donnee=location.pk, question_id=idquestion, defaults={'reponse': valeur})
