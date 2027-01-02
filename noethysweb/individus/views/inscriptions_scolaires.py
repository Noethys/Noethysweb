# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, logging
logger = logging.getLogger(__name__)
from django import forms
from django.urls import reverse_lazy, reverse
from django.db.models import Q
from django.http import JsonResponse
from django.utils.safestring import mark_safe
from django.utils.html import escape
from django.views.decorators.http import require_POST
from django.views.generic import TemplateView
from core.views import crud
from core.models import Classe, Scolarite, Ecole, Activite
from core.widgets import DatePickerWidget
from core.utils import utils_parametres, utils_dates
from core.views.mydatatableview import MyDatatable, columns, helpers
from fiche_individu.forms.individu_scolarite import Formulaire as Formulaire_scolarite
from individus.utils import utils_inscriptions_scolaires as moteur
from individus.utils import utils_impression_inscriptions_scolaires as impressions

CATEGORIE_PARAMETRES = "inscriptions_scolaires"
ERREUR_PERMISSION = "Vous n'avez pas la permission d'accéder à cette fonctionnalité"


# ---------------------------------------- AJAX ----------------------------------------

def Ajax(fonction):
    """ Vérifie la permission, lit les paramètres JSON et transforme les erreurs du moteur en réponse JSON """
    @require_POST
    def _fonction(request, *args, **kwargs):
        if not request.user.has_perm(moteur.PERMISSION):
            return JsonResponse({"erreur": ERREUR_PERMISSION}, status=403)
        try:
            parametres = json.loads(request.POST.get("parametres") or "{}")
            if not isinstance(parametres, dict):
                raise ValueError
        except ValueError:
            return JsonResponse({"erreur": "Les paramètres ne sont pas valides"}, status=400)
        try:
            return JsonResponse(fonction(request, parametres))
        except moteur.Erreur as err:
            return JsonResponse({"erreur": str(err)}, status=400)
    return _fonction


@Ajax
def Get_periodes(request, p):
    idecole = moteur.Get_entier(p.get("idecole"))
    if idecole:
        utils_parametres.Set(nom="ecole", categorie=CATEGORIE_PARAMETRES, utilisateur=request.user, valeur=idecole)
    return moteur.Get_periodes(idecole)


@Ajax
def Get_classes(request, p):
    return moteur.Get_classes(p.get("idecole"), p.get("periode"))


@Ajax
def Rechercher_eleves(request, p):
    return moteur.Rechercher_eleves(moteur.Get_classe(p.get("idclasse")), p.get("texte"))


@Ajax
def Ajouter_eleves(request, p):
    return moteur.Ajouter_eleves(moteur.Get_classe(p.get("idclasse")), p.get("lignes"), request=request,
                                 detail_historique=" - ajout par lot" if len(p.get("lignes") or []) > 1 else "")


@Ajax
def Get_sans_classe(request, p):
    return moteur.Get_sans_classe(moteur.Get_classe(p.get("idclasse")), p.get("filtres") or {}, request=request)


@Ajax
def Get_eleves_classes(request, p):
    return moteur.Get_eleves_classes(moteur.Get_classe(p.get("idclasse")), p.get("classes"), p.get("mode"), p.get("idniveau"))


@Ajax
def Changer_classe(request, p):
    return moteur.Changer_classe(moteur.Get_classe(p.get("idclasse")), p.get("ids"), p.get("destination"), p.get("date"),
                                 conserver_niveau=bool(p.get("conserver_niveau")), request=request)


@Ajax
def Changer_niveau(request, p):
    return moteur.Changer_niveau(moteur.Get_classe(p.get("idclasse")), p.get("ids"), p.get("idniveau"), request=request)


@Ajax
def Cloturer(request, p):
    return moteur.Cloturer(moteur.Get_classe(p.get("idclasse")), p.get("ids"), p.get("date"), p.get("motif"), request=request)


@Ajax
def Exporter_compte_rendu(request, p):
    compte_rendu = p.get("compte_rendu") or {}
    lignes = [[ligne.get("nom", ""), ligne.get("niveau", ""), compte_rendu.get("titre_valides", "")] for ligne in compte_rendu.get("valides", [])]
    lignes += [[ligne.get("nom", ""), "", "Ignoré : %s" % ligne.get("motif", "")] for ligne in compte_rendu.get("ignores", [])]
    donnees = {"titre": "Compte rendu - %s" % str(compte_rendu.get("classe", ""))[:100],
               "colonnes": [{"label": "Elève", "largeur": 34}, {"label": "Niveau", "largeur": 10}, {"label": "Résultat", "largeur": 70}],
               "groupes": [{"titre": "Compte rendu - %s" % str(compte_rendu.get("classe", ""))[:100], "lignes": [[str(v)[:300] for v in l] for l in lignes]}]}
    return {"url": impressions.Exporter_liste_xlsx(donnees)}


@Ajax
def Liste_classe(request, p):
    classe = moteur.Get_classe(p.get("idclasse"))
    options = {cle: p.get(cle) for cle in ("colonnes", "tri", "par_niveau", "toutes_classes", "format")}
    if p.get("memoriser", True):
        utils_parametres.Set(nom="liste_classe", categorie=CATEGORIE_PARAMETRES, utilisateur=request.user, valeur=json.dumps(options))
    donnees = moteur.Get_donnees_liste(classe, options, request=request)
    if p.get("format") == "xlsx":
        return {"url": impressions.Exporter_liste_xlsx(donnees)}
    impression = impressions.Impression_liste(titre=donnees["titre"], dict_donnees=donnees, request=request)
    return {"nom_fichier": impression.Get_nom_fichier()}


@Ajax
def Liste_croisee(request, p):
    classe = moteur.Get_classe(p.get("idclasse"))
    utils_parametres.Set(nom="liste_croisee", categorie=CATEGORIE_PARAMETRES, utilisateur=request.user,
                         valeur=json.dumps({"activites": moteur.Get_liste_entiers(p.get("activites")), "mode": p.get("mode")}))
    donnees = moteur.Get_donnees_croisee(classe, p, request=request)
    if p.get("sortie") == "pdf":
        impression = impressions.Impression_croisee(titre=donnees["titre"], dict_donnees=donnees, request=request)
        return {"nom_fichier": impression.Get_nom_fichier()}
    return donnees


@Ajax
def Trombinoscope(request, p):
    donnees = moteur.Get_donnees_trombinoscope(moteur.Get_classe(p.get("idclasse")), par_niveau=bool(p.get("par_niveau")), toutes_classes=bool(p.get("toutes_classes")))
    if p.get("sortie") == "pdf":
        impression = impressions.Impression_trombinoscope(titre=donnees["titre"], dict_donnees=donnees, request=request)
        return {"nom_fichier": impression.Get_nom_fichier()}
    return donnees


# ---------------------------------------- Pages ----------------------------------------

class Formulaire_dates(forms.Form):
    """ Sélecteurs de dates habituels de Noethysweb utilisés dans les fenêtres de la page """
    date_changement = forms.DateField(required=False, widget=DatePickerWidget(attrs={"afficher_fleches": False, "class": "form-control"}))
    date_cloture = forms.DateField(required=False, widget=DatePickerWidget(attrs={"afficher_fleches": False, "class": "form-control"}))
    date_croisee = forms.DateField(required=False, widget=DatePickerWidget(attrs={"afficher_fleches": True, "class": "form-control"}))


def Lire_json(valeur=None, defaut=None):
    try:
        resultat = json.loads(valeur) if valeur else defaut
        return resultat if isinstance(resultat, type(defaut)) else defaut
    except (ValueError, TypeError):
        return defaut


class Page(crud.Page):
    model = Scolarite
    url_liste = "inscriptions_scolaires_liste"
    url_ajouter = "inscriptions_scolaires_ajouter"
    url_ajouter_plusieurs = "inscriptions_scolaires_ajouter_plusieurs"
    url_modifier = "inscriptions_scolaires_modifier"
    url_supprimer = "inscriptions_scolaires_supprimer"
    url_supprimer_plusieurs = "inscriptions_scolaires_plusieurs"
    description_liste = "Saisissez ici les étapes de scolarité de l'individu."
    description_saisie = "Renseignez l'école, la classe, le niveau et les dates de l'étape de scolarité puis cliquez sur le bouton Enregistrer."
    objet_singulier = "une étape de scolarité"
    objet_pluriel = "des inscriptions scolaires"

    def get_context_data(self, **kwargs):
        context = super(Page, self).get_context_data(**kwargs)
        context['box_titre'] = "Scolarité"
        context['onglet_actif'] = "scolarite"
        return context

    def get_success_url(self):
        return reverse_lazy(self.url_liste, kwargs={'idclasse': self.Get_idclasse()})

    def Get_idclasse(self):
        return self.kwargs.get("idclasse", 0)

    def get_form_kwargs(self, **kwargs):
        form_kwargs = super(Page, self).get_form_kwargs(**kwargs)
        form_kwargs["idclasse"] = self.Get_idclasse()
        return form_kwargs

    def Get_detail_historique(self, instance):
        return "Classe %s (%s) du %s au %s" % (instance.classe.nom if instance.classe_id else instance.ecole.nom, moteur.Get_niveau_label(instance.niveau),
                                             utils_dates.ConvertDateToFR(instance.date_debut), utils_dates.ConvertDateToFR(instance.date_fin))


class Liste(Page, crud.Liste):
    model = Scolarite
    template_name = "individus/inscriptions_scolaires.html"

    def get_queryset(self):
        return Scolarite.objects.select_related("individu", "niveau", "ecole", "classe").filter(Q(classe=self.Get_idclasse()) & self.Get_filtres("Q"))

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)
        context['impression_introduction'] = ""
        context['impression_conclusion'] = ""
        context['url_supprimer_plusieurs'] = reverse_lazy(self.url_supprimer_plusieurs, kwargs={"idclasse": self.Get_idclasse(), "listepk": "xxx"})
        context["active_checkbox"] = True
        context["form"] = Formulaire_dates()
        context["ecoles"] = Ecole.objects.all().order_by("nom")
        context['boutons_liste'] = []

        classe = Classe.objects.select_related("ecole").filter(pk=self.Get_idclasse()).first() if self.Get_idclasse() else None
        context["classe"] = classe
        idecole = classe.ecole_id if classe else utils_parametres.Get(nom="ecole", categorie=CATEGORIE_PARAMETRES, utilisateur=self.request.user, valeur=None)
        if not idecole or not Ecole.objects.filter(pk=idecole).exists():
            premiere = Ecole.objects.all().order_by("nom").first()
            idecole = premiere.pk if premiere else None
        config = {
            "idecole": idecole, "idclasse": classe.pk if classe else None,
            "periode": moteur.Get_cle_periode(classe.date_debut, classe.date_fin) if classe else None,
            "url_liste": reverse("inscriptions_scolaires_liste"),
            "urls": {nom: reverse("ajax_inscriptions_scolaires_%s" % nom) for nom in (
                "get_periodes", "get_classes", "rechercher", "ajouter_eleves", "sans_classe", "changer_classe", "changer_niveau",
                "cloturer", "exporter_compte_rendu", "liste_classe", "liste_croisee", "trombinoscope")},
        }

        if classe:
            context['box_introduction'] = "Ajoutez des élèves avec le bandeau ci-dessous. Cochez des lignes de la liste pour changer de classe ou de niveau, clôturer ou supprimer des scolarités."
            context["synthese"] = moteur.Get_synthese(classe)
            config["synthese_classe"] = context["synthese"]
            niveaux_classe = moteur.Get_niveaux_classe(classe)
            config.update({
                "classe_nom": classe.nom,
                "niveaux": [{"id": n.pk, "label": moteur.Get_niveau_label(n)} for n in niveaux_classe],
                "tous_niveaux": [{"id": n.pk, "label": moteur.Get_niveau_label(n)} for n in moteur.NiveauScolaire.objects.all().order_by("ordre", "pk")],
                "destinations": moteur.Get_classes_destination(classe),
                "colonnes": moteur.Get_colonnes_autorisees(self.request),
                "colonnes_defaut": moteur.COLONNES_DEFAUT,
                "liste_classe": Lire_json(utils_parametres.Get(nom="liste_classe", categorie=CATEGORIE_PARAMETRES, utilisateur=self.request.user, valeur=""), {}),
                "liste_croisee": Lire_json(utils_parametres.Get(nom="liste_croisee", categorie=CATEGORIE_PARAMETRES, utilisateur=self.request.user, valeur=""), {}),
                "activites": [{"id": a.pk, "nom": a.nom, "active": a.Is_active()} for a in Activite.objects.filter(structure__in=self.request.user.structures.all()).order_by("-date_fin", "nom")],
                "date_reference": utils_dates.ConvertDateToFR(moteur.Get_date_reference(classe)),
                "url_seance_photo": reverse("seance_photo") if self.request.user.has_perm("core.seance_photo") else "",
            })
            # Actions sur les lignes cochées (pastilles de la barre d'outils de la liste)
            context['boutons_coches'] = json.dumps([
                {"id": "bouton_changer_classe", "action": "ins_ouvrir_action(\"classe\")", "title": "Transférer les élèves cochés dans une autre classe", "label": "<i class=\"fa fa-exchange margin-r-5\"></i>Changer de classe"},
                {"id": "bouton_changer_niveau", "action": "ins_ouvrir_action(\"niveau\")", "title": "Modifier le niveau des élèves cochés", "label": "<i class=\"fa fa-level-up margin-r-5\"></i>Changer de niveau"},
                {"id": "bouton_cloturer", "action": "ins_ouvrir_action(\"cloture\")", "title": "Terminer la scolarité des élèves cochés à une date", "label": "<i class=\"fa fa-calendar-times-o margin-r-5\"></i>Clôturer"},
            ])
        else:
            context['box_introduction'] = "Affectez ici les élèves aux écoles et aux classes. Sélectionnez une école et une période, puis cliquez sur une classe dans le cadre Paramètres."

        context["config_json"] = mark_safe(json.dumps(config).replace("</", "<\\/"))
        return context

    class datatable_class(MyDatatable):
        filtres = ["igenerique:individu", 'idscolarite', 'date_debut', 'date_fin', 'ecole__nom', 'classe__nom', 'niveau__abrege']
        check = columns.CheckBoxSelectColumn(label="")
        actions = columns.TextColumn("Actions", sources=None, processor='Get_actions_speciales')
        nom = columns.TextColumn("Nom", sources=["individu__nom"])
        prenom = columns.TextColumn("Prénom", sources=["individu__prenom"])
        date_naiss = columns.TextColumn("Date naiss.", sources=["individu__date_naiss"], processor=helpers.format_date('%d/%m/%Y'))
        niveau = columns.TextColumn("Niveau", sources=["niveau__abrege"])
        ville_resid = columns.TextColumn("Ville de résidence", sources=["individu__ville_resid"])

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ["check", "idscolarite", "nom", "prenom", "date_naiss", "date_debut", "date_fin", "niveau", "ville_resid"]
            hidden_columns = ["ville_resid"]
            processors = {
                'date_debut': helpers.format_date('%d/%m/%Y'),
                'date_fin': helpers.format_date('%d/%m/%Y'),
            }
            ordering = ["nom", "prenom"]

        def Get_actions_speciales(self, instance, *args, **kwargs):
            """ Inclut l'idclasse dans les boutons d'actions """
            view = kwargs["view"]
            kwargs = dict(view.kwargs)
            kwargs["pk"] = instance.pk
            html = [
                self.Create_bouton_modifier(url=reverse(view.url_modifier, kwargs=kwargs)),
                self.Create_bouton_supprimer(url=reverse(view.url_supprimer, kwargs=kwargs)),
            ]
            return self.Create_boutons_actions(html)


class Ajouter(Page, crud.Ajouter):
    form_class = Formulaire_scolarite


class Ajouter_plusieurs(Page, TemplateView):
    """ Inscription de plusieurs élèves récupérés d'autres classes, avec un niveau par élève """
    template_name = "individus/inscriptions_scolaires_ajouter_plusieurs.html"

    def get_context_data(self, **kwargs):
        context = super(Ajouter_plusieurs, self).get_context_data(**kwargs)
        classe = moteur.Get_classe(self.kwargs["idclasse"]) if Classe.objects.filter(pk=self.kwargs["idclasse"]).exists() else None
        context['box_titre'] = "Ajouter plusieurs inscriptions scolaires"
        context["classe"] = classe
        context["ecoles"] = Ecole.objects.all().order_by("nom")
        if classe:
            niveaux_classe = moteur.Get_niveaux_classe(classe)
            context['box_introduction'] = "Inscrivez ici plusieurs élèves dans la classe %s (%s). Récupérez les élèves d'une ou plusieurs autres classes : un niveau est proposé pour chacun et reste modifiable ligne par ligne." % (
                classe.nom, moteur.Libelle_periode(classe.date_debut, classe.date_fin))
            # Période précédente de la même école présélectionnée
            precedente = Classe.objects.filter(ecole=classe.ecole, date_fin__lt=classe.date_debut).order_by("-date_debut").first()
            config = {
                "idclasse": classe.pk, "classe_nom": classe.nom, "idecole": classe.ecole_id,
                "periode": moteur.Get_cle_periode(precedente.date_debut, precedente.date_fin) if precedente else moteur.Get_cle_periode(classe.date_debut, classe.date_fin),
                "niveaux": [{"id": n.pk, "label": moteur.Get_niveau_label(n)} for n in (niveaux_classe or moteur.NiveauScolaire.objects.all().order_by("ordre"))],
                "synthese": moteur.Get_synthese(classe),
                "url_liste": reverse("inscriptions_scolaires_liste", kwargs={"idclasse": classe.pk}),
                "urls": {nom: reverse("ajax_inscriptions_scolaires_%s" % nom) for nom in ("get_periodes", "get_classes", "eleves_classes", "ajouter_eleves", "exporter_compte_rendu")},
            }
            context["config_json"] = mark_safe(json.dumps(config).replace("</", "<\\/"))
        return context


class Modifier(Page, crud.Modifier):
    form_class = Formulaire_scolarite

    def get_context_data(self, **kwargs):
        context = super(Page, self).get_context_data(**kwargs)
        scolarite = Scolarite.objects.get(pk=self.kwargs["pk"])
        context['box_introduction'] = "Vous pouvez modifier ici l'étape de scolarité de %s :" % escape(scolarite.individu.Get_nom())
        return context


class Supprimer(Page, crud.Supprimer):
    pass


class Supprimer_plusieurs(Page, crud.Supprimer_plusieurs):
    def get_success_url(self):
        return reverse_lazy(self.url_liste, kwargs={"idclasse": self.kwargs["idclasse"]})
