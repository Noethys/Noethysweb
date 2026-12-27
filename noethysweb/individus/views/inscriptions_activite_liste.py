# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from django.contrib import messages
from django.http import JsonResponse
from django.urls import reverse_lazy, reverse
from django.db.models import Q
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe
from core.views.mydatatableview import MyDatatable, columns, helpers
from core.views import crud
from core.models import Inscription, Activite, Cotisation, Groupe
from core.utils import utils_texte, utils_dates
from fiche_individu.forms.individu_inscriptions import Formulaire
from individus.utils import utils_inscriptions_activite as moteur

CLE_SESSION = "inscriptions_activite_liste"


# ---------------------------------------- AJAX ----------------------------------------

def Changer_statut(request):
    """ Change le statut des inscriptions cochées """
    try:
        resultat = moteur.Changer_statut(request)
    except moteur.Erreur as err:
        return JsonResponse({"erreur": str(err)}, status=401)
    if "nbre" in resultat:
        pluriel = "s" if resultat["nbre"] > 1 else ""
        messages.add_message(request, messages.SUCCESS, "%d inscription%s modifiée%s : %s%s" % (resultat["nbre"], pluriel, pluriel, resultat["libelle"], pluriel if resultat["libelle"] != "en attente" else ""))
        if resultat["a_choisir"]:
            messages.add_message(request, messages.WARNING, "Le montant du forfait est à choisir depuis la rubrique Inscriptions de la fiche individuelle (bouton Appliquer un forfait daté) : %s" % ", ".join(resultat["a_choisir"]))
        if resultat["erreurs"]:
            messages.add_message(request, messages.ERROR, "Le forfait daté n'a pas pu être appliqué : %s" % ", ".join(resultat["erreurs"]))
    return JsonResponse(resultat)


def Ecrire_familles(request):
    """ Prépare un mail pour les familles des inscriptions cochées et renvoie l'URL de l'éditeur d'emails """
    if not request.user.has_perm("core.editeur_emails"):
        return JsonResponse({"erreur": "Vous n'avez pas la permission d'accéder à l'éditeur d'emails"}, status=401)
    try:
        mail, sans_mail, bloquees = moteur.Creer_mail(request)
    except moteur.Erreur as err:
        return JsonResponse({"erreur": str(err)}, status=401)
    if sans_mail:
        messages.add_message(request, messages.WARNING, "Adresses mail manquantes : %s" % ", ".join(sans_mail))
    if bloquees:
        messages.add_message(request, messages.WARNING, "Familles qui ne souhaitent pas recevoir d'emails groupés : %s" % ", ".join(bloquees))
    return JsonResponse({"url": reverse("editeur_emails", kwargs={"pk": mail.pk})})


# ---------------------------------------- Vues ----------------------------------------

class Page(crud.Page):
    model = Inscription
    chemin_structure = "activite__structure"
    url_liste = "inscriptions_activite_liste"
    url_modifier = "inscriptions_activite_modifier"
    url_supprimer = "inscriptions_activite_supprimer"
    url_supprimer_plusieurs = "inscriptions_activite_supprimer_plusieurs"
    description_liste = "Cliquez sur un groupe ou un statut pour filtrer la liste. Cochez des lignes pour agir sur plusieurs inscriptions à la fois. D'autres colonnes sont disponibles depuis le bouton Outils (coordonnées, adhésion, dates...)."
    description_saisie = "Renseignez l'activité, le groupe, la catégorie de tarif et les dates de l'inscription puis cliquez sur le bouton Enregistrer."
    objet_singulier = "une inscription"
    objet_pluriel = "des inscriptions"

    def Get_activite(self):
        """ ID de l'activité. La lettre A signale l'affichage des activités terminées (ex : 12A) """
        try:
            return int(str(self.kwargs.get("activite") or "").replace("A", "")) or None
        except ValueError:
            return None

    def get_success_url(self):
        """ Retourne à la liste telle qu'elle était affichée (activité, groupe et statut) """
        if self.request.POST.get("next"):
            return self.request.POST.get("next")
        memoire = self.request.session.get(CLE_SESSION) or {}
        if self.Get_activite() and memoire.get("activite") == self.Get_activite():
            return memoire["url"]
        return reverse(self.url_liste, kwargs={"activite": self.kwargs.get("activite") or "0"})


class Liste(Page, crud.Liste):
    template_name = "individus/inscriptions_activite_liste.html"
    model = Inscription

    def dispatch(self, request, *args, **kwargs):
        # Mémorise la liste affichée pour y revenir après une modification ou une suppression
        if request.user.is_authenticated and self.Get_activite() and request.session.get(CLE_SESSION, {}).get("url") != request.path:
            request.session[CLE_SESSION] = {"activite": self.Get_activite(), "url": request.path}
        return super(Liste, self).dispatch(request, *args, **kwargs)

    def get_queryset(self):
        condition = Q(activite__structure__in=self.request.user.structures.all())
        if self.Get_groupe():
            condition &= Q(groupe=self.Get_groupe())
        if self.Get_statut() != "toutes":
            condition &= moteur.Get_conditions_statuts()[self.Get_statut()]
        return Inscription.objects.select_related("famille", "individu", "groupe", "categorie_tarif", "activite", "activite__structure").filter(self.Get_filtres("Q"), condition, activite=self.Get_activite())

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)
        context["afficher_menu_brothers"] = True
        context["active_checkbox"] = True
        context["bouton_supprimer"] = False
        context["impression_conclusion"] = ""
        context["impression_introduction"] = ""

        # Choix de l'activité
        condition = Q()
        if not self.Get_afficher_obsoletes():
            condition &= (Q(date_fin__isnull=True) | Q(date_fin__gte=datetime.date.today()))
        activites = list(Activite.objects.filter(self.Get_condition_structure(), condition).order_by("-date_fin", "nom"))
        activite = self.Get_objet_activite()
        if activite and activite not in activites:
            activites.insert(0, activite)
        context["afficher_obsoletes"] = self.Get_afficher_obsoletes()
        context["activite"] = activite
        context["liste_activites"] = [(item.pk, item.nom, self.Get_label_periode(item)) for item in activites]
        if not activite:
            context["resume_activites"] = [dict(resume, periode=self.Get_label_periode(resume["activite"]), url=self.Get_url(resume["activite"].pk)) for resume in moteur.Get_resume_activites(activites)]
            return context

        # Groupes et statuts
        groupes = self.Get_groupes()
        idgroupe, statut = self.Get_groupe(), self.Get_statut()
        effectifs = {cle[1]: effectif for cle, effectif in moteur.Get_effectifs([activite]).items()}
        vide = moteur.Additionner([])
        cartes = [{"nom": "Tous les groupes", "active": not idgroupe, "url": self.Get_url(activite.pk, None, statut),
                   "jauge": moteur.Get_jauge(moteur.Additionner(effectifs.values()), moteur.Get_max_activite(activite, groupes))}]
        for groupe in groupes:
            cartes.append({"nom": groupe.nom, "active": groupe.pk == idgroupe, "url": self.Get_url(activite.pk, groupe.pk, statut),
                           "jauge": moteur.Get_jauge(moteur.Additionner([effectifs.get(groupe.pk, vide)]), groupe.nbre_inscrits_max)})
        # Avec un seul groupe, la carte du groupe ferait double emploi
        context["cartes_groupes"] = cartes if len(groupes) > 1 else []
        carte = next((carte for carte in cartes if carte["active"]), cartes[0])
        context["jauge"] = carte["jauge"]
        context["statuts"] = [{"code": code, "label": label, "icone": icone, "aide": aide, "nbre": carte["jauge"][code], "active": code == statut,
                               "url": self.Get_url(activite.pk, idgroupe, code)} for code, label, icone, aide in moteur.STATUTS]
        context["synthese"] = moteur.Get_synthese(activite, idgroupe)
        context["groupe"] = next((groupe for groupe in groupes if groupe.pk == idgroupe), None)

        # Titres des éditions
        context["impression_titre"] = activite.nom
        details = [context["groupe"].nom] if context["groupe"] else []
        if statut != "toutes":
            details.append("Inscriptions %s" % dict((item[0], item[1]) for item in moteur.STATUTS)[statut].lower())
        context["impression_introduction"] = " - ".join(details)

        context["url_supprimer_plusieurs"] = reverse_lazy(self.url_supprimer_plusieurs, kwargs={"activite": self.kwargs.get("activite"), "listepk": "xxx"})
        return context

    def Get_label_periode(self, activite=None):
        if not activite.date_fin or activite.date_fin.year == 2999:
            return "Activité illimitée"
        if not activite.date_debut:
            return "Jusqu'au %s" % activite.date_fin.strftime("%d/%m/%Y")
        return "Du %s au %s" % (activite.date_debut.strftime("%d/%m/%Y"), activite.date_fin.strftime("%d/%m/%Y"))

    def Get_url(self, idactivite=None, idgroupe=None, statut="toutes"):
        kwargs = {"activite": "%d%s" % (idactivite, "A" if self.Get_afficher_obsoletes() else ""), "groupe": idgroupe or 0}
        if statut != "toutes":
            kwargs["statut"] = statut
        return reverse(self.url_liste, kwargs=kwargs)

    def Get_objet_activite(self):
        """ Activité sélectionnée, si elle est accessible à l'utilisateur """
        if not hasattr(self, "objet_activite"):
            idactivite = self.Get_activite()
            self.objet_activite = Activite.objects.filter(pk=idactivite, structure__in=self.request.user.structures.all()).first() if idactivite else None
        return self.objet_activite

    def Get_groupes(self):
        if not hasattr(self, "liste_groupes"):
            self.liste_groupes = list(Groupe.objects.filter(activite_id=self.Get_activite()).order_by("ordre")) if self.Get_activite() else []
        return self.liste_groupes

    def Get_groupe(self):
        """ ID du groupe sélectionné. Un groupe d'une autre activité est ignoré """
        try:
            idgroupe = int(self.kwargs.get("groupe") or 0)
        except ValueError:
            return None
        return idgroupe if idgroupe in [groupe.pk for groupe in self.Get_groupes()] else None

    def Get_statut(self):
        statut = self.kwargs.get("statut", None)
        return statut if statut in moteur.Get_conditions_statuts() else "toutes"

    def Get_afficher_obsoletes(self):
        return "A" in (self.kwargs.get("activite") or "")

    class datatable_class(MyDatatable):
        filtres = ["igenerique:individu", "fgenerique:famille", "idinscription", "date_debut", "date_fin", "activite__nom", "groupe__nom", "statut", "categorie_tarif__nom"]
        check = columns.CheckBoxSelectColumn(label="")
        actions = columns.TextColumn("Actions", sources=None, processor="Get_actions_speciales")
        groupe = columns.TextColumn("Groupe", sources=["groupe__nom"])
        categorie_tarif = columns.TextColumn("Catégorie de tarif", sources=["categorie_tarif__nom"])
        individu = columns.CompoundColumn("Individu", sources=["individu__nom", "individu__prenom"], processor="Get_individu")
        responsables = columns.TextColumn("Responsables", sources=None, processor="Get_responsables")
        famille = columns.TextColumn("Famille", sources=["famille__nom"])
        individu_ville = columns.TextColumn("Ville de l'individu", processor="Get_ville_individu")
        famille_ville = columns.TextColumn("Ville de la famille", processor="Get_ville_famille")
        date_naiss = columns.TextColumn("Date naiss.", processor='Get_date_naiss')
        age = columns.TextColumn("Age", sources=['Get_age'], processor="Get_age")
        mail = columns.CompoundColumn("Email", processor='Get_mail')
        portable = columns.CompoundColumn("Portable", processor='Get_mobile')
        tel_parents = columns.TextColumn("Tél responsables", sources=None, processor="Get_tel_parents")
        mail_parents = columns.TextColumn("Mail responsables", sources=None, processor="Get_mail_parents")
        num_cotisation = columns.TextColumn("N° adhésion", sources=None, processor="Get_num_cotisation")
        total = columns.TextColumn("Total", sources=[], processor="Get_total")
        solde = columns.TextColumn("Solde", sources=[], processor="Get_solde")
        mail_famille = columns.TextColumn("Email famille", processor='Get_mail_famille')

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ["check", "idinscription", "individu", "date_naiss", "age", "mail", "portable", "famille", "responsables",
                       "tel_parents", "mail_parents", "mail_famille", "groupe", "categorie_tarif", "date_debut", "date_fin", "individu_ville",
                       "famille_ville", "num_cotisation", "statut", "total", "solde"]
            hidden_columns = ["idinscription", "date_debut", "date_fin", "date_naiss", "age", "mail", "portable", "famille", "tel_parents",
                              "mail_parents", "mail_famille", "categorie_tarif", "individu_ville", "famille_ville", "num_cotisation", "total"]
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

        def Get_date_naiss(self, instance, *args, **kwargs):
            return utils_dates.ConvertDateToFR(instance.individu.date_naiss)

        def Get_age(self, instance, *args, **kwargs):
            return instance.individu.Get_age()

        def Get_individu(self, instance, *args, **kwargs):
            """ Nom avec la photo ou les initiales, l'âge et la date de naissance. Les compléments sont placés dans des attributs
            affichés par la feuille de style : les exports et les impressions ne contiennent ainsi que le nom. """
            individu = instance.individu
            infos = []
            if individu.date_naiss:
                age = individu.Get_age()
                infos = ["%d an%s" % (age, "s" if age > 1 else ""), utils_dates.ConvertDateToFR(individu.date_naiss)]
            initiales = "".join(texte[0] for texte in (individu.nom, individu.prenom) if texte).upper()
            style = format_html(" style=\"--ia-photo: url('{}')\"", individu.Get_photo()) if individu.photo else ""
            return format_html("<span class='ia-individu ia-couleur-{}{}' data-initiales='{}' data-infos='{}'{}>{}</span>",
                               individu.pk % 5, " ia-photo" if individu.photo else "", "" if individu.photo else initiales, " · ".join(infos) or "Âge inconnu", style, individu.Get_nom())

        def Get_responsables(self, instance, *args, **kwargs):
            """ Un responsable par ligne : prénom, téléphone et email """
            lignes = []
            for parent, numero, type_tel in self.Get_parents(instance):
                if not numero:
                    tel = mark_safe("<small class='ia-discret'>Aucun téléphone</small>")
                elif type_tel == "portable":
                    tel = numero
                else:
                    label, icone = moteur.TYPES_TEL[type_tel]
                    tel = format_html("{} <i class='fa {} ia-discret' title='{}' aria-label='{}'></i>", numero, icone, label, label)
                email = format_html("<a href='mailto:{0}' title='{0}' aria-label='Ecrire à {0}'><i class='fa fa-envelope-o' aria-hidden='true'></i></a>", parent.mail) if parent.mail else ""
                lignes.append((parent.prenom or "", tel, email))
            return format_html_join("", "<div class='ia-responsable'><span>{}</span> {} {}</div>", lignes)

        def Get_parents(self, instance=None):
            """ Responsables de l'enfant : [(individu, numéro, type de téléphone)] """
            if not hasattr(self, "dict_responsables"):
                self.dict_responsables = moteur.Get_responsables(instance.activite_id)
            return [ligne for ligne in self.dict_responsables.get((instance.famille_id, instance.individu_id), []) if ligne[0].pk != instance.individu_id]

        def Formate_statut(self, instance, *args, **kwargs):
            if instance.statut == "attente":
                return "<span class='ia-pastille ia-orange'><i class='fa fa-hourglass-2' aria-hidden='true'></i> En attente</span>"
            if instance.statut == "refus":
                return "<span class='ia-pastille ia-rouge'><i class='fa fa-times' aria-hidden='true'></i> Refusée</span>"
            if moteur.Is_terminee(instance):
                return format_html("<span class='ia-pastille ia-gris' title='Terminée le {}'><i class='fa fa-sign-out' aria-hidden='true'></i> Terminée</span>", utils_dates.ConvertDateToFR(instance.date_fin))
            return "<span class='ia-pastille ia-vert'><i class='fa fa-check' aria-hidden='true'></i> Validée</span>"

        def Get_actions_speciales(self, instance, *args, **kwargs):
            view = kwargs["view"]
            html = [
                self.Create_bouton_modifier(url=reverse(view.url_modifier, args=[instance.activite_id, instance.pk])),
                self.Create_bouton_supprimer(url=reverse(view.url_supprimer, args=[instance.activite_id, instance.pk])),
                self.Create_bouton(url=reverse("famille_resume", args=[instance.famille_id]), title="Ouvrir la fiche famille", icone="fa-users"),
            ]
            return self.Create_boutons_actions(html)

        def Get_mail(self, instance, *args, **kwargs):
            return self.Echapper(instance.individu.mail)

        def Get_mobile(self, instance, *args, **kwargs):
            return self.Echapper(instance.individu.tel_mobile)

        def Get_ville_individu(self, instance, *args, **kwargs):
            return self.Echapper(instance.individu.ville_resid)

        def Get_ville_famille(self, instance, *args, **kwargs):
            return self.Echapper(instance.famille.ville_resid)

        def Get_tel_parents(self, instance, *args, **kwargs):
            return self.Echapper(" | ".join(["%s : %s" % (parent.prenom, numero) for parent, numero, type_tel in self.Get_parents(instance) if numero]))

        def Get_mail_parents(self, instance, *args, **kwargs):
            return self.Echapper(self.Calc_mail_parents(idindividu=instance.individu_id, idfamille=instance.famille_id))

        def Get_mail_famille(self, instance, *args, **kwargs):
            return self.Echapper(instance.famille.mail)

        def Get_num_cotisation(self, instance, *args, **kwargs):
            # Importation initiale des cotisations
            if not hasattr(self, "dict_cotisations"):
                self.dict_cotisations = {}
                condition = Q()
                if instance.activite.date_fin:
                    condition &= Q(date_debut__lte=instance.activite.date_fin)
                if instance.activite.date_debut:
                    condition &= Q(date_fin__gte=instance.activite.date_debut)
                for cotisation in Cotisation.objects.filter(condition).order_by("-date_debut"):
                    self.dict_cotisations.setdefault(cotisation.famille_id, [])
                    self.dict_cotisations[cotisation.famille_id].append(cotisation)

            # Recherche d'une cotisation valable durant l'activité
            for cotisation in self.dict_cotisations.get(instance.famille_id, []):
                if not cotisation.individu_id or cotisation.individu_id == instance.individu_id:
                    return self.Echapper(cotisation.numero)

            return None

        def Get_solde(self, instance, *args, **kwargs):
            """ Solde de l'activité pour l'individu """
            solde = self.Get_soldes(instance).get("solde", 0)
            if not solde:
                # "À jour" est affiché par la feuille de style : le montant reste exploitable dans les exports
                return format_html("<span class='ia-ajour'>{}</span>", utils_texte.Formate_montant(0))
            return format_html("<span class='{}'>{}</span>", "ia-debit" if solde < 0 else "ia-credit", utils_texte.Formate_montant(solde))

        def Get_total(self, instance, *args, **kwargs):
            """ Total des prestations de l'activité pour l'individu """
            return utils_texte.Formate_montant(self.Get_soldes(instance).get("total", 0))

        def Get_soldes(self, instance=None):
            if not hasattr(self, "dict_soldes"):
                self.dict_soldes = moteur.Get_soldes(instance.activite_id)
            return self.dict_soldes.get((instance.famille_id, instance.individu_id), {})


class Ajouter(Page, crud.Ajouter):
    form_class = Formulaire

class Modifier(Page, crud.Modifier):
    form_class = Formulaire

class Supprimer(Page, crud.Supprimer):
    pass

class Supprimer_plusieurs(Page, crud.Supprimer_plusieurs):
    pass
