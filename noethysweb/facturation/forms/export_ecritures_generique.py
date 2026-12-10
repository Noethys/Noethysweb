# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json
from django import forms
from django.db.models import Q
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, HTML, Fieldset
from crispy_forms.bootstrap import Field
from core.utils.utils_commandes import Commandes
from core.widgets import DateRangePickerWidget, Profil_configuration
from core.forms.base import FormulaireBase
from core.models import Parametre
from facturation.widgets import ColonnesExportComptaWidget
from facturation.utils import utils_export_generique as moteur

CATEGORIE_PROFIL = "export_ecritures_generique"

CHOIX_OUI_NON = [(True, "Oui"), (False, "Non")]


def Booleen(valeur):
    return valeur in (True, "True", "true", "1", "on")


class Formulaire(FormulaireBase, forms.Form):
    profil = forms.ModelChoiceField(label="Profil de configuration", queryset=Parametre.objects.none(), required=False,
                                    widget=Profil_configuration({"categorie": CATEGORIE_PROFIL, "module": "facturation.views.export_ecritures_generique"}))
    periode = forms.CharField(label="Période", required=True, widget=DateRangePickerWidget(attrs={"afficher_check": False}))

    # Contenu
    inclure_factures = forms.TypedChoiceField(label="Factures", choices=CHOIX_OUI_NON, coerce=Booleen, initial=True, required=False,
                                              help_text="Factures dont la date d'édition est dans la période (hors factures annulées).")
    inclure_avoirs = forms.TypedChoiceField(label="Avoirs", choices=CHOIX_OUI_NON, coerce=Booleen, initial=False, required=False,
                                            help_text="Factures dont le total est négatif. Elles sont exportées en sens inverse (client au crédit, produits au débit).")
    inclure_reglements = forms.TypedChoiceField(label="Règlements", choices=CHOIX_OUI_NON, coerce=Booleen, initial=True, required=False,
                                                help_text="Règlements dont la date de dépôt est dans la période.")
    detail_ventes = forms.ChoiceField(label="Lignes de produits", choices=[("prestation", "Une ligne par prestation"), ("compte", "Une ligne par compte et code analytique")], initial="prestation")
    contrepartie_banque = forms.ChoiceField(label="Contrepartie banque", choices=[("depot", "Une ligne par dépôt"), ("reglement", "Une ligne par règlement")], initial="depot")

    # Comptes et journaux
    journal_ventes = forms.CharField(label="Journal des ventes", max_length=20, initial="VT")
    journal_banque = forms.CharField(label="Journal banque par défaut", max_length=20, initial="BQ", help_text="Utilisé pour les modes de règlements sans code journal.")
    compte_clients = forms.CharField(label="Compte clients", max_length=50, initial="41100000")
    compte_tiers = forms.ChoiceField(label="Compte tiers", choices=[("code_famille", "Code comptable de la famille (sinon FAM000001)"), ("fam_auto", "Toujours FAM000001"), ("aucun", "Aucun")], initial="code_famille")
    compte_produits_defaut = forms.CharField(label="Compte produits par défaut", max_length=50, required=False,
                                             help_text="Utilisé pour les prestations sans code comptable (prestation, type d'adhésion ou activité).")
    compte_banque_defaut = forms.CharField(label="Compte banque par défaut", max_length=50, required=False,
                                           help_text="Utilisé pour les dépôts sans code comptable.")
    libelle_facture = forms.CharField(label="Libellé des factures", max_length=200, initial="Facture {piece}")
    libelle_reglement = forms.CharField(label="Libellé des règlements", max_length=200, initial="Règlement {famille_nom}")
    libelle_depot = forms.CharField(label="Libellé des dépôts", max_length=200, initial="{reference}")

    # Format du fichier
    type_fichier = forms.ChoiceField(label="Type de fichier", choices=[("csv", "Texte délimité (CSV, TXT)"), ("fixe", "Texte à largeur fixe"), ("xlsx", "Tableur Excel")], initial="csv")
    separateur = forms.ChoiceField(label="Séparateur", choices=[("pointvirgule", "Point-virgule ;"), ("virgule", "Virgule ,"), ("tabulation", "Tabulation"), ("barre", "Barre verticale |")], initial="pointvirgule")
    qualificateur = forms.ChoiceField(label="Guillemets", choices=[("auto", "Si nécessaire"), ("toujours", "Toujours"), ("aucun", "Jamais")], initial="auto")
    encodage = forms.ChoiceField(label="Encodage", choices=[("utf-8", "UTF-8"), ("utf-8-sig", "UTF-8 avec BOM"), ("cp1252", "Windows-1252 (ANSI)"), ("iso-8859-15", "ISO-8859-15"), ("ascii", "ASCII sans accents")], initial="utf-8")
    fin_ligne = forms.ChoiceField(label="Fin de ligne", choices=[("crlf", "Windows (CRLF)"), ("lf", "Unix (LF)")], initial="crlf")
    entete = forms.TypedChoiceField(label="Ligne de titres", choices=CHOIX_OUI_NON, coerce=Booleen, initial=True, required=False)
    extension = forms.CharField(label="Extension du fichier", max_length=10, initial="csv")
    format_date = forms.ChoiceField(label="Format des dates", choices=moteur.CHOIX_FORMATS_DATES, initial="%d/%m/%Y")
    mode_montants = forms.ChoiceField(label="Montants", choices=[("debit_credit", "Colonnes débit et crédit"), ("montant_sens", "Montant positif et sens"), ("montant_signe", "Montant signé (+ débit, - crédit)")], initial="debit_credit",
                                      help_text="Choisissez ensuite les colonnes Débit et Crédit, ou Montant et Sens.")
    separateur_decimal = forms.ChoiceField(label="Séparateur décimal", choices=[(",", "Virgule"), (".", "Point")], initial=",")
    montants_zero = forms.ChoiceField(label="Montant nul", choices=[("zero", "0,00"), ("vide", "Case vide")], initial="zero", help_text="Contenu de la colonne débit ou crédit inutilisée.")
    lettre_debit = forms.CharField(label="Code du sens débit", max_length=5, initial="D")
    lettre_credit = forms.CharField(label="Code du sens crédit", max_length=5, initial="C")

    # Colonnes
    colonnes = forms.CharField(label="Colonnes", required=True, widget=ColonnesExportComptaWidget())

    def __init__(self, *args, **kwargs):
        super(Formulaire, self).__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_id = "form_parametres"
        self.helper.form_method = "post"
        self.helper.form_class = "form-horizontal"
        self.helper.label_class = "col-md-3"
        self.helper.field_class = "col-md-9"

        # Profils accessibles
        conditions = Q(categorie=CATEGORIE_PROFIL) & (Q(utilisateur=self.request.user) | Q(utilisateur__isnull=True))
        conditions &= (Q(structure__in=self.request.user.structures.all()) | Q(structure__isnull=True))
        self.fields["profil"].queryset = Parametre.objects.filter(conditions).order_by("nom")
        self.fields["profil"].widget.request = self.request
        self.fields["profil"].label = False

        # Colonnes par défaut : préréglage EBP
        self.fields["colonnes"].initial = json.dumps(moteur.Get_preset("ebp")["colonnes"])
        self.fields["colonnes"].label = False

        self.helper.layout = Layout(
            Commandes(annuler_url="{% url 'facturation_toc' %}", enregistrer=False, ajouter=False,
                      commandes_principales=[HTML(
                          """<a type='button' class="btn btn-primary margin-r-5" onclick="exporter()" title="Générer le fichier"><i class='fa fa-bolt margin-r-5'></i>Exporter</a>"""),
                      ],
                      autres_commandes=[HTML(
                          """<a type='button' class="btn btn-default margin-r-5" onclick="actualiser_apercu()" title="Afficher les premières lignes et contrôler les écritures"><i class='fa fa-eye margin-r-5'></i>Aperçu</a>"""),
                      ]),
            # Champs sans libellé : ils occupent toute la largeur (voir la classe champ_pleine_largeur dans le template)
            Field("profil", wrapper_class="champ_pleine_largeur"),
            Fieldset("Période",
                Field("periode"),
            ),
            Fieldset("Contenu",
                Field("inclure_factures"),
                Field("inclure_avoirs"),
                Field("inclure_reglements"),
                Field("detail_ventes"),
                Field("contrepartie_banque"),
            ),
            Fieldset("Comptes et journaux",
                Field("journal_ventes"),
                Field("journal_banque"),
                Field("compte_clients"),
                Field("compte_tiers"),
                Field("compte_produits_defaut"),
                Field("compte_banque_defaut"),
                Field("libelle_facture"),
                Field("libelle_reglement"),
                Field("libelle_depot"),
                HTML("""<div class="form-group row"><div class="offset-md-3 col-md-9 small text-muted mt-n2">
                        Variables utilisables dans les libellés : %s</div></div>""" % ", ".join("{%s}" % variable for variable in ("piece", "reference", "famille_nom", "date", "mode_reglement"))),
            ),
            Fieldset("Format du fichier",
                HTML("""<div class="form-group row"><label class="col-form-label col-md-3" for="preset_export">Partir d'un préréglage</label>
                        <div class="col-md-9"><div class="input-group">
                        <select class="form-control" id="preset_export" aria-describedby="aide_preset_export"></select>
                        <div class="input-group-append"><button type="button" class="btn btn-default" onclick="appliquer_preset()"><i class="fa fa-magic margin-r-5"></i>Appliquer</button></div>
                        </div><small id="aide_preset_export" class="form-text text-muted">Remplace le format et les colonnes. Les comptes et journaux ne sont pas modifiés.</small></div></div>"""),
                Field("type_fichier"),
                Field("separateur"),
                Field("qualificateur"),
                Field("encodage"),
                Field("fin_ligne"),
                Field("entete"),
                Field("extension"),
                Field("format_date"),
                Field("mode_montants"),
                Field("separateur_decimal"),
                Field("montants_zero"),
                Field("lettre_debit"),
                Field("lettre_credit"),
            ),
            Fieldset("Colonnes",
                Field("colonnes", wrapper_class="champ_pleine_largeur"),
            ),
        )

    def clean_colonnes(self):
        try:
            return moteur.Normaliser_colonnes(json.loads(self.cleaned_data["colonnes"] or "[]"))
        except ValueError as err:
            raise forms.ValidationError(str(err))

    def clean(self):
        cleaned_data = super(Formulaire, self).clean()
        if not any(cleaned_data.get(champ) for champ in ("inclure_factures", "inclure_avoirs", "inclure_reglements")):
            self.add_error("inclure_factures", "Choisissez au moins un type de pièces à exporter")
        return cleaned_data
