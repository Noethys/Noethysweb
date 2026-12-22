# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import html
from decimal import Decimal
from core.utils import utils_dates, utils_formule_filtres
from django.utils.html import format_html
from django.utils.safestring import SafeString, mark_safe
from django.urls import reverse_lazy, reverse



class Colonne():
    def __init__(self, code="", label="", classe="CharField", label_filtre=""):
        self.code = code
        self.label = label
        self.classe = classe
        self.label_filtre = label_filtre


class CustomDatatable():
    """ Tableau simple. Les valeurs des lignes sont échappées à l'affichage : utiliser mark_safe ou format_html pour du HTML construit par l'application """
    def __init__(self, colonnes=[], lignes=[], filtres=[], mode="ET", formule=None):
        self.colonnes = colonnes
        self.lignes = lignes

        # Filtrage : toutes les conditions (ET), au moins une (OU) ou formule avancée (arbre de numéros de filtres)
        if filtres:
            dict_colonnes = self.Get_dict_colonnes()
            lignes_temp = []
            for ligne in self.lignes:
                tests = [self.Tester_filtre(ligne, filtre, dict_colonnes) for filtre in filtres]
                if mode == "FORMULE" and formule:
                    # Un filtre qui ne concerne aucune colonne (None) est neutre : considéré comme vrai, y compris sous un NON
                    valide = utils_formule_filtres.Evaluer(formule, feuille=lambda numero: tests[numero - 1], et=lambda a, b: a and b, ou=lambda a, b: a or b, non=lambda a: not a, vrai=True)
                else:
                    resultats = [resultat for resultat in tests if resultat is not None]
                    valide = not resultats or (any(resultats) if mode == "OU" else all(resultats))
                if valide:
                    lignes_temp.append(ligne)
            self.lignes = lignes_temp

    def Tester_filtre(self, ligne=None, filtre=None, dict_colonnes={}):
        """ Renvoie True si la ligne respecte le filtre, False sinon, None si le filtre ne concerne aucune colonne """
        champ = filtre["champ"]
        condition = filtre["condition"]
        criteres = filtre["criteres"]

        if champ not in dict_colonnes:
            return None
        colonne = dict_colonnes[champ]

        # Valeur à étudier
        valeur = ligne[colonne.index]

        # Conditions sur valeur vide
        if condition in ("EST_VIDE", "EST_NUL"):
            return valeur in (None, "")
        if condition in ("EST_PAS_VIDE", "EST_PAS_NUL"):
            return valeur not in (None, "")

        try:
            # Conversion
            if colonne.classe == "DecimalField":
                try:
                    valeur = Decimal(valeur)
                except:
                    valeur = 0
                criteres = [Decimal(critere) for critere in criteres]

            if colonne.classe == "FloatField":
                valeur = float(valeur)
                criteres = [float(critere) for critere in criteres]

            if colonne.classe == "IntegerField":
                valeur = int(valeur)
                criteres = [int(critere) for critere in criteres]

            if colonne.classe == "DateField":
                # Les lignes contiennent généralement des dates au format français (jj/mm/aaaa)
                if isinstance(valeur, str) and "/" in valeur:
                    valeur = utils_dates.ConvertDateFRtoDate(valeur)
                else:
                    valeur = utils_dates.ConvertDateENGtoDate(valeur or None)
                criteres = [utils_dates.ConvertDateENGtoDate(critere) for critere in criteres]
                if valeur is None:
                    return False

            if colonne.classe == "BooleanField":
                valeur = True if valeur in (True, "True", "Oui", "oui") else False

            if colonne.classe in ("CharField", ""):
                # Les cellules HTML de l'application (SafeString) sont comparées sans leurs entités
                valeur = (html.unescape(str(valeur)) if isinstance(valeur, SafeString) else str(valeur or "")).lower()
                criteres = [str(critere or "").lower() for critere in criteres]

            # Comparaison
            if condition == "EGAL" and not valeur == criteres[0]: return False
            if condition == "DIFFERENT" and not valeur != criteres[0]: return False
            if condition == "SUPERIEUR" and not valeur > criteres[0]: return False
            if condition == "INFERIEUR" and not valeur < criteres[0]: return False
            if condition == "SUPERIEUR_EGAL" and not valeur >= criteres[0]: return False
            if condition == "INFERIEUR_EGAL" and not valeur <= criteres[0]: return False
            if condition == "CONTIENT" and criteres[0] not in valeur: return False
            if condition == "NE_CONTIENT_PAS" and criteres[0] in valeur: return False
            if condition == "COMPRIS" and not (criteres[0] <= valeur <= criteres[1]): return False
            if condition == "VRAI" and not valeur == True: return False
            if condition == "FAUX" and not valeur == False: return False
        except (TypeError, ValueError, IndexError, ArithmeticError):
            # Valeur ou critère non comparable : la ligne est exclue plutôt que de provoquer une erreur 500
            return False

        return True

    def Get_dict_colonnes(self):
        dict_colonnes = {}
        for index, colonne in enumerate(self.colonnes):
            colonne.index = index
            dict_colonnes[colonne.code] = colonne
        return dict_colonnes


class ColonneAction:
    def __init__(self):
        self.liste_boutons = []

    def Ajouter(self, url=None, title="", image=""):
        if image == "modifier": image = "fa-pencil"
        if image == "imprimer": image = "fa-file-pdf-o"
        if image == "ouvrir": image = "fa-folder-open-o"
        if image == "famille": image = "fa-users"
        bouton = format_html("""<a type='button' class='btn btn-default btn-sm' href='{}' title='{}'><i class="fa {}"></i></a>""", url, title, image)
        self.liste_boutons.append(bouton)

    def Render(self):
        return mark_safe("&nbsp;".join(self.liste_boutons))

    def __str__(self):
        return self.Render()

