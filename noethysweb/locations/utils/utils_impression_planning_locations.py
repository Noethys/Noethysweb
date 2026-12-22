# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime
from reportlab.platypus import Spacer, Table, TableStyle
from core.utils.utils_pdf import Paragraph
from reportlab.platypus.flowables import Flowable
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from django.utils.html import escape
from core.models import Produit, Vacance, Ferie, Famille
from core.utils import utils_impression, utils_polices, utils_dates
from locations.utils import utils_locations, utils_planning_locations

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
MOIS_COURTS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
GRILLE, MUET, TEXTE = colors.HexColor("#dfe4ea"), colors.HexColor("#5b6472"), colors.HexColor("#1f2937")
FOND_CATEGORIE, FOND_WE, FOND_VACANCES, ROUGE = colors.HexColor("#eef1f5"), colors.HexColor("#f4f6f9"), colors.HexColor("#fff8e1"), colors.HexColor("#b91c1c")
HAUTEUR_BARRE = 13


def Get_taille_page(type_document="planning"):
    return A4 if type_document == "liste" else landscape(A4)


def Couleur(valeur=None):
    try:
        return colors.HexColor(valeur)
    except Exception:
        return colors.HexColor("#3c8dbc")


def Eclaircir(couleur=None, taux=0.75):
    return colors.Color(*[composante + (1 - composante) * taux for composante in (couleur.red, couleur.green, couleur.blue)])


def Format_heure(date=None):
    return "%dh%s" % (date.hour, "%02d" % date.minute if date.minute else "")


def Format_horaires(location=None):
    if not location.date_fin:
        return "%s > sans fin" % Format_heure(location.date_debut)
    if location.date_debut.date() == location.date_fin.date():
        return "%s-%s" % (Format_heure(location.date_debut), Format_heure(location.date_fin))
    return "%s > %s %s" % (Format_heure(location.date_debut), location.date_fin.strftime("%d/%m"), Format_heure(location.date_fin))


def Dernier_jour(location=None, defaut=None):
    """ Dernier jour occupé (une location qui se termine à minuit n'occupe pas le jour suivant) """
    if not location.date_fin:
        return defaut
    return max(location.date_debut.date(), (location.date_fin - datetime.timedelta(minutes=1)).date())


def Titre_periode(vue="", debut=None, fin=None):
    dernier = fin - datetime.timedelta(days=1)
    if vue == "jour":
        return "%s %d %s %d" % (JOURS[debut.weekday()].capitalize(), debut.day, MOIS[debut.month - 1], debut.year)
    if vue == "mois":
        return "%s %d" % (MOIS[debut.month - 1].capitalize(), debut.year)
    if vue == "annee":
        return "Année %d" % debut.year if debut.month == 1 else "Année scolaire %d-%d" % (debut.year, debut.year + 1)
    return "Semaine du %s au %s" % (debut.strftime("%d/%m/%Y"), dernier.strftime("%d/%m/%Y"))


class Ligne(Flowable):
    """ Une ligne du planning : entête, catégorie ou produit """
    def __init__(self, largeur=0, hauteur=20, libelle="", colonnes=[], total="", type_ligne="produit", couleur=None, barres=[], reperes=[], largeur_libelle=130, largeur_total=44):
        Flowable.__init__(self)
        self.largeur, self.hauteur, self.libelle, self.colonnes, self.total, self.type_ligne = largeur, hauteur, libelle, colonnes, total, type_ligne
        self.couleur, self.barres, self.reperes, self.largeur_libelle, self.largeur_total = couleur, barres, reperes, largeur_libelle, largeur_total

    def wrap(self, *args):
        return self.largeur, self.hauteur

    def Tronquer(self, texte="", police=None, taille=7, largeur=10):
        texte = texte or ""
        if self.canv.stringWidth(texte, police, taille) <= largeur:
            return texte
        while texte and self.canv.stringWidth(texte + "...", police, taille) > largeur:
            texte = texte[:-1]
        return texte + "..." if len(texte) > 1 else ""

    def Hachures(self, x=0, y=0, largeur=0, hauteur=0):
        c = self.canv
        c.saveState()
        chemin = c.beginPath()
        chemin.rect(x, y, largeur, hauteur)
        c.clipPath(chemin, stroke=0, fill=0)
        c.setFillColor(FOND_CATEGORIE)
        c.rect(x, y, largeur, hauteur, stroke=0, fill=1)
        c.setStrokeColor(colors.HexColor("#cdd4dc"))
        c.setLineWidth(1.6)
        position = x - hauteur
        while position < x + largeur:
            c.line(position, y, position + hauteur, y + hauteur)
            position += 5
        c.restoreState()

    def draw(self):
        c, x0 = self.canv, self.largeur_libelle
        piste = self.largeur - self.largeur_libelle - self.largeur_total
        if self.type_ligne == "categorie":
            c.setFillColor(FOND_CATEGORIE)
            c.rect(0, 0, self.largeur, self.hauteur, stroke=0, fill=1)
            c.setFillColor(TEXTE)
            c.setFont(utils_polices.FONT_BOLD, 8.5)
            c.drawString(5, self.hauteur / 2 - 3, self.Tronquer(self.libelle, utils_polices.FONT_BOLD, 8.5, self.largeur - 10))
            return

        # Fond et colonnes
        largeur_colonne = piste / max(1, len(self.colonnes))
        for index, colonne in enumerate(self.colonnes):
            x = x0 + index * largeur_colonne
            if colonne.get("fond"):
                c.setFillColor(colonne["fond"])
                c.rect(x, 0, largeur_colonne, self.hauteur, stroke=0, fill=1)
            c.setStrokeColor(GRILLE)
            c.setLineWidth(0.4)
            c.line(x, 0, x, self.hauteur)
            if self.type_ligne == "entete":
                c.setFillColor(colonne.get("couleur", TEXTE))
                c.setFont(utils_polices.FONT_BOLD, 7.5)
                if colonne.get("sous"):
                    c.drawCentredString(x + largeur_colonne / 2, 4, colonne["texte"])
                    c.setFont(utils_polices.FONT_NORMAL, 6.5)
                    c.drawCentredString(x + largeur_colonne / 2, 13, colonne["sous"])
                else:
                    c.drawCentredString(x + largeur_colonne / 2, self.hauteur / 2 - 3, colonne["texte"])
        c.setStrokeColor(GRILLE)
        c.line(x0 + piste, 0, x0 + piste, self.hauteur)
        c.line(0, 0, self.largeur, 0)

        # Occupation de l'année : une barre par jour et un pourcentage par mois
        for repere in self.reperes:
            largeur_jour = largeur_colonne / len(repere["jours"])
            for index, quantite in enumerate(repere["indisponibles"]):
                if quantite:
                    c.setFillColor(GRILLE)
                    c.rect(x0 + repere["colonne"] * largeur_colonne + index * largeur_jour, 10, largeur_jour, quantite * (self.hauteur - 13), stroke=0, fill=1)
            c.setFillColor(self.couleur)
            for index, taux in enumerate(repere["jours"]):
                if taux:
                    c.rect(x0 + repere["colonne"] * largeur_colonne + index * largeur_jour + 0.1, 10, largeur_jour * 0.85, max(2, min(1, taux) * (self.hauteur - 13)), stroke=0, fill=1)
            c.setFillColor(MUET)
            c.setFont(utils_polices.FONT_NORMAL, 6)
            c.drawCentredString(x0 + (repere["colonne"] + 0.5) * largeur_colonne, 3, repere["texte"])

        # Barres
        for barre in self.barres:
            x, largeur = x0 + barre["x0"] * piste + 0.8, max(2, (barre["x1"] - barre["x0"]) * piste - 1.6)
            y = self.hauteur - 2 - (barre["couloir"] + 1) * HAUTEUR_BARRE
            if barre["etat"] == "OPTION":
                # Option : contour pointillé
                c.setStrokeColor(self.couleur)
                c.setLineWidth(0.9)
                c.setDash(2.2, 1.6)
                c.setFillColor(colors.white)
                c.rect(x + 0.5, y + 0.5, largeur - 1, HAUTEUR_BARRE - 3, stroke=1, fill=1)
                c.setDash()
            elif barre["etat"] == "INDISPONIBLE":
                self.Hachures(x, y, largeur, HAUTEUR_BARRE - 2)
            else:
                couleur = self.couleur if barre["etat"] == "CONFIRMEE" else MUET
                c.setFillColor(Eclaircir(couleur))
                c.rect(x, y, largeur, HAUTEUR_BARRE - 2, stroke=0, fill=1)
                c.setFillColor(couleur)
                c.rect(x, y, 1.8, HAUTEUR_BARRE - 2, stroke=0, fill=1)
            c.setFillColor(TEXTE)
            c.setFont(utils_polices.FONT_NORMAL, 6.5)
            texte = self.Tronquer(barre["texte"], utils_polices.FONT_NORMAL, 6.5, largeur - 5) if largeur > 40 else barre["court"]
            c.drawString(x + 3.2, y + 3, texte)

        # Libellé et total
        if self.couleur and self.type_ligne == "produit":
            c.setFillColor(self.couleur)
            c.rect(5, self.hauteur / 2 - 3, 6, 6, stroke=0, fill=1)
        c.setFillColor(TEXTE if self.type_ligne == "produit" else MUET)
        c.setFont(utils_polices.FONT_BOLD, 8)
        c.drawString(15 if self.type_ligne == "produit" else 5, self.hauteur / 2 - 3, self.Tronquer(self.libelle, utils_polices.FONT_BOLD, 8, self.largeur_libelle - 20))
        c.setFont(utils_polices.FONT_BOLD, 7)
        c.drawCentredString(self.largeur - self.largeur_total / 2, self.hauteur / 2 - 3, self.total)


class Impression(utils_impression.Impression):
    def Draw(self):
        donnees = self.dict_donnees
        debut, fin, vue = donnees["date_debut"], donnees["date_fin"], donnees["vue"]
        self.produits = list(Produit.objects.select_related("categorie").exclude(pk__in=donnees["produits_masques"]).order_by("categorie__nom", "nom"))
        if not self.produits:
            self.erreurs.append("Aucun produit à imprimer")
            return
        locations = list(utils_planning_locations.Get_locations(debut, fin, donnees["produits_masques"], donnees["idfamille"], donnees["etats"]))
        self.feries, self.vacances = list(Ferie.objects.all()), list(Vacance.objects.filter(date_debut__lt=fin, date_fin__gte=debut))

        titre = "%s - %s" % ("Locations" if donnees["type"] == "liste" else "Planning des locations", Titre_periode(vue, debut, fin))
        famille = Famille.objects.filter(pk=donnees["idfamille"]).first() if donnees["idfamille"] else None
        self.Insert_header(titre=titre, espace_apres=10)
        if famille:
            self.story.append(Paragraph("Famille : <b>%s</b>" % escape(str(famille)), ParagraphStyle("f", fontName=utils_polices.FONT_NORMAL, fontSize=9)))
            self.story.append(Spacer(0, 8))
        if donnees["type"] == "liste":
            self.Draw_liste(locations, debut)
        else:
            self.Draw_planning(locations, debut, fin, vue)

    def Draw_liste(self, locations=[], debut=None):
        if not locations:
            self.story.append(Paragraph("Aucune location sur cette période.", ParagraphStyle("v", fontName=utils_polices.FONT_NORMAL, fontSize=9)))
            return
        style = ParagraphStyle("n", fontName=utils_polices.FONT_NORMAL, fontSize=8, leading=10)
        gras = ParagraphStyle("g", parent=style, fontName=utils_polices.FONT_BOLD)
        lignes, styles, date_precedente = [], [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, GRILLE), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)], None
        for location in locations:
            date = max(location.date_debut, debut).date()
            if date != date_precedente:
                date_precedente = date
                styles.extend([("SPAN", (0, len(lignes)), (-1, len(lignes))), ("BACKGROUND", (0, len(lignes)), (-1, len(lignes)), FOND_CATEGORIE)])
                lignes.append([Paragraph("%s %d %s %d" % (JOURS[date.weekday()].capitalize(), date.day, MOIS[date.month - 1], date.year), gras), "", "", ""])
            produit = escape(location.produit.nom) + (" x %d" % location.quantite if location.produit.quantite > 1 else "")
            observations = escape((location.observations or "")[:600]) if self.dict_donnees["parametres"]["observations"] else ""
            if location.etat != "CONFIRMEE":
                motif = " (%s)" % escape(location.motif_annulation) if location.motif_annulation else ""
                observations = "<b>%s</b>%s %s" % ("Annulée" if location.etat == "ANNULEE" else "Option expirée" if location.Est_expiree() else "Option", motif, observations)
            horaires = ("Depuis le %s, " % location.date_debut.strftime("%d/%m") if location.date_debut < debut else "") + Format_horaires(location)
            lignes.append([Paragraph(escape(horaires), style), Paragraph(produit, gras), Paragraph(escape(str(location.famille)), style), Paragraph(observations, style)])
        tableau = Table(lignes, [95, 140, 150, self.taille_page[0] - 75 - 385])
        tableau.setStyle(TableStyle(styles))
        self.story.append(tableau)

    def Fond_date(self, date=None):
        if any(vacance.date_debut <= date <= vacance.date_fin for vacance in self.vacances):
            return FOND_VACANCES
        return FOND_WE if date.weekday() >= 5 else None

    def Draw_planning(self, locations=[], debut=None, fin=None, vue="semaine"):
        largeur, jours = self.taille_page[0] - 75, (fin - debut).days
        par_produit = {}
        for location in locations:
            par_produit.setdefault(location.produit_id, []).append(location)
        # Le stock restant tient compte de toutes les locations, des options en cours et des indisponibilités
        occupations = utils_locations.Get_occupations(debut, fin, produits=self.produits)
        indisponibles = utils_locations.Get_jours_indisponibles(debut.date(), fin.date() - datetime.timedelta(days=1))

        # Colonnes
        mois = []
        if vue == "jour":
            parametres = self.dict_donnees["parametres"]
            h_min, h_max = parametres["heure_min"], parametres["heure_max"]
            for location in locations:
                if location.date_debut.date() == debut.date():
                    h_min = min(h_min, location.date_debut.hour)
                    h_max = max(h_max, min(24, location.date_debut.hour + 1))
                if location.date_fin and location.date_fin.date() == debut.date():
                    h_min = min(h_min, max(0, location.date_fin.hour - 1))
                    h_max = max(h_max, min(24, location.date_fin.hour + (1 if location.date_fin.minute else 0)))
            colonnes = [{"texte": "%dh" % heure} for heure in range(h_min, h_max)]
            total_entete = "Reste"
        elif vue == "annee":
            for index in range(12):
                numero = debut.month - 1 + index
                mois.append(datetime.date(debut.year + numero // 12, numero % 12 + 1, 1))
            colonnes = [{"texte": "%s %d" % (MOIS_COURTS[date.month - 1], date.year)} for date in mois]
            total_entete = "Occupé"
        else:
            colonnes = []
            for index in range(jours):
                date = debut.date() + datetime.timedelta(days=index)
                nom = JOURS[date.weekday()]
                colonnes.append({"texte": str(date.day), "sous": nom.capitalize() if vue == "semaine" else nom[0].upper(), "fond": self.Fond_date(date),
                                 "couleur": ROUGE if utils_dates.EstFerie(date, self.feries) else TEXTE})
            total_entete = "Occupé"
        fonds = [{"fond": colonne.get("fond")} for colonne in colonnes]
        lignes = [[Ligne(largeur=largeur, hauteur=22, libelle="Produits", colonnes=colonnes, total=total_entete, type_ligne="entete")]]

        idcategorie = None
        for produit in self.produits:
            if produit.categorie_id != idcategorie:
                idcategorie = produit.categorie_id
                lignes.append([Ligne(largeur=largeur, hauteur=16, libelle=produit.categorie.nom, type_ligne="categorie")])
            locations_produit = par_produit.get(produit.pk, [])
            stock, libelle = max(1, produit.quantite or 1), produit.nom + (" (%d)" % produit.quantite if produit.quantite > 1 else "")
            barres, reperes, occupes = [], [], {}
            for location in locations_produit:
                premier, dernier = max(0, (location.date_debut.date() - debut.date()).days), min(jours - 1, (Dernier_jour(location, fin.date()) - debut.date()).days)
                for index in range(premier, dernier + 1) if location.Est_bloquante() else []:
                    occupes[index] = occupes.get(index, 0) + (location.quantite or 1) / stock
                if vue == "annee":
                    continue
                if vue == "jour":
                    minutes = [(date - debut).total_seconds() / 60 if date else 1440 for date in (location.date_debut, location.date_fin)]
                    x0, x1 = [max(0, min(1, (valeur - h_min * 60) / ((h_max - h_min) * 60))) for valeur in minutes]
                else:
                    x0, x1 = premier / jours, (dernier + 1) / jours
                if x1 <= x0:
                    continue
                quantite = " x%d" % location.quantite if produit.quantite > 1 else ""
                texte = "%s%s %s" % (Format_horaires(location) + " " if vue != "mois" else "", location.famille, quantite)
                barres.append({"x0": x0, "x1": x1, "texte": texte.strip(), "etat": location.etat, "court": str(location.quantite) if produit.quantite > 1 else str(location.date_debut.hour)})

            # Indisponibilités
            if self.dict_donnees["indisponibilites"] and vue != "annee":
                for occupation in occupations.get(produit.pk, []):
                    if occupation.indisponibilite:
                        if vue == "jour":
                            minutes = [(date - debut).total_seconds() / 60 if date else 1440 for date in (occupation.date_debut, occupation.date_fin)]
                            x0, x1 = [max(0, min(1, (valeur - h_min * 60) / ((h_max - h_min) * 60))) for valeur in minutes]
                        else:
                            x0 = max(0, (occupation.date_debut.date() - debut.date()).days) / jours
                            x1 = (min(jours - 1, (Dernier_jour(occupation, fin.date()) - debut.date()).days) + 1) / jours
                        if x1 > x0:
                            barres.append({"x0": x0, "x1": x1, "texte": occupation.indisponibilite.motif + (" x%d" % occupation.quantite if produit.quantite > 1 else ""), "court": "", "etat": "INDISPONIBLE"})

            # Les barres qui se chevauchent sont placées l'une sous l'autre
            fins = []
            for barre in sorted(barres, key=lambda barre: (barre["x0"], -barre["x1"])):
                barre["couloir"] = next((index for index, valeur in enumerate(fins) if valeur <= barre["x0"] + 1e-6), len(fins))
                if barre["couloir"] == len(fins):
                    fins.append(0)
                fins[barre["couloir"]] = barre["x1"]

            # Les jours où tout le stock est indisponible ne comptent pas dans le taux d'occupation
            jours_fermes = [min(1, indisponibles.get(produit.pk, {}).get(debut.date() + datetime.timedelta(days=index), 0) / stock) for index in range(jours)]

            def nbre_ouverts(premier, dernier):
                return len([index for index in range(premier, dernier) if index in occupes or jours_fermes[index] < 1])

            if vue == "jour":
                reste = utils_locations.Calcule_reste(produit.quantite, occupations.get(produit.pk, []), debut, fin)
                total = "" if self.dict_donnees["idfamille"] else "%d / %d" % (reste, produit.quantite)
            else:
                total = "%d %%" % round(100.0 * len(occupes) / nbre_ouverts(0, jours)) if nbre_ouverts(0, jours) else "Indisp."
            if vue == "annee":
                for index, date in enumerate(mois):
                    suivant = mois[index + 1] if index < 11 else fin.date()
                    valeurs = [occupes.get((date - debut.date()).days + jour, 0) for jour in range((suivant - date).days)]
                    nbre = len([valeur for valeur in valeurs if valeur])
                    premier = (date - debut.date()).days
                    reperes.append({"colonne": index, "jours": valeurs, "indisponibles": jours_fermes[premier:premier + len(valeurs)] if self.dict_donnees["indisponibilites"] else [],
                                    "texte": "%d %%" % round(100.0 * nbre / nbre_ouverts(premier, premier + len(valeurs))) if nbre else "-"})
            # Une ligne ne peut pas dépasser la hauteur d'une page
            for premier_couloir in range(0, max(1, len(fins)), 30):
                partie = [dict(barre, couloir=barre["couloir"] - premier_couloir) for barre in barres if premier_couloir <= barre["couloir"] < premier_couloir + 30]
                nbre_couloirs = max(1, min(30, len(fins) - premier_couloir))
                lignes.append([Ligne(largeur=largeur, hauteur=32 if vue == "annee" else nbre_couloirs * HAUTEUR_BARRE + 5, libelle=libelle + (" (suite)" if premier_couloir else ""), colonnes=fonds, total=total, couleur=Couleur(produit.couleur), barres=partie, reperes=reperes)])

        tableau = Table(lignes, [largeur], repeatRows=1)
        tableau.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0), ("BOX", (0, 0), (-1, -1), 0.6, GRILLE)]))
        self.story.append(tableau)
