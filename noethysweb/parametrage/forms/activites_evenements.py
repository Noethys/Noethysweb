# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import re
from django import forms
from django.forms import ModelForm
from django_select2.forms import ModelSelect2Widget
from core.forms.base import FormulaireBase
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Hidden, HTML, Fieldset, Div
from crispy_forms.bootstrap import Field, InlineCheckboxes, StrictButton
from core.utils.utils_commandes import Commandes
from core.utils.utils_texte import Creation_tout_cocher
from core.utils import utils_dates, utils_images
from core.models import Unite, Groupe, Activite, CategorieEvenement, Consommation, Evenement, Prestation, Tarif, JOURS_SEMAINE
from core.widgets import DatePickerWidget, Crop_image


class Widget_copie_tarif_evenement(ModelSelect2Widget):
    search_fields = ["nom__icontains"]

    def label_from_instance(widget, instance):
        label = "%s : %s" % (utils_dates.ConvertDateToFR(instance.date), instance.nom)
        return label


CHOIX_TARIFICATION = [("GRATUIT", "Gratuit"), ("SIMPLE", "Montant unique"), ("AVANCE", "Tarifs avancés"), ("EXISTANT", "Copier un événement")]


def Clean_places_tarification(form, places=True, tarif=True):
    """ Contrôles communs à la saisie d'un événement et à la modification par lot """
    data = form.cleaned_data
    if places:
        if data.get("type_nbre_places") != "OUI":
            data["capacite_max"] = None
        elif not data.get("capacite_max") and "capacite_max" not in form.errors:
            form.add_error("capacite_max", "Vous devez saisir le nombre de places")
    if tarif:
        if data.get("type_tarification") != "SIMPLE":
            data["montant"] = None
        elif not data.get("montant") and "montant" not in form.errors:
            form.add_error("montant", "Vous devez saisir un montant")
        if data.get("type_tarification") == "EXISTANT" and not data.get("copie_evenement"):
            form.add_error("copie_evenement", "Vous devez sélectionner l'événement dont les tarifs sont à copier")


class Formulaire(FormulaireBase, ModelForm):
    # Date
    mode_saisie = forms.TypedChoiceField(label="Mode de saisie", choices=[("UNIQUE", "Une date"), ("MULTIDATES_CALENDRIER", "Plusieurs dates"), ("MULTIDATES_PLANNING", "Selon un planning"), ("MULTIDATES_SAISIE", "Saisie libre")], initial="UNIQUE", required=False)
    date = forms.DateField(label="Date", required=False, widget=DatePickerWidget())
    multidates_saisie = forms.CharField(label="Dates", required=False, help_text="Saisissez les dates souhaitées séparées par des virgules ou des points-virgules. Exemple : 15/12/2023;16/12/2023;17/12/2023")
    multidates_calendrier = forms.CharField(label="Dates", required=False, widget=DatePickerWidget(attrs={"multidate": True, "affichage_inline": True}), help_text="Cochez les dates souhaitées dans le calendrier.")
    multidates_planning = forms.CharField(label="Dates", required=False)
    multidates_planning_date_debut = forms.DateField(label="Date de début", required=False, widget=DatePickerWidget(), help_text="Saisissez la date de début de la période sur laquelle les événements doivent être créés.")
    multidates_planning_date_fin = forms.DateField(label="Date de fin", required=False, widget=DatePickerWidget(), help_text="Saisissez la date de fin de la période sur laquelle les événements doivent être créés.")
    multidates_planning_inclure_feries = forms.BooleanField(label="Inclure les fériés", required=False, help_text="Cochez cette case pour créer également des événements sur les jours fériés de la période.")
    multidates_planning_jours_scolaires = forms.MultipleChoiceField(label="Jours scolaires", required=False, widget=forms.CheckboxSelectMultiple, choices=JOURS_SEMAINE, help_text=Creation_tout_cocher("multidates_planning_jours_scolaires"))
    multidates_planning_jours_vacances = forms.MultipleChoiceField(label="Jours de vacances", required=False, widget=forms.CheckboxSelectMultiple, choices=JOURS_SEMAINE, help_text=Creation_tout_cocher("multidates_planning_jours_vacances"))
    choix_frequence = [(1, "Toutes les semaines"), (2, "Une semaine sur deux"),
                        (3, "Une semaine sur trois"), (4, "Une semaine sur quatre"),
                        (5, "Les semaines paires"), (6, "Les semaines impaires")]
    multidates_planning_frequence_type = forms.TypedChoiceField(label="Fréquence", choices=choix_frequence, initial=1, required=False, help_text="Sélectionnez la fréquence de création des événements. Exemple : une semaine sur deux pour un atelier organisé tous les quinze jours.")

    # Généralités
    unite = forms.ModelChoiceField(label="Unité", queryset=Unite.objects.none(), required=True, help_text="Sélectionnez obligatoirement l'unité de consommation de type 'Evénementiel' associée à cet événement.")
    groupe = forms.ModelChoiceField(label="Groupe", queryset=Groupe.objects.none(), required=False)
    groupes = forms.ModelMultipleChoiceField(label="Groupes", queryset=Groupe.objects.none(), required=False, widget=forms.CheckboxSelectMultiple())
    description = forms.CharField(label="Description", max_length=400, widget=forms.Textarea(attrs={'rows': 3}), required=False,
                                  help_text="Visible par les familles sur le portail. Exemple : RDV à 10h au port, n'oubliez pas vos casquettes...")

    # Heures
    heure_debut = forms.TimeField(label="Heure de début", required=False, widget=forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}))
    heure_fin = forms.TimeField(label="Heure de fin", required=False, widget=forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}))

    # Nombre max d'inscrits
    choix_nbre_places = [("NON", "Illimitées"), ("OUI", "Limitées")]
    type_nbre_places = forms.TypedChoiceField(label="Places", choices=choix_nbre_places, initial="NON", required=False)
    capacite_max = forms.IntegerField(label="Nombre de places", min_value=1, required=False, widget=forms.NumberInput(attrs={"class": "form-control", "min": 1}))

    # Tarification
    type_tarification = forms.TypedChoiceField(label="Tarif", choices=CHOIX_TARIFICATION, initial="GRATUIT", required=False)
    montant = forms.DecimalField(label="Montant", max_digits=10, decimal_places=2, min_value=0, required=False, widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": 0}))
    copie_evenement = forms.ModelChoiceField(label="Événement à copier", widget=Widget_copie_tarif_evenement({"lang": "fr", "data-width": "100%", "data-minimum-input-length": 0}), queryset=Evenement.objects.none(), required=False)

    # Image
    cropper_data = forms.CharField(widget=forms.HiddenInput(), required=False)

    class Meta:
        model = Evenement
        fields = "__all__"
        widgets = {
            "equiv_heures": forms.TimeInput(attrs={'type': 'time'}),
            "image": Crop_image(attrs={"largeur_min": 400, "hauteur_min": 100, "ratio": "400/100"}),
        }
        help_texts = {
            "nom": "Exemples : Patinoire, Sortie familiale au zoo, Soirée karaoké...",
            "categorie": "L'événement utilise l'image, les questions et les limites de réservation de sa catégorie.",
            "equiv_heures": "Utilisée uniquement dans l'état global et l'état nominatif.",
            "image": "Affichée en niveaux de gris sur la case de l'événement dans la grille des consommations.",
            "visible_portail": "Décochez cette case pour masquer l'événement sur le planning des familles.",
        }

    def __init__(self, *args, **kwargs):
        idactivite = kwargs.pop("idactivite")
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = 'activites_evenements_form'
        self.helper.form_method = 'post'
        self.helper.use_custom_control = False

        self.helper.form_class = 'form-horizontal'
        self.helper.label_class = 'col-md-2'
        self.helper.field_class = 'col-md-10'

        # Définit l'activité associée
        if hasattr(self.instance, "activite") == False:
            activite = Activite.objects.get(pk=idactivite)
        else:
            activite = self.instance.activite

        self.idactivite = activite.pk
        self.nbre_tarifs = Tarif.objects.filter(evenement=self.instance).count() if self.instance.pk else 0
        self.evenements = []

        # Date, unité et groupe : modifiables tant qu'il n'y a pas de consommation
        self.nbre_conso = Consommation.objects.filter(evenement=self.instance).count() if self.instance.pk else 0
        if self.nbre_conso:
            for champ in ("date", "unite", "groupe"):
                self.fields[champ].disabled = True

        # Unité de consommation
        self.fields['unite'].queryset = Unite.objects.filter(activite=activite, type="Evenement").order_by("ordre")
        unites = list(self.fields['unite'].queryset)
        if not self.instance.pk and len(unites) == 1:
            self.fields['unite'].initial = unites[0]

        # Groupes
        groupes = Groupe.objects.filter(activite=activite).order_by("ordre")
        self.fields['groupe'].queryset = groupes
        self.fields['groupes'].queryset = groupes
        if self.instance.pk:
            self.fields['groupe'].required = True
        elif len(groupes) == 1:
            self.fields['groupes'].initial = [groupes[0].pk]

        # Catégories de l'activité
        self.fields["categorie"].queryset = CategorieEvenement.objects.filter(activite=activite).order_by("nom")
        self.fields["categorie"].empty_label = "Aucune"

        # Jours
        self.fields["multidates_planning_jours_scolaires"].initial = [0, 1, 2, 3, 4]
        self.fields["multidates_planning_jours_vacances"].initial = [0, 1, 2, 3, 4]

        # Places et tarification
        if self.instance.pk and self.instance.capacite_max:
            self.fields['type_nbre_places'].initial = "OUI"
        if self.nbre_tarifs:
            self.fields['type_tarification'].initial = "AVANCE"
        elif self.instance.pk and self.instance.montant:
            self.fields['type_tarification'].initial = "SIMPLE"
        if not self.instance.montant:
            self.initial["montant"] = None
        self.fields["copie_evenement"].queryset = Evenement.objects.filter(activite=activite).exclude(pk=self.instance.pk).order_by("-date")

        # Affichage
        planning = Div(
            Field("multidates_planning", type="hidden"),
            Field("multidates_planning_date_debut"),
            Field("multidates_planning_date_fin"),
            InlineCheckboxes("multidates_planning_jours_scolaires"),
            InlineCheckboxes("multidates_planning_jours_vacances"),
            Field("multidates_planning_frequence_type"),
            Field("multidates_planning_inclure_feries"),
            id="div_id_multidates_planning",
        )
        dates = [Field("date")]
        if not self.instance.pk:
            dates = [HTML("{% include 'parametrage/evenement_mode_dates.html' %}"), Field("date"), Field("multidates_calendrier"), planning, Field("multidates_saisie")]
        self.helper.layout = Layout(
            Commandes(annuler_url="{{ view.get_success_url }}", commandes_principales=[
                StrictButton("<i class='fa fa-euro margin-r-5'></i>Enregistrer et saisir les tarifs", name="SaveAndTarifs", type="submit", css_class="btn-primary", css_id="bouton_tarifs", hidden=True)]),
            Hidden('activite', value=activite.idactivite),
            Field("cropper_data"),
            Fieldset("Événement",
                HTML("{% include 'parametrage/evenement_verrou.html' %}"),
                Field("nom"),
                Field("categorie"),
                Field("unite", type="hidden") if not self.instance.pk and len(unites) == 1 else Field("unite"),
                Field("groupe") if self.instance.pk else HTML("{% include 'parametrage/evenement_groupes.html' %}"),
            ),
            Fieldset("Dates et horaires", Div(*dates, css_class="" if self.instance.pk else "ev-sans-label"), HTML("{% include 'parametrage/evenement_horaires.html' %}")),
            Fieldset("Places et tarif", HTML("{% include 'parametrage/evenement_places_tarif.html' %}")),
            Fieldset("Portail famille",
                Field("visible_portail"),
                Field("description"),
            ),
            Fieldset("Options",
                Field("equiv_heures"),
                Field("image"),
            ),
        )

    def Get_dates(self):
        """ Dates demandées selon le mode de saisie. Les erreurs sont ajoutées aux champs concernés """
        data, mode = self.cleaned_data, self.cleaned_data.get("mode_saisie") or "UNIQUE"

        if self.instance.pk or mode == "UNIQUE":
            if not data.get("date") and "date" not in self.errors:
                self.add_error("date", "Vous devez sélectionner une date")
            return [data["date"]] if data.get("date") else []

        if mode in ("MULTIDATES_SAISIE", "MULTIDATES_CALENDRIER"):
            champ = mode.lower()
            convertir = utils_dates.ConvertDateFRtoDate if mode == "MULTIDATES_SAISIE" else utils_dates.ConvertDateENGtoDate
            textes = [texte.strip() for texte in re.split("[;,]", data.get(champ) or "") if texte.strip()]
            dates = [convertir(texte) for texte in textes]
            erreurs = ["La date '%s' semble erronée" % texte for texte, date in zip(textes, dates) if not date]
            if not textes:
                erreurs = ["Vous devez indiquer au moins une date"]
            if erreurs:
                self.add_error(champ, erreurs)
            return sorted({date for date in dates if date})

        # Planning
        prefixe = "multidates_planning_"
        debut, fin = data.get(prefixe + "date_debut"), data.get(prefixe + "date_fin")
        if not debut:
            self.add_error(prefixe + "date_debut", "Vous devez sélectionner une date de début")
        if not fin:
            self.add_error(prefixe + "date_fin", "Vous devez sélectionner une date de fin")
        if not debut or not fin:
            return []
        if debut > fin:
            self.add_error(prefixe + "date_fin", "La date de fin doit être supérieure à la date de début")
            return []
        if not data.get(prefixe + "jours_scolaires") and not data.get(prefixe + "jours_vacances"):
            self.add_error(prefixe + "jours_scolaires", "Vous devez cocher au moins un jour scolaire ou un jour de vacances")
            return []
        dates = utils_dates.Calcule_dates_planning(date_debut=debut, date_fin=fin, inclure_feries=data.get(prefixe + "inclure_feries"),
                                                   jours_scolaires=data.get(prefixe + "jours_scolaires"), jours_vacances=data.get(prefixe + "jours_vacances"),
                                                   frequence_type=data.get(prefixe + "frequence_type") or 1)
        if not dates:
            self.add_error(prefixe + "date_debut", "Aucune date n'a été trouvée dans ce planning")
        return dates

    def Get_evenements(self, dates):
        """ Evénements à créer : [(date, groupe, doublon)]. Un doublon a les mêmes date, groupe, unité et nom """
        groupes = list(self.cleaned_data.get("groupes") or [])
        nom = (self.cleaned_data.get("nom") or "").strip().lower()
        existants = {(date, groupe) for date, groupe, texte in Evenement.objects.filter(activite=self.idactivite, unite=self.cleaned_data.get("unite"), date__in=dates)
                     .values_list("date", "groupe_id", "nom") if nom and texte.strip().lower() == nom}
        return [(date, groupe, (date, groupe.pk) in existants) for date in dates for groupe in groupes]

    def clean(self):
        data = self.cleaned_data

        # Dates et groupes
        dates = self.Get_dates()
        if dates:
            data["date"] = dates[0]
        if not self.instance.pk:
            if not data.get("groupes") and "groupes" not in self.errors:
                self.add_error("groupes", "Vous devez cocher au moins un groupe")
            self.evenements = self.Get_evenements(dates)
            a_creer = [(date, groupe) for date, groupe, doublon in self.evenements if not doublon]
            if a_creer:
                data["date"], data["groupe"] = a_creer[0]
            elif self.evenements:
                self.add_error("nom", "Cet événement existe déjà pour toutes les dates et tous les groupes sélectionnés")

        # Horaires
        if data.get("heure_debut") and data.get("heure_fin") and data["heure_debut"] >= data["heure_fin"]:
            self.add_error("heure_fin", "L'heure de fin doit être supérieure à l'heure de début")

        Clean_places_tarification(self)
        if self.nbre_tarifs and data.get("type_tarification") != "AVANCE" and Prestation.objects.filter(tarif__evenement=self.instance).exists():
            self.add_error("type_tarification", "Les tarifs avancés de cet événement ont déjà servi à créer des prestations : ils ne peuvent pas être remplacés")
        return data

    def save(self):
        # Django ignore un montant vide absent de la requête, car ce champ a une valeur par défaut
        self.instance.montant = self.cleaned_data["montant"]
        form = super(Formulaire, self).save()
        cropper_data = self.cleaned_data.get("cropper_data")
        if cropper_data:
            utils_images.Recadrer_image_form(cropper_data, form.image)
        return form




class Formulaire_modifier_plusieurs(FormulaireBase, forms.Form):
    """ Chaque champ n'est appliqué que si la case 'modifier_xxx' associée est cochée """
    description = forms.CharField(label="Description", max_length=400, widget=forms.Textarea(attrs={'rows': 2, "class": "form-control"}), required=False)
    categorie = forms.ModelChoiceField(label="Catégorie", queryset=CategorieEvenement.objects.none(), required=False, empty_label="Aucune", widget=forms.Select(attrs={"class": "form-control"}))
    heure_debut = forms.TimeField(label="Heure de début", required=False, widget=forms.TimeInput(attrs={'type': 'time', "class": "form-control"}))
    heure_fin = forms.TimeField(label="Heure de fin", required=False, widget=forms.TimeInput(attrs={'type': 'time', "class": "form-control"}))
    visible_portail = forms.TypedChoiceField(label="Portail famille", choices=[("OUI", "Visible"), ("NON", "Masqué")], initial="OUI", required=False)
    type_nbre_places = forms.TypedChoiceField(label="Places", choices=[("NON", "Illimitées"), ("OUI", "Limitées")], initial="NON", required=False)
    capacite_max = forms.IntegerField(label="Nombre de places", min_value=1, required=False, widget=forms.NumberInput(attrs={"class": "form-control", "min": 1}))
    type_tarification = forms.TypedChoiceField(label="Tarif", choices=[choix for choix in CHOIX_TARIFICATION if choix[0] != "AVANCE"], initial="GRATUIT", required=False)
    montant = forms.DecimalField(label="Montant", max_digits=10, decimal_places=2, min_value=0, required=False, widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": 0}))
    copie_evenement = forms.ModelChoiceField(label="Événement à copier", widget=Widget_copie_tarif_evenement({"lang": "fr", "data-width": "100%", "data-minimum-input-length": 0}), queryset=Evenement.objects.none(), required=False)
    image = forms.ImageField(label="Image", required=False, widget=Crop_image(attrs={"largeur_min": 400, "hauteur_min": 100, "ratio": "400/100"}))
    cropper_data = forms.CharField(widget=forms.HiddenInput(), required=False)

    LIGNES = [("categorie", "Catégorie"), ("heure_debut", "Heure de début"), ("heure_fin", "Heure de fin"), ("places", "Places"), ("tarif", "Tarif"), ("visible_portail", "Portail famille"), ("description", "Description"), ("image", "Image")]

    def __init__(self, *args, **kwargs):
        idactivite = kwargs.pop("idactivite")
        super(Formulaire_modifier_plusieurs, self).__init__(*args, **kwargs)
        for code, label in self.LIGNES:
            self.fields["modifier_%s" % code] = forms.BooleanField(label=label, required=False)
        self.fields["categorie"].queryset = CategorieEvenement.objects.filter(activite=idactivite).order_by("nom")
        self.fields["copie_evenement"].queryset = Evenement.objects.filter(activite=idactivite).order_by("-date")
        self.helper = FormHelper()
        self.helper.form_id = 'activites_evenements_form_modifier_plusieurs'
        self.helper.form_method = 'post'
        self.helper.layout = Layout(
            Commandes(annuler_url="{{ view.get_success_url }}", ajouter=False),
            Field("cropper_data"),
            HTML("{% include 'parametrage/evenement_lot.html' %}"),
        )

    def Get_lignes(self):
        return [{"code": code, "case": self["modifier_%s" % code], "champ": self[code] if code in self.fields else None} for code, label in self.LIGNES]

    def clean(self):
        data = self.cleaned_data
        if not any(data.get("modifier_%s" % code) for code, label in self.LIGNES):
            raise forms.ValidationError("Cochez au moins un élément à modifier")
        if data.get("modifier_image") and not data.get("image") and "image" not in self.errors:
            self.add_error("image", "Vous devez sélectionner une image")
        if data.get("modifier_heure_debut") and data.get("modifier_heure_fin") and data.get("heure_debut") and data.get("heure_fin") and data["heure_debut"] >= data["heure_fin"]:
            self.add_error("heure_fin", "L'heure de fin doit être supérieure à l'heure de début")
        Clean_places_tarification(self, places=data.get("modifier_places"), tarif=data.get("modifier_tarif"))
        return data


class Formulaire_suppression(forms.Form):
    supprimer_ouvertures = forms.BooleanField(required=False, initial=True, help_text="Aucun autre événement ni aucune consommation ne les utilise.")

    def __init__(self, *args, **kwargs):
        nbre = kwargs.pop("nbre", 1)
        super(Formulaire_suppression, self).__init__(*args, **kwargs)
        self.fields["supprimer_ouvertures"].label = "Supprimer aussi les %d ouvertures correspondantes dans le calendrier" % nbre if nbre > 1 else "Supprimer aussi l'ouverture correspondante dans le calendrier"
        if nbre == 1:
            self.fields["supprimer_ouvertures"].help_text = "Aucun autre événement ni aucune consommation ne l'utilise."
        self.helper = FormHelper()
        self.helper.form_tag = False
        self.helper.disable_csrf = True
        self.helper.layout = Layout(Field("supprimer_ouvertures"))
