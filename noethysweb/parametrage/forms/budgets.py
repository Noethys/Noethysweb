# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, datetime
from django import forms
from django.forms import ModelForm
from django.db.models import Q
from django.urls import reverse_lazy
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Fieldset, Div, HTML
from crispy_forms.bootstrap import Field
from core.forms.select2 import Select2MultipleWidget
from core.forms.base import FormulaireBase
from core.utils.utils_commandes import Commandes
from core.utils import utils_preferences, utils_structures
from core.models import ComptaBudget, ComptaAnalytique, Parametre, Regime
from core.widgets import DatePickerWidget
from comptabilite.utils import utils_calcul_recettes
from parametrage.utils import utils_budgets
from parametrage.widgets import Previsions_budget


class Formulaire(FormulaireBase, ModelForm):
    analytiques = forms.ModelMultipleChoiceField(label="Postes analytiques", widget=Select2MultipleWidget(), queryset=ComptaAnalytique.objects.all(), required=True, help_text="Sélectionnez les postes analytiques suivis dans ce budget.")
    previsions = forms.CharField(label="Prévisions", required=False, widget=Previsions_budget(attrs={}))

    class Meta:
        model = ComptaBudget
        fields = "__all__"
        widgets = {
            "observations": forms.Textarea(attrs={'rows': 2}),
            "date_debut": DatePickerWidget(),
            "date_fin": DatePickerWidget(),
        }
        help_texts = {
            "nom": "Saisissez le nom du budget. Exemple : Budget ALSH 2026.",
            "observations": "Vous pouvez saisir ici des informations complémentaires sur ce budget.",
            "recettes_familles": "Facturé : toutes les prestations des familles, à leur date. Encaissé : les règlements des familles à leur date, répartis selon les prestations réglées. Ce choix s'applique aux recettes dont la source est « Recettes familles ».",
            "structure": "Sélectionnez la structure associée à ce budget. Laissez 'Toutes les structures' pour que ce budget soit disponible dans toutes les structures.",
        }

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = "budgets_form"
        self.helper.form_method = 'post'

        self.helper.form_class = 'form-horizontal'
        self.helper.label_class = 'col-md-2'
        self.helper.field_class = 'col-md-10'

        # Analytiques
        condition_structure = Q(structure__in=self.request.user.structures.all()) | Q(structure__isnull=True)
        self.fields["analytiques"].queryset = ComptaAnalytique.objects.filter(condition_structure).order_by("nom")

        # Prévisions
        self.categories = utils_budgets.Get_categories(self.request.user, self.instance)
        self.fields["previsions"].initial = json.dumps(utils_budgets.Get_lignes(self.instance) if self.instance.pk else [])
        budgets = ComptaBudget.objects.filter(utils_structures.Get_condition(self.request.user)).exclude(pk=self.instance.pk).order_by("-date_debut", "nom")
        self.fields["previsions"].widget.attrs.update({
            "categories": [{"id": categorie.pk, "nom": categorie.nom, "type": categorie.type} for categorie in self.categories],
            "budgets": [(budget.pk, budget.nom) for budget in budgets],
            "monnaie": utils_preferences.Get_symbole_monnaie(),
            "url_realise": reverse_lazy("ajax_budgets_get_realise"),
            "url_montants": reverse_lazy("ajax_budgets_get_montants"),
            "url_calcul": reverse_lazy("ajax_budgets_calculer_recette"),
            "url_unites": reverse_lazy("ajax_budgets_get_unites"),
            "url_associations": reverse_lazy("recettes_familles") if self.request.user.has_perm("core.recettes_familles") else "",
            "idbudget": self.instance.pk or 0,
            "options_calcul": self.Get_options_calcul(),
        })

        # Affichage
        self.helper.layout = Layout(
            Commandes(annuler_url="{% url 'budgets_liste' %}"),
            Fieldset("Généralités",
                Field("nom"),
                Div(
                    Field("date_debut"),
                    Field("date_fin"),
                    css_class="cpt-budget-dates"
                ),
                HTML(self.Get_html_raccourcis()),
                Field("analytiques"),
                Field("recettes_familles"),
                Field("structure"),
                Field("observations"),
            ),
            Fieldset("Prévisions",
                Field("previsions", wrapper_class="cpt-budget-previsions"),
            ),
        )

    def Get_html_raccourcis(self):
        """ Boutons qui remplissent les dates de début et de fin """
        annee = datetime.date.today().year
        periodes = [("Année %d" % a, "01/01/%d" % a, "31/12/%d" % a) for a in (annee, annee + 1)]
        periodes.append(("Année scolaire %d-%d" % (annee, annee + 1), "01/09/%d" % annee, "31/08/%d" % (annee + 1)))
        boutons = ["<button type='button' class='btn btn-default btn-xs' data-debut='%s' data-fin='%s'>%s</button>" % (debut, fin, label) for label, debut, fin in periodes]
        return "<div class='cpt-budget-raccourcis'><span>Raccourcis :</span> %s</div>" % " ".join(boutons)

    def Get_options_calcul(self):
        """ Choix proposés dans la fenêtre Source de la recette """
        profils = list(utils_calcul_recettes.Get_profils(self.request.user).values_list("pk", "nom"))
        # Un profil déjà utilisé reste proposé, même s'il appartient à un autre utilisateur
        utilises = {parametres.get("profil") for parametres in utils_calcul_recettes.Get_parametres_enregistres(self.instance)} - {pk for pk, nom in profils} - {None}
        profils += [(pk, "%s (autre utilisateur)" % nom) for pk, nom in Parametre.objects.filter(pk__in=utilises).values_list("pk", "nom")]
        return {
            "quantites": [(code, label) for code, label, unite in utils_calcul_recettes.QUANTITES],
            "etats": utils_calcul_recettes.ETATS, "etats_defaut": utils_calcul_recettes.ETATS_DEFAUT, "colonnes": utils_calcul_recettes.COLONNES_PROFIL,
            "activites": list(utils_calcul_recettes.Get_activites(self.request.user, self.instance).values_list("pk", "nom")),
            "regimes": list(Regime.objects.order_by("nom").values_list("pk", "nom")), "profils": profils,
        }

    def clean_previsions(self):
        return utils_budgets.Valider(self.cleaned_data["previsions"], self.categories, self.request.user, self.instance)

    def clean(self):
        cleaned_data = super(Formulaire, self).clean()
        date_debut, date_fin = self.cleaned_data.get("date_debut"), self.cleaned_data.get("date_fin")
        if date_debut and date_fin and date_fin < date_debut:
            self.add_error("date_fin", "La date de fin doit être postérieure à la date de début.")
        return cleaned_data
