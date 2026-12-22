# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import re
from django.utils.html import strip_tags, conditional_escape
from django.utils.safestring import mark_safe
from core.utils import utils_preferences


def Masquer_iban(iban="", caractere="*"):
    """ Masque un IBAN pour ne laisser apparaître que ses 4 derniers caractères """
    if not iban:
        return ""
    iban = str(iban).replace(" ", "")
    return caractere * max(len(iban) - 4, 0) + iban[-4:]

def Echapper(valeur=None):
    """ Échappe une donnée à insérer dans du HTML construit en Python (None est conservé) """
    return None if valeur is None else conditional_escape(valeur)

def Echapper_crispy(valeur=None):
    """ Échappe une donnée à insérer dans un HTML() de crispy forms. Ce texte est interprété comme un gabarit Django :
    les accolades sont donc neutralisées en plus du HTML """
    return mark_safe(conditional_escape("" if valeur is None else valeur).replace("{", "&#123;").replace("}", "&#125;"))

def Convert_liste_to_texte_virgules(liste=[]):
    """ Convertit un liste ['a', 'b', 'c'] en un texte 'a, b et c' """
    if len(liste) == 0:
        return ""
    elif len(liste) == 1:
        return liste[0]
    else:
        return ", ".join(liste[:-1]) + " et " + liste[-1]

def Incrementer(texte=""):
    """ Incrémenter un numéro dans une chaîne """
    lastNum = re.compile(r'(?:[^\d]*(\d+)[^\d]*)+')
    if isinstance(texte, int):
        texte = str(texte)
    m = lastNum.search(texte)
    if m:
        next = str(int(m.group(1))+1)
        start, end = m.span(1)
        texte = texte[:max(end-len(next), start)] + next + texte[end:]
    return texte

def Fusionner_motscles(texte, dict_motscles={}):
    for motcle, valeur in dict_motscles.items():
        texte = texte.replace(motcle, str(valeur))
    return texte

def Formate_montant(montant=0.0, avec_symbole=True):
    if not montant: montant = 0.0
    texte = "%.02f" % montant
    if avec_symbole:
        texte += " %s" % utils_preferences.Get_symbole_monnaie()
    return texte


def ConvertStrToListe(texte=None, siVide=[], separateur=";", typeDonnee="entier"):
    """ Convertit un texte "1;2;3;4" en [1, 2, 3, 4] """
    if texte == None or texte == "":
        return siVide
    listeResultats = []
    temp = texte.split(separateur)
    for ID in temp:
        if typeDonnee == "entier":
            ID = int(ID)
        listeResultats.append(ID)
    return listeResultats

def ConvertListeToStr(liste=[], separateur=";"):
    """ Convertit une liste en texte """
    if liste == None : liste = []
    return separateur.join([str(x) for x in liste])

def Supprimer_accents(texte=""):
    import unicodedata
    return unicodedata.normalize('NFKD', texte).encode('ASCII', 'ignore').decode("utf-8")

def Textify(html):
    """ Convertit un html en str """
    text_only = re.sub('[ \t]+', ' ', strip_tags(html))
    return text_only.replace('\n ', '\n').strip()

def Creation_tout_cocher(nom_champ=""):
    """ Utilisé pour générer un lien tout cocher et un lien tout décocher à insérer dans un help_text pour un CheckboxSelectMultiple """
    texte = """<a href="javascript:void(0)" onclick="$('input[name=%s]').prop('checked', true);">Tout cocher</a>""" % nom_champ
    texte += """ | <a href="javascript:void(0)" onclick="$('input[name=%s]').prop('checked', false);">Tout décocher</a>""" % nom_champ
    return texte
