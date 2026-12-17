# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime, json, re
from django import forms
from django.core.exceptions import ValidationError
from django.forms.utils import flatatt
from django.forms.widgets import Widget, Textarea, ClearableFileInput, FileInput, SelectMultiple, TextInput
from django.template import loader
from django.template.loader import render_to_string
from django.utils.safestring import mark_safe
from django.conf import settings
from crispy_forms.layout import LayoutObject, TEMPLATE_PACK
from core.utils import utils_dates
from core.models import Activite, TypeGroupeActivite, Groupe, Organisateur


class DatePickerWidget(Widget):
    template_name = 'core/widgets/datepicker.html'

    class Media:
        css = {"all": ("lib/datepicker/css/bootstrap-datepicker3.min.css",)}
        js = ("lib/datepicker/js/bootstrap-datepicker.min.js", "lib/datepicker/locales/bootstrap-datepicker.fr.min.js", "lib/moment/moment.min.js")

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        try:
            value = utils_dates.ConvertDateToFR(value)
        except:
            pass

        if "aria-describedby" in attrs:
            context["aria_describedby"] = attrs["aria-describedby"]

        if value and context.get("multidate", False):
            if ";" in value:
                context['dates'] = value.split(";")
            else:
                context['dates'] = [str(utils_dates.ConvertDateToDate(value)),]

        if value is not None:
            if isinstance(value, str) and len(value) == 10:
                value = datetime.datetime.strptime(value, "%d/%m/%Y")
            context['value'] = value

        if 'format' not in context:
            context['format'] = 'dd/mm/yyyy'
        context['djformat'] = settings.DATE_FORMAT

        # Identifiant utilisable dans les noms de fonctions JS (Ex : id_forfait-0-date dans un formset)
        context['id_js'] = str(context.get("id", "")).replace("-", "_")
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))

    def value_from_datadict(self, data, files, name):
        date_str = data.get(name, None)
        if date_str:
            if ";" in date_str:
                return date_str
            if "/" in date_str:
                return utils_dates.ConvertDateFRtoDate(date_str)
            if "-" in date_str:
                return utils_dates.ConvertDateENGtoDate(date_str)
        return None


class MonthPickerWidget(Widget):
    template_name = 'core/widgets/monthpicker.html'

    class Media:
        css = {"all": ("lib/datepicker/css/bootstrap-datepicker3.min.css",)}
        js = ("lib/datepicker/js/bootstrap-datepicker.min.js", "lib/datepicker/locales/bootstrap-datepicker.fr.min.js")

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value is not None:
            context['value'] = value
        context['djformat'] = settings.DATE_FORMAT
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))


class TimePickerWidget(Widget):
    template_name = 'core/widgets/timepicker.html'

    class Media:
        css = {"all": ("lib/timepicker/bootstrap-timepicker.min.css",)}
        js = ("lib/timepicker/bootstrap-timepicker.min.js",)

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value is not None:
            context['value'] = value
        if 'format' not in context:
            context['format'] = 'HH:ii P'
        context['djformat'] = settings.TIME_FORMAT
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))


class DateTimePickerWidget(Widget):
    template_name = 'core/widgets/datetimepicker.html'

    class Media:
        css = {"all": ("lib/datetimepicker/css/bootstrap-datetimepicker.min.css",)}
        js = ("lib/datetimepicker/js/bootstrap-datetimepicker.min.js", "lib/datetimepicker/js/locales/bootstrap-datetimepicker.fr.js")

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if isinstance(value, str):
            # Valeur texte (saisie invalide renvoyée par value_from_datadict ou valeur initiale) : conversion si possible, sinon affichage tel quel
            try:
                value = forms.DateTimeField().to_python(value.strip()) if value.strip() else None
            except ValidationError:
                context['value_brute'] = value
                value = None
        if value is not None:
            context['value'] = value
        if 'format' not in context:
            context['format'] = 'dd/mm/yyyy hh:ii'
        if context.get("afficher_secondes", False):
            context['format'] = 'dd/mm/yyyy hh:ii:ss'
        context['djformat'] = settings.DATETIME_FORMAT
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))

    def value_from_datadict(self, data, files, name):
        date = data.get(name, None)
        if not date:
            return None
        format = "%d/%m/%Y %H:%M:%S" if len(date) == 19 else "%d/%m/%Y %H:%M"
        try:
            return datetime.datetime.strptime(date, format)
        except ValueError:
            # Saisie invalide : le texte est renvoyé tel quel pour que le champ lève une erreur de validation (au lieu d'une erreur 500)
            return date


class DateHeureWidget(Widget):
    """ Date et heure dans deux champs : calendrier habituel (DatePickerWidget) + heure à choisir dans une grille ou à saisir (8h15, 8:15, 815...).
        L'attribut heure_defaut définit l'heure proposée quand la date est vide. """
    template_name = 'core/widgets/date_heure.html'

    @property
    def media(self):
        return DatePickerWidget().media + forms.Media(css={"all": ("css/date_heure.css",)}, js=("js/date_heure.js",))

    @staticmethod
    def Convertir_heure(texte):
        """ Renvoie un objet time ou None si la saisie est invalide """
        resultat = re.match(r"^([0-9]{1,2}?)\s*[:hH]?\s*([0-9]{2})?(?::[0-9]{2})?$", (texte or "").strip())
        try:
            return datetime.time(int(resultat.group(1)), int(resultat.group(2) or 0)) if resultat else None
        except ValueError:
            return None

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs, **(attrs or {}))
        date, heure = None, context.get("heure_defaut", "")
        if isinstance(value, str):
            # Saisie invalide renvoyée par value_from_datadict : la partie valide est conservée
            texte_date, _, heure = value.strip().partition(" ")
            try:
                date = datetime.datetime.strptime(texte_date, "%d/%m/%Y").date()
            except ValueError:
                pass
        elif value:
            date, heure = value.date(), value.strftime("%H:%M")
        attrs_date = {cle: context[cle] for cle in ("id", "class", "required", "disabled", "aria-describedby") if cle in context}
        context.update({"name": name, "heure": heure, "html_date": DatePickerWidget().render(name, date, attrs_date)})
        return context

    def render(self, name, value, attrs=None, renderer=None):
        return mark_safe(loader.render_to_string(self.template_name, self.get_context(name, value, attrs)))

    def value_from_datadict(self, data, files, name):
        texte_date = (data.get(name) or "").strip()
        if not texte_date:
            return None
        texte_heure = (data.get("%s_heure" % name) or "").strip()
        heure = self.Convertir_heure(texte_heure or self.attrs.get("heure_defaut", "00:00"))
        try:
            return datetime.datetime.combine(datetime.datetime.strptime(texte_date, "%d/%m/%Y").date(), heure)
        except (ValueError, TypeError):
            # Le texte est renvoyé tel quel pour que le champ lève une erreur de validation
            return "%s %s" % (texte_date, texte_heure)


class ColorPickerWidget(Widget):
    template_name = 'core/widgets/colorpicker.html'

    class Media:
        css = {"all": ("lib/colorpicker/bootstrap-colorpicker.min.css",)}
        js = ("lib/colorpicker/bootstrap-colorpicker.min.js",)

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value is not None:
            context['value'] = value
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))


class CKEditorWidget(Textarea):

    template_name = 'core/widgets/ckeditor.html'

    def get_context(self, name, value, attrs=None):
        self.attrs['flatatt'] = flatatt(self.attrs)
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value is not None:
            context['value'] = value
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))



class Telephone(Widget):
    template_name = 'core/widgets/telephone.html'

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value is not None:
            context['value'] = value
        context["TELEPHONE_FORMAT_FR"] = settings.TELEPHONE_FORMAT_FR
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))


class DateMask(Widget):
    template_name = 'core/widgets/date_mask.html'

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value is not None:
            context['value'] = value
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))


class Rue(Widget):
    template_name = 'core/widgets/rue.html'

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context["name"] = name
        if value is not None:
            context["value"] = value
        # Récupération des coordonnées GPS de l'organisateur pour une meilleure précision des réponses de l'API adresse
        from core.utils import utils_adresse
        context["gps_organisateur"] = utils_adresse.Get_gps_organisateur()
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))


class Ville(Widget):
    template_name = 'core/widgets/ville.html'

    # class Media:
    #     js = ("lib/jqueryui/jquery-ui.min.js",)

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value is not None:
            context['value'] = value
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))


class CodePostal(Widget):
    template_name = 'core/widgets/codepostal.html'

    # class Media:
    #     js = ("lib/jqueryui/jquery-ui.min.js",)

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value is not None:
            context['value'] = value
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))


class Formset(LayoutObject):
    template = "core/widgets/formset.html"

    def __init__(self, formset_name_in_context, template=None):
        self.formset_name_in_context = formset_name_in_context
        self.fields = []
        if template:
            self.template = template

    def render(self, *args, **kwargs):
        """ Arguments ci-dessus différents selon versions de crispy :
        avec django-crispy-forms 1.x : form, form_style, context, template_pack=TEMPLATE_PACK
        avec django-crispy-forms 2.x : form, context, template_pack=TEMPLATE_PACK
        """
        context = args[-1]
        formset = context[self.formset_name_in_context]
        return render_to_string(self.template, {'formset': formset})


class SliderWidget(Widget):
    template_name = 'core/widgets/slider.html'

    class Media:
        css = {"all": ("lib/bootstrap-slider/css/bootstrap-slider.min.css",)}
        js = ("lib/bootstrap-slider/bootstrap-slider.min.js",)

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value is not None:
            context['value'] = value
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))


class Select_avec_commandes(Widget):
    template_name = 'core/widgets/select_avec_commandes.html'

    class Media:
        css = {"all": ("lib/select2/css/select2.min.css",)}
        js = ("django_select2/django_select2.js", "lib/select2/js/select2.min.js", "lib/select2/js/i18n/fr.js")

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        context['choices'] = self.choices
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value:
            context['value'] = int(value)
        if "donnees_extra" not in context:
            context['donnees_extra'] = {}
        context['donnees_extra'] = json.dumps(context['donnees_extra'])
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))


class Select_avec_commandes_form(Widget):
    template_name = 'core/widgets/select_avec_commandes_form.html'

    class Media:
        css = {"all": ("lib/select2/css/select2.min.css",)}
        js = ("django_select2/django_select2.js", "lib/select2/js/select2.min.js", "lib/select2/js/i18n/fr.js")

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        context['choices'] = self.choices
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value:
            context['value'] = int(value)
        if "donnees_extra" not in context:
            context['donnees_extra'] = {}
        if "afficher_bouton_ajouter" not in context:
            context['afficher_bouton_ajouter'] = True
        context['donnees_extra'] = json.dumps(context['donnees_extra'])
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))


class Select_avec_commandes_advanced(Widget):
    template_name = 'core/widgets/select_avec_commandes_advanced.html'

    class Media:
        css = {"all": ("lib/select2/css/select2.min.css",)}
        js = ("django_select2/django_select2.js", "lib/select2/js/select2.min.js", "lib/select2/js/i18n/fr.js")

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        context['choices'] = self.choices
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value:
            context['value'] = int(value)
        if "donnees_extra" not in context:
            context['donnees_extra'] = {}
        if "afficher_bouton_ajouter" not in context:
            context['afficher_bouton_ajouter'] = True
        context['donnees_extra'] = json.dumps(context['donnees_extra'])
        context["url_ajax"] = "ajax_select_avec_commandes_advanced"
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))


class Select_many_avec_plus(SelectMultiple):
    template_name = 'core/widgets/select_many_avec_plus.html'

    class Media:
        css = {"all": ("lib/select2/css/select2.min.css",)}
        js = ("django_select2/django_select2.js", "lib/select2/js/select2.min.js", "lib/select2/js/i18n/fr.js")

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        context['choices'] = self.choices
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        context['selections'] = value
        if "donnees_extra" not in context:
            context['donnees_extra'] = {}
        if "afficher_bouton_ajouter" not in context:
            context['afficher_bouton_ajouter'] = True
        context['donnees_extra'] = json.dumps(context['donnees_extra'])
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))



class DateRangePickerWidget(Widget):
    template_name = 'core/widgets/daterangepicker.html'

    class Media:
        css = {"all": ("lib/daterangepicker/daterangepicker.css",)}
        js = ("lib/moment/moment.min.js", "lib/daterangepicker/daterangepicker.js")

    def get_context(self, name, value, attrs=None):
        if value and ";" in value:
            date_debut, date_fin = value.split(";")
            date_debut = utils_dates.ConvertDateToFR(date_debut)
            date_fin = utils_dates.ConvertDateToFR(date_fin)
            value = "%s - %s" % (date_debut, date_fin)
        context = dict(self.attrs.items())
        attrs["auto_application"] = "true" if attrs.get("auto_application", False) else "false"
        attrs["afficher_periodes_predefinies"] = attrs.get("afficher_periodes_predefinies", True)
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value is not None:
            context['value'] = value
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))

    def value_from_datadict(self, data, files, name):
        """ Convertit la période de datesfr en date python """
        try:
            periodestr = data.get(name)
            date_debut, date_fin = periodestr.split("-")
            date_debut = utils_dates.ConvertDateFRtoDate(date_debut)
            date_fin = utils_dates.ConvertDateFRtoDate(date_fin)
            return "%s;%s" % (date_debut, date_fin)
        except:
            return None



class SelectionActivitesWidget(Widget):
    template_name = 'core/widgets/selection_activites.html'
    request = None

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        context['id'] = attrs.get("id", 0)
        context['selection'] = {"type": "groupes_activites", "ids": []}
        context.setdefault('afficher_colonne_detail', True)
        if value:
            try:
                # Si la valeur importée est un JSON
                context['selection'] = json.loads(value)
            except:
                # Si la valeur importée est un str
                if ":" in value:
                    type_selection, valeurs = value.split(":")
                    context['selection'] = {"type": type_selection, "ids": [int(x) for x in valeurs.split(";")]}

        context['groupes_activites'] = TypeGroupeActivite.objects.filter(structure__in=self.request.user.structures.all()).order_by("nom")
        context['activites'] = Activite.objects.filter(structure__in=self.request.user.structures.all()).order_by("-date_fin", "nom")
        if context.get("afficher_groupes", False):
            context['groupes'] = {}
            for groupe in Groupe.objects.select_related('activite').filter(activite__structure__in=self.request.user.structures.all()).order_by("ordre"):
                context['groupes'].setdefault(groupe.activite, [])
                context['groupes'][groupe.activite].append(groupe)
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))

    def value_from_datadict(self, data, files, name):
        if isinstance(data, list):
            choix_activites = None
            dict_valeurs = {}
            for dict_temp in data:
                if dict_temp["name"] == "choix_activites":
                    choix_activites = dict_temp["value"]
                if dict_temp["name"] in ["liste_groupes_activites", "liste_activites", "liste_groupes"]:
                    dict_valeurs.setdefault(dict_temp["name"].replace("liste_", ""), [])
                    dict_valeurs[dict_temp["name"].replace("liste_", "")].append(int(dict_temp["value"]))
            return json.dumps({"type": choix_activites, "ids": dict_valeurs.get(choix_activites, [])})
        else:
            if data.get("choix_activites") == "toutes":
                return json.dumps({"type": "toutes", "ids": []})
            if data.get("choix_activites") == "groupes_activites":
                return json.dumps({"type": "groupes_activites", "ids": [int(x) for x in data.getlist("liste_groupes_activites", [])]})
            if data.get("choix_activites") == "activites":
                return json.dumps({"type": "activites", "ids": [int(x) for x in data.getlist("liste_activites", [])]})
            if data.get("choix_activites") == "groupes":
                return json.dumps({"type": "groupes", "ids": [int(x) for x in data.getlist("liste_groupes", [])]})


class CheckDateWidget(Widget):
    template_name = 'core/widgets/checkdate.html'

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value is not None:
            context['value'] = value
            etat = ""
        else:
            etat = "disabled"
        id = attrs.get("id")
        widget_date = DatePickerWidget(attrs={"id": id, "class": "datepickerwidget check_date", "disabled": etat})
        context['widget_date'] = widget_date.render(name=name, value=value)
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))


# class CheckDateRangePickerWidget(Widget):
#     template_name = 'core/widgets/checkdaterangepicker.html'
#
#     class Media:
#         css = {"all": ("lib/daterangepicker/daterangepicker.css",)}
#         js = ("lib/moment/moment.min.js", "lib/daterangepicker/daterangepicker.js")
#
#     def get_context(self, name, value, attrs=None):
#         context = dict(self.attrs.items())
#         if attrs is not None:
#             context.update(attrs)
#         context['name'] = name
#         if value is not None:
#             context['value'] = value
#             etat = ""
#         else:
#             etat = "disabled"
#         id = attrs.get("id")
#         widget_date = DateRangePickerWidget(attrs={"id": id, "class": "daterangepickerwidget check_date form-control", "disabled": etat})
#         context['widget_date'] = widget_date.render(name=name, value=value)
#         return context
#
#     def render(self, name, value, attrs=None, renderer=None):
#         context = self.get_context(name, value, attrs)
#         return mark_safe(loader.render_to_string(self.template_name, context))
#
#     def value_from_datadict(self, data, files, name):
#         """ Convertit la période de datesfr en date python """
#         try:
#             periodestr = data.get(name)
#             date_debut, date_fin = periodestr.split("-")
#             date_debut = utils_dates.ConvertDateFRtoDate(date_debut)
#             date_fin = utils_dates.ConvertDateFRtoDate(date_fin)
#             return "%s;%s" % (date_debut, date_fin)
#         except:
#             return None


class FormIntegreWidget(Widget):
    template_name = 'core/widgets/form_integre.html'

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value is not None:
            context['value'] = value
        if "hauteur" not in context:
            context["hauteur"] = 200
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))


class Profil_configuration(Widget):
    template_name = 'core/widgets/profil_configuration.html'
    request = None

    def __init__(self, attrs=None):
        super(Profil_configuration, self).__init__(attrs)
        # Déclare le couple catégorie / module : seuls les modules déclarés peuvent enregistrer un profil
        from core.views.profil_configuration import MODULES_AUTORISES
        if attrs and attrs.get("categorie") and attrs.get("module"):
            MODULES_AUTORISES.add((attrs["categorie"], attrs["module"]))

    def get_context(self, name, value, attrs=None):
        from core.views import profil_configuration
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        try:
            context['value'] = int(str(value)) if value not in (None, "") else None
        except (TypeError, ValueError):
            context['value'] = None

        # Liste des profils avec leur visibilité
        queryset = getattr(self.choices, "queryset", None)
        profils = []
        if queryset is not None:
            for parametre in queryset.select_related("structure", "utilisateur"):
                portee = profil_configuration.Get_portee(parametre)
                profils.append({"id": parametre.pk, "nom": parametre.nom, "portee": portee, "structure": parametre.structure.nom if parametre.structure else "",
                                "auteur": parametre.utilisateur_id == self.request.user.pk if self.request else False})
        context['profils'] = json.dumps(profils)
        context['structures'] = json.dumps([{"id": structure.pk, "nom": structure.nom} for structure in self.request.user.structures.all().order_by("nom")]) if self.request else "[]"

        # Profil par défaut : chargé automatiquement à l'ouverture de la page (requête GET sans profil sélectionné)
        id_defaut = profil_configuration.Get_id_profil_defaut(self.request, context.get("categorie")) if self.request else None
        context['id_defaut'] = json.dumps(id_defaut)
        context['charger_defaut'] = json.dumps(bool(id_defaut and not context['value'] and self.request.method == "GET"))

        # Le profil vient-il d'être appliqué par le serveur (ouverture de la page ou application explicite) ?
        context['profil_applique'] = json.dumps(bool(self.request and (self.request.method == "GET" or self.request.POST.get("application_profil"))))

        # Paramètres qui ne font pas partie du profil (ignorés pour détecter les modifications)
        # Les champs propres au widget (profil sélectionné, demande d'application) et le jeton CSRF ne sont jamais des paramètres du profil
        ignorer = list(context.get("ignorer", ["periode", "date", "dates", "date_debut", "date_fin", "date_situation"]))
        context['ignorer'] = json.dumps(ignorer + [name, "application_profil", "csrfmiddlewaretoken"])
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))


class Selection_image(ClearableFileInput):
    template_name = 'core/widgets/selection_image.html'

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value is not None:
            context['value'] = value
        if "masquer_image" not in context:
            context["masquer_image"] = False
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))



class Crop_image(ClearableFileInput):
    template_name = 'core/widgets/crop_image.html'

    class Media:
        css = {"all": ("lib/cropper/cropper.min.css",)}
        js = ("lib/cropper/cropper.min.js",)

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value is not None:
            context['value'] = value
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))


class Selection_fichier(FileInput):
    template_name = 'core/widgets/selection_fichier.html'

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value is not None:
            context['value'] = value
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))


class Select_activite(Widget):
    template_name = 'core/widgets/select_activite.html'

    class Media:
        css = {"all": ("lib/select2/css/select2.min.css",)}
        js = ("django_select2/django_select2.js", "lib/select2/js/select2.min.js", "lib/select2/js/i18n/fr.js")

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        if "request" in self.attrs:
            context["activites"] = Activite.objects.filter(structure__in=self.attrs["request"].user.structures.all()).order_by("-date_fin", "nom")
        else:
            context["activites"] = []
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value:
            context['value'] = int(value)
        if "afficher_tout" not in context:
            context['afficher_tout'] = False
        # Si la valeur actuelle (sélection en cours, y compris après un rejet du formulaire pour
        # cause de validation) correspond à une activité obsolète, la case "Afficher les activités
        # obsolètes" doit rester cochée : sinon l'option correspondante est rendue "disabled" alors
        # qu'elle est justement celle sélectionnée.
        if context.get('value') and not context['afficher_tout']:
            activite_selectionnee = next((activite for activite in context["activites"] if activite.pk == context['value']), None)
            if activite_selectionnee and not activite_selectionnee.Is_active():
                context['afficher_tout'] = True
        if "donnees_extra" not in context:
            context['donnees_extra'] = {}
        context['donnees_extra'] = json.dumps(context['donnees_extra'])
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))


class Selection_avec_icone(Widget):
    template_name = "core/widgets/selection_avec_icone.html"

    class Media:
        css = {"all": ("lib/select2/css/select2.min.css",)}
        js = ("django_select2/django_select2.js", "lib/select2/js/select2.min.js", "lib/select2/js/i18n/fr.js")

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        context['choices'] = self.choices
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value is not None:
            context['value'] = value
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))

    def value_from_datadict(self, data, files, name):
        valeur = data.get(name)
        if valeur == "None": return None
        return valeur


class Selection_avec_description(Widget):
    template_name = "core/widgets/selection_avec_description.html"

    class Media:
        css = {"all": ("lib/select2/css/select2.min.css",)}
        js = ("django_select2/django_select2.js", "lib/select2/js/select2.min.js", "lib/select2/js/i18n/fr.js")

    def get_context(self, name, value, attrs=None):
        context = dict(self.attrs.items())
        context['choices'] = self.choices
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if value is not None:
            context['value'] = value
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))

    def value_from_datadict(self, data, files, name):
        valeur = data.get(name)
        if valeur == "None": return None
        return valeur


class IbanWidget(TextInput):
    """ Champ IBAN. Si un IBAN est déjà enregistré (valeur_actuelle), il n'est jamais envoyé au navigateur :
        seuls ses 4 derniers caractères sont affichés en lecture seule et un bouton Modifier permet d'en saisir un nouveau. """
    template_name = "core/widgets/champ_iban.html"
    valeur_actuelle = None

    def value_from_datadict(self, data, files, name):
        # Champ masqué non modifié : il n'est pas posté, on conserve l'IBAN enregistré
        if self.valeur_actuelle and name not in data:
            return self.valeur_actuelle
        return super().value_from_datadict(data, files, name)

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        masque = bool(self.valeur_actuelle) and context["widget"]["value"] == str(self.valeur_actuelle)
        context["widget"]["masque"] = masque
        if masque:
            from core.utils import utils_texte
            from facturation.utils import utils_prelevements
            context["widget"]["value"] = None
            context["widget"]["valeur_masquee"] = utils_texte.Masquer_iban(self.valeur_actuelle, caractere="•")
            context["widget"]["valide"] = utils_prelevements.CheckIBAN(self.valeur_actuelle)
        return context


class BicWidget(TextInput):
    template_name = "core/widgets/champ_bic.html"


class SelecteurModelesPlanningWidget(SelectMultiple):
    """ Sélecteur compact de modèles de planning des collaborateurs (recherche, récents, restrictions) """
    template_name = "core/widgets/selecteur_modeles_planning.html"

    def use_required_attribute(self, initial):
        return False

    def get_context(self, name, value, attrs=None):
        context = super().get_context(name, value, attrs)
        context["collaborateurs_selector"] = self.attrs.get("collaborateurs_selector", "")
        context["idcollaborateur"] = self.attrs.get("idcollaborateur", 0) or 0
        return context
