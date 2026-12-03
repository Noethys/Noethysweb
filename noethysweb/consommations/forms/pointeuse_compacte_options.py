# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django import forms
from crispy_forms.bootstrap import Field
from consommations.forms.grille_options import Formulaire as FormulaireOptions


class Formulaire(FormulaireOptions):
    """ Options de la pointeuse compacte : options de la grille + mode de pointage des unités horaires à début fixe """
    pointage_horaires = forms.ChoiceField(label="Pointage des unités horaires à début fixe",
        choices=[("arrivee_depart", "À l'arrivée, puis au départ"), ("depart", "Au départ uniquement")], initial="arrivee_depart", required=False,
        help_text="Concerne les unités horaires dont l'heure de début est fixe (ex : accueil du soir). "
                  "« Au départ uniquement » : le pointage enregistre directement l'heure actuelle comme heure de fin.")

    afficher_photos = forms.ChoiceField(label="Afficher les photos des individus", choices=[("oui", "Oui"), ("non", "Non")], initial="oui", required=False,
        help_text="Remplace les initiales par la photo de l'individu, lorsqu'elle existe.")

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        # Photos : juste après "Afficher présents dans totaux"
        noms_champs = [getattr(champ, "fields", [None])[0] for champ in self.helper.layout.fields]
        position = noms_champs.index("afficher_presents_totaux") + 1 if "afficher_presents_totaux" in noms_champs else len(noms_champs)
        self.helper.layout.fields.insert(position, Field("afficher_photos"))
        self.helper.layout.append(Field("pointage_horaires"))
