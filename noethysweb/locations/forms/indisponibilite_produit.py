# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django import forms
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Hidden, HTML, Fieldset
from crispy_forms.bootstrap import Field
from core.forms.base import FormulaireBase
from core.models import IndisponibiliteProduit, Produit
from core.utils.utils_commandes import Commandes
from fiche_famille.forms.famille_locations import Widget_date_heure


class Formulaire(FormulaireBase, forms.ModelForm):
    """ Indisponibilité d'un ou plusieurs produits (travaux, ménage, réparation...) """
    liste_produits = forms.MultipleChoiceField(label="Produits", choices=[], widget=forms.SelectMultiple(attrs={"data-placeholder": "Ajouter un produit ou une catégorie...", "style": "width: 100%;"}))
    choix_quantite = [("TOUT", "Tout le stock"), ("PARTIE", "Une partie")]
    type_quantite = forms.ChoiceField(label="Quantité", choices=choix_quantite, initial="TOUT", required=False, widget=forms.HiddenInput())
    quantite = forms.IntegerField(label="Quantité", min_value=1, required=False, widget=forms.NumberInput(attrs={"class": "form-control", "min": 1, "aria-label": "Quantité indisponible"}))
    motif = forms.CharField(label="Motif", max_length=200, widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "off"}))
    choix_periode = [("UNIQUE", "Une période"), ("ILLIMITEE", "Sans date de fin")]
    type_periode = forms.ChoiceField(label="Période", choices=choix_periode, initial="UNIQUE", required=False, widget=forms.HiddenInput())
    # Noms différents de ceux du formulaire des locations, qui peut être présent dans la même page
    indispo_debut = forms.SplitDateTimeField(label="Début", widget=Widget_date_heure(label="début"))
    indispo_fin = forms.SplitDateTimeField(label="Fin", required=False, widget=Widget_date_heure(label="fin"))
    motifs = ["Travaux", "Ménage", "Réparation", "Fermeture"]

    class Meta:
        model = IndisponibiliteProduit
        fields = ["motif", "quantite", "observations"]
        widgets = {"observations": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.fields["observations"].widget.attrs["id"] = "id_indispo_observations"
        self.fields["quantite"].widget.attrs["id"] = "id_indispo_quantite"

        # Chaque catégorie propose tous ses produits en une fois
        self.categories = {}
        for produit in Produit.objects.select_related("categorie").order_by("categorie__nom", "nom"):
            self.categories.setdefault((produit.categorie_id, produit.categorie.nom), []).append(produit)
        self.fields["liste_produits"].choices = [(nom, ([("c%d" % idcategorie, "%s : toute la catégorie" % nom)] if len(produits) > 1 else []) + [("p%d" % produit.pk, produit.nom) for produit in produits]) for (idcategorie, nom), produits in self.categories.items()]

        if self.instance.pk:
            self.fields["liste_produits"].initial = ["p%d" % pk for pk in self.instance.produits.values_list("pk", flat=True)]
            self.fields["type_quantite"].initial = "TOUT" if self.instance.quantite is None else "PARTIE"
            self.fields["type_periode"].initial = "UNIQUE" if self.instance.date_fin else "ILLIMITEE"
            self.fields["indispo_debut"].initial, self.fields["indispo_fin"].initial = self.instance.date_debut, self.instance.date_fin

        self.helper = FormHelper()
        self.helper.form_id = "lo_form_action"
        self.helper.form_method = "post"
        self.helper.form_class = "form-horizontal lf-form"
        self.helper.label_class = "col-md-2"
        self.helper.field_class = "col-md-10"
        commandes = [HTML("""<button type="submit" class="btn btn-primary"><i class="fa fa-check margin-r-5" aria-hidden="true"></i>Enregistrer</button> """)]
        if self.instance.pk:
            commandes.append(HTML("""<button type="button" class="btn btn-warning" id="lf_supprimer_indispo" data-id="%d"><i class="fa fa-trash margin-r-5" aria-hidden="true"></i>Supprimer</button> """ % self.instance.pk))
        commandes.append(HTML("""<a class="btn btn-danger" href="#" data-bs-dismiss="modal"><i class="fa fa-ban margin-r-5" aria-hidden="true"></i>Annuler</a>"""))
        self.helper.layout = Layout(
            Commandes(enregistrer=False, ajouter=False, annuler=False, aide=False, autres_commandes=commandes),
            Hidden("idindisponibilite", value=self.instance.pk or ""),
            Fieldset("Produits concernés", HTML("{% include 'locations/indisponibilite_produits.html' %}")),
            Fieldset("Période", HTML("{% include 'locations/indisponibilite_periode.html' %}")),
            Fieldset("Informations complémentaires", Field("observations")),
        )

    def clean_liste_produits(self):
        """ Remplace les catégories par leurs produits """
        choix, produits = self.cleaned_data["liste_produits"], []
        for (idcategorie, nom), liste in self.categories.items():
            produits.extend([produit for produit in liste if "c%d" % idcategorie in choix or "p%d" % produit.pk in choix])
        return produits

    def clean(self):
        donnees = self.cleaned_data
        produits = donnees.get("liste_produits") or []
        if donnees.get("type_quantite") != "PARTIE" or len(produits) != 1 or produits[0].quantite < 2:
            # La quantité partielle n'a de sens que pour un seul produit en plusieurs exemplaires
            self._errors.pop("quantite", None)
            donnees["quantite"] = None
        elif not donnees.get("quantite"):
            if not self.has_error("quantite"):
                self.add_error("quantite", "Vous devez saisir la quantité indisponible")
        elif donnees["quantite"] > produits[0].quantite:
            self.add_error("quantite", "La quantité indisponible dépasse le stock (%d)" % produits[0].quantite)
        if donnees.get("type_periode") == "ILLIMITEE":
            self._errors.pop("indispo_fin", None)
            donnees["indispo_fin"] = None
        elif not donnees.get("indispo_fin") and not self.has_error("indispo_fin"):
            self.add_error("indispo_fin", "Vous devez saisir la date et l'heure de fin, ou choisir 'Sans date de fin'")
        if donnees.get("indispo_debut") and donnees.get("indispo_fin") and donnees["indispo_fin"] <= donnees["indispo_debut"]:
            self.add_error("indispo_fin", "La fin doit être postérieure au début")
        return donnees

    def save(self):
        self.instance.date_debut, self.instance.date_fin = self.cleaned_data["indispo_debut"], self.cleaned_data["indispo_fin"]
        instance = super(Formulaire, self).save()
        instance.produits.set(self.cleaned_data["liste_produits"])
        return instance
