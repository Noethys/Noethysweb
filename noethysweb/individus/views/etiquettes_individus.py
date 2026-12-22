# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.urls import reverse_lazy, reverse
from core.views import crud
from core.models import Individu
from core.views.mydatatableview import MyDatatable, columns, helpers
from individus.views import etiquettes
from individus.utils import utils_anonymisation



class Liste(etiquettes.Page, crud.Liste):
    description_liste = "Imprimez des étiquettes ou des badges pour les individus (porte-manteaux, badges nominatifs...). Cochez les individus souhaités, choisissez un modèle de document et le format de la page, puis générez le PDF. Les modèles se créent dans le menu Paramétrage > Modèles > Modèles de documents."
    model = Individu

    def get_queryset(self):
        return Individu.objects.filter(self.Get_filtres("Q")).exclude(utils_anonymisation.Conditions_individus_anonymes())

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)
        context['active_checkbox'] = True
        context['bouton_supprimer'] = False
        return context

    class datatable_class(MyDatatable):
        filtres = ["igenerique:pk",]
        check = columns.CheckBoxSelectColumn(label="")
        rue_resid = columns.TextColumn("Rue", processor='Get_rue_resid')
        cp_resid = columns.TextColumn("CP", processor='Get_cp_resid')
        ville_resid = columns.TextColumn("Ville",  sources=None, processor='Get_ville_resid')

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ['check', "idindividu", "nom", "prenom", "rue_resid", "cp_resid", "ville_resid"]
            ordering = ["nom", "prenom"]

        def Get_rue_resid(self, instance, *args, **kwargs):
            return self.Echapper(instance.rue_resid)

        def Get_cp_resid(self, instance, *args, **kwargs):
            return self.Echapper(instance.cp_resid)

        def Get_ville_resid(self, instance, *args, **kwargs):
            return self.Echapper(instance.ville_resid)
