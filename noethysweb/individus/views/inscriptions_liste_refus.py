# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from core.views.mydatatableview import MyDatatable, columns, helpers
from individus.views.inscriptions_liste import Liste_base, Datatable_regroupement


class Liste(Liste_base):
    """ Liste des inscriptions : statut Refusées """
    statut = "refus"
    titre = "Inscriptions refusées"
    regroupement = True
    description_liste = "Demandes refusées, classées par activité et par groupe. Vous pouvez remettre une demande en attente ou la valider."

    class datatable_class(Datatable_regroupement):
        statut = "refus"

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ["check", "idinscription", "regroupement", "individu", "date_naiss", "age", "famille", "responsables", "tel_parents", "mail_parents", "mail_famille",
                       "activite", "groupe", "categorie_tarif", "individu_ville", "famille_ville", "date_debut", "date_fin", "actions"]
            hidden_columns = ["idinscription", "regroupement", "date_naiss", "age", "famille", "tel_parents", "mail_parents", "mail_famille", "activite", "groupe",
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

        def Get_actions_speciales(self, instance, *args, **kwargs):
            return self.Get_boutons_traitement(instance, kwargs["view"], boutons=[("attente", "fa-hourglass-2 ia-icone-attente", "Remettre en attente")], autres=[("ok", "fa-check", "Valider")])
