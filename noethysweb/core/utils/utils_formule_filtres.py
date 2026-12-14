# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Formule avancée des filtres de liste : 1 ET (2 OU NON 3)

Une formule est représentée par un arbre :
    ["F", n]                 -> filtre n
    ["ET", [enfant, ...]]    -> tous les enfants
    ["OU", [enfant, ...]]    -> au moins un enfant
    ["NON", enfant]          -> inverse de l'enfant

Priorités : NON, puis ET, puis OU. Ainsi NON 1 ET 2 OU 3 se lit ((NON 1) ET 2) OU 3.

L'arbre saisi par l'utilisateur contient les numéros affichés sur les pastilles (1, 2, 3...).
L'arbre enregistré contient les ID des filtres (FiltreListe.idfiltre) : ainsi la suppression ou l'ajout
d'un filtre ne décale rien. Au chargement, les filtres supprimés sont retirés de la formule
et les nouveaux filtres y sont ajoutés avec ET.
"""

import re, json
from functools import reduce

LONGUEUR_MAX = 300
REGEX_JETON = re.compile(r"\d+|ET(?![A-Z])|OU(?![A-Z])|NON(?![A-Z])|\(|\)")


class ErreurFormule(ValueError):
    pass


def Tokeniser(texte=""):
    texte = (texte or "").upper()
    jetons, position = [], 0
    while position < len(texte):
        if texte[position].isspace():
            position += 1
            continue
        resultat = REGEX_JETON.match(texte, position)
        if not resultat:
            raise ErreurFormule("« %s » inattendu" % texte[position])
        jetons.append(resultat.group(0))
        position = resultat.end()
    return jetons


def Analyser(texte="", nbre_filtres=0):
    """ Convertit le texte saisi en arbre (numéros de 1 à nbre_filtres). Lève ErreurFormule si la formule est incorrecte. """
    if len(texte or "") > LONGUEUR_MAX:
        raise ErreurFormule("La formule est trop longue (%d caractères maximum)" % LONGUEUR_MAX)
    jetons = Tokeniser(texte)
    if not jetons:
        raise ErreurFormule("Saisissez une formule")
    position = [0]

    def Suivant():
        return jetons[position[0]] if position[0] < len(jetons) else None

    def Primaire():
        jeton = Suivant()
        position[0] += 1
        if jeton == "NON":
            return ["NON", Primaire()]
        if jeton == "(":
            noeud = Expression_ou()
            if Suivant() != ")":
                raise ErreurFormule("Parenthèse fermante manquante")
            position[0] += 1
            return noeud
        if jeton and jeton.isdigit():
            numero = int(jeton)
            if not 1 <= numero <= nbre_filtres:
                raise ErreurFormule("Le filtre %d n'existe pas (filtres 1 à %d)" % (numero, nbre_filtres))
            return ["F", numero]
        if jeton is None:
            raise ErreurFormule("Formule incomplète")
        raise ErreurFormule("« %s » inattendu" % jeton)

    def Expression(operateur, sous_expression):
        enfants = [sous_expression()]
        while Suivant() == operateur:
            position[0] += 1
            enfants.append(sous_expression())
        return enfants[0] if len(enfants) == 1 else [operateur, enfants]

    def Expression_et():
        return Expression("ET", Primaire)

    def Expression_ou():
        return Expression("OU", Expression_et)

    try:
        arbre = Expression_ou()
    except RecursionError:
        raise ErreurFormule("La formule est trop complexe")
    if position[0] < len(jetons):
        raise ErreurFormule("« %s » inattendu" % jetons[position[0]])
    return Simplifier(arbre)


def Est_valide(arbre):
    """ Vérifie la structure d'un arbre (lu dans la base de données) """
    if not isinstance(arbre, list) or len(arbre) != 2:
        return False
    if arbre[0] == "F":
        return isinstance(arbre[1], int)
    if arbre[0] == "NON":
        return Est_valide(arbre[1])
    if arbre[0] in ("ET", "OU") and isinstance(arbre[1], list) and arbre[1]:
        return all(Est_valide(enfant) for enfant in arbre[1])
    return False


def Convertir(arbre, fonction):
    """ Remplace chaque numéro de filtre par fonction(numero). Si fonction renvoie None, le filtre est retiré. """
    if arbre is None:
        return None
    if arbre[0] == "F":
        valeur = fonction(arbre[1])
        return None if valeur is None else ["F", valeur]
    if arbre[0] == "NON":
        # Si le filtre inversé a été supprimé, la négation disparaît avec lui
        enfant = Convertir(arbre[1], fonction)
        return None if enfant is None else Simplifier(["NON", enfant])
    enfants = [enfant for enfant in (Convertir(enfant, fonction) for enfant in arbre[1]) if enfant is not None]
    if not enfants:
        return None
    return Simplifier([arbre[0], enfants])


def Simplifier(arbre):
    """ Supprime les niveaux inutiles : ET(a) -> a, ET(a, ET(b, c)) -> ET(a, b, c), NON(NON(a)) -> a """
    if arbre is None or arbre[0] == "F":
        return arbre
    if arbre[0] == "NON":
        enfant = Simplifier(arbre[1])
        return enfant[1] if enfant[0] == "NON" else ["NON", enfant]
    enfants = []
    for enfant in arbre[1]:
        enfant = Simplifier(enfant)
        if enfant[0] == arbre[0]:
            enfants.extend(enfant[1])
        else:
            enfants.append(enfant)
    return enfants[0] if len(enfants) == 1 else [arbre[0], enfants]


def Get_numeros(arbre):
    if arbre is None:
        return set()
    if arbre[0] == "F":
        return {arbre[1]}
    if arbre[0] == "NON":
        return Get_numeros(arbre[1])
    return set().union(*[Get_numeros(enfant) for enfant in arbre[1]])


def Texte(arbre):
    """ Convertit un arbre en texte : 1 ET (2 OU NON 3) """
    if arbre is None:
        return ""
    if arbre[0] == "F":
        return str(arbre[1])
    if arbre[0] == "NON":
        texte = Texte(arbre[1])
        return "NON %s" % (texte if arbre[1][0] in ("F", "NON") else "(%s)" % texte)
    textes = []
    for enfant in arbre[1]:
        texte = Texte(enfant)
        if arbre[0] == "ET" and enfant[0] == "OU":
            texte = "(%s)" % texte
        textes.append(texte)
    return (" %s " % arbre[0]).join(textes)


def Evaluer(arbre, feuille, et, ou, non=None, vrai=True):
    """ Évalue l'arbre : feuille(numero) donne la valeur d'un filtre, et/ou combinent deux valeurs, non inverse une valeur.
    Si feuille renvoie None, le filtre est neutre (il ne s'applique pas) : il vaut 'vrai', y compris sous un NON. """
    valeur = Evaluer_noeud(arbre, feuille, et, ou, non)
    return vrai if valeur is None else valeur


def Evaluer_noeud(arbre, feuille, et, ou, non):
    if arbre[0] == "F":
        return feuille(arbre[1])
    if arbre[0] == "NON":
        valeur = Evaluer_noeud(arbre[1], feuille, et, ou, non)
        if valeur is None:
            return None
        if non is None:
            raise ErreurFormule("La négation n'est pas disponible pour cette liste")
        return non(valeur)
    # Les filtres neutres sont ignorés (équivalent à 'vrai' dans un ET)
    valeurs = [Evaluer_noeud(enfant, feuille, et, ou, non) for enfant in arbre[1]]
    if arbre[0] == "OU" and None in valeurs:
        # Comme avant : un filtre neutre dans un OU rend le OU toujours vrai
        return None
    valeurs = [valeur for valeur in valeurs if valeur is not None]
    return reduce(et if arbre[0] == "ET" else ou, valeurs) if valeurs else None


def Enregistrer(texte="", ids_filtres=[]):
    """ Analyse le texte saisi (numéros) et renvoie le JSON à enregistrer (ID des filtres) """
    arbre = Analyser(texte, len(ids_filtres))
    return json.dumps(Convertir(arbre, lambda numero: ids_filtres[numero - 1]))


def Charger(valeur_db=None, ids_filtres=[]):
    """ Renvoie l'arbre en numéros (1, 2...) correspondant aux filtres actuels, ou None """
    if not ids_filtres:
        return None
    try:
        arbre = json.loads(valeur_db) if valeur_db else None
    except (TypeError, ValueError):
        arbre = None
    if not Est_valide(arbre):
        arbre = None

    # Retire les filtres supprimés et convertit les ID en numéros
    numeros = {idfiltre: index + 1 for index, idfiltre in enumerate(ids_filtres)}
    arbre = Convertir(arbre, lambda idfiltre: numeros.get(idfiltre))

    # Ajoute avec ET les filtres absents de la formule (filtres ajoutés après la saisie de la formule)
    absents = [["F", numero] for numero in range(1, len(ids_filtres) + 1) if numero not in Get_numeros(arbre)]
    if absents:
        arbre = Simplifier(["ET", ([arbre] if arbre else []) + absents])
    return arbre
