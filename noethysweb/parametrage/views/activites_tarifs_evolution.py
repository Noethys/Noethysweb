# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json
from django import forms
from django.contrib import messages
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.views.generic import TemplateView
from core.models import Prestation
from core.utils import utils_dates, utils_historique
from core.widgets import DatePickerWidget
from parametrage.utils.utils_evolution_tarifs import ErreurEvolution, Evolution, Get_date_defaut
from parametrage.views.activites import Onglet


class Formulaire(forms.Form):
    date = forms.DateField(label="À partir du", required=True, widget=DatePickerWidget(attrs={"class": "form-control"}))


class View(Onglet, TemplateView):
    template_name = "parametrage/activite_tarifs_evolution.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        evolution = Evolution(idactivite=self.Get_idactivite())
        context.update({
            "onglet_actif": "tarifs",
            "box_titre": "Faire évoluer les tarifs",
            "box_introduction": "Choisissez la date et l'évolution à appliquer, puis vérifiez les nouveaux montants : ils restent modifiables un par un. Un nouveau tarif sera créé pour chaque tarif coché, les tarifs actuels ne sont pas modifiés.",
            "idactivite": self.Get_idactivite(),
            "tarifs": list(evolution.tarifs.values()),
            "exclus": evolution.exclus,
        })
        context.setdefault("form", Formulaire(initial={"date": Get_date_defaut()}))
        context.setdefault("saisie", None)

        # Ouverture depuis un tarif : seul ce tarif est coché
        idtarif = self.request.GET.get("tarif", "")
        if idtarif:
            for tarif in context["tarifs"]:
                tarif.coche = str(tarif.pk) == idtarif
            context["tarif_indisponible"] = not any([tarif.coche for tarif in context["tarifs"]])
        return context

    def post(self, request, *args, **kwargs):
        # Les montants sont regroupés dans un seul champ pour ne pas dépasser le nombre maximal de champs d'un formulaire
        try:
            saisie = json.loads(request.POST.get("saisie", ""))
            selection = {int(idtarif): dict(montants) for idtarif, montants in dict(saisie["tarifs"]).items()}
        except (ValueError, TypeError, KeyError):
            saisie, selection = None, {}

        form = Formulaire(request.POST)
        try:
            if not form.is_valid():
                raise ErreurEvolution("Vous devez saisir une date valide")
            date = form.cleaned_data["date"]
            resultats = Evolution(idactivite=self.Get_idactivite()).Creer(date=date, selection=selection)
        except ErreurEvolution as erreur:
            messages.add_message(request, messages.ERROR, "%s. Aucun tarif n'a été créé." % erreur)
            return self.render_to_response(self.get_context_data(form=form, saisie=saisie))

        for ancien, nouveau in resultats:
            utils_historique.Ajouter(titre="Faire évoluer un tarif", detail="%s (évolution du tarif ID%d)" % (nouveau, ancien.pk), utilisateur=request.user, objet="Tarif", idobjet=nouveau.pk, classe="Tarif")
        messages.add_message(request, messages.SUCCESS, "%d nouveaux tarifs ont été créés" % len(resultats) if len(resultats) > 1 else "1 nouveau tarif a été créé")

        # Prestations déjà saisies après la date de changement
        nbre = Prestation.objects.filter(tarif__in=[ancien for ancien, nouveau in resultats], date__gte=date, facture__isnull=True).count()
        if nbre:
            messages.add_message(request, messages.WARNING, "%d prestation%s non facturée%s à partir du %s utilise%s encore les anciens tarifs. Lancez un recalcul depuis le menu Facturation > Recalculer des prestations." % (
                nbre, "s" if nbre > 1 else "", "s" if nbre > 1 else "", utils_dates.ConvertDateToFR(date), "nt" if nbre > 1 else ""))
        return HttpResponseRedirect(reverse("activites_tarifs_liste", kwargs={"idactivite": self.Get_idactivite()}))
