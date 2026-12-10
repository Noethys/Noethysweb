# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, logging
logger = logging.getLogger(__name__)
from django.http import JsonResponse, QueryDict
from django.contrib import messages
from django.views.generic import TemplateView
from django.template import Template, Context
from core.views.base import CustomView
from core.views import profil_configuration
from facturation.forms.export_ecritures_generique import Formulaire, CATEGORIE_PROFIL
from facturation.utils import utils_export_generique as moteur

PERMISSION = "core.export_ecritures_generique"


def get_data_profil(donnees=None, request=None):
    """ Données à mémoriser dans le profil de configuration (appelée par le widget Profil_configuration) """
    form = Formulaire(QueryDict(donnees), request=request)
    if not form.is_valid():
        return JsonResponse({"erreur": ["<b>%s</b> : %s " % (form.fields[nom_champ].label or nom_champ, erreur[0].message) for nom_champ, erreur in form.errors.as_data().items()]}, status=401)

    # La période et le profil ne font pas partie du profil
    data = form.cleaned_data
    [data.pop(key, None) for key in ["profil", "periode"]]
    data["colonnes"] = json.dumps(data["colonnes"])
    return data


def Get_exporter(request):
    """ Renvoie (exporter, nom du profil) ou une JsonResponse d'erreur """
    if not request.user.has_perm(PERMISSION):
        return JsonResponse({"erreur": "Vous n'avez pas accès à cet export"}, status=401)
    form = Formulaire(request.POST, request=request)
    if not form.is_valid():
        erreurs = ["%s : %s" % (form.fields[nom_champ].label or "Paramètres", erreur[0].message) for nom_champ, erreur in form.errors.as_data().items()]
        return JsonResponse({"erreur": "Veuillez corriger les paramètres. " + " ".join(erreurs)}, status=401)
    profil = form.cleaned_data.get("profil")
    return moteur.Exporter(request=request, options=form.cleaned_data), profil.nom if profil else ""


def Exporter(request):
    """ Génère le fichier d'export """
    resultat = Get_exporter(request)
    if isinstance(resultat, JsonResponse):
        return resultat
    exporter, nom_profil = resultat
    nom_fichier = exporter.Generer(nom_profil=nom_profil)
    if not nom_fichier:
        return JsonResponse({"erreur": " ".join(exporter.erreurs)}, status=401)
    return JsonResponse({"resultat": "ok", "nom_fichier": nom_fichier})


def Apercu(request):
    """ Premières lignes du fichier et contrôle des écritures """
    resultat = Get_exporter(request)
    if isinstance(resultat, JsonResponse):
        return resultat
    exporter, nom_profil = resultat
    donnees = exporter.Get_apercu()
    return JsonResponse({"html": Template(HTML_APERCU).render(Context(donnees))})


class View(CustomView, TemplateView):
    menu_code = "export_ecritures_generique"
    template_name = "facturation/export_ecritures_generique.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context['page_titre'] = "Export des écritures comptables"
        context['box_titre'] = "Export générique des écritures comptables"
        context['box_introduction'] = "Choisissez un profil ou partez d'un préréglage, adaptez le format et les colonnes au logiciel de comptabilité, puis cliquez sur Exporter. Enregistrez vos réglages dans un profil pour les retrouver la prochaine fois."
        context['presets'] = json.dumps([{"code": code, "label": preset["label"], "parametres": moteur.Get_preset(code)} for code, preset in moteur.PRESETS.items()])
        if "form" not in kwargs:
            context['form'] = Formulaire(request=self.request)

        # Application du profil de configuration (la période en cours est conservée)
        profil = profil_configuration.Get_profil(self.request, CATEGORIE_PROFIL, self.request.POST.get("profil")) if self.request.POST.get("profil") else None
        if profil and self.request.POST.get("application_profil"):
            try:
                donnees_profil = json.loads(profil.parametre or "{}")
            except ValueError:
                donnees_profil = {}
            if not isinstance(donnees_profil, dict) or not donnees_profil:
                donnees_profil = {}
                messages.add_message(self.request, messages.WARNING, "Le profil « %s » ne contient aucun paramètre enregistré. Réglez les paramètres puis choisissez « Enregistrer les modifications » dans le menu du profil." % profil.nom)
            donnees_profil.pop("periode", None)
            initial = self.request.POST.dict()
            initial.update(donnees_profil)
            initial["profil"] = profil.pk
            context['form'] = Formulaire(initial=initial, request=self.request)
        return context

    def post(self, request, **kwargs):
        # Le formulaire n'est envoyé en POST classique que pour appliquer un profil
        return self.render_to_response(self.get_context_data(form=Formulaire(initial=request.POST.dict(), request=self.request)))


HTML_APERCU = """
<div class="row mb-3">
    <div class="col-6 col-md-3"><div class="small text-muted">Pièces</div><div class="h5 mb-0">{{ controle.nbre_pieces }}</div></div>
    <div class="col-6 col-md-3"><div class="small text-muted">Lignes</div><div class="h5 mb-0">{{ controle.nbre_lignes }}</div></div>
    <div class="col-6 col-md-3"><div class="small text-muted">Total débit</div><div class="h5 mb-0">{{ controle.total_debit|floatformat:2 }}</div></div>
    <div class="col-6 col-md-3"><div class="small text-muted">Total crédit</div><div class="h5 mb-0">{{ controle.total_credit|floatformat:2 }}</div></div>
</div>
{% for erreur in erreurs %}<div class="alert alert-danger py-2">{{ erreur }}</div>{% endfor %}
{% if controle.desequilibres %}
    <div class="alert alert-warning py-2">
        <b>{{ controle.desequilibres|length }} pièce{{ controle.desequilibres|length|pluralize }} déséquilibrée{{ controle.desequilibres|length|pluralize }}</b> :
        {% for piece in controle.desequilibres|slice:":10" %}{{ piece.piece|default:"sans n°" }} (écart {{ piece.ecart|floatformat:2 }}){% if not forloop.last %}, {% endif %}{% endfor %}{% if controle.desequilibres|length > 10 %}…{% endif %}
    </div>
{% endif %}
{% if controle.sans_compte %}
    <div class="alert alert-warning py-2">
        <b>{{ controle.sans_compte|length }} ligne{{ controle.sans_compte|length|pluralize }} sans compte comptable</b>. Renseignez les codes dans le paramétrage ou un compte par défaut dans le profil.
        <ul class="mb-0 mt-1">{% for ligne in controle.sans_compte|slice:":10" %}<li>{{ ligne.type_piece }} {{ ligne.piece }} : {{ ligne.libelle }}</li>{% endfor %}</ul>
    </div>
{% endif %}
{% if not controle.nbre_lignes %}
    <p class="text-muted mb-0">Aucune écriture sur cette période.</p>
{% elif apercu.type == "tableau" %}
    <div class="table-responsive"><table class="table table-sm table-bordered small mb-0">
        {% if apercu.entete %}<thead><tr>{% for titre in apercu.entete %}<th>{{ titre }}</th>{% endfor %}</tr></thead>{% endif %}
        <tbody>{% for ligne in apercu.lignes %}<tr>{% for valeur in ligne %}<td>{{ valeur }}</td>{% endfor %}</tr>{% endfor %}</tbody>
    </table></div>
{% else %}
    <pre class="mb-0 p-2 border rounded" style="max-height: 400px; overflow: auto; font-size: 12px;">{{ apercu.texte }}</pre>
{% endif %}
{% if apercu.tronque %}<div class="small text-muted mt-1">Seules les premières lignes sont affichées. Le contrôle porte sur toutes les écritures.</div>{% endif %}
"""
