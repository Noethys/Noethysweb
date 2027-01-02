# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django import forms
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, HTML
from crispy_forms.bootstrap import Field
from core.widgets import DateRangePickerWidget, SelectionActivitesWidget
from core.forms.select2 import Select2MultipleWidget
from core.forms.base import FormulaireBase
from core.forms.accordeon import Accordeon, Section


class Formulaire(FormulaireBase, forms.Form):
    type_reglements = forms.ChoiceField(label="Type de règlements", choices=[("saisis", "Saisis"), ("deposes", "Déposés"), ("non_deposes", "Non déposés")], initial="saisis", required=False)
    periode = forms.CharField(label="Période", required=True, widget=DateRangePickerWidget())
    type_activites = forms.ChoiceField(label="Activités", choices=[("TOUTES", "Toutes les activités"), ("SELECTION", "Les activités suivantes")], initial="TOUTES", required=False)
    activites = forms.CharField(label="Sélection des Activités", required=False, widget=SelectionActivitesWidget(attrs={"afficher_colonne_detail": False}))
    types_prestations = forms.MultipleChoiceField(label="Type de prestation", required=True, widget=Select2MultipleWidget(), choices=[("cotisation", "Cotisations"), ("consommation", "Consommations"), ("location", "Locations"), ("autre", "Autres"), ("avoir", "Avoirs")], initial=["cotisation", "consommation", "location", "autre", "avoir"])
    ventilation = forms.CharField(label="Les prestations ventilés sur une période", required=False, widget=DateRangePickerWidget(attrs={"afficher_check": True}))

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = "form_parametres"
        self.helper.form_method = "post"

        self.helper.layout = Layout(
            Accordeon(
                Section("Données",
                    Field("type_reglements"),
                    Field("periode"),
                    icone="fa-database",
                ),
                Section("Filtres",
                    Field("type_activites"),
                    Field("activites"),
                    Field("types_prestations"),
                    Field("ventilation"),
                    icone="fa-filter",
                ),
                css_id="accordeon_synthese_modes_reglements",
            ),
            HTML(EXTRA_HTML),
        )


EXTRA_HTML = """
<script nonce='{% csp_nonce %}'>
    function On_change_type_activites() {
        $('#div_id_activites').hide();
        if ($("#id_type_activites").val() == 'SELECTION') {
            $('#div_id_activites').show();
        };
    }
    $(document).ready(function() {
        $('#id_type_activites').on('change', On_change_type_activites);
        On_change_type_activites.call($('#id_type_activites').get(0));
    });
</script>
"""
