# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django import forms
from django.forms import ModelForm
from django.db.models import Q
from django.urls import reverse
from core.forms.base import FormulaireBase
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Hidden, Fieldset, Div, HTML
from crispy_forms.bootstrap import Field, PrependedText
from core.utils.utils_commandes import Commandes
from core.utils import utils_preferences
from core.models import ComptaOperation, ComptaTiers, ComptaVentilation, ComptaRecurrence, ComptaReleve, CompteBancaire
from core.widgets import DatePickerWidget, Select_avec_commandes_advanced
from comptabilite.widgets import Ventilation_operation
from comptabilite.utils import utils_cloture, utils_ventilation

SCRIPT_REPETITION = """<script nonce='{% csp_nonce %}'>
    $(document).ready(function() {
        function maj() {$("#div_repetition_fin").toggle(!!$("#id_repetition").val())}
        $("#id_repetition").on("change", maj);
        maj();
    });
</script>"""


class Formulaire(FormulaireBase, ModelForm):
    ventilation = forms.CharField(label="Ventilation", required=True, widget=Ventilation_operation(attrs={}))
    repetition = forms.ChoiceField(label="Répéter", required=False, choices=[("", "Ne pas répéter")] + ComptaRecurrence.FREQUENCES, help_text="L'opération vous sera proposée à chaque échéance dans la liste des opérations récurrentes.")
    repetition_fin = forms.DateField(label="Jusqu'au", required=False, widget=DatePickerWidget(), help_text="Laissez vide pour une durée indéterminée.")

    class Meta:
        model = ComptaOperation
        exclude = ["virement", "recurrence", "depot"]
        widgets = {
            "date": DatePickerWidget(),
            "observations": forms.Textarea(attrs={'rows': 3}),
            "tiers": Select_avec_commandes_advanced(attrs={"id_form": "tiers_form", "module_form": "parametrage.forms.tiers", "nom_objet": "un tiers", "champ_nom": "nom"}),
            "mode": Select_avec_commandes_advanced(attrs={"id_form": "modes_reglements_form", "module_form": "parametrage.forms.modes_reglements", "nom_objet": "un mode de règlement", "champ_nom": "label"}),
        }

    def __init__(self, *args, **kwargs):
        idcompte = kwargs.pop("categorie")
        type = kwargs.pop("type")
        releve = kwargs.pop("releve", None)
        modele = kwargs.pop("modele", None)
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = "operations_tresorerie_form"
        self.helper.form_method = 'post'

        self.helper.form_class = 'form-horizontal'
        self.helper.label_class = 'col-md-2'
        self.helper.field_class = 'col-md-10'

        # Type
        self.idcompte = idcompte
        if self.instance.pk:
            type = self.instance.type

        # Date
        self.fields["date"].initial = datetime.date.today()

        # Tiers
        self.fields["tiers"].queryset = ComptaTiers.objects.filter(Q(structure__in=self.request.user.structures.all()) | Q(structure__isnull=True)).order_by("nom")

        # Relevé : uniquement ceux du compte de l'opération
        self.fields["releve"].queryset = ComptaReleve.objects.filter(Q(compte_id=idcompte, verrouille=False) | Q(pk=self.instance.releve_id)).order_by("-date_debut")
        if releve:
            self.fields["releve"].initial = releve.pk

        # Ventilation
        ventilations = ComptaVentilation.objects.filter(operation_id=self.instance.pk) if self.instance.pk else []
        self.type_operation, self.ventilations = type, list(ventilations)
        utils_ventilation.Preparer_widget(self.fields["ventilation"], request=self.request, type_operation=type, ventilations=self.ventilations,
                                          url_tiers=reverse("ajax_operations_tresorerie_infos_tiers") if not self.instance.pk else None)
        self.fields["ventilation"].initial = utils_ventilation.En_json(self.ventilations)

        # Duplication
        if modele:
            for champ in ("libelle", "tiers", "mode", "montant", "observations"):
                self.fields[champ].initial = getattr(modele, champ)
            self.fields["ventilation"].initial = utils_ventilation.En_json([ComptaVentilation(date_budget=datetime.date.today(), analytique_id=v.analytique_id, categorie_id=v.categorie_id, montant=v.montant)
                                                                           for v in ComptaVentilation.objects.filter(operation=modele)], avec_id=False)

        # Répétition : uniquement à la création
        if self.instance.pk or not self.request.user.has_perm("core.operations_recurrentes_liste"):
            del self.fields["repetition"], self.fields["repetition_fin"]
            repetition = []
        else:
            repetition = [Fieldset("Répétition", Field("repetition"), Div(Field("repetition_fin"), css_id="div_repetition_fin"), HTML(SCRIPT_REPETITION))]

        # Affichage
        self.helper.layout = Layout(
            Commandes(annuler_url="{{ view.get_success_url }}"),
            Hidden("compte", value=idcompte),
            Hidden("type", value=type),
            Fieldset("Généralités",
                Field("date"),
                Field("tiers"),
                Field("libelle"),
                Field("mode"),
                Field("num_piece"),
                PrependedText("montant", utils_preferences.Get_symbole_monnaie()),
            ),
            Fieldset("Ventilation",
                Field("ventilation"),
            ),
            *repetition,
            Fieldset("Options",
                Field("releve"),
                Field("ref_piece"),
                Field("observations"),
                Field("document"),
            ),
        )

    def clean_ventilation(self):
        return utils_ventilation.Valider(self.cleaned_data["ventilation"], request=self.request, type_operation=self.type_operation, existantes=self.ventilations)

    def clean(self):
        if not self.cleaned_data.get("montant"):
            self.add_error("montant", "Vous devez saisir un montant.")
            return

        # Le type et le compte ne sont pas modifiables
        self.cleaned_data["type"] = self.type_operation
        self.cleaned_data["compte"] = self.instance.compte if self.instance.pk else CompteBancaire.objects.get(pk=self.idcompte)
        if self.cleaned_data.get("releve") and self.cleaned_data["releve"].compte_id != self.cleaned_data["compte"].pk:
            self.add_error("releve", "Ce relevé est associé à un autre compte bancaire.")

        if self.cleaned_data.get("repetition") and self.cleaned_data.get("repetition_fin") and self.cleaned_data.get("date") and self.cleaned_data["repetition_fin"] <= self.cleaned_data["date"]:
            self.add_error("repetition_fin", "La date de fin doit être postérieure à la date de l'opération.")

        utils_ventilation.Verifier_total(self)
        utils_cloture.Verifier_formulaire(self, self.cleaned_data["compte"], ventilations=self.ventilations)
        return self.cleaned_data
