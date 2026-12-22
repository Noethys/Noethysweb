# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging, decimal
logger = logging.getLogger(__name__)
logging.getLogger("PIL").setLevel(logging.WARNING)
from django.db.models import Sum, Count
from reportlab.platypus import Spacer, Table, TableStyle
from core.utils.utils_pdf import Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from core.models import Depot, Reglement
from core.utils import utils_dates, utils_impression, utils_texte, utils_polices


class Impression(utils_impression.Impression):
    def Draw(self):
        # Importation du dépôt
        depot = Depot.objects.select_related("compte").get(pk=self.dict_donnees["iddepot"])

        # Recherche du tri de la liste
        tri_colonne = self.dict_donnees["tri_colonne"]
        if tri_colonne == "mode": tri = "mode__label"
        elif tri_colonne == "famille": tri = "famille__nom"
        elif tri_colonne == "payeur": tri = "payeur__nom"
        elif tri_colonne == "actions": tri = "famille__nom"
        else: tri = tri_colonne
        if self.dict_donnees["tri_sens"] == "desc":
            tri = "-" + tri

        # Importation des règlements
        reglements = Reglement.objects.select_related("famille", "mode", "emetteur", "payeur").filter(depot=depot).order_by(tri)

        # Préparation des polices
        style_defaut = ParagraphStyle(name="defaut", fontName=utils_polices.FONT_NORMAL, fontSize=7, spaceAfter=0, leading=9)
        style_centre = ParagraphStyle(name="centre", fontName=utils_polices.FONT_NORMAL, alignment=1, fontSize=7, spaceAfter=0, leading=9)
        style_titre = ParagraphStyle(name="titre", fontName=utils_polices.FONT_BOLD, alignment=1, fontSize=11, spaceAfter=0, leading=11)

        # Création du titre du document
        self.Insert_header()

        # Tableau de description du dépôt
        dataTableau = [(
            Paragraph(depot.nom, style_titre),
            Paragraph("<br/>".join((
                "Date : %s" % depot.date.strftime("%d/%m/%Y") if depot.date else "---",
                "Compte : %s" % depot.compte.nom,
                ("N° Compte : %s" % depot.compte.numero) if depot.compte.numero else "",
            )), style_defaut),
        )]
        tableau = Table(dataTableau, [320, 200])
        tableau.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BOX", (0, 0), (-1, -1), 0.25, colors.black),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ]))
        self.story.append(tableau)

        # Tableau des totaux du dépôt
        dataTableau = [(
            Paragraph("Total : <b>%s</b>" % utils_texte.Formate_montant(sum([reglement.montant for reglement in reglements])), style_centre),
            Paragraph("Quantité : <b>%s règlements</b>" % len(reglements), style_centre),
        )]
        tableau = Table(dataTableau, [260, 260])
        tableau.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BOX", (0, 0), (-1, -1), 0.25, colors.black),
            ("BACKGROUND", (0, 0), (-1, 0), (0.8, 0.8, 0.8)),
        ]))
        self.story.append(tableau)

        self.story.append(Spacer(0, 15))

        # Remplissage du tableau
        dataTableau = [("ID", "Date", "Mode", "Emetteur", "N° pièce", "Montant", "Famille", "Payeur", "N° quittancier", "Différé")]

        for reglement in reglements:
            ligne = []

            # ID
            ligne.append(reglement.pk)

            # Date
            ligne.append(Paragraph(reglement.date.strftime("%d/%m/%Y"), style_defaut))

            # Mode
            ligne.append(Paragraph(reglement.mode.label if reglement.mode else "", style_centre))

            # Emetteur
            ligne.append(Paragraph(reglement.emetteur.nom if reglement.emetteur else "", style_centre))

            # N° pièce
            ligne.append(Paragraph(reglement.numero_piece or "", style_centre))

            # Montant
            ligne.append(Paragraph(utils_texte.Formate_montant(reglement.montant), style_centre))

            # Famille
            ligne.append(Paragraph(reglement.famille.nom, style_centre))

            # Payeur
            ligne.append(Paragraph(reglement.payeur.nom if reglement.payeur else "", style_centre))

            # Numéro quittancier
            ligne.append(Paragraph(reglement.numero_quittancier or "", style_centre))

            # Différé
            ligne.append(Paragraph(reglement.date_differe.strftime("%d/%m/%Y") if reglement.date_differe else "", style_defaut))

            # Finalisation de la ligne
            dataTableau.append(ligne)

        # Finalisation du tableau
        style = TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("FONT", (0, 0), (-1, -1), utils_polices.FONT_NORMAL, 7),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.black),
            ("ALIGN", (0, 0), (-1, -1), "CENTRE"),
        ])
        # Création du tableau
        tableau = Table(dataTableau, [30, 50, 50, 55, 45, 45, 85, 60, 50, 50], repeatRows=1)
        tableau.setStyle(style)
        self.story.append(tableau)

        # Tableau du détail par mode de règlement
        quantite = Reglement.objects.filter(depot=depot).count()
        stats = Reglement.objects.select_related("mode").values("mode__label").filter(depot=depot).annotate(total=Sum("montant"), nbre=Count("pk"))
        if not stats:
            texte = "<b>Aucun règlement</b>"
        else:
            total = decimal.Decimal(0)
            liste_details = []
            for stat in stats:
                liste_details.append("%d %s (%s)" % (stat["nbre"], stat["mode__label"], utils_texte.Formate_montant(stat["total"])))
                total += stat["total"]
            texte = "<b>%d règlements (%s)</b> : %s." % (quantite, utils_texte.Formate_montant(total), utils_texte.Convert_liste_to_texte_virgules(liste_details))

        dataTableau = [(Paragraph(texte, style_centre),)]
        tableau = Table(dataTableau, [520,])
        tableau.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BOX", (0, 0), (-1, -1), 0.25, colors.black),
            ("BACKGROUND", (0, 0), (-1, 0), (0.8, 0.8, 0.8)),
        ]))
        self.story.append(tableau)
