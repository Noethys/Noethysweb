# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django.db.models import Q, Count
from django.urls import reverse, reverse_lazy
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from core.views.mydatatableview import MyDatatable, columns, helpers
from core.views import crud
from core.models import Inscription, Activite, TypeGroupeActivite
from fiche_individu.forms.individu_inscriptions import Formulaire
from individus.utils import utils_inscriptions_activite as moteur
from individus.views.inscriptions_colonnes import Colonnes_inscriptions

CLE_SESSION = "inscriptions_liste"


class Page(crud.Page):
    model = Inscription
    chemin_structure = "activite__structure"
    menu_code = "inscriptions_liste"
    url_liste = "inscriptions_liste"
    url_modifier = "inscriptions_modifier"
    url_supprimer = "inscriptions_supprimer"
    url_supprimer_plusieurs = "inscriptions_supprimer_plusieurs"
    description_saisie = "Renseignez l'activité, le groupe, la catégorie de tarif et les dates de l'inscription puis cliquez sur le bouton Enregistrer."
    objet_singulier = "une inscription"
    objet_pluriel = "des inscriptions"

    def get_success_url(self):
        """ Retourne à la liste telle qu'elle était affichée (statut et activités) """
        return self.request.POST.get("next") or self.request.session.get(CLE_SESSION) or reverse(self.url_liste)


class Liste_base(Page, crud.Liste):
    """ Base commune aux listes par statut. Le paramètre filtre de l'URL contient les activités (12), les groupes d'activités (g3)
    et t pour inclure les activités terminées, séparés par des tirets. Exemple : 12-15-g3-t """
    template_name = "individus/inscriptions_liste.html"
    model = Inscription
    statut = "toutes"
    titre = "Toutes les inscriptions"
    regroupement = False

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.session.get(CLE_SESSION) != request.path:
            request.session[CLE_SESSION] = request.path
        return super(Liste_base, self).dispatch(request, *args, **kwargs)

    def Get_statut(self):
        return self.statut

    def Get_filtre(self):
        if not hasattr(self, "filtre"):
            codes = str(self.kwargs.get("filtre") or "").split("-")
            self.filtre = {
                "activites": [int(code) for code in codes if code.isdecimal() and int(code)],
                "groupes_activites": [int(code[1:]) for code in codes if code[:1] == "g" and code[1:].isdecimal()],
                "terminees": "t" in codes,
            }
        return self.filtre

    def Get_activites(self):
        """ Activités à afficher """
        filtre = self.Get_filtre()
        condition = Q(structure__in=self.request.user.structures.all())
        if not filtre["terminees"]:
            condition &= Q(date_fin__isnull=True) | Q(date_fin__gte=datetime.date.today())
        if filtre["activites"] or filtre["groupes_activites"]:
            groupes = Activite.objects.filter(groupes_activites__in=filtre["groupes_activites"]).values("pk")
            condition &= Q(pk__in=filtre["activites"]) | Q(pk__in=groupes)
        return Activite.objects.filter(condition)

    def get_queryset(self):
        condition = Q(activite__in=self.Get_activites().values("pk"))
        if self.Get_statut() != "toutes":
            condition &= moteur.Get_conditions_statuts()[self.Get_statut()]
        return Inscription.objects.select_related("famille", "individu", "groupe", "categorie_tarif", "activite", "activite__structure").filter(self.Get_filtres("Q"), condition)

    def Get_url(self, statut="toutes", filtre=None):
        filtre = filtre or self.kwargs.get("filtre") or "0"
        if statut in ("attente", "refus"):
            return reverse("inscriptions_liste_%s" % statut, kwargs={"filtre": filtre})
        return reverse("inscriptions_liste", kwargs={"statut": statut, "filtre": filtre})

    def get_context_data(self, **kwargs):
        context = super(Liste_base, self).get_context_data(**kwargs)
        statut = self.Get_statut()
        context["box_titre"] = self.titre
        context["statut"] = statut
        context["impression_titre"] = self.titre
        context["impression_introduction"] = ""
        context["impression_conclusion"] = ""
        context["afficher_menu_brothers"] = True
        context["active_checkbox"] = True
        context["bouton_supprimer"] = False
        if self.regroupement:
            context["colonne_regroupement"] = "nw_regrouper_inscriptions"

        # Choix des activités
        filtre = self.Get_filtre()
        condition = Q(structure__in=self.request.user.structures.all())
        condition_dates = Q() if filtre["terminees"] else Q(date_fin__isnull=True) | Q(date_fin__gte=datetime.date.today())
        context["liste_activites"] = Activite.objects.filter(condition, condition_dates).order_by("-date_fin", "nom")
        context["liste_groupes_activites"] = TypeGroupeActivite.objects.filter(condition).order_by("nom")
        context["filtre"] = filtre
        context["url_filtre"] = self.Get_url(statut, "xxx")

        # Nombre d'inscriptions par statut
        compteurs = {code: Count("pk", filter=condition) for code, condition in moteur.Get_conditions_statuts().items()}
        compteurs["toutes"] = Count("pk")
        effectifs = Inscription.objects.filter(activite__in=self.Get_activites().values("pk")).aggregate(**compteurs)
        context["statuts"] = [{"code": code, "label": label, "icone": icone, "aide": aide, "nbre": effectifs[code], "active": code == statut, "url": self.Get_url(code)}
                              for code, label, icone, aide in moteur.STATUTS]
        return context


class Datatable_base(Colonnes_inscriptions, MyDatatable):
    """ Colonnes communes à toutes les listes """
    filtres = ["igenerique:individu", "fgenerique:famille", "idinscription", "date_debut", "date_fin", "activite__nom", "groupe__nom", "statut", "categorie_tarif__nom"]
    check = columns.CheckBoxSelectColumn(label="")
    individu = columns.CompoundColumn("Individu", sources=["individu__nom", "individu__prenom"], processor="Get_individu")
    responsables = columns.TextColumn("Responsables", sources=None, processor="Get_responsables")
    date_naiss = columns.TextColumn("Date naiss.", processor="Get_date_naiss")
    age = columns.TextColumn("Age", sources=["Get_age"], processor="Get_age")
    famille = columns.TextColumn("Famille", sources=["famille__nom"])
    tel_parents = columns.TextColumn("Tél responsables", sources=None, processor="Get_tel_parents")
    mail_parents = columns.TextColumn("Mail responsables", sources=None, processor="Get_mail_parents")
    activite = columns.TextColumn("Activité", sources=["activite__nom"])
    groupe = columns.TextColumn("Groupe", sources=["groupe__nom"])
    categorie_tarif = columns.TextColumn("Catégorie de tarif", sources=["categorie_tarif__nom"])
    individu_ville = columns.TextColumn("Ville de l'individu", processor="Get_ville_individu")
    famille_ville = columns.TextColumn("Ville de la famille", processor="Get_ville_famille")
    mail_famille = columns.TextColumn("Email famille", processor="Get_mail_famille")
    actions = columns.TextColumn("Actions", sources=None, processor="Get_actions_speciales")

    def Get_actions_speciales(self, instance, *args, **kwargs):
        view = kwargs["view"]
        return self.Create_boutons_actions([
            self.Create_bouton_modifier(url=reverse(view.url_modifier, args=[instance.pk])),
            self.Create_bouton_supprimer(url=reverse(view.url_supprimer, args=[instance.pk])),
            self.Create_bouton(url=reverse("famille_resume", args=[instance.famille_id]), title="Ouvrir la fiche famille", icone="fa-users"),
        ])


class Datatable_regroupement(Datatable_base):
    """ Listes regroupées par activité et par groupe (en attente et refusées) """
    regroupement = columns.TextColumn("Regroupement", sources=None, processor="Get_regroupement")

    def __init__(self, *args, **kwargs):
        super(Datatable_regroupement, self).__init__(*args, **kwargs)
        # L'ordre des lignes est celui de la file d'attente
        for colonne in self.columns.values():
            colonne.sortable = False

    def sort(self, queryset):
        return queryset.order_by("activite__nom", "activite_id", "groupe__ordre", "groupe_id", "pk")

    def Get_effectifs_groupes(self):
        """ Effectifs de tous les groupes des activités affichées, sans tenir compte des filtres ni de la recherche """
        if not hasattr(self, "dict_effectifs"):
            self.dict_effectifs = moteur.Get_effectifs({ligne.activite_id for ligne in self.lignes_page})
        return self.dict_effectifs

    def Get_regroupement(self, instance, *args, **kwargs):
        if not hasattr(self, "dict_regroupements"):
            self.dict_regroupements = {}
        if instance.groupe_id not in self.dict_regroupements:
            effectifs = self.Get_effectifs_groupes()
            jauge = moteur.Get_jauge(moteur.Additionner([effectifs[(instance.activite_id, instance.groupe_id)]]), instance.groupe.nbre_inscrits_max)
            texte = "%d / %d - %s" % (jauge["encours"], jauge["max"], jauge["texte"]) if jauge["max"] else jauge["texte"]
            couleur = {"": "ia-vert", "presque": "ia-vert" if jauge["places"] else "ia-orange", "depassement": "ia-rouge"}[jauge["couleur"]] if jauge["max"] else ""
            # Capacité de l'activité, si elle est atteinte avant celle du groupe
            pastille = ""
            if instance.activite.nbre_inscrits_max and (jauge["places"] is None or jauge["places"] > 0):
                total = sum(effectif["encours"] for cle, effectif in effectifs.items() if cle[0] == instance.activite_id)
                if total >= instance.activite.nbre_inscrits_max:
                    pastille = format_html("<span class='ia-pastille ia-orange'>Activité complète : {} / {}</span> ", total, instance.activite.nbre_inscrits_max)
            nbre = jauge[self.statut]
            label = "en attente" if self.statut == "attente" else "refusée%s" % ("s" if nbre > 1 else "")
            self.dict_regroupements[instance.groupe_id] = format_html("<div class='ia-regroupement' data-groupe='{}'><span><b>{} - {}</b> <span class='ia-discret'>{} {}</span></span><span>{}<span class='ia-pastille {}'>{}</span></span></div>",
                instance.groupe_id, instance.activite.nom, instance.groupe.nom, nbre, label, pastille, couleur, texte)
        return self.dict_regroupements[instance.groupe_id]

    def Get_boutons_traitement(self, instance=None, view=None, boutons=[], autres=[]):
        """ Boutons de changement de statut et menu des autres actions """
        nom = "%s - %s (%s)" % (instance.individu.Get_nom(), instance.activite.nom, instance.groupe.nom)
        html = [format_html("<button type='button' class='btn btn-default btn-sm' data-ia-statut='{}' data-ia-id='{}' data-ia-nom='{}'><i class='fa {}' aria-hidden='true'></i> {}</button>", statut, instance.pk, nom, icone, label)
                for statut, icone, label in boutons]
        menu = [format_html("<button type='button' class='dropdown-item' data-ia-statut='{}' data-ia-id='{}' data-ia-nom='{}'><i class='fa fa-fw {} margin-r-5'></i> {}</button>", statut, instance.pk, nom, icone, label) for statut, icone, label in autres]
        menu += [format_html("<a class='dropdown-item' href='{}'><i class='fa fa-fw {} margin-r-5'></i> {}</a>", url, icone, label) for url, icone, label in (
            (reverse(view.url_modifier, args=[instance.pk]), "fa-pencil", "Modifier"),
            (reverse("famille_resume", args=[instance.famille_id]), "fa-users", "Ouvrir la fiche famille"),
            (reverse(view.url_supprimer, args=[instance.pk]), "fa-trash-o", "Supprimer"),
        )]
        return format_html("<div class='ia-traitement'>{}<div class='dropdown'><button type='button' class='btn btn-default btn-sm dropdown-toggle' data-bs-toggle='dropdown' data-bs-popper-config='{}' aria-expanded='false' aria-label='Autres actions'></button><div class='dropdown-menu dropdown-menu-end'>{}</div></div></div>",
                           mark_safe("".join(html)), '{"strategy": "fixed"}', mark_safe("".join(menu)))


class Liste(Liste_base):
    description_liste = "Retrouvez ici les inscriptions à toutes les activités de vos structures. Choisissez un statut ou une ou plusieurs activités dans le cadre Paramètres. D'autres colonnes sont disponibles depuis le bouton Outils (famille, tarif, ville...)."

    def Get_statut(self):
        statut = self.kwargs.get("statut")
        return statut if statut in ("encours", "terminees") else "toutes"

    def get_context_data(self, **kwargs):
        self.titre = {"encours": "Inscriptions en cours", "terminees": "Inscriptions terminées"}.get(self.Get_statut(), "Toutes les inscriptions")
        return super(Liste, self).get_context_data(**kwargs)

    class datatable_class(Datatable_base):
        activite_groupe = columns.CompoundColumn("Activité et groupe", sources=["activite__nom", "groupe__nom"], processor="Get_activite_groupe")

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ["check", "idinscription", "individu", "date_naiss", "age", "famille", "responsables", "tel_parents", "mail_parents", "mail_famille", "activite_groupe",
                       "activite", "groupe", "categorie_tarif", "individu_ville", "famille_ville", "date_debut", "date_fin", "statut", "actions"]
            hidden_columns = ["idinscription", "date_naiss", "age", "famille", "tel_parents", "mail_parents", "mail_famille", "activite", "groupe", "categorie_tarif",
                              "individu_ville", "famille_ville", "date_fin"]
            page_length = 100
            processors = {
                "date_debut": helpers.format_date("%d/%m/%Y"),
                "date_fin": helpers.format_date("%d/%m/%Y"),
                "statut": "Formate_statut",
            }
            labels = {
                "date_debut": "Début",
                "date_fin": "Fin",
            }
            ordering = ["individu"]

        def Get_activite_groupe(self, instance, *args, **kwargs):
            return format_html("<span class='ia-activite'>{}</span> <span class='ia-discret'>{}</span>", instance.activite.nom, instance.groupe.nom)


class Ajouter(Page, crud.Ajouter):
    form_class = Formulaire

class Modifier(Page, crud.Modifier):
    form_class = Formulaire

class Supprimer(Page, crud.Supprimer):
    pass

class Supprimer_plusieurs(Page, crud.Supprimer_plusieurs):
    pass
