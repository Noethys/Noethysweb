# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django import forms
from django.forms import ModelForm
from django.db.models import Max
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Hidden, HTML, Fieldset
from crispy_forms.bootstrap import Field
from core.forms.base import FormulaireBase
from core.widgets import DatePickerWidget
from core.utils.utils_commandes import Commandes
from core.models import UniteRemplissage, Unite, Activite
from parametrage.forms.activites_tarifs import Ligne_condition
from parametrage.forms.activites_unites_conso import DATE_DEBUT_ILLIMITEE, DATE_FIN_ILLIMITEE


class Formulaire(FormulaireBase, ModelForm):
    # Unités de consommation (affichées sous la forme d'un tableau)
    unites = forms.ModelMultipleChoiceField(label="Unités de consommation", widget=forms.CheckboxSelectMultiple(), queryset=Unite.objects.none(), required=True,
                                            error_messages={"required": "Vous devez cocher au moins une unité de consommation"})

    # Seuil d'alerte
    seuil_alerte = forms.IntegerField(label="Seuil d'alerte", min_value=0, initial=5, required=True, help_text="Nombre de places restantes à partir duquel la case devient jaune. Valeur conseillée : 5.")

    # Plage horaire
    choix_plage = [("TOUS", "Toute la journée"), ("SELECTION", "Uniquement une plage horaire")]
    plage_type = forms.TypedChoiceField(label="Plage horaire", choices=choix_plage, initial="TOUS", required=True)
    heure_min = forms.TimeField(label="Heure de début", required=False, widget=forms.TimeInput(attrs={'type': 'time'}))
    heure_max = forms.TimeField(label="Heure de fin", required=False, widget=forms.TimeInput(attrs={'type': 'time'}))

    # Durée de validité
    choix_validite = [("ILLIMITEE", "Durée illimitée"), ("LIMITEE", "Durée limitée")]
    validite_type = forms.TypedChoiceField(label="Dates d'utilisation", choices=choix_validite, initial='ILLIMITEE', required=True)
    validite_date_debut = forms.DateField(label="Date de début", required=False, widget=DatePickerWidget())
    validite_date_fin = forms.DateField(label="Date de fin", required=False, widget=DatePickerWidget())

    class Meta:
        model = UniteRemplissage
        fields = ["ordre", "activite", "nom", "abrege", "seuil_alerte", "date_debut", "date_fin", "unites", "heure_min", "heure_max",
                  "afficher_page_accueil", "afficher_grille_conso"]
        labels = {
            "afficher_page_accueil": "Afficher dans le suivi des consommations",
            "afficher_grille_conso": "Afficher dans les totaux de la grille des consommations",
        }
        help_texts = {
            "nom": "Exemples : Journée, Matinée, Repas, Séance, Atelier...",
            "abrege": "Utilisé dans le calendrier et les tableaux, où la place est limitée. Exemples : J, M, R, SEANCE...",
            "afficher_page_accueil": "Concerne le suivi de la page d'accueil et celui du menu Consommations.",
            "afficher_grille_conso": "Si vous masquez l'unité, le nombre de places reste contrôlé lors des réservations.",
        }

    def __init__(self, *args, **kwargs):
        idactivite = kwargs.pop("idactivite")
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = 'activites_unites_remplissage_form'
        self.helper.form_method = 'post'

        self.helper.form_class = 'form-horizontal'
        self.helper.label_class = 'col-md-2'
        self.helper.field_class = 'col-md-10'

        # Définit l'activité associée
        if hasattr(self.instance, "activite") == False:
            activite = Activite.objects.get(pk=idactivite)
        else:
            activite = self.instance.activite
        self.idactivite = activite.pk

        # Importe la durée de validité
        date_debut = None if self.instance.date_debut == DATE_DEBUT_ILLIMITEE else self.instance.date_debut
        date_fin = None if self.instance.date_fin == DATE_FIN_ILLIMITEE else self.instance.date_fin
        self.fields['validite_type'].initial = "LIMITEE" if date_debut or date_fin else "ILLIMITEE"
        self.fields['validite_date_debut'].initial = date_debut
        self.fields['validite_date_fin'].initial = date_fin

        # Importe la plage horaire
        if self.instance.heure_min or self.instance.heure_max:
            self.fields['plage_type'].initial = "SELECTION"

        # Unités associées
        self.fields['unites'].queryset = Unite.objects.filter(activite=activite).order_by("ordre")

        # Ordre
        if self.instance.ordre == None:
            max = UniteRemplissage.objects.filter(activite=activite).aggregate(Max('ordre'))['ordre__max']
            if max == None:
                max = 0
            self.fields['ordre'].initial = max + 1
        else:
            self.fields['ordre'].initial = self.instance.ordre

        # Affichage
        self.helper.layout = Layout(
            Commandes(annuler_url="{{ view.get_success_url }}"),
            Hidden('activite', value=activite.idactivite),
            Hidden('ordre', value=self.fields['ordre'].initial),
            Fieldset("Nom de l'unité",
                Field("nom"),
                Field("abrege"),
            ),
            Fieldset("Quelles consommations occupent une place ?", HTML("{% include 'parametrage/unite_remplissage_unites.html' %}")),
            Fieldset("Places",
                Field("seuil_alerte"),
                HTML("{% include 'parametrage/unite_remplissage_seuil.html' %}"),
            ),
            Fieldset("Affichage",
                Field("afficher_page_accueil"),
                Field("afficher_grille_conso"),
            ),
            Fieldset("Horaires et dates",
                Ligne_condition("Plage horaire", "fa-clock-o", "plage_type", Field("heure_min"), Field("heure_max")),
                HTML("<p class='co-app uc-aide ur-aide' data-condition='plage_type'>La plage horaire filtre les listes de consommations imprimées et sert d'horaire par défaut dans le module Collaborateurs. Elle ne limite pas les places : elles sont toujours comptées sur toute la journée.</p>"),
                Ligne_condition("Dates", "fa-calendar-o", "validite_type", Field("validite_date_debut"), Field("validite_date_fin")),
                HTML("<p class='co-app uc-aide ur-aide' data-condition='validite_type'>En dehors de ces dates, l'unité n'apparaît plus dans les totaux de la grille ni dans le suivi des consommations. Les places saisies dans le calendrier restent contrôlées.</p>"),
            ),
        )

    def Get_unites(self):
        """ Unités de consommation à cocher, avec leurs incompatibilités (dans les deux sens) """
        cochees = {str(getattr(valeur, "pk", valeur)) for valeur in self["unites"].value() or []}
        unites = list(self.fields["unites"].queryset.prefetch_related("incompatibilites"))
        incompatibles = {unite.pk: set() for unite in unites}
        for unite in unites:
            for autre in unite.incompatibilites.all():
                incompatibles[unite.pk].add(autre.pk)
                incompatibles.setdefault(autre.pk, set()).add(unite.pk)
        return [{"unite": unite, "coche": str(unite.pk) in cochees, "incompatibles": " ".join(str(pk) for pk in sorted(incompatibles[unite.pk]))} for unite in unites]

    def clean_nom(self):
        """ Refuse un doublon, sans bloquer la modification d'une unité dont le nom existait déjà en double """
        nom = self.cleaned_data["nom"].strip()
        autres = UniteRemplissage.objects.filter(activite=self.idactivite).exclude(pk=self.instance.pk)
        if "nom" in self.changed_data and any(unite.nom.strip().lower() == nom.lower() for unite in autres):
            raise forms.ValidationError("Une autre unité de remplissage de cette activité porte déjà ce nom")
        return nom

    def clean(self):
        cleaned_data = self.cleaned_data

        # Plage horaire
        if cleaned_data.get("plage_type") != "SELECTION":
            cleaned_data["heure_min"], cleaned_data["heure_max"] = None, None
        elif not {"heure_min", "heure_max"} & set(self.errors):
            for champ, texte in (("heure_min", "l'heure de début"), ("heure_max", "l'heure de fin")):
                if cleaned_data.get(champ) is None:
                    self.add_error(champ, "Vous devez saisir %s de la plage horaire" % texte)
            if not {"heure_min", "heure_max"} & set(self.errors) and cleaned_data["heure_min"] >= cleaned_data["heure_max"]:
                self.add_error("heure_max", "L'heure de fin doit être supérieure à l'heure de début")

        # Durée de validité
        cleaned_data["date_debut"], cleaned_data["date_fin"] = DATE_DEBUT_ILLIMITEE, DATE_FIN_ILLIMITEE
        if cleaned_data.get("validite_type") == "LIMITEE" and not {"validite_date_debut", "validite_date_fin"} & set(self.errors):
            date_debut, date_fin = cleaned_data.get("validite_date_debut"), cleaned_data.get("validite_date_fin")
            if not date_debut and not date_fin:
                self.add_error("validite_date_fin", "Vous devez saisir au moins une date")
            elif date_debut and date_fin and date_debut > date_fin:
                self.add_error("validite_date_fin", "La date de fin doit être supérieure à la date de début")
            else:
                cleaned_data["date_debut"] = date_debut or DATE_DEBUT_ILLIMITEE
                cleaned_data["date_fin"] = date_fin or DATE_FIN_ILLIMITEE

        return cleaned_data
