#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json
from django.db.models import QuerySet
from django.utils.html import format_html, conditional_escape
from django.utils.safestring import mark_safe
from django.urls import reverse_lazy, reverse
from django.views import View
from django.http import JsonResponse
from datatableview import Datatable, columns, helpers
from datatableview.views import DatatableView, MultipleDatatableView, XEditableDatatableView
from core.utils import utils_texte, utils_parametres, utils_structures
from core.models import Parametre, Rattachement


class MyDatatableView(DatatableView):
    pass


class MyMultipleDatatableView(MultipleDatatableView):
    pass


class Deplacer_lignes(View):
    """ A surcharger avec un model pour activer le déplacement des lignes dans la liste.
        La requête POST est protégée par le jeton CSRF envoyé par mydatatableview.js. """
    model = None

    def post(self, request, *args, **kwargs):
        data = request.POST.get("deplacements")
        dict_deplacements = json.loads(data)
        chemin = getattr(self, "chemin_structure", None) or utils_structures.Get_chemin_defaut(self.model)
        if chemin:
            utils_structures.Verifier(request, self.model, list(dict_deplacements), chemin)
        for id, new_ordre in dict_deplacements.items():
            niveau = self.model.objects.get(pk=int(id))
            niveau.ordre = int(new_ordre)
            niveau.save()
        return JsonResponse({'status': 'Success'})


class MyDatatable(Datatable):
    structure_template = "core/widgets/datatableview/bootstrap_structure.html"

    def __init__(self, *args, **kwargs):
        nom_view = str(kwargs["view"])
        nom_view = nom_view[1:nom_view.find(" object at ")]
        nom_view = nom_view.replace(".Liste", "")
        request = kwargs["view"].request

        # Importation des paramètres de la liste
        parametres = {parametre.categorie: utils_parametres.To_python(parametre.parametre, None) for parametre in Parametre.objects.filter(nom=nom_view, utilisateur=request.user)}

        # Tri mémorisé de la liste (valeur ignorée si elle ne correspond pas à une colonne de la liste)
        if parametres.get("tri_liste", None):
            nom_colonne, _, sens = parametres["tri_liste"].partition(";")
            if nom_colonne in self.Get_noms_colonnes_declarees():
                self._meta.ordering = ["%s%s" % ("-" if sens == "desc" else "", nom_colonne)]

        # Colonnes cachées mémorisées
        if parametres.get("hidden_columns", None):
            try:
                self._meta.hidden_columns = [nom_colonne for nom_colonne in json.loads(parametres["hidden_columns"]) if nom_colonne and isinstance(nom_colonne, str)]
            except (ValueError, TypeError):
                pass

        # Page length mémorisées (nombre entier uniquement)
        if parametres.get("page_length", None):
            try:
                self._meta.page_length = int(parametres["page_length"])
            except (ValueError, TypeError):
                pass

        super(MyDatatable, self).__init__(*args, **kwargs)

        # Ordre des colonnes mémorisé (liste de codes, appliqué par mydatatableview.js)
        self.nw_ordre_colonnes = ""
        if parametres.get("ordre_colonnes", None):
            try:
                ordre = json.loads(parametres["ordre_colonnes"])
                if isinstance(ordre, list) and all(isinstance(code, str) for code in ordre):
                    self.nw_ordre_colonnes = json.dumps(ordre)
            except (ValueError, TypeError):
                pass

        # vérifie que les hidden columns sont bien cachées
        if parametres.get("hidden_columns", None):
            for code, colonne in self.columns.items():
                if colonne and code not in getattr(self._meta, "hidden_columns", []):
                    colonne.visible = True

    def Get_noms_colonnes_declarees(self):
        """ Noms des colonnes de la liste """
        return set(getattr(type(self), "base_columns", {}).keys())

    def sort(self, queryset):
        """ Ajoute l'ID en dernier critère de tri : sans lui, l'ordre des lignes à égalité (même date...) n'est pas fixe
            et une ligne peut apparaître sur deux pages de la liste ou sur aucune. """
        resultats = super(MyDatatable, self).sort(queryset)
        if isinstance(resultats, QuerySet):
            resultats = resultats.order_by(*resultats.query.order_by, "pk")
        return resultats

    def _get_current_page(self):
        """ Optimisation : recherche d'abord les ID des lignes de la page, puis charge uniquement ces lignes.
            La requête d'origine applique un DISTINCT sur toutes les colonnes et toutes les tables jointes, ce qui oblige
            la base à construire la liste entière pour n'afficher qu'une page. """
        if self.config["page_length"] == -1 or not isinstance(self._records, QuerySet) or not isinstance(self.object_list, QuerySet):
            return super(MyDatatable, self)._get_current_page()
        debut = self.config["start_offset"]
        liste_pk = list(self._records.select_related(None).prefetch_related(None).values_list("pk", flat=True)[debut:debut + self.config["page_length"]])
        lignes = {ligne.pk: ligne for ligne in self.object_list.filter(pk__in=liste_pk)}
        return [lignes[pk] for pk in liste_pk if pk in lignes]

    def get_record_data(self, obj):
        """ Echappe les valeurs brutes des colonnes (champs du modèle) pour éviter l'injection de code HTML.
            Les colonnes calculées par une fonction (processor) produisent leur propre HTML et doivent échapper leurs données. """
        data = super(MyDatatable, self).get_record_data(obj)
        for index, (nom, column) in enumerate(self.columns.items()):
            valeur = data.get(str(index))
            if valeur is not None and not self.get_processor_method(column, index):
                data[str(index)] = conditional_escape(valeur)
        return data

    def Echapper(self, valeur=None):
        """ Échappe une valeur renvoyée par une colonne calculée (à utiliser pour toute donnée saisie par un utilisateur ou une famille) """
        return utils_texte.Echapper(valeur)

    def Create_boutons_actions(self, liste_boutons=[]):
        # Les boutons sont déjà du HTML construit (et échappé) par Create_bouton : simple assemblage
        return mark_safe("&nbsp;".join(liste_boutons))

    def Create_bouton_imprimer(self, url=None, title="Imprimer"):
        return self.Create_bouton(url=url, title=title, icone="fa-file-pdf-o")

    def Create_bouton_word(self, url=None, title="Fusionner vers un fichier Word"):
        return self.Create_bouton(url=url, title=title, icone="fa-file-word-o")

    def Create_bouton_modifier(self, url=None, title="Modifier"):
        return self.Create_bouton(url=url, title=title, icone="fa-pencil")

    def Create_bouton_supprimer(self, url=None, title="Supprimer"):
        return self.Create_bouton(url=url, title=title, icone="fa-times")

    def Create_bouton_dupliquer(self, url=None, title="Dupliquer"):
        return self.Create_bouton(url=url, title=title, icone="fa-copy")

    def Create_bouton(self, url=None, title="", icone="fa-copy", args=""):
        """ url, title et icone sont échappés. args contient des attributs HTML supplémentaires écrits dans le code (ex : target="_blank") """
        return format_html("""<a type='button' class='btn btn-default btn-xs' href='{}' title='{}' {}><i class="fa fa-fw {}"></i></a>""", url, title, mark_safe(args), icone)

    def Get_actions_standard(self, instance, *args, **kwargs):
        view = kwargs["view"]
        html = [
            self.Create_bouton_modifier(url=reverse(view.url_modifier, args=[instance.pk])),
            self.Create_bouton_supprimer(url=reverse(view.url_supprimer, args=[instance.pk])),
        ]
        return self.Create_boutons_actions(html)

    def Formate_montant_standard(self, instance, **kwargs):
        return "%0.2f" % kwargs.get("default_value", 0.0)

    def Init_dict_parents(self):
        # Importation initiale des parents
        if not hasattr(self, "dict_parents"):
            self.dict_parents = {}
            self.liste_enfants = set()
            for rattachement in Rattachement.objects.filter(categorie__in=(1, 2)).select_related("individu").only(
                "categorie", "famille_id", "individu_id", "individu__prenom", "individu__tel_mobile", "individu__mail"
            ):
                if rattachement.categorie == 1:
                    self.dict_parents.setdefault(rattachement.famille_id, [])
                    self.dict_parents[rattachement.famille_id].append(rattachement.individu)
                if rattachement.categorie == 2:
                    self.liste_enfants.add((rattachement.famille_id, rattachement.individu_id))

    def Calc_tel_parents(self, idfamille=None, idindividu=None):
        self.Init_dict_parents()
        liste_tel = []
        if (idfamille, idindividu) in self.liste_enfants:
            for individu in self.dict_parents.get(idfamille, []):
                if individu.tel_mobile and individu.pk != idindividu:
                    liste_tel.append("%s : %s" % (individu.prenom, individu.tel_mobile))
        return " | ".join(liste_tel)

    def Calc_mail_parents(self, idfamille=None, idindividu=None):
        self.Init_dict_parents()
        liste_mail = []
        if (idfamille, idindividu) in self.liste_enfants:
            for individu in self.dict_parents.get(idfamille, []):
                if individu.mail and individu.pk != idindividu:
                    liste_mail.append("%s : %s" % (individu.prenom, individu.mail))
        return " | ".join(liste_mail)
