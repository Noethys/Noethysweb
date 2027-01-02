# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django import forms
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, HTML
from crispy_forms.bootstrap import Field
from core.forms.base import FormulaireBase
from core.widgets import DatePickerWidget


class Formulaire(FormulaireBase, forms.Form):
    date = forms.CharField(label="Date", required=True, widget=DatePickerWidget(attrs={'multidate': True, 'affichage_inline': True}))
    multidate = forms.BooleanField(label="Activer la sélection multiple", required=False, initial=False)

    def __init__(self, *args, **kwargs):
        dates = kwargs.pop("dates", [])
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = 'form_date'
        self.helper.form_method = 'post'

        # Pour permettre la récupération de forms multiples
        self.helper.form_tag = False

        # Valeurs initiales
        self.fields['date'].label = False
        self.fields["date"].initial = ";".join([str(date) for date in dates])

        # Affichage
        self.helper.layout = Layout(
            Field('date'),
            Field('multidate'),
            HTML(EXTRA_HTML),
        )


EXTRA_HTML = """
<script nonce='{% csp_nonce %}'>

    // Activation du multidates
    function On_change_multidate() {
        multidate_id_date = $(this).prop("checked");
        $(".datepicker_id_date").datepicker('destroy');
        init_datepicker_id_date();
    }
    $(document).ready(function() {
        $('#id_multidate').on('change', On_change_multidate);
        On_change_multidate.call($('#id_multidate').get(0));
    });

</script>
"""