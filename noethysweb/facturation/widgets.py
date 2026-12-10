# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.forms.widgets import Widget, Textarea
from django.template import loader
from django.utils.safestring import mark_safe


class ChampAutomatiqueWidget(Widget):
    template_name = 'facturation/widgets/champ_automatique.html'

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

    def value_from_datadict(self, data, files, name):
        return data.get(name)
        # if data.get("checkbox_%s" % name) == "true":
        #     return "auto"
        # else:
        #     return data.get(name)


class ColonnesExportComptaWidget(Widget):
    """ Éditeur des colonnes de l'export générique des écritures comptables (liste JSON) """
    template_name = 'facturation/widgets/colonnes_export_compta.html'

    def get_context(self, name, value, attrs=None):
        import json
        from facturation.utils import utils_export_generique as moteur
        context = dict(self.attrs.items())
        if attrs is not None:
            context.update(attrs)
        context['name'] = name
        if isinstance(value, list):
            value = json.dumps(value)
        try:
            colonnes = moteur.Normaliser_colonnes(json.loads(value or "[]"))
        except (ValueError, TypeError):
            colonnes = []
        context['value'] = json.dumps(colonnes)
        context['sources'] = json.dumps([{"code": code, "label": label} for code, label, montant in moteur.SOURCES])
        context['variables'] = ", ".join("{%s}" % variable for variable in moteur.VARIABLES_GABARIT)
        return context

    def render(self, name, value, attrs=None, renderer=None):
        context = self.get_context(name, value, attrs)
        return mark_safe(loader.render_to_string(self.template_name, context))
