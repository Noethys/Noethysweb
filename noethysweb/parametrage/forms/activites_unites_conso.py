# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django import forms
from django.forms import ModelForm
from django.db.models import Max
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Hidden, Submit, HTML, Row, Div, Fieldset, ButtonHolder
from crispy_forms.bootstrap import Field, FormActions, StrictButton
from core.forms.base import FormulaireBase
from core.utils.utils_commandes import Commandes
from core.models import Unite, UniteRemplissage, Groupe, Activite, CategorieTarif
from core.widgets import DatePickerWidget
from core.forms.select2 import Select2MultipleWidget
from parametrage.forms.activites_tarifs import Ligne_condition


DATE_DEBUT_ILLIMITEE = datetime.date(1977, 1, 1)
DATE_FIN_ILLIMITEE = datetime.date(2999, 1, 1)

# Types d'unité : code, label, icône et description
TYPES = [
    ("Unitaire", "Unitaire", "fa-check-square-o", "Une simple case à cocher. Journée, matin, repas..."),
    ("Horaire", "Horaire", "fa-clock-o", "Une heure de début et une heure de fin. Garderie facturée au temps..."),
    ("Multihoraires", "Multihoraires", "fa-exchange", "Plusieurs plages horaires le même jour. Allers et venues..."),
    ("Quantite", "Quantité", "fa-sort-numeric-asc", "Un nombre. 10 repas pour une association..."),
    ("Evenement", "Événementiel", "fa-star-o", "Un ou plusieurs événements à choisir. Sorties, ateliers jeunes..."),
]


class Formulaire(FormulaireBase, ModelForm):
    heure_debut = forms.TimeField(label="Heure de début par défaut", required=False, widget=forms.TimeInput(attrs={'type': 'time'}))
    heure_fin = forms.TimeField(label="Heure de fin par défaut", required=False, widget=forms.TimeInput(attrs={'type': 'time'}))
    heure_debut_min = forms.TimeField(label="Heure de début au plus tôt", required=False, widget=forms.TimeInput(attrs={'type': 'time'}))
    heure_debut_max = forms.TimeField(label="Heure de début au plus tard", required=False, widget=forms.TimeInput(attrs={'type': 'time'}))
    heure_fin_min = forms.TimeField(label="Heure de fin au plus tôt", required=False, widget=forms.TimeInput(attrs={'type': 'time'}))
    heure_fin_max = forms.TimeField(label="Heure de fin au plus tard", required=False, widget=forms.TimeInput(attrs={'type': 'time'}))

    # Durée de validité
    choix_validite = [("ILLIMITEE", "Durée illimitée"), ("LIMITEE", "Durée limitée")]
    validite_type = forms.TypedChoiceField(label="Type de validité", choices=choix_validite, initial='ILLIMITEE', required=True)
    validite_date_debut = forms.DateField(label="Date de début", required=False, widget=DatePickerWidget())
    validite_date_fin = forms.DateField(label="Date de fin", required=False, widget=DatePickerWidget())

    # Groupes
    choix_groupes = [("TOUS", "Tous les groupes"), ("SELECTION", "Uniquement certains groupes")]
    groupes_type = forms.TypedChoiceField(label="Groupes associés", choices=choix_groupes, initial='TOUS', required=True)
    groupes = forms.ModelMultipleChoiceField(label="Sélection des groupes", widget=Select2MultipleWidget(), queryset=Groupe.objects.none(), required=False)

    # Catégories de tarifs
    choix_categories = [("TOUS", "Toutes les catégories de tarifs"), ("SELECTION", "Uniquement certaines catégories de tarifs")]
    categories_tarifs_type = forms.TypedChoiceField(label="Catégories de tarifs associées", choices=choix_categories, initial='TOUS', required=True)
    categories_tarifs = forms.ModelMultipleChoiceField(label="Sélection des catégories", widget=Select2MultipleWidget(), queryset=CategorieTarif.objects.none(), required=False)

    # Relations avec les autres unités (affichées sous la forme d'un tableau)
    incompatibilites = forms.ModelMultipleChoiceField(label="Unités incompatibles", widget=forms.CheckboxSelectMultiple(), queryset=Unite.objects.none(), required=False)
    dependances = forms.ModelMultipleChoiceField(label="Unités nécessaires", widget=forms.CheckboxSelectMultiple(), queryset=Unite.objects.none(), required=False)
    solidaires = forms.ModelMultipleChoiceField(label="Unités ajoutées avec", widget=forms.CheckboxSelectMultiple(), queryset=Unite.objects.none(), required=False)

    # Unités de remplissage
    unites_remplissage = forms.ModelMultipleChoiceField(label="Unités de remplissage", queryset=UniteRemplissage.objects.none(), required=False, widget=forms.CheckboxSelectMultiple())

    class Meta:
        model = Unite
        fields = ["ordre", "activite", "nom", "abrege", "type", "heure_debut", "heure_fin", "heure_debut_fixe", "heure_fin_fixe",
                  "repas", "restaurateur", "touche_raccourci", "date_debut", "date_fin", "groupes", "categories_tarifs", "incompatibilites", "visible_portail", "imposer_saisie_valeur",
                  "heure_debut_min", "heure_debut_max", "heure_fin_min", "heure_fin_max", "equiv_journees", "equiv_heures", "dependances", "solidaires"]
        help_texts = {
            "nom": "Exemples : Journée, Matin, Repas, Séance, Atelier...",
            "abrege": "Utilisé dans le calendrier et les tableaux, où la place est limitée. Exemples : J, M, R, SEANCE...",
            "touche_raccourci": "Dans la grille des consommations, gardez cette touche enfoncée pour saisir cette unité en même temps qu'une autre.",
            "visible_portail": "Décochez cette case pour masquer l'unité sur le planning des familles. Elle reste visible dans la grille des consommations.",
            "imposer_saisie_valeur": "Si cette case n'est pas cochée, la réservation est enregistrée avec les horaires par défaut ou une quantité de 1.",
            "repas": "Les consommations de cette unité seront comptées dans la liste des repas.",
            "restaurateur": "Sélectionnez si besoin le restaurateur qui fournit les repas de cette unité. Cette information est indicative : les commandes de repas utilisent le restaurateur défini dans le modèle de commande.",
        }
        widgets = {
            "equiv_heures": forms.TimeInput(attrs={'type': 'time'}),
        }

    def __init__(self, *args, **kwargs):
        idactivite = kwargs.pop("idactivite")
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = 'activites_unites_conso_form'
        self.helper.form_method = 'post'

        self.helper.form_class = 'form-horizontal'
        self.helper.label_class = 'col-md-2'
        self.helper.field_class = 'col-md-10'

        # Définit l'activité associée
        if hasattr(self.instance, "activite") == False:
            activite = Activite.objects.get(pk=idactivite)
        else:
            activite = self.instance.activite

        # Incompatibilités
        self.fields['incompatibilites'].queryset = Unite.objects.filter(activite=activite).exclude(pk=self.instance.pk)

        # Dépendances
        self.fields['dependances'].queryset = Unite.objects.filter(activite=activite).exclude(pk=self.instance.pk)

        # Solidaires
        self.fields['solidaires'].queryset = Unite.objects.filter(activite=activite).exclude(pk=self.instance.pk)

        # Importe la durée de validité
        date_debut = None if self.instance.date_debut == DATE_DEBUT_ILLIMITEE else self.instance.date_debut
        date_fin = None if self.instance.date_fin == DATE_FIN_ILLIMITEE else self.instance.date_fin
        self.fields['validite_type'].initial = "LIMITEE" if date_debut or date_fin else "ILLIMITEE"
        self.fields['validite_date_debut'].initial = date_debut
        self.fields['validite_date_fin'].initial = date_fin

        # Ordre
        if self.instance.ordre == None:
            max = Unite.objects.filter(activite=activite).aggregate(Max('ordre'))['ordre__max']
            if max == None:
                max = 0
            self.fields['ordre'].initial = max + 1
        else:
            self.fields['ordre'].initial = self.instance.ordre

        # Importe les groupes
        self.fields['groupes'].queryset = Groupe.objects.filter(activite=activite)
        if self.instance.ordre != None:
            if len(self.instance.groupes.all()) > 0:
                self.fields['groupes_type'].initial = "SELECTION"

        # Importe les catégories de tarifs
        self.fields['categories_tarifs'].queryset = CategorieTarif.objects.filter(activite=activite)
        if self.instance.ordre != None:
            if len(self.instance.categories_tarifs.all()) > 0:
                self.fields['categories_tarifs_type'].initial = "SELECTION"

        # Champs affichés hors de crispy
        for nom in ("heure_debut", "heure_debut_min", "heure_debut_max", "heure_fin", "heure_fin_min", "heure_fin_max", "equiv_journees", "equiv_heures"):
            self.fields[nom].widget.attrs["class"] = "form-control"

        # Unités de remplissage
        self.fields["unites_remplissage"].queryset = UniteRemplissage.objects.filter(activite=activite).order_by("ordre")
        if self.instance.pk:
            self.fields["unites_remplissage"].initial = self.instance.unite_remplissage_unites.all()

        # Touche raccourci : seules Shift et Alt sont gérées par la grille des consommations
        self.fields["touche_raccourci"].choices = [("", "Aucune"), ("WXK_SHIFT", "Shift"), ("WXK_ALT", "Alt")]

        # Affichage
        self.helper.layout = Layout(
            Commandes(annuler_url="{{ view.get_success_url }}"),
            Hidden('activite', value=activite.idactivite),
            Hidden('ordre', value=self.fields['ordre'].initial),
            Fieldset("Nom de l'unité",
                Field("nom"),
                Field("abrege"),
            ),
            Fieldset("Type de saisie", HTML("{% include 'parametrage/unite_conso_types.html' %}")),
            Fieldset("Horaires", HTML("{% include 'parametrage/unite_conso_horaires.html' %}"), id="uc_horaires"),
            Fieldset("Places et autres unités", HTML("{% include 'parametrage/unite_conso_relations.html' %}")),
            Fieldset("Portail famille",
                Field("visible_portail"),
                Field("imposer_saisie_valeur"),
            ),
            Fieldset("Qui peut utiliser cette unité ?",
                Ligne_condition("Groupes", "fa-users", "groupes_type", Field("groupes")),
                Ligne_condition("Catégories de tarifs", "fa-euro", "categories_tarifs_type", Field("categories_tarifs")),
                Ligne_condition("Dates", "fa-calendar-o", "validite_type", Field("validite_date_debut"), Field("validite_date_fin")),
                HTML("<p class='co-app uc-aide' id='uc_aide_dates'>Ces dates sont contrôlées par l'assistant de traitement par lot. Dans la grille des consommations, une unité apparaît selon les ouvertures du calendrier.</p>"),
            ),
            Fieldset("Options",
                Field("repas"),
                Field("restaurateur"),
                Field("touche_raccourci"),
                Div(
                    HTML("<label class='col-form-label col-md-2'>Équivalences</label>"),
                    Div(HTML("{% include 'parametrage/unite_conso_equivalences.html' %}"), css_class="col-md-10"),
                    css_class="form-group row",
                ),
            ),
        )

    def Get_relations(self):
        """ Cases à cocher du tableau des relations avec les autres unités """
        valeurs = {}
        for champ in ("incompatibilites", "dependances", "solidaires"):
            valeurs[champ] = {str(getattr(valeur, "pk", valeur)) for valeur in self[champ].value() or []}
        return [{"unite": unite, "cases": [{"champ": champ, "coche": str(unite.pk) in valeurs[champ]} for champ in valeurs]}
                for unite in self.fields["incompatibilites"].queryset.order_by("ordre")]

    def Get_types(self):
        return [{"code": code, "label": label, "icone": icone, "detail": detail, "actif": self["type"].value() == code} for code, label, icone, detail in TYPES]

    def clean_nom(self):
        """ Refuse un doublon, sans bloquer la modification d'une unité dont le nom existait déjà en double """
        nom = self.cleaned_data["nom"].strip()
        if "nom" in self.changed_data and any(unite.nom.strip().lower() == nom.lower() for unite in self.fields["incompatibilites"].queryset):
            raise forms.ValidationError("Une autre unité de cette activité porte déjà ce nom")
        return nom

    def clean(self):
        cleaned_data = self.cleaned_data
        self.Verifie_horaires()

        # Relations contradictoires
        incompatibles = set(cleaned_data.get("incompatibilites") or [])
        for champ, texte in (("dependances", "nécessaire"), ("solidaires", "ajoutée avec cette unité")):
            for unite in sorted(incompatibles & set(cleaned_data.get(champ) or []), key=lambda unite: unite.ordre):
                self.add_error(champ, "L'unité '%s' ne peut pas être à la fois incompatible et %s" % (unite.nom, texte))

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

        # Groupes et catégories de tarifs associés
        for champ, texte in (("groupes", "un groupe"), ("categories_tarifs", "une catégorie de tarifs")):
            if cleaned_data.get("%s_type" % champ) != "SELECTION":
                cleaned_data[champ] = []
            elif not cleaned_data.get(champ) and champ not in self.errors:
                self.add_error(champ, "Vous devez sélectionner au moins %s" % texte)

        return cleaned_data

    def Verifie_horaires(self):
        """ Vérifie la cohérence des heures par défaut et des limites """
        heures = self.cleaned_data
        for champ, label in (("heure_debut", "L'heure de début"), ("heure_fin", "L'heure de fin")):
            defaut, mini, maxi = heures.get(champ), heures.get("%s_min" % champ), heures.get("%s_max" % champ)
            if mini and maxi and mini > maxi:
                self.add_error("%s_max" % champ, "%s au plus tard est antérieure à l'heure au plus tôt" % label)
            elif defaut and ((mini and defaut < mini) or (maxi and defaut > maxi)):
                self.add_error(champ, "%s par défaut est en dehors des limites" % label)
            if heures.get("type") == "Horaire" and heures.get("%s_fixe" % champ) and not defaut and champ not in self.errors:
                self.add_error(champ, "%s non modifiable doit avoir une valeur par défaut" % label)
        # Une unité sans saisie d'horaires peut se terminer le lendemain (exemple : une nuit)
        if heures.get("type") in ("Horaire", "Multihoraires") and heures.get("heure_debut") and heures.get("heure_fin") and heures["heure_debut"] >= heures["heure_fin"]:
            self.add_error("heure_fin", "L'heure de fin doit être supérieure à l'heure de début")

    def save(self, commit=True):
        """
        Surcharge de la méthode save() pour garantir la synchronisation bidirectionnelle
        des incompatibilités entre unités.
        
        Important : Sans cette surcharge, les incompatibilités ne seraient enregistrées
        que dans un seul sens (ex: Matin incompatible avec Journée) mais pas dans l'autre
        sens (Journée incompatible avec Matin).
        """
        # Sauvegarde de l'instance principale avec la méthode parent
        instance = super().save(commit=commit)
        
        if commit:
            # Si la sauvegarde est immédiate, on synchronise directement les incompatibilités
            self._sync_incompatibilites(instance)
            self._sync_unites_remplissage(instance)
        else:
            # Si commit=False, la sauvegarde est différée. On crée une fonction wrapper
            # qui sera appelée lors de save_m2m() pour garantir la synchronisation
            original_save_m2m = self.save_m2m

            def save_m2m():
                # Sauvegarde des relations many-to-many par défaut
                original_save_m2m()
                # Synchronisation bidirectionnelle
                self._sync_incompatibilites(instance)
                self._sync_unites_remplissage(instance)
            self.save_m2m = save_m2m
        return instance

    def _sync_incompatibilites(self, instance):
        """
        Synchronise les incompatibilités dans les deux sens pour maintenir la cohérence.

        Le modèle Unite utilise une relation many-to-many asymétrique (symmetrical=False)
        pour les incompatibilités. Cette méthode garantit que si Unité A est incompatible
        avec Unité B, alors Unité B est automatiquement incompatible avec Unité A.

        Processus :
        1. Récupère les nouvelles incompatibilités sélectionnées dans le formulaire
        2. Trouve les incompatibilités inverses existantes
        3. Ajoute les relations manquantes dans les deux sens
        4. Supprime les relations obsolètes dans les deux sens
        """
        # Récupération des nouvelles incompatibilités depuis le formulaire
        nouvelles = set(self.cleaned_data.get('incompatibilites', []))

        # Recherche des unités qui incompatibilisent actuellement l'instance
        # (relations inverses existantes)
        actuelles_inverses = set(Unite.objects.filter(incompatibilites=instance).exclude(pk=instance.pk))

        # Ajout des nouvelles incompatibilités dans le sens inverse
        # Pour chaque unité nouvellement incompatible avec l'instance,
        # on ajoute l'instance à ses incompatibilités
        for unite in nouvelles - actuelles_inverses:
            unite.incompatibilites.add(instance)

        # Suppression des anciennes incompatibilités dans le sens inverse
        # Pour chaque unité qui n'est plus incompatible avec l'instance,
        # on retire l'instance de ses incompatibilités
        for unite in actuelles_inverses - nouvelles:
            unite.incompatibilites.remove(instance)

    def _sync_unites_remplissage(self, instance):
        """ Associe l'unité aux unités de remplissage cochées """
        instance.unite_remplissage_unites.set(self.cleaned_data.get("unites_remplissage", []))
