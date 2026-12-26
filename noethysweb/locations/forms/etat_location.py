# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django import forms
from django.db.models import Sum
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Hidden, HTML
from core.forms.base import FormulaireBase
from core.models import Prestation
from core.utils.utils_commandes import Commandes
from locations.utils import utils_etats_locations, utils_locations
from locations.utils.utils_saisie_location import Format_montant, Formate_tarifs, Texte_occupation

TITRES = {"confirmer": "Confirmer une option", "annuler": "Annuler une location", "retablir": "Rétablir une location"}
BOUTONS = {"confirmer": "Confirmer la location", "annuler": "Annuler la location", "retablir": "Rétablir la location"}


class Formulaire(FormulaireBase, forms.Form):
    """ Confirmer une option, annuler ou rétablir une location. Utilisé par le planning et par la fiche famille. """
    portee = forms.ChoiceField(label="Appliquer à", choices=[("OCCURENCE", "Cette location"), ("SUIVANTES", "Cette location et les suivantes"), ("SERIE", "Toute la série")], initial="OCCURENCE", required=False, widget=forms.HiddenInput())
    motif = forms.CharField(label="Motif", max_length=300, required=False)
    prestation = forms.ChoiceField(label="Prestation", choices=[("SUPPRIMER", "Supprimer"), ("CONSERVER", "Conserver")], initial="SUPPRIMER", required=False, widget=forms.HiddenInput())
    tarif = forms.ChoiceField(label="Prestation", choices=[], required=False)

    def __init__(self, *args, **kwargs):
        self.location, self.action, annuler_url = kwargs.pop("location"), kwargs.pop("action"), kwargs.pop("annuler_url", None)
        super(Formulaire, self).__init__(*args, **kwargs)
        self.option = self.location.etat == "OPTION"
        self.titre = "Annuler une option" if self.action == "annuler" and self.option else TITRES[self.action]
        self.texte = Texte_occupation(utils_locations.Occupation(location=self.location))

        # Série : nombre de locations et montant des prestations selon le choix
        self.portees = []
        for code, label in self.fields["portee"].choices:
            locations = list(utils_etats_locations.Get_concernees(self.location, self.action, code))
            prestations = Prestation.objects.filter(location__in=locations)
            self.portees.append({"code": code, "label": label, "nbre": len(locations), "facturees": prestations.filter(facture__isnull=False).exists(),
                                 "prestations": prestations.filter(facture__isnull=True).exists(), "montant": Format_montant(prestations.filter(facture__isnull=True).aggregate(total=Sum("montant"))["total"] or 0)})
        if self.portees[-1]["nbre"] < 2:
            del self.fields["portee"]
            self.portees = self.portees[:1]
        self.choix_prestation = any([portee["prestations"] for portee in self.portees])

        if self.action == "annuler":
            del self.fields["tarif"]
            self.fields["motif"].widget.attrs.update({"class": "form-control", "autocomplete": "off"})
        else:
            del self.fields["motif"], self.fields["prestation"]
            self.prestation_existante = Prestation.objects.filter(location=self.location).exists()
            if self.prestation_existante:
                del self.fields["tarif"]
            else:
                tarifs = Formate_tarifs(utils_locations.Get_tarifs_produit(self.location.produit, self.location.date_debut.date(), self.location.quantite))
                self.fields["tarif"].choices = [("", "Sans prestation")] + [(str(tarif["id"]), tarif["texte"]) for tarif in tarifs]
                self.fields["tarif"].initial = str(tarifs[0]["id"]) if len(tarifs) == 1 else ""
                self.fields["tarif"].widget.attrs["class"] = "form-control"
                self.nbre_tarifs = len(tarifs)

        self.helper = FormHelper()
        self.helper.form_id = "lo_form_action"
        self.helper.form_class = "form-horizontal lf-form"
        self.helper.form_method = "post"
        self.bouton = "Annuler l'option" if self.action == "annuler" and self.option else BOUTONS[self.action]
        fermer = """href="%s\"""" % annuler_url if annuler_url else """href="#" data-bs-dismiss="modal\""""
        self.helper.layout = Layout(
            Commandes(enregistrer=False, ajouter=False, annuler=False, aide=False, autres_commandes=[
                HTML("""<button type="submit" class="btn btn-%s"><i class="fa fa-%s margin-r-5" aria-hidden="true"></i><span id="lf_bouton_etat">%s</span></button> """ % ("warning" if self.action == "annuler" else "primary", "ban" if self.action == "annuler" else "check", self.bouton)),
                HTML("""<a class="btn btn-danger" %s><i class="fa fa-times margin-r-5" aria-hidden="true"></i>Fermer</a>""" % fermer),
            ]),
            Hidden("idlocation", value=self.location.pk),
            Hidden("action", value=self.action),
            HTML("{% include 'locations/etat_location.html' %}"),
        )
