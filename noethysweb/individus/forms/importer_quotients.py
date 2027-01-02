# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from dateutil.relativedelta import relativedelta
from django import forms
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, HTML, Div
from crispy_forms.bootstrap import Field
from core.models import LISTE_MOIS, TypeQuotient
from core.utils.utils_commandes import Commandes
from core.widgets import DatePickerWidget, DateRangePickerWidget, SelectionActivitesWidget
from core.forms.base import FormulaireBase
from individus.utils import utils_quotients


class Formulaire(FormulaireBase, forms.Form):
    familles = forms.ChoiceField(label="Familles", choices=[("TOUTES", "Toutes les familles"), ("INSCRITES", "Les familles ayant une inscription en cours"), ("SELECTION", "Une sélection de familles")], initial="SELECTION", required=True, help_text="Généralement vous utiliserez l'option Une sélection de familles afin de cibler un panel de familles. L'option Les familles ayant une inscription en cours écarte les anciennes familles.")
    date = forms.DateField(label="Date de situation", required=True, widget=DatePickerWidget(), help_text="Sélectionnez la date à laquelle il faut rechercher l'existence ou l'absence d'un quotient.")
    activites = forms.CharField(label="Activités", required=True, widget=SelectionActivitesWidget(attrs={"id": 2, "afficher_colonne_detail": False}), help_text="Cochez les activités ou les groupes d'activités auxquels l'individu doit être inscrit.")
    presents = forms.CharField(label="Uniquement les présents", required=False, widget=DateRangePickerWidget(attrs={"afficher_check": True}), help_text="Cochez cette case pour sélectionner uniquement les individus ayant des consommations sur la période donnée.")
    filtre_quotients = forms.ChoiceField(label="Filtre", choices=[("TOUTES", "Familles avec ou sans QF"), ("AVEC_QF", "Uniquement les familles avec QF"), ("SANS_QF", "Uniquement les familles sans QF")], initial="SANS_QF", required=True, help_text="Vous choisirez généralement l'option Uniquement sans QF afin de cibler un panel de familles.")

    mois = forms.ChoiceField(label="Mois du quotient", required=False, help_text="Laissez Mois en cours pour obtenir le dernier quotient connu, ou sélectionnez un mois antérieur si votre règlement impose un mois de référence.")

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop("request", None)
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = "form_importer_quotients"
        self.helper.form_method = "post"
        self.helper.form_class = "form-horizontal"
        self.helper.label_class = "col-md-2"
        self.helper.field_class = "col-md-10"

        self.fields['date'].initial = datetime.date.today()

        # Mois du quotient : les 24 derniers mois
        dict_mois = dict(LISTE_MOIS)
        premier_mois = datetime.date.today().replace(day=1)
        liste_mois = [premier_mois - relativedelta(months=x) for x in range(1, 25)]
        self.fields["mois"].choices = [("", "Mois en cours")] + [("%d-%02d" % (d.year, d.month), "%s %d" % (dict_mois[d.month], d.year)) for d in liste_mois]

        self.helper.layout = Layout(
            Commandes(annuler_url="{% url 'individus_toc' %}", enregistrer_label="<i class='fa fa-search margin-r-5'></i>Rechercher les quotients", ajouter=False),
            Field("familles"),
            Field("activites"),
            Field("presents"),
            Field("filtre_quotients"),
            Field("date"),
            Field("mois"),
            HTML(EXTRA_HTML),
        )

EXTRA_HTML = """
<script nonce='{% csp_nonce %}'>
    function On_change_familles() {
        $('#div_id_activites').hide();
        $('#div_id_presents').hide();
        if ($("#id_familles").val() == "SELECTION") {
            $('#div_id_activites').show();
            $('#div_id_presents').show();
        };
    }
    $(document).ready(function() {
        $('#id_familles').change(On_change_familles);
        On_change_familles.call($('#id_familles').get(0));
    });
</script>
"""


class Formulaire_parametres_enregistrer(FormulaireBase, forms.Form):
    date_debut = forms.DateField(label="Date de début", required=True, widget=DatePickerWidget(), help_text="Saisissez la date de début de validité.")
    date_fin = forms.DateField(label="Date de fin", required=True, widget=DatePickerWidget(), help_text="Saisissez la date de fin de validité.")
    type_cnaf = forms.ModelChoiceField(label="Type pour la CAF", queryset=TypeQuotient.objects.order_by("nom"), required=False, help_text="Type à attribuer aux quotients fournis par la CAF.")
    type_msa = forms.ModelChoiceField(label="Type pour la MSA", queryset=TypeQuotient.objects.order_by("nom"), required=False, help_text="Type à attribuer aux quotients fournis par la MSA. Les types se créent dans Paramétrage > Types de quotients.")
    cloturer = forms.BooleanField(label="Clôturer les quotients en cours", required=False, help_text="Si une famille a déjà un quotient de même type sur la période, sa date de fin est ramenée à la veille du nouveau quotient. Sinon, le nouveau quotient est refusé.")

    def __init__(self, *args, **kwargs):
        date_situation = kwargs.pop("date_situation", None)
        super(Formulaire_parametres_enregistrer, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = 'famille_quotients_enregistrer_form'
        self.helper.form_method = 'post'
        self.helper.form_class = 'form-horizontal'
        self.helper.label_class = 'col-md-3'
        self.helper.field_class = 'col-md-9'

        # Propose une période de validité qui couvre la date de situation
        self.fields["date_debut"].initial, self.fields["date_fin"].initial = utils_quotients.Get_periode_defaut(date_situation)

        # Types de quotients
        self.fields["type_cnaf"].initial = utils_quotients.Get_type_quotient_defaut("CNAF")
        self.fields["type_msa"].initial = utils_quotients.Get_type_quotient_defaut("MSA")

        # Affichage
        self.helper.layout = Layout(
            Div(
                Field("date_debut"),
                Field("date_fin"),
                HTML("<div id='alerte_periode' class='alert alert-warning' style='display: none;'></div>"),
                Field("type_cnaf"),
                Field("type_msa"),
                Field("cloturer"),
            ),
        )

    def clean(self):
        if not self.cleaned_data.get("date_debut") or not self.cleaned_data.get("date_fin"):
            return self.cleaned_data
        if self.cleaned_data["date_debut"] > self.cleaned_data["date_fin"]:
            self.add_error('date_fin', "La date de fin doit être supérieure à la date de début")
            return
        return self.cleaned_data
