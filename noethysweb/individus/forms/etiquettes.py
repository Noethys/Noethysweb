# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import copy, json
from django import forms
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, HTML
from crispy_forms.bootstrap import Field
from core.forms.select2 import Select2Widget
from core.models import ModeleDocument
from core.utils import utils_parametres
from core.forms.base import FormulaireBase


# Gabarits de planches proposés. Les valeurs sont en mm.
# Pour les planches du commerce, "etiquette" donne la taille réelle d'une étiquette : elle sert de pas à la grille
# (les modèles de documents ayant des dimensions entières, ils ne peuvent pas reproduire 63,5 x 38,1 mm par exemple).
def _generique(label, largeur, hauteur, gouttiere):
    """ Format générique : marges extérieures de 10 mm, gouttière entre les étiquettes """
    return {"label": label, "largeur": largeur, "hauteur": hauteur, "marge_haut": 10, "marge_bas": 10, "marge_gauche": 10, "marge_droite": 10,
            "espace_vertical": gouttiere, "espace_horizontal": gouttiere}

def _commerce(label, colonnes, lignes, etiquette, marge_gauche, marge_haut, pas_horizontal, pas_vertical):
    """ Planche A4 portrait du commerce, d'après les gabarits du fabricant (marges et pas) """
    espace_horizontal = round(pas_horizontal - etiquette[0], 2)
    espace_vertical = round(pas_vertical - etiquette[1], 2)
    return {"label": label, "largeur": 210, "hauteur": 297, "etiquette": etiquette,
            "marge_gauche": marge_gauche, "marge_haut": marge_haut,
            "marge_droite": max(0, round(210 - marge_gauche - colonnes * etiquette[0] - (colonnes - 1) * espace_horizontal, 2)),
            "marge_bas": max(0, round(297 - marge_haut - lignes * etiquette[1] - (lignes - 1) * espace_vertical, 2)),
            "espace_horizontal": espace_horizontal, "espace_vertical": espace_vertical}

GABARITS_GROUPES = [
    ("Formats génériques (marges 10 mm)", {
        "adhesive": _generique("A4 portrait · sans gouttière", 210, 297, 0),
        "decoupe": _generique("A4 portrait · gouttières 5 mm", 210, 297, 5),
        "adhesive_paysage": _generique("A4 paysage · sans gouttière", 297, 210, 0),
        "decoupe_paysage": _generique("A4 paysage · gouttières 5 mm", 297, 210, 5),
        "a5_portrait_sans_gouttiere": _generique("A5 portrait · sans gouttière", 148, 210, 0),
        "a5_portrait": _generique("A5 portrait · gouttières 5 mm", 148, 210, 5),
        "a5_paysage_sans_gouttiere": _generique("A5 paysage · sans gouttière", 210, 148, 0),
        "a5_paysage": _generique("A5 paysage · gouttières 5 mm", 210, 148, 5),
    }),
    ("Planches du commerce (A4)", {
        "avery_l7651": _commerce("Avery L7651 · 65 étiq. 38,1 × 21,2 mm (5 × 13)", 5, 13, (38.1, 21.17), 4.67, 10.9, 40.64, 21.17),
        "avery_l7159": _commerce("Avery L7159 · 24 étiq. 63,5 × 33,9 mm (3 × 8)", 3, 8, (64, 33.86), 6.46, 13.06, 66.54, 33.86),
        "avery_3475": _commerce("Avery 3475 / Herma 4360 · 24 étiq. 70 × 36 mm (3 × 8)", 3, 8, (70, 36), 0, 4.5, 70, 36),
        "avery_3474": _commerce("Avery 3474 · 24 étiq. 70 × 37 mm (3 × 8)", 3, 8, (70, 37.12), 0, 0, 70, 37.12),
        "avery_l7160": _commerce("Avery L7160 · 21 étiq. 63,5 × 38,1 mm (3 × 7)", 3, 7, (63.5, 38.1), 7.2, 15.15, 66.04, 38.1),
        "avery_l7161": _commerce("Avery L7161 · 18 étiq. 63,5 × 46,6 mm (3 × 6)", 3, 6, (63.5, 46.56), 7.21, 8.82, 66.04, 46.56),
        "avery_l7163": _commerce("Avery L7163 · 14 étiq. 99,1 × 38,1 mm (2 × 7)", 2, 7, (99.06, 38.1), 4.67, 15.15, 101.6, 38.1),
        "avery_l7173": _commerce("Avery L7173 · 10 étiq. 99,1 × 57 mm (2 × 5)", 2, 5, (99.06, 57), 4.67, 6, 101.6, 57),
        "avery_l7165": _commerce("Avery L7165 · 8 étiq. 99,1 × 67,7 mm (2 × 4)", 2, 4, (99.06, 67.73), 4.67, 13.04, 101.6, 67.73),
        "avery_3483": _commerce("Avery 3483 · 4 étiq. 105 × 148 mm (2 × 2)", 2, 2, (105, 148), 0, 0, 105, 148),
    }),
    ("Autre", {
        "perso": {"label": "Personnalisé"},
    }),
]
GABARITS = {code: valeurs for _, groupe in GABARITS_GROUPES for code, valeurs in groupe.items()}
CHAMPS_GABARIT = ["largeur", "hauteur", "marge_haut", "marge_bas", "marge_gauche", "marge_droite", "espace_vertical", "espace_horizontal"]


class Formulaire_categorie(forms.Form):
    categorie = forms.ChoiceField(label="Catégorie", choices=[("individu", "Individus"), ("famille", "Familles")], required=False)

    def __init__(self, *args, **kwargs):
        categorie = kwargs.pop("categorie", "individu")
        super(Formulaire_categorie, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = 'form_categorie'
        self.helper.form_method = 'post'
        self.helper.form_tag = False
        self.helper.form_show_labels = False
        self.fields["categorie"].initial = categorie
        self.helper.layout = Layout(Field('categorie'))


class Formulaire_parametres(FormulaireBase, forms.Form):
    modele = forms.ModelChoiceField(label="Modèle", widget=Select2Widget(), queryset=ModeleDocument.objects.all(), required=False)
    gabarit = forms.ChoiceField(label="Planche", choices=[(groupe, [(code, valeurs["label"]) for code, valeurs in gabarits.items()]) for groupe, gabarits in GABARITS_GROUPES], initial="decoupe", required=True)
    largeur = forms.FloatField(label="Largeur page", initial=210.0, min_value=1, required=True)
    hauteur = forms.FloatField(label="Hauteur page", initial=297.0, min_value=1, required=True)
    espace_vertical = forms.FloatField(label="Gouttière verticale", initial=5.0, min_value=0, required=True)
    espace_horizontal = forms.FloatField(label="Gouttière horizontale", initial=5.0, min_value=0, required=True)
    marge_haut = forms.FloatField(label="Marge haut", initial=10.0, min_value=0, required=True)
    marge_bas = forms.FloatField(label="Marge bas", initial=5.0, min_value=0, required=True)
    marge_gauche = forms.FloatField(label="Marge gauche", initial=10.0, min_value=0, required=True)
    marge_droite = forms.FloatField(label="Marge droite", initial=10.0, min_value=0, required=True)
    nbre_copies = forms.IntegerField(label="Copies", initial=1, min_value=1, max_value=100, required=True)
    centrer = forms.BooleanField(label="Centrer la grille sur la page", required=False, initial=True)
    contours = forms.BooleanField(label="Afficher les contours", required=False, initial=True)
    reperes = forms.BooleanField(label="Afficher les repères de découpe", required=False, initial=True)
    # Position de la première étiquette sur la planche (non mémorisée)
    position_depart = forms.IntegerField(initial=1, min_value=1, required=False, widget=forms.HiddenInput())

    def __init__(self, *args, **kwargs):
        categorie = kwargs.pop("categorie")
        super(Formulaire_parametres, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = 'form_parametres'
        self.helper.form_method = 'post'
        self.helper.form_tag = False

        # Importation des paramètres mémorisés
        parametres_defaut = {nom: field.initial for nom, field in self.fields.items() if nom not in ("modele", "position_depart")}
        parametres = utils_parametres.Get_categorie(categorie="gabarit_etiquettes", utilisateur=self.request.user, parametres=parametres_defaut)
        for nom, valeur in parametres.items():
            if nom in self.fields:
                self.fields[nom].initial = valeur

        self.fields['modele'].queryset = ModeleDocument.objects.filter(categorie=categorie).order_by("nom")
        self.fields['modele'].label_from_instance = lambda modele: "%s — %s × %s mm" % (modele.nom, modele.largeur, modele.hauteur)

        # Classes CSS des champs numériques
        for nom in CHAMPS_GABARIT:
            self.fields[nom].widget.attrs.update({"class": "form-control form-control-sm champ_gabarit", "data-champ": nom, "step": "0.01"})
        self.fields["gabarit"].widget.attrs.update({"class": "form-control"})
        for nom in ("centrer", "contours", "reperes"):
            self.fields[nom].widget.attrs.update({"class": "custom-control-input"})
        self.fields["nbre_copies"].widget.attrs.update({"class": "form-control text-center", "style": "max-width: 56px"})

    def Get_dimensions_modeles(self):
        """ Dimensions des modèles pour l'aperçu de la planche """
        return json.dumps({modele.pk: [modele.largeur, modele.hauteur] for modele in self.fields['modele'].queryset})

    def Get_gabarits(self):
        return json.dumps({code: {k: v for k, v in valeurs.items() if k != "label"} for code, valeurs in GABARITS.items()})

    def clean(self):
        # Applique les valeurs du gabarit choisi (sauf personnalisé)
        gabarit = GABARITS.get(self.cleaned_data.get("gabarit"), {})
        for nom in CHAMPS_GABARIT:
            if nom in gabarit:
                self.cleaned_data[nom] = gabarit[nom]

        # Mémorisation des paramètres
        parametres = copy.copy(self.cleaned_data)
        for nom in ("modele", "position_depart"):
            parametres.pop(nom, None)

        # Planche du commerce : la grille suit la taille réelle des étiquettes
        self.cleaned_data["etiquette"] = gabarit.get("etiquette")
        utils_parametres.Set_categorie(categorie="gabarit_etiquettes", utilisateur=self.request.user, parametres=parametres)
        return self.cleaned_data
