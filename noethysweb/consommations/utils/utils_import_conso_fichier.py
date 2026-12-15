# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Lecture des fichiers Excel ou CSV pour l'import des consommations.

Ce module ne fait aucun accès à la base de données. Il lit le fichier, détecte sa structure (tableau croisé ou liste)
et le transforme en une liste d'entrées : une par individu, date et créneau.
Les numéros de lignes et de colonnes de la structure commencent à 1, comme dans Excel.
"""

import csv, datetime, io, logging, re, unicodedata
logger = logging.getLogger(__name__)
from individus.utils.utils_inscriptions_assistant_lot import Erreur, Get_entier, Normaliser_texte
from parametrage.utils.utils_import_evenements import Convertir_cellule, Lire_heure, Normaliser

MAX_TAILLE_FICHIER = 10 * 1024 * 1024    # 10 Mo
MAX_LIGNES = 3000
MAX_COLONNES = 400
MAX_CELLULES = 150000
MAX_LIGNES_VIDES = 500                   # Arrêt de la lecture d'une feuille après ce nombre de lignes vides consécutives
NBRE_LIGNES_ENTETE = 20                  # Les en-têtes sont recherchés dans les premières lignes
NBRE_COLONNES_APERCU = 45

DISPOSITIONS = ("tableau", "liste")
ORGANISATIONS = ("deux", "ensemble", "dates", "creneaux")
FORMATS_DATES = ("complete", "jour_mois", "jour_semaine", "num_jour", "feuille")
NOMS = ("deux", "nom_prenom", "prenom_nom")

JOURS = {"lundi": 0, "mardi": 1, "mercredi": 2, "jeudi": 3, "vendredi": 4, "samedi": 5, "dimanche": 6, "lun": 0, "mar": 1, "mer": 2, "jeu": 3, "ven": 4,
         "sam": 5, "dim": 6, "lu": 0, "ma": 1, "me": 2, "je": 3, "ve": 4, "sa": 5, "di": 6}
MOIS = {"janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12,
        "janv": 1, "jan": 1, "fevr": 2, "fev": 2, "avr": 4, "juil": 7, "sept": 9, "sep": 9, "oct": 10, "nov": 11, "dec": 12}

TITRES_NOM = ("nom", "noms", "nom enfant", "nom de l enfant", "nom eleve", "nom de l eleve", "nom de famille")
TITRES_PRENOM = ("prenom", "prenoms", "prenom enfant", "prenom de l enfant", "prenom eleve", "prenom de l eleve")
TITRES_NOM_COMPLET = ("enfant", "enfants", "eleve", "eleves", "individu", "individus", "nom prenom", "nom et prenom", "noms prenoms", "noms et prenoms", "prenom nom",
                      "prenom et nom", "nom prenom enfant", "nom et prenom de l enfant", "nom et prenom de l eleve", "nom complet")
TITRES_DATE = ("date", "jour", "dates", "date conso", "date consommation", "date de presence")
TITRES_CRENEAU = ("unite", "creneau", "prestation", "activite", "service", "unite de consommation", "type", "accueil", "periode")
TITRES_VALEUR = ("etat", "presence", "present", "statut", "valeur", "pointage")
TITRES_DEBUT = ("heure debut", "heure de debut", "debut", "arrivee", "heure arrivee", "heure d arrivee", "entree")
TITRES_FIN = ("heure fin", "heure de fin", "fin", "depart", "heure depart", "heure de depart", "sortie")
TITRES_QUANTITE = ("quantite", "qte", "nombre", "nb", "nbre")

MOTIF_TOTAL = re.compile(r"^(sous )?(total|totaux|s total|somme|effectif|effectifs|nombre|nbre|nb|moyenne|synthese)\b")
MOTIF_TITRE = re.compile(r"\b(tps|ps|ms|gs|cp|ce1|ce2|cm1|cm2|ulis|classe|groupe|niveau|section|maternelle|elementaire|primaire|college|6eme|5eme|4eme|3eme)\b")
MOTIF_CRENEAU = re.compile(r"(matin|midi|soir|apres|gouter|repas|cantine|garderie|accueil|etude|journee|arrivee|depart|\bam\b|\bpm\b|\d\s*h)")


# ---------------------------------------------- Lecture ----------------------------------------------

def Nettoyer_ligne(valeurs=()):
    valeurs = [re.sub(r"\s+", " ", Convertir_cellule(valeur)).strip() for valeur in valeurs[:MAX_COLONNES]]
    while valeurs and not valeurs[-1]:
        valeurs.pop()
    return valeurs


def Lire_lignes(lignes=[], nom=""):
    """ Lignes nettoyées de la feuille, sans les lignes vides de fin """
    resultats, nbre_vides, nbre_cellules = [], 0, 0
    for valeurs in lignes:
        valeurs = Nettoyer_ligne(list(valeurs))
        nbre_vides = 0 if valeurs else nbre_vides + 1
        if nbre_vides > MAX_LIGNES_VIDES:
            break
        resultats.append(valeurs)
        nbre_cellules += len(valeurs)
        if len(resultats) - nbre_vides > MAX_LIGNES or nbre_cellules > MAX_CELLULES:
            raise Erreur("La feuille '%s' est trop volumineuse (%d lignes maximum). Découpez le fichier en plusieurs fichiers." % (nom, MAX_LIGNES))
    while resultats and not resultats[-1]:
        resultats.pop()
    return resultats


def Lire_fichier(fichier=None):
    """ Lit toutes les feuilles d'un fichier XLSX ou CSV : {"nom_fichier", "feuilles": [{"nom", "lignes": [[texte, ...], ...]}]} """
    if not fichier:
        raise Erreur("Sélectionnez un fichier")
    nom = fichier.name.lower()
    if not nom.endswith((".xlsx", ".xlsm", ".csv")):
        raise Erreur("Le fichier doit être au format XLSX ou CSV. Pour un fichier .xls ou .ods, enregistrez-le au préalable au format .xlsx.")
    if fichier.size > MAX_TAILLE_FICHIER:
        raise Erreur("Le fichier est trop volumineux (%d Mo maximum)" % (MAX_TAILLE_FICHIER // (1024 * 1024)))
    contenu = fichier.read()
    feuilles = []

    if nom.endswith(".csv"):
        try:
            texte = contenu.decode("utf-8-sig")
        except UnicodeDecodeError:
            texte = contenu.decode("cp1252", errors="replace")
        debut = "\n".join(texte.splitlines()[:20])
        separateur = max((";", "\t", ","), key=debut.count)
        try:
            feuilles.append({"nom": "CSV", "lignes": Lire_lignes(csv.reader(io.StringIO(texte), delimiter=separateur), "CSV")})
        except csv.Error:
            raise Erreur("Le fichier CSV n'a pas pu être lu")
    else:
        from openpyxl import load_workbook
        try:
            classeur = load_workbook(filename=io.BytesIO(contenu), data_only=True, read_only=True)
        except Exception as err:
            logger.debug("Import des consommations : fichier illisible (%s)", err)
            raise Erreur("Le fichier n'a pas pu être lu. Vérifiez qu'il s'agit bien d'un fichier XLSX valide.")
        try:
            for feuille in classeur.worksheets:
                feuille.reset_dimensions()  # Les dimensions enregistrées par certains logiciels sont fausses
                feuilles.append({"nom": feuille.title, "lignes": Lire_lignes(feuille.iter_rows(values_only=True), feuille.title)})
        finally:
            classeur.close()

    feuilles = [feuille for feuille in feuilles if feuille["lignes"]]
    if not feuilles:
        raise Erreur("Le fichier ne contient aucune donnée")
    if sum(len(ligne) for feuille in feuilles for ligne in feuille["lignes"]) > MAX_CELLULES:
        raise Erreur("Le fichier est trop volumineux. Découpez-le en plusieurs fichiers.")
    return {"nom_fichier": fichier.name, "feuilles": feuilles}


def Cellule(feuille={}, ligne=None, colonne=None):
    """ Texte d'une cellule (numéros à partir de 1) """
    if not ligne or not colonne or ligne < 1 or colonne < 1 or ligne > len(feuille["lignes"]):
        return ""
    valeurs = feuille["lignes"][ligne - 1]
    return valeurs[colonne - 1] if colonne <= len(valeurs) else ""


def Nbre_colonnes(feuille={}):
    return max([len(ligne) for ligne in feuille["lignes"]] or [0])


def Nom_colonne(numero=1):
    texte = ""
    while numero:
        numero, reste = divmod(numero - 1, 26)
        texte = chr(65 + reste) + texte
    return texte


# ---------------------------------------------- Dates ----------------------------------------------

def Sans_accents(texte=""):
    """ Minuscules sans accents, en conservant la longueur du texte """
    return "".join(unicodedata.normalize("NFD", c)[0] for c in texte).lower()


def Creer_date(annee, mois, jour):
    try:
        return datetime.date(int(annee), int(mois), int(jour))
    except ValueError:
        return None


NOMS_MOIS = "|".join(sorted(MOIS, key=len, reverse=True))
NOMS_JOURS = "|".join(sorted(JOURS, key=len, reverse=True))
MOTIF_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?: 00:00)?(?!\d)")
MOTIF_COMPLETE = re.compile(r"(?<!\d)(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4}|\d{2})(?!\d)")
MOTIF_TEXTE = re.compile(r"(?<!\d)(\d{1,2})(?:er)?[ \-]+(%s)\b\.?(?:[ \-]+(\d{4}|\d{2})(?![\dh:]))?" % NOMS_MOIS)
MOTIF_JOUR_MOIS = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?![\d/])")
MOTIF_JOUR = re.compile(r"\b(%s)\b\.?" % NOMS_JOURS)
MOTIF_NUMERO = re.compile(r"^\D{0,2}?(\d{1,2})(?:er)?(?![\dh:/.])(?!\s*h\b)")


def Analyser_date(texte=""):
    """ Recherche une date dans un en-tête : {"date", "jour_mois", "jour", "numero", "reste"}. "reste" est le texte sans la date """
    resultat = {"date": None, "jour_mois": None, "jour": None, "numero": None, "reste": texte}
    if not texte:
        return resultat
    travail, reste = Sans_accents(texte), texte

    def Retirer(trouve):
        return travail[:trouve.start()] + " " * (trouve.end() - trouve.start()) + travail[trouve.end():], \
               reste[:trouve.start()] + " " * (trouve.end() - trouve.start()) + reste[trouve.end():]

    trouve = MOTIF_ISO.search(travail)
    if trouve:
        resultat["date"] = Creer_date(*trouve.groups())
    if not resultat["date"]:
        trouve = MOTIF_COMPLETE.search(travail)
        if trouve:
            annee = int(trouve.group(3))
            resultat["date"] = Creer_date(annee + 2000 if annee < 100 else annee, trouve.group(2), trouve.group(1))
    if not resultat["date"]:
        trouve = MOTIF_TEXTE.search(travail)
        if trouve and Creer_date(2024, MOIS[trouve.group(2)], trouve.group(1)):
            mois = MOIS[trouve.group(2)]
            if trouve.group(3):
                annee = int(trouve.group(3))
                resultat["date"] = Creer_date(annee + 2000 if annee < 100 else annee, mois, trouve.group(1))
            else:
                resultat["jour_mois"] = (int(trouve.group(1)), mois)
        else:
            trouve = MOTIF_JOUR_MOIS.search(travail)
            if trouve and Creer_date(2024, trouve.group(2), trouve.group(1)):
                resultat["jour_mois"] = (int(trouve.group(1)), int(trouve.group(2)))
    if resultat["date"] or resultat["jour_mois"]:
        travail, reste = Retirer(trouve)

    trouve = MOTIF_JOUR.search(travail)
    if trouve:
        resultat["jour"] = JOURS[trouve.group(1)]
        travail, reste = Retirer(trouve)

    if not resultat["date"] and not resultat["jour_mois"]:
        decalage = len(travail) - len(travail.lstrip())
        trouve = MOTIF_NUMERO.search(travail.lstrip())
        if trouve and 1 <= int(trouve.group(1)) <= 31:
            resultat["numero"] = int(trouve.group(1))
            fin = decalage + trouve.end()
            resultat["reste_numero"] = Nettoyer_reste(reste[fin:])
    resultat["reste"] = Nettoyer_reste(reste)
    return resultat


def Nettoyer_reste(texte=""):
    texte = re.sub(r"\(\s*\)", " ", re.sub(r"\s+", " ", texte))
    return re.sub(r"\s+", " ", texte).strip(" -–—·:,;/|").strip()


def Convertir_date(analyse={}, format_date="complete", annee=None, reference=None, precedente=None):
    """ Date correspondant à un en-tête selon le format choisi (None si l'en-tête n'est pas une date) """
    if format_date in ("complete", "jour_mois"):
        if analyse["date"]:
            return analyse["date"]
        if analyse["jour_mois"] and annee:
            jour, mois = analyse["jour_mois"]
            date = Creer_date(annee, mois, jour)
            # Passage à l'année suivante dans un fichier à cheval sur deux années (28/12, 04/01...)
            if date and precedente and (precedente - date).days > 180:
                date = Creer_date(annee + 1, mois, jour)
            return date
        return None
    if format_date == "jour_semaine" and reference and analyse["jour"] is not None:
        return reference - datetime.timedelta(days=reference.weekday()) + datetime.timedelta(days=analyse["jour"])
    if format_date == "num_jour" and reference and analyse["numero"]:
        return Creer_date(reference.year, reference.month, analyse["numero"])
    return None


def Is_total(texte=""):
    return bool(MOTIF_TOTAL.match(Normaliser(texte)))


def Get_cle(texte=""):
    """ Clé de comparaison d'un créneau ou d'une valeur : sans accents ni majuscules, ou le texte brut pour un symbole """
    return Normaliser(texte) or texte.strip()


def Get_cle_nom(texte=""):
    return " ".join(re.sub(r"[^A-Z0-9 ]", " ", Normaliser_texte(texte)).split())[:200]


# ---------------------------------------------- Structure ----------------------------------------------

def Lire_structure(donnees={}):
    """ Vérifie et complète la structure transmise par la page """
    donnees = donnees if isinstance(donnees, dict) else {}
    structure = {
        "disposition": donnees.get("disposition") if donnees.get("disposition") in DISPOSITIONS else "tableau",
        "organisation": donnees.get("organisation") if donnees.get("organisation") in ORGANISATIONS else "deux",
        "format_dates": donnees.get("format_dates") if donnees.get("format_dates") in FORMATS_DATES else "complete",
        "noms": donnees.get("noms") if donnees.get("noms") in NOMS else "deux",
        "periode_par_feuille": bool(donnees.get("periode_par_feuille")),
        "ignorer_titres": bool(donnees.get("ignorer_titres", True)),
        "references": {},
    }
    for champ in ("ligne_dates", "ligne_creneaux", "col_debut", "col_fin", "col_nom", "col_prenom", "ligne_debut", "ligne_fin", "annee",
                  "col_date", "col_creneau", "col_valeur", "col_heure_debut", "col_heure_fin", "col_quantite"):
        valeur = Get_entier(donnees.get(champ))
        structure[champ] = valeur if valeur and 0 < valeur < 100000 else None
    if structure["annee"] and not 2000 <= structure["annee"] <= 2100:
        raise Erreur("L'année n'est pas valide")
    if structure["organisation"] == "creneaux":
        structure["format_dates"] = "feuille"
    elif structure["format_dates"] == "feuille":
        structure["format_dates"] = "complete"
    for index, valeur in (donnees.get("references") if isinstance(donnees.get("references"), dict) else {}).items():
        texte = str(valeur or "")
        texte = texte + "-01" if re.match(r"^\d{4}-\d{2}$", texte) else texte
        try:
            structure["references"][str(index)] = datetime.date.fromisoformat(texte[:10]) if texte else None
        except ValueError:
            raise Erreur("Une des dates saisies n'est pas valide")
    return structure


def Structure_vers_json(structure={}):
    return dict(structure, references={index: str(date) if date else "" for index, date in structure["references"].items()})


def Get_reference(structure={}, index_feuille=0, feuilles=[]):
    """ Date de référence de la feuille (jour, semaine ou mois) """
    references = structure["references"]
    if structure["periode_par_feuille"]:
        return references.get(str(index_feuille))
    return next((references[str(index)] for index in feuilles if references.get(str(index))), None)


def Trouver_colonne(feuille={}, ligne=None, titres=(), deja=()):
    for colonne, texte in enumerate(feuille["lignes"][ligne - 1], start=1):
        if texte and colonne not in deja and Normaliser(texte) in titres:
            return colonne
    return None


def Chercher_colonnes_noms(feuille={}):
    """ Ligne des titres et colonnes du nom et du prénom : (ligne, mode, col_nom, col_prenom) """
    for ligne in range(1, min(NBRE_LIGNES_ENTETE, len(feuille["lignes"])) + 1):
        col_prenom = Trouver_colonne(feuille, ligne, TITRES_PRENOM)
        col_nom = Trouver_colonne(feuille, ligne, TITRES_NOM)
        if col_nom and col_prenom:
            return ligne, "deux", col_nom, col_prenom
        col_complet = Trouver_colonne(feuille, ligne, TITRES_NOM_COMPLET) or col_nom
        if col_complet:
            return ligne, "nom_prenom", col_complet, None
    # Sans titre reconnu : première colonne contenant surtout des textes différents
    for colonne in range(1, min(Nbre_colonnes(feuille), 10) + 1):
        textes = [valeurs[colonne - 1] for valeurs in feuille["lignes"] if len(valeurs) >= colonne and valeurs[colonne - 1]]
        noms = [texte for texte in textes if re.search(r"[^\W\d_]{2,}", texte) and Analyser_date(texte)["date"] is None]
        if len(noms) >= 3 and len(noms) >= 0.8 * len(textes) and len(set(noms)) >= 0.8 * len(noms):
            return None, "nom_prenom", colonne, None
    return None, "nom_prenom", 1, None


def Deviner_ordre_noms(feuille={}, colonne=1, ligne_debut=1):
    """ Alice EXEMPLE ou EXEMPLE Alice, d'après les majuscules """
    prenom_nom, nom_prenom = 0, 0
    for valeurs in feuille["lignes"][ligne_debut - 1:]:
        mots = (valeurs[colonne - 1] if len(valeurs) >= colonne else "").split()
        if len(mots) >= 2 and len(mots[0]) > 1 and len(mots[-1]) > 1:
            if mots[-1].isupper() and not mots[0].isupper():
                prenom_nom += 1
            elif mots[0].isupper() and not mots[-1].isupper():
                nom_prenom += 1
    return "prenom_nom" if prenom_nom > nom_prenom else "nom_prenom"


def Trouver_date_feuille(feuille={}, avant_ligne=10):
    """ Première date complète trouvée dans le nom de la feuille ou dans les lignes de titre """
    textes = [feuille["nom"]] + [texte for ligne in feuille["lignes"][:avant_ligne] for texte in ligne[:5]]
    for texte in textes:
        date = Analyser_date(texte)["date"]
        if date:
            return date
    # Mois et année : "Novembre 2026"
    for texte in textes:
        trouve = re.search(r"\b(%s)\b\.? (\d{4})" % NOMS_MOIS, Sans_accents(texte))
        if trouve:
            return datetime.date(int(trouve.group(2)), MOIS[trouve.group(1)], 1)
    # Numéro de semaine : "S47", "Semaine 47"
    for texte in textes:
        trouve = re.search(r"\b(?:s|sem|semaine)\.? ?(\d{1,2})\b", Sans_accents(texte))
        if trouve and 1 <= int(trouve.group(1)) <= 52:
            aujourdhui = datetime.date.today()
            # Année dont la semaine est la plus proche d'aujourd'hui
            return min((datetime.date.fromisocalendar(annee, int(trouve.group(1)), 1) for annee in range(aujourdhui.year - 1, aujourdhui.year + 2)), key=lambda d: abs((d - aujourdhui).days))
    return None


def Trouver_annee(feuille={}):
    """ Année indiquée dans les premières lignes (la plus récente date complète, sinon l'année en cours) """
    date = None
    for ligne in feuille["lignes"][:NBRE_LIGNES_ENTETE]:
        for texte in ligne[:5]:
            date = date or Analyser_date(texte)["date"]
    return date.year if date else datetime.date.today().year


def Chercher_ligne_dates(feuille={}):
    """ Ligne d'en-tête contenant le plus de dates : (ligne, format, colonnes) """
    meilleure = None
    for ligne in range(1, min(NBRE_LIGNES_ENTETE, len(feuille["lignes"])) + 1):
        valeurs = feuille["lignes"][ligne - 1]
        analyses = {colonne: Analyser_date(texte) for colonne, texte in enumerate(valeurs, start=1) if texte and len(texte) <= 60}
        nbre_remplies = len([texte for texte in valeurs if texte])
        colonnes_dates = [c for c, a in analyses.items() if a["date"] or a["jour_mois"]]
        candidats = []
        if len(colonnes_dates) >= 2 or (len(colonnes_dates) == 1 and nbre_remplies >= 3):
            candidats.append((3, "complete" if all(analyses[c]["date"] for c in colonnes_dates) else "jour_mois", colonnes_dates))
        colonnes_jours = [c for c, a in analyses.items() if a["jour"] is not None and not a["date"] and not a["jour_mois"]]
        colonnes_numeros = [c for c, a in analyses.items() if a["numero"]]
        numeros = [analyses[c]["numero"] for c in colonnes_numeros]
        if len(numeros) >= 5 and all(b >= a for a, b in zip(numeros, numeros[1:])) and len(set(numeros)) >= 5:
            candidats.append((2, "num_jour", colonnes_numeros))
        if len(colonnes_jours) >= 2:
            candidats.append((1, "jour_semaine", colonnes_jours))
        for priorite, format_dates, colonnes in candidats:
            if meilleure is None or (priorite, len(colonnes)) > meilleure[0]:
                meilleure = ((priorite, len(colonnes)), ligne, format_dates, colonnes)
    return meilleure[1:] if meilleure else (None, None, [])


def Detecter_liste(feuille={}):
    """ Structure d'une liste (une ligne par consommation), ou None """
    for ligne in range(1, min(NBRE_LIGNES_ENTETE, len(feuille["lignes"])) + 1):
        col_date = Trouver_colonne(feuille, ligne, TITRES_DATE)
        if not col_date:
            continue
        textes = [Cellule(feuille, numero, col_date) for numero in range(ligne + 1, len(feuille["lignes"]) + 1)]
        textes = [texte for texte in textes if texte]
        analyses = [Analyser_date(texte) for texte in textes[:200]]
        nbre_dates = len([a for a in analyses if a["date"] or a["jour_mois"]])
        if not nbre_dates or nbre_dates < 0.6 * len(analyses):
            continue
        ligne_noms, noms, col_nom, col_prenom = Chercher_colonnes_noms(feuille)
        if noms != "deux":
            noms = Deviner_ordre_noms(feuille, col_nom, ligne + 1)
        return {
            "disposition": "liste", "format_dates": "complete" if all(a["date"] for a in analyses if a["date"] or a["jour_mois"]) else "jour_mois",
            "annee": Trouver_annee(feuille), "noms": noms, "col_nom": col_nom, "col_prenom": col_prenom, "col_date": col_date,
            "col_creneau": Trouver_colonne(feuille, ligne, TITRES_CRENEAU), "col_valeur": Trouver_colonne(feuille, ligne, TITRES_VALEUR),
            "col_heure_debut": Trouver_colonne(feuille, ligne, TITRES_DEBUT), "col_heure_fin": Trouver_colonne(feuille, ligne, TITRES_FIN),
            "col_quantite": Trouver_colonne(feuille, ligne, TITRES_QUANTITE), "ligne_debut": ligne + 1, "ligne_fin": len(feuille["lignes"]),
        }
    return None


def Is_texte_creneau(texte=""):
    """ Vrai si le texte ressemble à un titre de créneau plutôt qu'à une valeur de pointage """
    cle = Normaliser(texte)
    return bool(MOTIF_CRENEAU.search(Sans_accents(texte))) or (len(cle) >= 3 and cle not in ("oui", "non", "abs", "present", "absent", "annule"))


def Detecter_structure(feuilles=[], selection=[]):
    """ Propose une structure d'après la première feuille sélectionnée """
    feuille = feuilles[selection[0]]
    ligne_dates, format_dates, colonnes = Chercher_ligne_dates(feuille)
    liste = Detecter_liste(feuille)
    if liste and len(colonnes) < 2:
        structure = dict(liste)
    else:
        ligne_noms, noms, col_nom, col_prenom = Chercher_colonnes_noms(feuille)
        structure = {"disposition": "tableau", "annee": Trouver_annee(feuille), "noms": noms, "col_nom": col_nom, "col_prenom": col_prenom,
                     "ligne_dates": ligne_dates, "format_dates": format_dates}
        col_derniere_nom = max(col_nom or 1, col_prenom or 0)
        colonnes = [colonne for colonne in colonnes if colonne > col_derniere_nom] or colonnes
        if ligne_dates and colonnes:
            analyses = [Analyser_date(Cellule(feuille, ligne_dates, colonne)) for colonne in colonnes]
            # Ligne des créneaux : juste sous les dates, remplie là où les dates sont en cellules fusionnées ou avec des titres de créneaux
            ligne_creneaux = ligne_dates + 1
            col_max = max(len(feuille["lignes"][ligne_dates - 1]), len(feuille["lignes"][ligne_creneaux - 1]) if ligne_creneaux <= len(feuille["lignes"]) else 0)
            dessous = {colonne: Cellule(feuille, ligne_creneaux, colonne) for colonne in range(colonnes[0], col_max + 1)}
            remplies = {colonne: texte for colonne, texte in dessous.items() if texte}
            # La ligne n'est pas une ligne de titres si elle contient déjà un nom d'individu
            is_individu = bool(ligne_noms and ligne_noms < ligne_creneaux and Cellule(feuille, ligne_creneaux, col_nom))
            nbre_titres = len([texte for texte in remplies.values() if Is_texte_creneau(texte)])
            if remplies and not is_individu and nbre_titres >= 0.6 * len(remplies) and len(remplies) >= len(colonnes) and not (ligne_noms and ligne_noms > ligne_creneaux):
                structure.update({"organisation": "deux", "ligne_creneaux": ligne_creneaux, "col_debut": colonnes[0]})
                # Dernière colonne : on s'arrête au premier titre qui n'est pas une date (synthèse, totaux...)
                derniere = colonnes[0]
                for colonne in range(colonnes[0], col_max + 1):
                    titre = Cellule(feuille, ligne_dates, colonne)
                    if (titre and colonne not in colonnes) or Is_total(dessous.get(colonne, "")):
                        break
                    if dessous.get(colonne):
                        derniere = colonne
                structure["col_fin"] = derniere
                ligne_entete = max(ligne_creneaux, ligne_noms or 0)
            else:
                restes = [a.get("reste_numero", "") if format_dates == "num_jour" else a["reste"] for a in analyses]
                nbre_creneaux = len([reste for reste in restes if reste and (MOTIF_CRENEAU.search(Sans_accents(reste)))])
                cles = [a["date"] or a["jour_mois"] or (a["numero"] if format_dates == "num_jour" else a["jour"]) for a in analyses]
                ensemble = nbre_creneaux >= 0.5 * len(restes) or (len(set(cles)) < len(cles) and all(restes))
                structure.update({"organisation": "ensemble" if ensemble else "dates", "col_debut": colonnes[0], "col_fin": colonnes[-1]})
                ligne_entete = max(ligne_dates, ligne_noms or 0)
        else:
            # Aucune date dans les en-têtes : une feuille par jour, avec seulement les créneaux
            ligne_entete = ligne_noms or 1
            titres = [colonne for colonne, texte in enumerate(feuille["lignes"][ligne_entete - 1], start=1) if texte and colonne > col_derniere_nom and not Is_total(texte)]
            structure.update({"organisation": "creneaux", "format_dates": "feuille", "ligne_dates": None, "ligne_creneaux": ligne_entete,
                              "col_debut": titres[0] if titres else col_derniere_nom + 1, "col_fin": titres[-1] if titres else max(Nbre_colonnes(feuille), col_derniere_nom + 1)})
        structure["ligne_debut"] = ligne_entete + 1
        structure["ligne_fin"] = len(feuille["lignes"])
        if noms != "deux":
            structure["noms"] = Deviner_ordre_noms(feuille, col_nom, ligne_entete + 1)

    Proposer_references(structure, feuilles, selection)
    return Lire_structure(structure)


def Proposer_references(structure={}, feuilles=[], selection=[]):
    """ Propose le jour, la semaine ou le mois de chaque feuille d'après son nom ou ses titres """
    dates = {index: Trouver_date_feuille(feuilles[index], max((structure.get("ligne_dates") or structure.get("ligne_debut") or 2) - 1, 1)) for index in selection}
    if structure.get("format_dates") in ("jour_semaine", "num_jour", "feuille"):
        periodes = {(date.isocalendar()[:2] if structure["format_dates"] == "jour_semaine" else (date.year, date.month) if structure["format_dates"] == "num_jour" else date) for date in dates.values() if date}
        structure["periode_par_feuille"] = len(selection) > 1 and (len(periodes) > 1 or structure["format_dates"] == "feuille")
    structure["references"] = {str(index): str(date) if date else "" for index, date in dates.items()}


def Adapter_structure(structure={}, feuilles=[], selection=[]):
    """ Adapte la structure d'un modèle à un nouveau fichier : les lignes, les colonnes et les dates de fin peuvent changer """
    structure = dict(structure)
    feuille = feuilles[selection[0]]
    structure["ligne_fin"] = max(len(feuilles[index]["lignes"]) for index in selection)
    structure["annee"] = Trouver_annee(feuille)
    if structure.get("disposition") == "tableau" and structure.get("format_dates") == "num_jour":
        structure["col_fin"] = max(structure.get("col_fin") or 1, Chercher_ligne_dates(feuille)[2][-1] if Chercher_ligne_dates(feuille)[2] else 1)
    par_feuille = structure.get("periode_par_feuille")
    Proposer_references(structure, feuilles, selection)
    if par_feuille and len(selection) > 1:
        structure["periode_par_feuille"] = True
    return Lire_structure(structure)


# ---------------------------------------------- Extraction ----------------------------------------------

def Get_colonnes(feuille={}, structure={}, reference=None):
    """ Colonnes de données d'un tableau croisé : [{"colonne", "date", "creneau", "cle"}] """
    colonnes = []
    organisation, format_dates = structure["organisation"], structure["format_dates"]
    date, precedente, creneau_precedent = None, None, ""
    for colonne in range(structure["col_debut"] or 1, min(structure["col_fin"] or 0, MAX_COLONNES) + 1):
        texte_date = Cellule(feuille, structure["ligne_dates"], colonne) if organisation != "creneaux" else ""
        texte_creneau = Cellule(feuille, structure["ligne_creneaux"], colonne) if organisation in ("deux", "creneaux") else ""
        creneau = ""
        if organisation == "creneaux":
            date, creneau = reference, texte_creneau
            if not creneau:
                continue
        else:
            analyse = Analyser_date(texte_date)
            if texte_date:
                date = Convertir_date(analyse, format_dates, structure["annee"], reference, precedente)
                precedente = date or precedente
            elif organisation != "deux":
                date = None
            if organisation == "deux":
                # Une ligne de créneaux placée au-dessus des dates peut aussi être fusionnée
                if not texte_creneau and (structure["ligne_creneaux"] or 0) < (structure["ligne_dates"] or 0):
                    texte_creneau = creneau_precedent
                creneau = creneau_precedent = texte_creneau
                if not creneau:
                    continue
            elif organisation == "ensemble":
                creneau = analyse.get("reste_numero", "") if format_dates == "num_jour" else analyse["reste"]
        if not date or Is_total(creneau):
            continue
        colonnes.append({"colonne": colonne, "date": date, "creneau": creneau, "cle": Get_cle(creneau)})
    return colonnes


def Get_nom(feuille={}, ligne=1, structure={}):
    """ (nom, prénom) de la ligne. Dans une colonne unique, le texte complet est dans le nom """
    nom = Cellule(feuille, ligne, structure["col_nom"])
    prenom = Cellule(feuille, ligne, structure["col_prenom"]) if structure["noms"] == "deux" else ""
    return nom, prenom


def Get_type_ligne(feuille={}, ligne=1, structure={}, colonnes=[]):
    """ Type de la ligne : "individu", "ignoree" (titre, total, en-tête répété) ou "vide" """
    if not feuille["lignes"][ligne - 1]:
        return "vide"
    nom, prenom = Get_nom(feuille, ligne, structure)
    if not Get_cle_nom("%s %s" % (nom, prenom)) or not re.search(r"[^\W\d_]", nom + prenom):
        return "ignoree"
    if structure["ignorer_titres"]:
        normalise = Normaliser("%s %s" % (nom, prenom))
        if Is_total(nom) or normalise in TITRES_NOM + TITRES_NOM_COMPLET:
            return "ignoree"
        if structure["disposition"] == "tableau" and not prenom and MOTIF_TITRE.search(normalise) and not any(Cellule(feuille, ligne, c["colonne"]) for c in colonnes):
            return "ignoree"
    return "individu"


def Verifier_structure(structure={}):
    if not structure["col_nom"] or (structure["noms"] == "deux" and not structure["col_prenom"]):
        raise Erreur("Indiquez la colonne du nom et celle du prénom")
    if not structure["ligne_debut"] or not structure["ligne_fin"] or structure["ligne_debut"] > structure["ligne_fin"]:
        raise Erreur("La première et la dernière ligne des individus ne sont pas valides")
    if structure["disposition"] == "liste":
        if not structure["col_date"]:
            raise Erreur("Indiquez la colonne de la date")
        return
    if not structure["col_debut"] or not structure["col_fin"] or structure["col_debut"] > structure["col_fin"]:
        raise Erreur("La première et la dernière colonne des en-têtes ne sont pas valides")
    if structure["organisation"] != "creneaux" and not structure["ligne_dates"]:
        raise Erreur("Indiquez la ligne des dates")
    if structure["organisation"] in ("deux", "creneaux") and not structure["ligne_creneaux"]:
        raise Erreur("Indiquez la ligne des créneaux")


class Extraction():
    """ Transforme les feuilles sélectionnées en entrées.
    self.entrees = [{"nom" (clé), "date", "creneau" (clé), "valeur", "debut", "fin", "quantite"}]. Les 3 derniers champs concernent les listes """

    def __init__(self, feuilles=[], selection=[], structure={}):
        Verifier_structure(structure)
        self.feuilles, self.selection, self.structure = feuilles, selection, structure
        self.entrees, self.noms, self.creneaux = [], {}, {}
        self.dates = set()
        self.nbre_ignorees = 0
        self.dates_invalides = []
        self.types_lignes, self.colonnes = {}, {}
        for index in selection:
            getattr(self, "Extraire_%s" % structure["disposition"])(index, feuilles[index])

    def Ajouter_nom(self, feuille={}, ligne=1):
        nom, prenom = Get_nom(feuille, ligne, self.structure)
        texte = ("%s %s" % (nom, prenom)).strip()
        cle = Get_cle_nom(texte)
        self.noms.setdefault(cle, {"cle": cle, "nom": nom, "prenom": prenom, "texte": texte})
        return cle

    def Extraire_tableau(self, index=0, feuille={}):
        reference = Get_reference(self.structure, index, self.selection)
        colonnes = self.colonnes[index] = Get_colonnes(feuille, self.structure, reference)
        for colonne in colonnes:
            self.dates.add(colonne["date"])
            self.creneaux.setdefault(colonne["cle"], colonne["creneau"])
        types = self.types_lignes[index] = {}
        for ligne in range(self.structure["ligne_debut"], min(self.structure["ligne_fin"], len(feuille["lignes"])) + 1):
            types[ligne] = Get_type_ligne(feuille, ligne, self.structure, colonnes)
            if types[ligne] == "ignoree":
                self.nbre_ignorees += 1
            if types[ligne] != "individu":
                continue
            cle = self.Ajouter_nom(feuille, ligne)
            for colonne in colonnes:
                self.entrees.append({"nom": cle, "date": colonne["date"], "creneau": colonne["cle"], "valeur": Cellule(feuille, ligne, colonne["colonne"])})

    def Extraire_liste(self, index=0, feuille={}):
        s = self.structure
        types = self.types_lignes[index] = {}
        self.colonnes[index] = []
        precedente = None
        for ligne in range(s["ligne_debut"], min(s["ligne_fin"], len(feuille["lignes"])) + 1):
            types[ligne] = Get_type_ligne(feuille, ligne, s)
            if types[ligne] == "ignoree":
                self.nbre_ignorees += 1
            if types[ligne] != "individu":
                continue
            date = Convertir_date(Analyser_date(Cellule(feuille, ligne, s["col_date"])), s["format_dates"], s["annee"], None, precedente)
            if not date:
                self.dates_invalides.append("%s, ligne %d" % (feuille["nom"], ligne))
                continue
            precedente = date
            self.dates.add(date)
            creneau = Cellule(feuille, ligne, s["col_creneau"]) if s["col_creneau"] else ""
            self.creneaux.setdefault(Get_cle(creneau), creneau)
            entree = {"nom": self.Ajouter_nom(feuille, ligne), "date": date, "creneau": Get_cle(creneau),
                      "valeur": Cellule(feuille, ligne, s["col_valeur"]) if s["col_valeur"] else "Ligne présente"}
            for champ, colonne in (("debut", "col_heure_debut"), ("fin", "col_heure_fin"), ("quantite", "col_quantite")):
                if s[colonne]:
                    entree[champ] = Cellule(feuille, ligne, s[colonne])
            self.entrees.append(entree)


def Get_apercu(extraction=None):
    """ Aperçu coloré de chaque feuille : les premières lignes, puis les dernières """
    s = extraction.structure
    apercus = []
    for index in extraction.selection:
        feuille = extraction.feuilles[index]
        nbre_lignes = len(feuille["lignes"])
        colonnes = {colonne["colonne"]: colonne for colonne in extraction.colonnes[index]}
        nbre_colonnes = min(Nbre_colonnes(feuille), NBRE_COLONNES_APERCU)
        debut = max(min(s["ligne_debut"], s["ligne_dates"] or 9999, s["ligne_creneaux"] or 9999) - 3, 1) if s["ligne_debut"] > 15 else 1
        numeros = [n for n in range(debut, nbre_lignes + 1) if feuille["lignes"][n - 1]]
        limite = s["ligne_debut"] + 11
        visibles = [n for n in numeros if n <= limite]
        finales = [n for n in numeros if n > limite][-4:]
        lignes = []
        for numero in visibles + finales:
            if lignes and numero == (finales[0] if finales else None) and numero - lignes[-1]["numero"] > 1:
                lignes.append({"numero": None, "cellules": []})
            type_ligne = extraction.types_lignes[index].get(numero)
            cellules = []
            for colonne in range(1, nbre_colonnes + 1):
                zone = ""
                if s["disposition"] == "tableau" and colonne in colonnes and numero == s["ligne_dates"] and s["organisation"] != "creneaux":
                    zone = "date" if s["organisation"] != "ensemble" else "creneau"
                elif s["disposition"] == "tableau" and colonne in colonnes and numero == s["ligne_creneaux"] and s["organisation"] in ("deux", "creneaux"):
                    zone = "creneau"
                elif type_ligne != "individu":
                    zone = "ignore"
                elif colonne == s["col_nom"] or (s["noms"] == "deux" and colonne == s["col_prenom"]):
                    zone = "nom"
                elif s["disposition"] == "liste":
                    if colonne == s["col_date"]:
                        zone = "date"
                    elif colonne == s["col_creneau"]:
                        zone = "creneau"
                    elif colonne not in (s["col_valeur"], s["col_heure_debut"], s["col_heure_fin"], s["col_quantite"]):
                        zone = "hors"
                elif colonne not in colonnes:
                    zone = "hors"
                texte = Cellule(feuille, numero, colonne)
                if re.match(r"^\d{4}-\d{2}-\d{2}$", texte):
                    texte = datetime.date.fromisoformat(texte).strftime("%d/%m/%Y")
                cellules.append([texte[:60], zone])
            lignes.append({"numero": numero, "cellules": cellules})
        apercus.append({"index": index, "nom": feuille["nom"], "colonnes": [Nom_colonne(c) for c in range(1, nbre_colonnes + 1)], "lignes": lignes,
                        "tronque": Nbre_colonnes(feuille) > nbre_colonnes})
    return apercus


# ---------------------------------------------- Valeurs ----------------------------------------------

def Lire_heure_texte(texte=""):
    """ Heure au format HH:MM, ou None si la cellule est vide. Lève ValueError si l'heure n'est pas valide """
    texte = texte.strip()
    trouve = re.match(r"^(\d{1,2})[.,](\d{2})$", texte)   # 16.35 ou 16,35
    if trouve and int(trouve.group(2)) <= 59:
        texte = "%s:%s" % trouve.groups()
    heure = Lire_heure(texte)
    return heure.strftime("%H:%M") if heure else None


def Lire_plage(texte=""):
    """ 7h45-8h30, 07:45 à 08:30... -> ("07:45", "08:30") """
    morceaux = [morceau for morceau in re.split(r"\s*(?:-|–|—|/|>|\bà\b|\ba\b)\s*", re.sub(r"^\s*de\s+", "", texte.strip(), flags=re.I), flags=re.I) if morceau]
    if len(morceaux) != 2:
        raise ValueError("La plage horaire '%s' n'est pas valide" % texte)
    return Lire_heure_texte(morceaux[0]), Lire_heure_texte(morceaux[1])


def Is_heure(texte=""):
    return bool(re.match(r"^\d{1,2}\s*[h:]\s*(\d{2})?(:\d{2})?$", texte.strip().lower()))


def Is_plage(texte=""):
    try:
        return bool(re.search(r"[h:]", texte.lower())) and all(Lire_plage(texte))
    except ValueError:
        return False


def Detecter_contenu(titre="", valeurs=[]):
    """ Contenu probable des cellules d'un créneau d'après ses valeurs et son titre """
    remplies = [valeur for valeur in valeurs if valeur]
    if not remplies:
        return "presence"
    if len([v for v in remplies if Is_plage(v)]) >= 0.7 * len(remplies):
        return "plage"
    if len([v for v in remplies if Is_heure(v)]) >= 0.7 * len(remplies):
        return "fin" if re.search(r"(depart|fin|sortie)", Sans_accents(titre)) else "debut"
    return "presence"
