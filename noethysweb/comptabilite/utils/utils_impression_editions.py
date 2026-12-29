# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import html, io, logging, datetime
logger = logging.getLogger(__name__)
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, portrait, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Image, KeepTogether, LongTable, Spacer, Table, TableStyle
from core.models import Organisateur
from core.utils import utils_impression, utils_polices
from core.utils.utils_pdf import Paragraph

MARGE = 36
COULEUR = colors.HexColor("#3c8dbc")
COULEUR_TOTAL = colors.HexColor("#f4f6f8")
COULEUR_TRAIT = colors.HexColor("#dee2e6")
COULEUR_DISCRET = colors.HexColor("#5a6268")
COULEURS_ETATS = {"positif": colors.HexColor("#17683a"), "negatif": colors.HexColor("#a93226")}


def Nettoyer(texte=""):
    """ Les polices PDF standard n'ont pas l'espace fine insécable. Le texte saisi par l'utilisateur ne doit pas être lu comme des balises """
    return html.escape(str(texte or "").replace("\u202f", "\u00a0"), quote=False).replace("\n", "<br/>")


class Impression(utils_impression.Impression):
    """ Rendu PDF d'un utils_editions.Document, transmis dans dict_donnees["document"] """
    def __init__(self, *args, **kwds):
        self.document = kwds["dict_donnees"]["document"]
        kwds["taille_page"] = landscape(A4) if kwds["dict_donnees"]["orientation"] == "paysage" else portrait(A4)
        utils_impression.Impression.__init__(self, *args, **kwds)

    def Draw(self):
        self.doc.leftMargin = self.doc.rightMargin = MARGE - 6
        self.doc.title = self.document.titre
        self.doc.onFirstPage = self.doc.onLaterPages = self.Dessiner_pied
        self.largeur = self.taille_page[0] - 2 * MARGE

        self.Dessiner_entete()
        self.Dessiner_chiffres()
        self.Dessiner_tableau()

        style = ParagraphStyle(name="texte", fontName=utils_polices.FONT_NORMAL, fontSize=9, leading=12)
        style_titre = ParagraphStyle(name="titre", parent=style, fontName=utils_polices.FONT_BOLD, spaceBefore=14, spaceAfter=3)
        style_note = ParagraphStyle(name="note", parent=style, fontSize=7.5, leading=10, textColor=COULEUR_DISCRET)
        if self.document.observations:
            self.story.append(Paragraph("Observations", style_titre))
            self.story.append(Paragraph(Nettoyer(self.document.observations), style))
        if self.document.notes:
            self.story.append(Spacer(0, 10))
            self.story.extend([Paragraph(Nettoyer(note), style_note) for note in self.document.notes])
        if self.document.signature:
            tableau = Table([["Fait à ____________________, le ____________________", "Signature"]], [self.largeur * 0.65, self.largeur * 0.35], rowHeights=[70])
            tableau.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), utils_polices.FONT_NORMAL, 9), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
            self.story.append(KeepTogether([Spacer(0, 28), tableau]))

    def Dessiner_pied(self, canvas, doc):
        canvas.saveState()
        canvas.setFont(utils_polices.FONT_NORMAL, 7.5)
        canvas.setFillColor(COULEUR_DISCRET)
        canvas.drawString(MARGE, 18, self.document.titre.replace("\u202f", " ")[:100])
        canvas.drawRightString(self.taille_page[0] - MARGE, 18, "Page %d" % doc.page)
        canvas.restoreState()

    def Get_logo(self, organisateur=None):
        if not organisateur or not organisateur.logo:
            return None
        try:
            with organisateur.logo.open("rb") as fichier:
                contenu = fichier.read()
            largeur, hauteur = ImageReader(io.BytesIO(contenu)).getSize()
            ratio = min(110 / largeur, 46 / hauteur)
            return Image(io.BytesIO(contenu), width=largeur * ratio, height=hauteur * ratio, hAlign="LEFT")
        except Exception:
            logger.exception("Editions comptables : logo illisible")
            return None

    def Dessiner_entete(self):
        organisateur = Organisateur.objects.filter(pk=1).first()
        style_organisateur = ParagraphStyle(name="organisateur", fontName=utils_polices.FONT_BOLD, fontSize=9.5, leading=12)
        style_date = ParagraphStyle(name="date", fontName=utils_polices.FONT_NORMAL, fontSize=8, leading=12, alignment=2, textColor=COULEUR_DISCRET)
        logo = self.Get_logo(organisateur)
        cellules, largeurs = [Paragraph(Nettoyer(organisateur.nom if organisateur else ""), style_organisateur), Paragraph("Édité le %s" % datetime.date.today().strftime("%d/%m/%Y"), style_date)], [self.largeur - 120, 120]
        if logo:
            cellules, largeurs = [logo] + cellules, [122, self.largeur - 242, 120]
        tableau = Table([cellules], largeurs)
        tableau.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE" if logo else "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
        self.story.append(tableau)
        self.story.append(Paragraph(Nettoyer(self.document.titre), ParagraphStyle(name="titre_document", fontName=utils_polices.FONT_BOLD, fontSize=17, leading=21, spaceBefore=12)))
        self.story.append(Paragraph(Nettoyer(self.document.sous_titre), ParagraphStyle(name="sous_titre", fontName=utils_polices.FONT_NORMAL, fontSize=9.5, leading=13, textColor=COULEUR_DISCRET, spaceAfter=12)))

    def Dessiner_chiffres(self):
        if not self.document.chiffres:
            return
        style_label = ParagraphStyle(name="label", fontName=utils_polices.FONT_NORMAL, fontSize=8, leading=11, textColor=COULEUR_DISCRET)
        cellules = []
        for chiffre in self.document.chiffres:
            style_valeur = ParagraphStyle(name="valeur", fontName=utils_polices.FONT_BOLD, fontSize=12.5, leading=17, textColor=COULEURS_ETATS.get(chiffre.get("etat"), colors.black))
            cellules.append([Paragraph(Nettoyer(chiffre["label"]), style_label), Paragraph(Nettoyer(chiffre["valeur"]), style_valeur), Paragraph(Nettoyer(chiffre["detail"]), style_label)])
        tableau = Table([cellules], [self.largeur / len(cellules)] * len(cellules))
        tableau.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, COULEUR_TRAIT), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
        self.story.append(tableau)
        self.story.append(Spacer(0, 14))

    def Dessiner_tableau(self):
        document = self.document
        nbre_colonnes = len(document.colonnes)
        # La taille du texte diminue avec le nombre de colonnes pour que les montants tiennent sur une ligne
        largeur_unite = self.largeur / sum([colonne["largeur"] for colonne in document.colonnes])
        taille = max(4.5, min(8.5, largeur_unite / 6.2))
        styles = {}
        for code, police, couleur in (("ligne", utils_polices.FONT_NORMAL, colors.black), ("total", utils_polices.FONT_BOLD, colors.black), ("section", utils_polices.FONT_BOLD, colors.white), ("entete", utils_polices.FONT_BOLD, colors.black)):
            for alignement in (0, 2):
                styles[(code, alignement)] = ParagraphStyle(name="%s%d" % (code, alignement), fontName=police, fontSize=taille, leading=taille + 2.5, textColor=couleur, alignment=alignement)
        alignements = [0 if colonne["format"] == "texte" else 2 for colonne in document.colonnes]

        donnees = [[Paragraph(Nettoyer(colonne["titre"]), styles[("entete", alignement)]) for colonne, alignement in zip(document.colonnes, alignements)]]
        commandes = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("FONTSIZE", (0, 0), (-1, -1), taille), ("LEADING", (0, 0), (-1, -1), taille + 2.5), ("LINEBELOW", (0, 0), (-1, -1), 0.4, COULEUR_TRAIT), ("BACKGROUND", (0, 0), (-1, 0), COULEUR_TOTAL),
                     ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5)]
        for num_ligne, ligne in enumerate(document.lignes, 1):
            # Espaces insécables dans les montants : le signe ne doit pas être séparé du nombre
            donnees.append([Paragraph(Nettoyer(texte.replace(" ", "\u00a0") if alignement else texte), styles[(ligne["type"], alignement)]) if texte else "" for texte, alignement in zip(document.Get_textes(ligne), alignements)])
            if ligne["type"] != "ligne":
                commandes.append(("BACKGROUND", (0, num_ligne), (-1, num_ligne), COULEUR if ligne["type"] == "section" else COULEUR_TOTAL))
                # Le titre occupe toutes les cellules de texte vides qui le suivent
                fin = 0
                while fin + 1 < nbre_colonnes and ligne["valeurs"][fin + 1] is None:
                    fin += 1
                if fin:
                    commandes.append(("SPAN", (0, num_ligne), (fin, num_ligne)))
            if ligne["type"] == "section":
                commandes.append(("NOSPLIT", (0, num_ligne), (-1, num_ligne + 1)))
        tableau = LongTable(donnees, [largeur_unite * colonne["largeur"] for colonne in document.colonnes], repeatRows=1)
        tableau.setStyle(TableStyle(commandes))
        self.story.append(tableau)
