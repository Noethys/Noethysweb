# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json
from django import forms
from django.forms import ModelForm
from django.conf import settings
from django.utils.safestring import mark_safe
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Fieldset, HTML
from crispy_forms.bootstrap import Field
from core.forms.base import FormulaireBase
from core.utils.utils_commandes import Commandes
from core.utils import utils_accueil
from core.models import ModeleTableauBord


class Formulaire(FormulaireBase, ModelForm):
    configuration = forms.CharField(label="Disposition", widget=forms.HiddenInput(), required=False)

    class Meta:
        model = ModeleTableauBord
        fields = ["nom", "structure", "configuration"]

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = "modeles_tableau_bord_form"
        self.helper.form_method = "post"

        self.helper.form_class = "form-horizontal"
        self.helper.label_class = "col-md-2"
        self.helper.field_class = "col-md-10"

        # Données de l'éditeur de disposition
        configuration = self.instance.Get_configuration() if self.instance.pk else settings.CONFIG_ACCUEIL_DEFAUT
        self.editeur = {
            "colonnes_disponibles": utils_accueil.COLONNES_DISPONIBLES,
            "items_disponibles": utils_accueil.Get_widgets_disponibles(),
            "config_defaut": mark_safe(json.dumps(settings.CONFIG_ACCUEIL_DEFAUT)),
            "config_actuelle": mark_safe(json.dumps(configuration)),
        }

        # Affichage
        self.helper.layout = Layout(
            Commandes(annuler_url="{{ view.get_success_url }}"),
            Fieldset("Généralités",
                Field("nom"),
                Field("structure"),
            ),
            Fieldset("Disposition",
                Field("configuration"),
                HTML(EDITEUR),
            ),
        )

    def clean_configuration(self):
        configuration = utils_accueil.Valider_configuration(self.cleaned_data.get("configuration") or "[]")
        if configuration is None:
            raise forms.ValidationError("La disposition n'est pas valide")
        return json.dumps(configuration)


EDITEUR = """
{% with editeur=form.editeur %}
    {% include 'core/accueil/editeur_disposition.html' with editeur_form_id='modeles_tableau_bord_form' editeur_champ_resultat='id_configuration' items_disponibles=editeur.items_disponibles colonnes_disponibles=editeur.colonnes_disponibles config_defaut=editeur.config_defaut config_actuelle=editeur.config_actuelle %}
{% endwith %}
"""
