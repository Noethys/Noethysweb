# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from core.views.mydatatableview import MyDatatable, columns, helpers
from individus.views.inscriptions_liste import Liste_base, Datatable_regroupement
from individus.utils import utils_inscriptions_activite as moteur


class Liste(Liste_base):
    """ Liste des inscriptions : statut En attente """
    statut = "attente"
    titre = "Inscriptions en attente"
    regroupement = True
    description_liste = "Demandes à traiter, classées par activité et par groupe dans l'ordre de la file d'attente. La colonne Place indique si la demande peut être validée sans dépasser le nombre maximal d'inscrits."

    class datatable_class(Datatable_regroupement):
        statut = "attente"
        rang = columns.TextColumn("Rang", sources=None, processor="Get_rang")
        place = columns.TextColumn("Place", sources=None, processor="Get_place")

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ["check", "idinscription", "regroupement", "rang", "individu", "date_naiss", "age", "famille", "responsables", "tel_parents", "mail_parents", "mail_famille",
                       "activite", "groupe", "categorie_tarif", "individu_ville", "famille_ville", "date_debut", "date_fin", "place", "actions"]
            hidden_columns = ["idinscription", "regroupement", "date_naiss", "age", "famille", "tel_parents", "mail_parents", "mail_famille", "activite", "groupe", "categorie_tarif",
                              "individu_ville", "famille_ville", "date_fin"]
            page_length = 100
            processors = {
                "date_debut": helpers.format_date("%d/%m/%Y"),
                "date_fin": helpers.format_date("%d/%m/%Y"),
            }
            labels = {
                "date_debut": "Début",
                "date_fin": "Fin",
            }
            ordering = ["idinscription"]

        def Get_file(self, instance=None):
            if not hasattr(self, "dict_file"):
                self.dict_file = moteur.Get_file_attente({ligne.activite for ligne in self.lignes_page})
            return self.dict_file.get(instance.pk, ("", False))

        def Get_rang(self, instance, *args, **kwargs):
            return "<span class='ia-rang'>%s</span>" % self.Get_file(instance)[0]

        def Get_place(self, instance, *args, **kwargs):
            if self.Get_file(instance)[1]:
                return "<span class='ia-pastille ia-vert'><i class='fa fa-check' aria-hidden='true'></i> Disponible</span>"
            return "<span class='ia-pastille ia-orange'><i class='fa fa-ban' aria-hidden='true'></i> Complet</span>"

        def Get_actions_speciales(self, instance, *args, **kwargs):
            return self.Get_boutons_traitement(instance, kwargs["view"], boutons=[("ok", "fa-check text-success", "Valider"), ("refus", "fa-times text-danger", "Refuser")])
