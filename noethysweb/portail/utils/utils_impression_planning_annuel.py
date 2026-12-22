# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" PDF du planning annuel de l'espace collaborateur : reproduction de la vue « Colonnes » affichée à l'écran
    (une colonne par mois, une ligne par jour), en lecture seule et sans alertes réglementaires. """

from reportlab.platypus import Spacer, Table, TableStyle
from core.utils.utils_pdf import Paragraph
from reportlab.platypus.flowables import Flowable
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.pdfbase.pdfmetrics import stringWidth
from django.utils.html import escape
from core.utils import utils_polices
from collaborateurs.utils import utils_impression_planning
from collaborateurs.utils.utils_impression_planning import Couleur

# Mêmes couleurs que la feuille de style de l'espace collaborateur (espace_collaborateur.css)
BLEU = colors.HexColor("#1a6fa8")
GRIS_TEXTE = colors.HexColor("#6c757d")
GRIS_WE = colors.HexColor("#8a94a3")
GRIS_FOND = colors.HexColor("#f3f5f7")
GRIS_LIGNE = colors.HexColor("#e3e6ea")
GRIS_LIGNE_FORTE = colors.HexColor("#c5cbd3")
GRIS_HACHURES = colors.HexColor("#d6dce3")
ROSE_FERIE = colors.HexColor("#fde7ea")
ROUGE_FERIE = colors.HexColor("#a3172b")
JAUNE_VACANCES = colors.HexColor("#ffc107")
FOND_VACANCES = colors.HexColor("#fff3cd")
TEXTE_VACANCES = colors.HexColor("#5c4300")


def Hachures(canvas, largeur, hauteur, couleur=GRIS_HACHURES, pas=4):
    """ Hachures diagonales (jours hors contrat, non consultables ou inexistants) limitées au rectangle """
    canvas.saveState()
    chemin = canvas.beginPath()
    chemin.rect(0, 0, largeur, hauteur)
    canvas.clipPath(chemin, stroke=0, fill=0)
    canvas.setStrokeColor(couleur)
    canvas.setLineWidth(0.6)
    x = -hauteur
    while x < largeur:
        canvas.line(x, 0, x + hauteur, hauteur)
        x += pas
    canvas.restoreState()


def Texte_ajuste(texte="", police="", taille=6, largeur=10):
    """ Coupe le texte avec des points de suspension pour qu'il tienne dans la largeur (comme text-overflow: ellipsis) """
    if stringWidth(texte, police, taille) <= largeur:
        return texte
    while texte and stringWidth(texte + "…", police, taille) > largeur:
        texte = texte[:-1]
    return texte + "…" if texte else ""


class Cellule_jour(Flowable):
    """ Un jour du planning : lettre du jour, numéro et pastille de la catégorie principale """
    def __init__(self, largeur=60, hauteur=12, cellule=None):
        Flowable.__init__(self)
        self.largeur, self.hauteur, self.cellule = largeur, hauteur, cellule

    def wrap(self, *args):
        return self.largeur, self.hauteur

    def draw(self):
        c, l, h, cellule = self.canv, self.largeur, self.hauteur, self.cellule
        # Jour inexistant (31 février...) ou antérieur à la limite de consultation
        if cellule is None or cellule.get("masque"):
            if cellule:
                c.setFillColor(GRIS_FOND)
                c.rect(0, 0, l, h, stroke=0, fill=1)
            Hachures(c, l, h)
            return
        classes = cellule["classes"].split()
        # Fond
        if "ferie" in classes:
            c.setFillColor(ROSE_FERIE)
            c.rect(0, 0, l, h, stroke=0, fill=1)
        elif "we" in classes:
            c.setFillColor(GRIS_FOND)
            c.rect(0, 0, l, h, stroke=0, fill=1)
        if "hors" in classes:
            Hachures(c, l, h)
        if "vac" in classes:
            c.setFillColor(JAUNE_VACANCES)
            c.rect(0, 0, 2, h, stroke=0, fill=1)
        if "lundi" in classes:
            c.setStrokeColor(GRIS_LIGNE_FORTE)
            c.setLineWidth(0.6)
            c.line(0, h, l, h)
        # Lettre et numéro du jour
        couleur_jour = ROUGE_FERIE if "ferie" in classes else (GRIS_WE if "we" in classes else colors.black)
        c.setFillColor(GRIS_TEXTE if couleur_jour == colors.black else couleur_jour)
        c.setFont(utils_polices.FONT_BOLD, 4.8)
        c.drawCentredString(5.5, h / 2 - 1.7, cellule["lettre"])
        c.setFillColor(couleur_jour)
        c.setFont(utils_polices.FONT_BOLD, 6)
        c.drawString(9, h / 2 - 2.1, "%02d" % cellule["jour"])
        # Pastille
        x, largeur_pastille, hauteur_pastille = 19, l - 21, h - 3
        pastille = cellule.get("pastille")
        if pastille:
            c.setFillColor(Couleur(pastille["couleur"]))
            c.roundRect(x, 1.5, largeur_pastille, hauteur_pastille, 1.8, stroke=0, fill=1)
            if pastille["multi"]:
                # Bande claire à droite : plusieurs catégories dans la journée
                c.saveState()
                chemin = c.beginPath()
                chemin.roundRect(x, 1.5, largeur_pastille, hauteur_pastille, 1.8)
                c.clipPath(chemin, stroke=0, fill=0)
                c.setFillColor(colors.Color(1, 1, 1, alpha=0.45))
                c.rect(x + largeur_pastille - 3, 1.5, 3, hauteur_pastille, stroke=0, fill=1)
                c.restoreState()
            c.setFillColor(colors.white)
            c.setFont(utils_polices.FONT_BOLD, 5.5)
            c.drawCentredString(x + largeur_pastille / 2, h / 2 - 1.9, Texte_ajuste(pastille["texte"], utils_polices.FONT_BOLD, 5.5, largeur_pastille - 3))
        elif cellule.get("ferie"):
            c.setFillColor(ROUGE_FERIE)
            c.setFont(utils_polices.FONT_BOLD, 5.5)
            c.drawCentredString(x + largeur_pastille / 2, h / 2 - 1.9, "Férié")
        # Aujourd'hui
        if "auj" in classes:
            c.setStrokeColor(BLEU)
            c.setLineWidth(1)
            c.rect(0.5, 0.5, l - 1, h - 1, stroke=1, fill=0)


class Legende(Flowable):
    """ Ligne de légende avec retour à la ligne automatique. Eléments : (type, couleur, texte), type = puce, badge, hachures ou texte """
    def __init__(self, largeur=700, elements=[], taille=7):
        Flowable.__init__(self)
        self.largeur, self.elements, self.taille = largeur, elements, taille
        self.hauteur_ligne = taille + 6

    def Placer(self):
        positions, x, y = [], 0, 0
        for type_element, couleur, texte in self.elements:
            police = utils_polices.FONT_BOLD if type_element in ("badge", "hachures") else utils_polices.FONT_NORMAL
            largeur = stringWidth(texte, police, self.taille) + (17 if type_element == "puce" else (8 if type_element != "texte" else 0))
            if x and x + largeur > self.largeur:
                x, y = 0, y + 1
            positions.append((x, y, largeur, police, type_element, couleur, texte))
            x += largeur + 12
        return positions

    def wrap(self, *args):
        positions = self.Placer()
        self.nbre_lignes = (positions[-1][1] + 1) if positions else 0
        return self.largeur, self.nbre_lignes * self.hauteur_ligne

    def draw(self):
        c = self.canv
        for x, ligne, largeur, police, type_element, couleur, texte in self.Placer():
            y = (self.nbre_lignes - ligne - 1) * self.hauteur_ligne
            c.setFont(police, self.taille)
            if type_element == "puce":
                c.setFillColor(Couleur(couleur))
                c.roundRect(x, y + 2, 13, 6.5, 1.5, stroke=0, fill=1)
                c.setFillColor(colors.black)
                c.drawString(x + 17, y + 2.6, texte)
            elif type_element in ("badge", "hachures"):
                c.saveState()
                c.translate(x, y)
                if type_element == "hachures":
                    Hachures(c, largeur, self.taille + 4, couleur=GRIS_LIGNE_FORTE)
                else:
                    c.setFillColor(couleur[0])
                    c.roundRect(0, 0, largeur, self.taille + 4, 1.5, stroke=0, fill=1)
                    if len(couleur) > 2:
                        c.setFillColor(couleur[2])
                        c.rect(0, 0, 2, self.taille + 4, stroke=0, fill=1)
                c.setFillColor(couleur[1] if type_element == "badge" else colors.black)
                c.drawString(4, 2.6, texte)
                c.restoreState()
            else:
                c.setFillColor(GRIS_TEXTE)
                c.drawString(x, y + 2.6, texte)


class Impression(utils_impression_planning.Impression):
    """ dict_donnees : {"annuel": résultat de Get_planning_annuel(), "nom": nom du collaborateur, "limite": date limite de consultation} """
    def Draw(self):
        for nom in ("leftMargin", "rightMargin", "topMargin", "bottomMargin"):
            setattr(self.doc, nom, 28)
        self.largeur = self.taille_page[0] - 56
        annuel = self.dict_donnees["annuel"]
        periode = annuel["periode"]
        self.Insert_header(titre="%s - %s" % (annuel["titre"], self.dict_donnees["nom"]), espace_apres=6)

        # Total de l'année
        s_total = ParagraphStyle(name="total", fontName=utils_polices.FONT_NORMAL, fontSize=8, leading=10)
        limite = self.dict_donnees.get("limite")
        texte = "<b>%s</b> comptées sur l'année" % escape(annuel["total"])
        if limite and periode["debut"] < limite:
            texte += " (à partir du %s)" % limite.strftime("%d/%m/%Y")
        self.story += [Paragraph(texte, s_total), Spacer(0, 4)]

        # Tableau : une colonne par mois, une ligne par jour
        largeur_colonne = self.largeur / 12
        hauteur_ligne = 12
        s_mois = ParagraphStyle(name="mois", fontName=utils_polices.FONT_BOLD, fontSize=7, leading=8.5, alignment=1)
        s_mois_courant = ParagraphStyle(name="mois_courant", parent=s_mois, textColor=BLEU)
        s_pied = ParagraphStyle(name="pied", fontName=utils_polices.FONT_BOLD, fontSize=7, leading=8.5, alignment=1)
        lignes = [[Paragraph(escape(mois["titre"][:1].upper() + mois["titre"][1:]), s_mois_courant if mois["courant"] else s_mois) for mois in annuel["mois"]]]
        for ligne in annuel["lignes"]:
            lignes.append([Cellule_jour(largeur_colonne, hauteur_ligne, cellule) for cellule in ligne])
        lignes.append([Paragraph("%s<br/><font size='6' color='#6c757d'>cumul %s</font>" % (escape(mois["total"]), escape(mois["cumul"])) if mois["visible"] else "–", s_pied)
                       for mois in annuel["mois"]])
        styles = [
            ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 1), (-1, -2), 0), ("BOTTOMPADDING", (0, 1), (-1, -2), 0),
            ("TOPPADDING", (0, 0), (-1, 0), 2), ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
            ("TOPPADDING", (0, -1), (-1, -1), 2), ("BOTTOMPADDING", (0, -1), (-1, -1), 2),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BACKGROUND", (0, 0), (-1, 0), GRIS_FOND), ("BACKGROUND", (0, -1), (-1, -1), GRIS_FOND),
            ("INNERGRID", (0, 0), (-1, -1), 0.25, GRIS_LIGNE), ("BOX", (0, 0), (-1, -1), 0.5, GRIS_LIGNE_FORTE),
            ("LINEBELOW", (0, 0), (-1, 0), 0.6, GRIS_LIGNE_FORTE), ("LINEABOVE", (0, -1), (-1, -1), 0.8, GRIS_LIGNE_FORTE),
        ]
        for index, mois in enumerate(annuel["mois"]):
            if mois["courant"]:
                styles.append(("LINEBELOW", (index, 0), (index, 0), 1.2, BLEU))
        tableau = Table(lignes, [largeur_colonne] * 12, rowHeights=[None] + [hauteur_ligne] * len(annuel["lignes"]) + [None], repeatRows=1)
        tableau.setStyle(TableStyle(styles))
        self.story += [tableau, Spacer(0, 6)]

        # Légendes : catégories affichées, puis repères du calendrier
        if annuel.get("legende"):
            self.story += [Legende(self.largeur, [("puce", categorie.couleur, categorie.nom) for categorie in annuel["legende"]]), Spacer(0, 2)]
        self.story.append(Legende(self.largeur, [
            ("badge", (FOND_VACANCES, TEXTE_VACANCES, JAUNE_VACANCES), "Vacances scolaires"),
            ("badge", (ROSE_FERIE, ROUGE_FERIE), "Jour férié"),
            ("hachures", None, "Hachuré : hors contrat"),
            ("texte", None, "Pastille : catégorie principale du jour"),
        ]))
