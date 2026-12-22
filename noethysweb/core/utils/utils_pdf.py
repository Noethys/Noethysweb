# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Paragraphe ReportLab tolérant, à utiliser à la place de reportlab.platypus.Paragraph.

ReportLab interprète des balises (<b>, <font>, <img>...) dans le texte des paragraphes. Une donnée saisie par une famille (ex : un contact
nommé "<b>Paul") pouvait donc provoquer une erreur et bloquer toute l'édition, ou faire insérer une image du serveur.
- Un texte correct est affiché exactement comme avec la classe d'origine.
- Seules les images des fichiers statiques de l'application sont autorisées.
- Un texte mal formé est réparé (balises fermées, caractères spéciaux échappés) au lieu de bloquer l'édition. """

import logging, os, re
logger = logging.getLogger(__name__)
from django.conf import settings
from reportlab.platypus import Paragraph as ParagraphReportlab

BALISES = ("a", "b", "br", "em", "font", "greek", "i", "img", "link", "nobr", "para", "span", "strike", "strong", "sub", "sup", "super", "u")
BALISES_SIMPLES = ("br", "img")
TAILLE_MAX = 200    # Taille maximale (en points) demandée par une balise : au-delà, le texte ne tient plus dans la page

ATTRIBUT = r"""\s+[A-Za-z_][\w:-]*\s*=\s*(?:"[^"<>]*"|'[^'<>]*'|[^\s"'<>=]+)"""
REGEX_BALISE = re.compile(r"<(/?)([A-Za-z]+)((?:%s)*)\s*(/?)>" % ATTRIBUT)
REGEX_BALISE_SENSIBLE = re.compile(r"<(?=\s*(?:img|ondraw|font|span|para)\b)", re.IGNORECASE)
REGEX_SRC = re.compile(r"""\bsrc\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""", re.IGNORECASE)
REGEX_TAILLE = re.compile(r"""\b(?:size|fontsize|leading|space\w*|\w*indent|rise|width|height)\s*=\s*["']?\s*[+-]?(\d+)""", re.IGNORECASE)
REGEX_ESPERLUETTE = re.compile(r"&(?!(?:[A-Za-z][A-Za-z0-9]*|#[0-9]+|#[xX][0-9A-Fa-f]+);)")


def Echapper(texte=""):
    """ Échappe les caractères spéciaux, en conservant les entités existantes (&nbsp; &amp;...) """
    return REGEX_ESPERLUETTE.sub("&amp;", texte).replace("<", "&lt;").replace(">", "&gt;")


def Image_autorisee(attributs=""):
    """ Seules les images des fichiers statiques de l'application peuvent être insérées """
    correspondance = REGEX_SRC.search(attributs)
    if not correspondance:
        return False
    repertoire = os.path.realpath(str(settings.STATIC_ROOT))
    chemin = os.path.realpath(next(valeur for valeur in correspondance.groups() if valeur is not None) if any(correspondance.groups()) else "")
    return chemin.startswith(repertoire + os.sep)


def Balise_autorisee(balise=None):
    nom, attributs = balise.group(2).lower(), balise.group(3)
    if nom not in BALISES:
        return False
    if nom == "img" and not balise.group(1) and not Image_autorisee(attributs):
        return False
    return not any(int(taille) > TAILLE_MAX for taille in REGEX_TAILLE.findall(attributs))


def Securiser(texte=""):
    """ Neutralise les images non autorisées et les tailles démesurées. Les autres textes ne sont pas modifiés """
    def Remplacer(correspondance):
        balise = REGEX_BALISE.match(texte, correspondance.start())
        return "<" if balise and Balise_autorisee(balise) else "&lt;"
    return REGEX_BALISE_SENSIBLE.sub(Remplacer, texte)


def Reparer(texte=""):
    """ Reconstruit un texte mal formé : balises inconnues échappées, balises orphelines retirées ou fermées """
    resultat, ouvertes, position = [], [], 0
    for balise in REGEX_BALISE.finditer(texte):
        resultat.append(Echapper(texte[position:balise.start()]))
        position = balise.end()
        nom = balise.group(2).lower()
        if not Balise_autorisee(balise):
            resultat.append(Echapper(balise.group(0)))
        elif nom in BALISES_SIMPLES:
            if not balise.group(1):
                resultat.append("<%s%s/>" % (nom, balise.group(3)))
        elif balise.group(1):
            # Balise fermante : ferme aussi les balises ouvertes depuis
            if nom in ouvertes:
                while ouvertes:
                    derniere = ouvertes.pop()
                    resultat.append("</%s>" % derniere)
                    if derniere == nom:
                        break
        elif nom == "para" and "".join(resultat).strip():
            continue    # <para> n'est accepté qu'au début du texte
        elif not balise.group(4):
            ouvertes.append(nom)
            resultat.append("<%s%s>" % (nom, balise.group(3)))
    resultat.append(Echapper(texte[position:]))
    resultat.extend("</%s>" % nom for nom in reversed(ouvertes))
    return "".join(resultat)


def Texte_brut(texte=""):
    """ Dernier recours : retire toutes les balises sauf les retours à la ligne """
    lignes = re.split(r"<br\s*/?>", texte, flags=re.IGNORECASE)
    return "<br/>".join(Echapper(REGEX_BALISE.sub("", ligne)) for ligne in lignes)


class Paragraph(ParagraphReportlab):
    def _setup(self, text, style, bulletText, frags, cleaner):
        if frags is not None or not isinstance(text, str) or "<" not in text:
            return super(Paragraph, self)._setup(text, style, bulletText, frags, cleaner)
        try:
            return super(Paragraph, self)._setup(Securiser(text), style, bulletText, frags, cleaner)
        except Exception as err:
            logger.warning("PDF : texte mal formé réparé (%s)" % type(err).__name__)
        try:
            return super(Paragraph, self)._setup(Reparer(text), style, bulletText, frags, cleaner)
        except Exception:
            return super(Paragraph, self)._setup(Texte_brut(text), style, bulletText, frags, cleaner)
