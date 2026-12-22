# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Éditions de la page Inscriptions scolaires : liste de classe (PDF et Excel), liste croisée avec les activités et trombinoscope (PDF) """

import os, uuid, logging
logger = logging.getLogger(__name__)
logging.getLogger('PIL').setLevel(logging.WARNING)
from django.conf import settings
from reportlab.platypus import Table, TableStyle, Spacer, PageBreak, Image
from core.utils.utils_pdf import Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4, portrait, landscape
from reportlab.lib import colors
from core.models import Individu
from core.utils import utils_impression, utils_polices


def Echapper(texte=""):
    return str(texte or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Impression_liste(utils_impression.Impression):
    """ Liste de classe : un tableau par classe (ou par niveau), une page par groupe """
    def __init__(self, *args, **kwds):
        nbre_colonnes = len(kwds["dict_donnees"]["colonnes"])
        kwds["taille_page"] = landscape(A4) if nbre_colonnes > 5 else portrait(A4)
        utils_impression.Impression.__init__(self, *args, **kwds)

    def Draw(self):
        colonnes = self.dict_donnees["colonnes"]
        style = ParagraphStyle(name="normal", fontName=utils_polices.FONT_NORMAL, fontSize=7, leading=8.5)
        style_entete = ParagraphStyle(name="entete", fontName=utils_polices.FONT_BOLD, fontSize=7, leading=8.5)
        largeur_dispo = self.taille_page[0] - 75
        total = float(sum(colonne["largeur"] for colonne in colonnes)) or 1.0
        largeurs = [largeur_dispo * colonne["largeur"] / total for colonne in colonnes]
        groupes = self.dict_donnees["groupes"] or [{"titre": self.dict_donnees["titre"], "lignes": []}]
        for index, groupe in enumerate(groupes):
            if index:
                self.story.append(PageBreak())
            self.Insert_header(titre=groupe["titre"], detail="%d élève%s" % (len(groupe["lignes"]), "s" if len(groupe["lignes"]) > 1 else ""))
            donnees = [[Paragraph(Echapper(colonne["label"]), style_entete) for colonne in colonnes]]
            for ligne in groupe["lignes"]:
                donnees.append([Paragraph(Echapper(valeur), style) for valeur in ligne])
            tableau = Table(donnees, largeurs, repeatRows=1)
            tableau.setStyle(TableStyle([
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('GRID', (0, 0), (-1, -1), 0.25, colors.black),
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#E7E7E7")),
            ]))
            self.story.append(tableau)


class Impression_croisee(utils_impression.Impression):
    """ Liste croisée classe / activités """
    def __init__(self, *args, **kwds):
        kwds["taille_page"] = landscape(A4)
        utils_impression.Impression.__init__(self, *args, **kwds)

    def Draw(self):
        d = self.dict_donnees
        self.Insert_header(titre=d["titre"], detail="%d élève%s" % (len(d["lignes"]), "s" if len(d["lignes"]) > 1 else ""))
        style = ParagraphStyle(name="normal", fontName=utils_polices.FONT_NORMAL, fontSize=8, leading=9.5)
        style_entete = ParagraphStyle(name="entete", fontName=utils_polices.FONT_BOLD, fontSize=7, leading=8.5, alignment=1)
        largeur_dispo = self.taille_page[0] - 75
        avec_infos = d.get("infos_autorisees")
        largeur_nom, largeur_niveau = 140, 40
        largeur_regimes = 110 if not avec_infos else 90
        largeur_infos = 130 if avec_infos else 0
        reste = largeur_dispo - largeur_nom - largeur_niveau - largeur_regimes - largeur_infos
        largeur_colonne = max(30, reste / max(1, len(d["colonnes"])))
        entetes = [Paragraph("Elève", style_entete), Paragraph("Niveau", style_entete)] + [Paragraph(Echapper(c["label"]), style_entete) for c in d["colonnes"]]
        entetes.append(Paragraph("Régimes", style_entete))
        if avec_infos:
            entetes.append(Paragraph("Informations", style_entete))
        donnees = [entetes]
        for ligne in d["lignes"]:
            valeurs = [Paragraph("<b>%s</b> %s" % (Echapper(ligne["nom"]), Echapper(ligne["prenom"])), style), ligne["niveau"]]
            valeurs += ["X" if valeur else "" for valeur in ligne["valeurs"]]
            valeurs.append(Paragraph(Echapper(ligne["regimes"]), style))
            if avec_infos:
                valeurs.append(Paragraph(Echapper(ligne["infos"]), style))
            donnees.append(valeurs)
        totaux = ["Total", ""] + [str(t) for t in d["totaux"]] + [""] + ([""] if avec_infos else [])
        donnees.append(totaux)
        largeurs = [largeur_nom, largeur_niveau] + [largeur_colonne] * len(d["colonnes"]) + [largeur_regimes] + ([largeur_infos] if avec_infos else [])
        tableau = Table(donnees, largeurs, repeatRows=1)
        tableau.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('GRID', (0, 0), (-1, -1), 0.25, colors.black),
            ('FONT', (0, 1), (-1, -1), utils_polices.FONT_NORMAL, 8), ('ALIGN', (1, 1), (-1, -1), 'CENTER'),
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#E7E7E7")),
            ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#EEF3F7")), ('FONT', (0, -1), (-1, -1), utils_polices.FONT_BOLD, 8),
        ]))
        self.story.append(tableau)


class Impression_trombinoscope(utils_impression.Impression):
    """ Trombinoscope : 6 élèves par ligne """
    def __init__(self, *args, **kwds):
        kwds["taille_page"] = portrait(A4)
        utils_impression.Impression.__init__(self, *args, **kwds)

    def Draw(self):
        d = self.dict_donnees
        groupes = d.get("groupes") or [{"titre": d["titre"], "eleves": d["eleves"]}]
        individus = {individu.pk: individu for individu in Individu.objects.filter(pk__in=[eleve["id"] for eleve in d["eleves"]])}
        style = ParagraphStyle(name="nom", fontName=utils_polices.FONT_NORMAL, fontSize=8, leading=9.5, alignment=1)
        nbre_colonnes = 6
        largeur = (self.taille_page[0] - 75) / nbre_colonnes
        taille_photo = largeur - 14
        for index_groupe, groupe in enumerate(groupes):
            if index_groupe:
                self.story.append(PageBreak())
            self.Insert_header(titre=groupe["titre"], detail="%d élève%s" % (len(groupe["eleves"]), "s" if len(groupe["eleves"]) > 1 else ""))
            cellules = []
            for eleve in groupe["eleves"]:
                individu = individus.get(eleve["id"])
                chemin = None
                if individu:
                    try:
                        chemin = individu.Get_photo(forTemplate=False)
                    except Exception:
                        chemin = None
                contenu = []
                if chemin and os.path.isfile(chemin):
                    try:
                        contenu.append(Image(chemin, width=taille_photo, height=taille_photo))
                    except Exception as err:
                        logger.debug("Photo illisible pour le trombinoscope : %s" % err)
                contenu.append(Paragraph("<b>%s</b><br/>%s<br/><font size=7 color='#6c757d'>%s</font>" % (Echapper(eleve["prenom"]), Echapper(eleve["nom"]), Echapper(eleve["niveau"])), style))
                cellules.append(contenu)
            lignes = [cellules[index:index + nbre_colonnes] for index in range(0, len(cellules), nbre_colonnes)]
            if lignes:
                lignes[-1] += [""] * (nbre_colonnes - len(lignes[-1]))
                tableau = Table(lignes, [largeur] * nbre_colonnes)
                tableau.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                                             ('TOPPADDING', (0, 0), (-1, -1), 6), ('BOTTOMPADDING', (0, 0), (-1, -1), 10)]))
                self.story.append(tableau)
            else:
                self.story.append(Paragraph("Aucun élève dans la classe.", style))


def Exporter_liste_xlsx(donnees={}):
    """ Liste de classe au format Excel : un onglet par groupe (classe ou niveau). Renvoie l'URL du fichier. """
    import xlsxwriter
    rep_temp = os.path.join("temp", str(uuid.uuid4()))
    os.makedirs(os.path.join(settings.MEDIA_ROOT, rep_temp), exist_ok=True)
    nom_fichier = "liste_de_classe.xlsx"
    classeur = xlsxwriter.Workbook(os.path.join(settings.MEDIA_ROOT, rep_temp, nom_fichier))
    format_titre = classeur.add_format({"bold": True, "font_size": 14})
    format_entete = classeur.add_format({"bold": True, "bg_color": "#efefef", "border": 1, "text_wrap": True, "valign": "top"})
    format_cellule = classeur.add_format({"border": 1, "text_wrap": True, "valign": "top"})
    noms_utilises = set()
    groupes = donnees["groupes"] or [{"titre": donnees["titre"], "lignes": []}]
    for groupe in groupes:
        # Nom d'onglet : 31 caractères maximum, sans caractères interdits, unique
        nom = "".join(c for c in groupe["titre"] if c not in "[]:*?/\\")[:28] or "Liste"
        nom_unique, index = nom, 2
        while nom_unique.lower() in noms_utilises:
            nom_unique = "%s %d" % (nom[:26], index)
            index += 1
        noms_utilises.add(nom_unique.lower())
        feuille = classeur.add_worksheet(nom_unique)
        feuille.write(0, 0, groupe["titre"][:200], format_titre)
        for colonne, infos in enumerate(donnees["colonnes"]):
            feuille.write(2, colonne, infos["label"], format_entete)
            feuille.set_column(colonne, colonne, infos["largeur"])
        for index_ligne, ligne in enumerate(groupe["lignes"]):
            for colonne, valeur in enumerate(ligne):
                feuille.write_string(3 + index_ligne, colonne, str(valeur)[:1000], format_cellule)
        feuille.autofilter(2, 0, 2 + len(groupe["lignes"]), len(donnees["colonnes"]) - 1)
        feuille.freeze_panes(3, 0)
    classeur.close()
    return os.path.join(settings.MEDIA_URL, rep_temp, nom_fichier)
