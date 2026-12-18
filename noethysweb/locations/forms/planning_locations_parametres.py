# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django import forms
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, HTML, Fieldset
from crispy_forms.bootstrap import Field
from core.forms.base import FormulaireBase
from core.utils.utils_commandes import Commandes
from locations.utils import utils_planning_locations


class Formulaire(FormulaireBase, forms.Form):
    vue = forms.ChoiceField(label="Vue favorite", choices=utils_planning_locations.VUES, required=True, help_text="Période affichée à l'ouverture du planning.")
    presentation = forms.ChoiceField(label="Présentation", choices=utils_planning_locations.PRESENTATIONS, required=True, help_text="Sur smartphone, le planning s'ouvre toujours en liste.")
    heure_min = forms.TypedChoiceField(label="Heure minimale affichée", coerce=int, choices=[(x, "%02d:00" % x) for x in range(0, 24)], required=True, help_text="La plage horaire s'élargit automatiquement si une location commence plus tôt ou se termine plus tard.")
    heure_max = forms.TypedChoiceField(label="Heure maximale affichée", coerce=int, choices=[(x, "%02d:00" % x) for x in range(1, 25)], required=True)
    observations = forms.BooleanField(label="Afficher les observations de la location", required=False)

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = 'form_planning_locations_parametres'
        self.helper.form_method = 'post'

        # Affichage
        self.helper.layout = Layout(
            Commandes(enregistrer=False, ajouter=False, annuler=False, aide=False,
                autres_commandes=[
                    HTML("""<button type="submit" name="enregistrer" title="Enregistrer" class="btn btn-primary"><i class="fa fa-check margin-r-5"></i>Enregistrer</button> """),
                    HTML("""<a class="btn btn-danger" title="Annuler" onclick="$('#modal_parametres').modal('hide');"><i class="fa fa-ban margin-r-5"></i>Annuler</a> """),
                ],
            ),
            Fieldset("Affichage par défaut",
                Field("vue"),
                Field("presentation"),
            ),
            Fieldset("Vues Jour et Semaine",
                Field("heure_min"),
                Field("heure_max"),
            ),
            Fieldset("Barres de location",
                Field("observations"),
            ),
        )

    def clean(self):
        if self.cleaned_data.get("heure_min", 0) >= self.cleaned_data.get("heure_max", 24):
            self.add_error("heure_max", "L'heure maximale affichée doit être supérieure à l'heure minimale")
        return self.cleaned_data
