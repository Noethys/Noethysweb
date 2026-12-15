# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Moteur de l'import des consommations depuis un fichier Excel ou CSV.

- La lecture du fichier est faite par utils_import_conso_fichier.
- Les contrôles (ouvertures, capacités, incompatibilités...) sont ceux de l'assistant de traitement par lot.
- L'enregistrement est fait par paquets d'individus avec la grille virtuelle, pour conserver exactement les règles
  de facturation de la grille des consommations.
"""

import datetime, json, logging, re, time, uuid
from collections import Counter
logger = logging.getLogger(__name__)
from django.db.models import Max, Q
from core.models import Consommation, CorrespondanceImportConso, Evenement, Individu, Inscription, ModeleImportConso, Unite
from core.utils import utils_dates, utils_historique
from consommations.utils import utils_assistant_traitement_lot as moteur_lot, utils_import_conso_fichier as lecteur
from consommations.utils.utils_assistant_traitement_lot import Date_fr, Get_activite, Heure, Lire_parametres, ETATS_POINTES
from individus.utils.utils_inscriptions_assistant_lot import Erreur, Get_entier, Get_liste_entiers, Get_nom_complet, Get_valeurs, Normaliser_texte, Par_paquets

LIBELLE_FONCTION = "Importer des consommations"
CLE_SESSION = "import_consommations"          # Fichiers lus
CLE_SESSION_LOT = "import_consommations_lot"  # Dernier import (pour l'annulation)
MAX_FICHIERS_SESSION = 2
TAILLE_PAQUET = 10
NBRE_MAX_VALEURS = 40
SEUIL_RESSEMBLANCE = 0.9

ACTIONS_ABSENTE = {"present": "Importer comme présent", "reservation": "Importer comme réservation", "absentj": "Importer comme absence justifiée",
                   "absenti": "Importer comme absence injustifiée", "rien": "Ne rien faire"}
ACTIONS_RESERVATION = {"present": "Passer en présent", "conserver": "Conserver telle quelle", "absentj": "Passer en absence justifiée",
                       "absenti": "Passer en absence injustifiée", "supprimer": "Supprimer la réservation"}
CONTENUS = {"presence": "Présence", "debut": "Heure de début", "fin": "Heure de fin", "plage": "Plage horaire (7h45-8h30)", "quantite": "Quantité"}
CONTENUS_UNITES = {"Unitaire": ["presence"], "Horaire": ["presence", "debut", "fin", "plage"], "Multihoraires": ["presence", "debut", "fin", "plage"],
                   "Quantite": ["presence", "quantite"], "Evenement": ["presence"]}

VALEURS_PRESENT = ("1", "x", "xx", "oui", "o", "p", "pr", "pres", "present", "presente", "v", "vrai", "true", "ok", "y", "yes", "reservation", "reserve", "ligne presente", "✓", "✔", "☑", "✅")
VALEURS_ABSENT = ("", "0", "non", "n", "a", "abs", "absent", "absente", "annule", "annulee", "faux", "false", "no", "-", "–", "/", "☐", "❌", "absence justifiee", "absence injustifiee")

# Résultat de chaque case : (groupe d'affichage, libellé)
STATUTS = {
    "creer": ("creer", "Consommation créée"),
    "attente": ("attente", "Créée en attente (complet)"),
    "modifier": ("modifier", "Réservation modifiée"),
    "supprimer": ("supprimer", "Réservation supprimée"),
    "pointee": ("inchange", "Déjà pointée : inchangée"),
    "existe": ("inchange", "Déjà existante : inchangée"),
    "reservation_sans": ("reserve", "Réservation sans présence : conservée"),
    "ecart": ("reserve", "Pointée présente, mais absente du fichier : conservée"),
    "conservee": ("reserve", "Réservation existante : conservée"),
    "sans_reservation": ("erreur", "Aucune réservation à pointer"),
    "doublon": ("inchange", "Présence en double dans le fichier"),
    "facturee": ("erreur", "Consommation facturée : conservée"),
    "forfait": ("erreur", "Consommation liée à un forfait : conservée"),
    "interdit": ("erreur", "Consommation en attente ou refusée : conservée"),
    "ferme": ("erreur", "Jour fermé pour le groupe"),
    "incompatible": ("erreur", "Unité incompatible déjà réservée"),
    "hors_inscription": ("erreur", "Hors période d'inscription"),
    "plusieurs_inscriptions": ("erreur", "Plusieurs inscriptions possibles à cette date"),
    "unite_groupe": ("erreur", "Unité non proposée à ce groupe"),
    "unite_validite": ("erreur", "Unité hors période de validité"),
    "evenement": ("erreur", "Aucun événement, ou plusieurs événements, à cette date"),
    "heure_manquante": ("erreur", "Heure manquante"),
    "valeur_invalide": ("erreur", "Heure ou quantité non valide"),
    "non_inscrit": ("erreur", "Individu non importé"),
}
STATUTS_ACTION = ("creer", "attente", "modifier", "supprimer")
STATUTS_RETENUS = ("creer", "attente", "modifier", "pointee", "existe")


# ---------------------------------------------- Fichier en session ----------------------------------------------

def Memoriser_fichier(request=None, activite=None, donnees={}):
    """ Mémorise le fichier lu sous un jeton (plusieurs onglets peuvent être ouverts en parallèle) """
    fichiers = dict(request.session.get(CLE_SESSION, {}))
    jeton = uuid.uuid4().hex
    fichiers[jeton] = {"activite": activite.pk, "nom_fichier": donnees["nom_fichier"], "feuilles": donnees["feuilles"]}
    while len(fichiers) > MAX_FICHIERS_SESSION:
        del fichiers[next(iter(fichiers))]
    request.session[CLE_SESSION] = fichiers
    return jeton


def Oublier_fichier(request=None, jeton=""):
    fichiers = dict(request.session.get(CLE_SESSION, {}))
    if fichiers.pop(str(jeton or ""), None):
        request.session[CLE_SESSION] = fichiers


def Get_fichier(p={}, request=None):
    """ Activité, fichier mémorisé et feuilles sélectionnées """
    activite = Get_activite(p.get("idactivite"), request)
    fichier = request.session.get(CLE_SESSION, {}).get(str(p.get("jeton") or ""))
    if not fichier or fichier["activite"] != activite.pk:
        raise Erreur("Le fichier n'est plus disponible. Veuillez le sélectionner à nouveau.")
    selection = sorted({index for index in Get_liste_entiers(p.get("feuilles")) if 0 <= index < len(fichier["feuilles"])})
    if not selection:
        raise Erreur("Sélectionnez au moins une feuille")
    return activite, fichier, selection


def Lire_fichier(request=None):
    activite = Get_activite(request.POST.get("idactivite"), request)
    donnees = lecteur.Lire_fichier(request.FILES.get("fichier"))
    jeton = Memoriser_fichier(request, activite, donnees)
    return {"jeton": jeton, "nom_fichier": donnees["nom_fichier"],
            "feuilles": [{"index": index, "nom": f["nom"], "lignes": len(f["lignes"]), "colonnes": lecteur.Nbre_colonnes(f)} for index, f in enumerate(donnees["feuilles"])]}


# ---------------------------------------------- Activité et modèles ----------------------------------------------

def Get_unites(activite=None):
    return list(Unite.objects.prefetch_related("groupes", "incompatibilites").filter(activite=activite).order_by("ordre", "pk"))


def Get_infos_activite(activite=None):
    return {
        "id": activite.pk, "nom": activite.nom,
        "date_debut_fr": Date_fr(activite.date_debut), "date_fin_fr": Date_fr(activite.date_fin), "illimitee": moteur_lot.Is_validite_illimitee(activite),
        "inscrits": Inscription.objects.filter(activite=activite, statut="ok").values("individu").distinct().count(),
        "unites": [{"id": u.pk, "nom": u.nom, "type": u.type, "contenus": CONTENUS_UNITES.get(u.type, ["presence"]),
                    "heure_debut": Heure(u.heure_debut) or "", "heure_fin": Heure(u.heure_fin) or ""} for u in Get_unites(activite)],
        "modeles": Get_modeles(activite),
    }


def Get_modeles(activite=None):
    return [{"id": modele.pk, "nom": modele.nom} for modele in ModeleImportConso.objects.filter(activite=activite).order_by("nom")]


def Get_modele(idmodele=None, activite=None):
    if not Get_entier(idmodele):
        return None
    modele = ModeleImportConso.objects.filter(pk=Get_entier(idmodele), activite=activite).first()
    if not modele:
        raise Erreur("Ce modèle d'import n'existe plus")
    try:
        parametres = json.loads(modele.parametres)
    except ValueError:
        raise Erreur("Ce modèle d'import n'est pas lisible")
    return {"nom": modele.nom, "parametres": parametres}


def Enregistrer_modele(p={}, activite=None, structure={}):
    """ Enregistre la structure et les correspondances (sans les dates, propres à chaque fichier) """
    nom = " ".join(str(p.get("nom_modele") or "").split())[:200]
    if not nom:
        return
    parametres = {"structure": dict(lecteur.Structure_vers_json(structure), references={}), "creneaux": p.get("creneaux") or {}, "valeurs": p.get("valeurs") or {}, "regles": p.get("regles") or {}}
    ModeleImportConso.objects.update_or_create(activite=activite, nom=nom, defaults={"parametres": json.dumps(parametres)})


# ---------------------------------------------- Étape Structure ----------------------------------------------

def Get_extraction(p={}, fichier={}, selection=[]):
    return lecteur.Extraction(fichier["feuilles"], selection, lecteur.Lire_structure(p.get("structure")))


def Get_structure(parametres=None, request=None):
    """ Détecte (ou applique) la structure et retourne l'aperçu coloré """
    p = Lire_parametres(parametres)
    activite, fichier, selection = Get_fichier(p, request)
    modele = None
    if p.get("structure"):
        structure = lecteur.Lire_structure(p["structure"])
    else:
        modele = Get_modele(p.get("modele"), activite)
        if modele:
            structure = lecteur.Adapter_structure(modele["parametres"].get("structure") or {}, fichier["feuilles"], selection)
        else:
            structure = lecteur.Detecter_structure(fichier["feuilles"], selection)

    resultat = {"structure": lecteur.Structure_vers_json(structure), "modele": modele, "nbre_colonnes": max(lecteur.Nbre_colonnes(fichier["feuilles"][index]) for index in selection)}
    try:
        extraction = lecteur.Extraction(fichier["feuilles"], selection, structure)
    except Erreur as err:
        return dict(resultat, erreur=str(err), apercu=[])
    dates = sorted(extraction.dates)
    erreur = ""
    if not dates:
        references_manquantes = structure["format_dates"] in ("jour_semaine", "num_jour", "feuille") and not any(structure["references"].values())
        erreur = "Indiquez la période du fichier dans le cadre Dates" if references_manquantes else "Aucune date n'a été reconnue avec ces réglages"
    elif not extraction.noms:
        erreur = "Aucun individu n'a été trouvé avec ces réglages"
    elif structure["periode_par_feuille"] and structure["format_dates"] in ("jour_semaine", "num_jour", "feuille") and any(not structure["references"].get(str(i)) for i in selection):
        erreur = "Indiquez la période de chaque feuille dans le cadre Dates"
    return dict(resultat, erreur=erreur, apercu=lecteur.Get_apercu(extraction), nbre_dates=len(dates), texte_dates=Get_texte_dates(dates),
                nbre_individus=len(extraction.noms), nbre_ignorees=extraction.nbre_ignorees, dates_invalides=extraction.dates_invalides[:10])


def Get_texte_dates(dates=[]):
    if not dates:
        return ""
    if len(dates) > 7:
        return "du %s au %s" % (utils_dates.DateComplete(dates[0]).lower(), utils_dates.DateComplete(dates[-1]).lower())
    return ", ".join(utils_dates.DateComplete(date).lower() for date in dates)


# ---------------------------------------------- Étape Correspondances ----------------------------------------------

def Proposer_unite(titre="", unites=[]):
    """ Unité la plus proche du titre du créneau (nom, horaires ou moment de la journée) """
    if len(unites) == 1:
        return unites[0].pk
    cle = lecteur.Normaliser(titre)
    if not cle:
        return None
    for unite in unites:
        if cle in (lecteur.Normaliser(unite.nom), lecteur.Normaliser(unite.abrege)):
            return unite.pk
    scores = {}
    plage = lecteur.Lire_plage(titre) if lecteur.Is_plage(titre) else None
    for unite in unites:
        mots = set(cle.split()) & set(lecteur.Normaliser(unite.nom).split()) - {"de", "du", "la", "le", "des", "et"}
        score = 10 * len(mots)
        if plage and unite.heure_debut and unite.heure_fin:
            debut, fin = max(plage[0], Heure(unite.heure_debut)), min(plage[1], Heure(unite.heure_fin))
            if debut < fin:
                minutes = [int(h[:2]) * 60 + int(h[3:]) for h in (debut, fin, Heure(unite.heure_debut), Heure(unite.heure_fin))]
                score += 20 * (minutes[1] - minutes[0]) / max(minutes[3] - minutes[2], 1)
        scores[unite.pk] = score
    meilleur = max(scores.values()) if scores else 0
    meilleures = [pk for pk, score in scores.items() if score == meilleur]
    return meilleures[0] if meilleur > 0 and len(meilleures) == 1 else None


def Proposer_actions(cle=""):
    if cle in VALEURS_PRESENT:
        return {"absente": "present", "reservation": "present"}
    if cle in VALEURS_ABSENT:
        return {"absente": "rien", "reservation": "conserver"}
    return {"absente": "", "reservation": ""}


def Get_correspondances(parametres=None, request=None):
    """ Créneaux et valeurs trouvés dans le fichier, avec les correspondances proposées """
    p = Lire_parametres(parametres)
    activite, fichier, selection = Get_fichier(p, request)
    extraction = Get_extraction(p, fichier, selection)
    unites = Get_unites(activite)
    if not unites:
        raise Erreur("Cette activité ne contient aucune unité de consommation")
    par_creneau, libelles = {}, {}
    for entree in extraction.entrees:
        cle = lecteur.Get_cle(entree["valeur"])
        libelles.setdefault(cle, entree["valeur"])
        par_creneau.setdefault(entree["creneau"], Counter())[cle] += 1
    textes = {}
    for entree in extraction.entrees:
        textes.setdefault(entree["creneau"], []).append(entree["valeur"])

    liste = extraction.structure["disposition"] == "liste"
    creneaux = []
    for cle, titre in extraction.creneaux.items():
        valeurs = par_creneau.get(cle, Counter())
        contenu = "presence" if liste else lecteur.Detecter_contenu(titre, textes.get(cle, []))
        # Trop de valeurs différentes : elles ne sont pas détaillées (heures, noms...)
        detail = dict(valeurs.most_common(NBRE_MAX_VALEURS + 1)) if contenu == "presence" else {}
        creneaux.append({"cle": cle, "titre": titre, "nbre": sum(n for v, n in valeurs.items() if v), "contenu": contenu, "unite": Proposer_unite(titre, unites),
                         "valeurs": detail, "quantites": bool([v for v in valeurs if v]) and all(re.match(r"^\d{1,3}$", v) for v in valeurs if v)})
    return {
        "creneaux": creneaux, "liste": liste,
        "detail_liste": [champ for champ, colonne in (("debut", "col_heure_debut"), ("fin", "col_heure_fin"), ("quantite", "col_quantite")) if liste and extraction.structure[colonne]],
        "valeurs": {cle: {"texte": libelles[cle], "proposition": Proposer_actions(cle)} for creneau in creneaux for cle in creneau["valeurs"]},
        "nbre_max_valeurs": NBRE_MAX_VALEURS,
    }


class Reglages():
    """ Correspondances choisies à l'étape 3, vérifiées """

    def __init__(self, p={}, activite=None, extraction=None):
        self.unites = {unite.pk: unite for unite in Get_unites(activite)}
        self.creneaux = {}
        for cle, choix in (p.get("creneaux") or {}).items():
            if cle not in extraction.creneaux:
                continue
            idunite = Get_entier((choix or {}).get("unite"))
            if not idunite:
                continue
            unite = self.unites.get(idunite)
            if not unite:
                raise Erreur("Une des unités n'appartient pas à cette activité")
            contenu = choix.get("contenu") or "presence"
            if contenu not in CONTENUS_UNITES.get(unite.type, ["presence"]):
                raise Erreur("Le contenu « %s » n'est pas possible avec l'unité %s" % (CONTENUS.get(contenu, contenu), unite.nom))
            self.creneaux[cle] = {"unite": idunite, "contenu": contenu}
        if not self.creneaux:
            raise Erreur("Associez au moins un créneau à une unité")
        # Les heures de début et de fin d'une même unité doivent être dans des créneaux différents
        utilises = Counter((c["unite"], c["contenu"]) for c in self.creneaux.values() if c["contenu"] != "presence")
        for (idunite, contenu), nbre in utilises.items():
            if nbre > 1 and self.unites[idunite].type != "Multihoraires":
                raise Erreur("Plusieurs créneaux contiennent « %s » pour l'unité %s" % (CONTENUS[contenu], self.unites[idunite].nom))

        self.valeurs = {}
        for cle, choix in (p.get("valeurs") or {}).items():
            if choix.get("absente") in ACTIONS_ABSENTE and choix.get("reservation") in ACTIONS_RESERVATION:
                self.valeurs[cle] = (choix["absente"], choix["reservation"])
        for entree in extraction.entrees:
            creneau = self.creneaux.get(entree["creneau"])
            if creneau and creneau["contenu"] == "presence" and lecteur.Get_cle(entree["valeur"]) not in self.valeurs:
                raise Erreur("Choisissez une action pour la valeur « %s »" % (entree["valeur"] or "(vide)"))

        regles = p.get("regles") or {}
        self.etat = regles.get("etat") if regles.get("etat") in ("present", "reservation") else "present"
        self.existante = regles.get("existante") if regles.get("existante") in ("actualiser", "conserver") else "actualiser"
        self.heure_manquante = regles.get("heure_manquante") if regles.get("heure_manquante") in ("signaler", "unite") else "signaler"

    def Get_action(self, entree={}):
        return self.valeurs[lecteur.Get_cle(entree["valeur"])]

    def Is_active(self, entree={}):
        """ Vrai si la cellule indique quelque chose à importer """
        creneau = self.creneaux.get(entree["creneau"])
        if not creneau:
            return False
        if creneau["contenu"] == "presence":
            absente, reservation = self.Get_action(entree)
            return absente != "rien" or reservation == "present"
        if creneau["contenu"] == "quantite":
            return entree["valeur"].strip() not in ("", "0")
        return bool(entree["valeur"].strip())


# ---------------------------------------------- Étape Individus ----------------------------------------------

def Get_inscrits(activite=None, dates=[]):
    """ Individus ayant une inscription validée sur la période : {idindividu: (nom, prénom)} """
    inscriptions = Inscription.objects.filter(activite=activite, statut="ok")
    if dates:
        inscriptions = inscriptions.filter(date_debut__lte=max(dates)).filter(Q(date_fin__isnull=True) | Q(date_fin__gte=min(dates)))
    return Get_valeurs(Individu, set(inscriptions.values_list("individu_id", flat=True)), ["nom", "prenom"])


def Ressemblance(texte1="", texte2=""):
    """ Ressemblance entre deux noms normalisés, de 0 à 1 """
    import jellyfish
    similarite = getattr(jellyfish, "jaro_winkler_similarity", None) or jellyfish.jaro_winkler
    mots1, mots2 = set(texte1.split()), set(texte2.split())
    # Nom incomplet : MARTIN Alice / MARTIN EXEMPLE Alice
    if len(mots1) >= 2 and len(mots2) >= 2 and (mots1 <= mots2 or mots2 <= mots1):
        return 0.99
    return max(similarite(texte1, texte2), similarite(" ".join(sorted(mots1)), " ".join(sorted(mots2))))


def Get_individus(parametres=None, request=None):
    """ Rapproche les noms du fichier et les inscrits de l'activité """
    p = Lire_parametres(parametres)
    activite, fichier, selection = Get_fichier(p, request)
    extraction = Get_extraction(p, fichier, selection)
    reglages = Reglages(p, activite, extraction)
    presences = Counter(entree["nom"] for entree in extraction.entrees if reglages.Is_active(entree))

    inscrits = Get_inscrits(activite, extraction.dates)
    labels = {pk: Get_nom_complet(*valeurs) for pk, valeurs in inscrits.items()}
    index, normalises = {}, {}
    for pk, (nom, prenom) in inscrits.items():
        nom, prenom = lecteur.Get_cle_nom(nom), lecteur.Get_cle_nom(prenom)
        normalises[pk] = ("%s %s" % (nom, prenom)).strip()
        for texte in {nom + prenom, prenom + nom}:
            index.setdefault(texte.replace(" ", ""), set()).add(pk)
    memorises = dict(CorrespondanceImportConso.objects.filter(activite=activite).values_list("texte", "individu_id"))

    lignes = []
    for cle, infos in extraction.noms.items():
        exacts = sorted(index.get(cle.replace(" ", ""), ()))
        ligne = {"cle": cle, "texte": infos["texte"], "nom": infos["nom"], "prenom": infos["prenom"], "presences": presences.get(cle, 0), "propositions": [], "choix": None, "info": ""}
        if memorises.get(cle) in inscrits:
            ligne.update({"statut": "reconnu", "choix": memorises[cle], "info": "Correspondance mémorisée"})
        elif len(exacts) == 1:
            ligne.update({"statut": "reconnu", "choix": exacts[0]})
            if Normaliser_texte(infos["texte"]) == Normaliser_texte(labels[exacts[0]]) and infos["texte"].upper() != labels[exacts[0]].upper():
                ligne["info"] = "Accent, tiret ou espace différent"
        elif exacts:
            ligne.update({"statut": "verifier", "info": "Plusieurs inscrits portent ce nom", "propositions": exacts})
        else:
            scores = sorted(((Ressemblance(cle, texte), pk) for pk, texte in normalises.items()), key=lambda x: (-x[0], normalises[x[1]]))
            proches = [(score, pk) for score, pk in scores[:5] if score >= SEUIL_RESSEMBLANCE]
            if proches:
                ligne.update({"statut": "verifier", "info": "Nom incomplet" if proches[0][0] == 0.99 else "Nom proche", "propositions": [pk for score, pk in proches]})
            else:
                ligne.update({"statut": "introuvable", "info": "Aucun inscrit ne correspond"})
        if ligne["choix"]:
            ligne["propositions"] = [ligne["choix"]]
        ligne["propositions"] = [{"id": pk, "label": labels[pk]} for pk in ligne["propositions"]]
        lignes.append(ligne)
    ordre = {"verifier": 0, "introuvable": 1, "reconnu": 2}
    lignes.sort(key=lambda ligne: (ordre[ligne["statut"]], ligne["cle"]))
    return {"lignes": lignes}


def Rechercher_inscrits(activite=None, texte=""):
    return moteur_lot.Rechercher_inscrits(activite, texte)


def Enregistrer_correspondances(p={}, activite=None, noms={}, individus=set()):
    """ Mémorise les rapprochements confirmés par l'utilisateur """
    for cle in (p.get("confirmes") or [])[:2000]:
        idindividu = Get_entier((p.get("individus") or {}).get(cle))
        if cle in noms and idindividu in individus:
            CorrespondanceImportConso.objects.update_or_create(activite=activite, texte=cle, defaults={"individu_id": idindividu})


# ---------------------------------------------- Simulation ----------------------------------------------

class Simulation(moteur_lot.Simulation):
    """ Calcule, sans rien enregistrer, l'opération à réaliser pour chaque case du fichier.
    Reprend le chargement des données et les contrôles de création de l'assistant de traitement par lot.
    self.operations = {idindividu: [operation, ...]} """

    def __init__(self, parametres=None, request=None, individus=None):
        self.p = Lire_parametres(parametres)
        self.request = request
        self.action = "ajouter"
        self.activite, self.fichier, feuilles = Get_fichier(self.p, request)
        self.extraction = Get_extraction(self.p, self.fichier, feuilles)
        self.reglages = Reglages(self.p, self.activite, self.extraction)
        self.dates = sorted(self.extraction.dates)
        if not self.dates:
            raise Erreur("Aucune date n'a été reconnue dans le fichier")

        # Individus choisis à l'étape 4 (limités aux inscrits de l'activité)
        inscrits = Get_inscrits(self.activite, self.dates)
        choix = self.p.get("individus") or {}
        self.individus = {}
        for cle in self.extraction.noms:
            idindividu = Get_entier(choix.get(cle))
            if idindividu and idindividu not in inscrits:
                raise Erreur("%s n'est pas associé à un inscrit de l'activité" % self.extraction.noms[cle]["texte"])
            self.individus[cle] = idindividu
        self.noms_individus = {pk: Get_nom_complet(*inscrits[pk]) for pk in set(self.individus.values()) if pk}
        retenus = {pk for pk in self.noms_individus if individus is None or pk in individus}

        # Données utilisées par les contrôles de l'assistant de traitement par lot
        self.unites = {pk: self.reglages.unites[pk] for pk in {c["unite"] for c in self.reglages.creneaux.values()}}
        self.groupes_unites = {pk: {g.pk for g in unite.groupes.all()} for pk, unite in self.unites.items()}
        self.incompatibilites = {pk: {u.pk for u in unite.incompatibilites.all()} for pk, unite in self.unites.items()}
        self.evenements = {e.pk: e for e in Evenement.objects.filter(activite=self.activite, unite_id__in=[pk for pk, u in self.unites.items() if u.type == "Evenement"], date__in=self.dates)}
        self.depassements = {}
        self.etat, self.regle_complet = "present", "forcer"

        self.inscriptions = {}
        self.selection = []
        champs = ("pk", "individu_id", "famille_id", "groupe_id", "date_debut", "date_fin")
        for paquet in Par_paquets(retenus):
            for valeurs in Inscription.objects.filter(activite=self.activite, statut="ok", individu_id__in=paquet).order_by("pk").values_list(*champs):
                ligne = dict(zip(("inscription", "individu", "famille", "groupe", "date_debut", "date_fin"), valeurs))
                self.inscriptions.setdefault(ligne["individu"], []).append(ligne)
                self.selection.append(ligne)
        self.Charger_donnees()

        # Regroupement des entrées par case
        cases = {}
        self.non_importes = {}
        for entree in self.extraction.entrees:
            creneau = self.reglages.creneaux.get(entree["creneau"])
            if not creneau:
                continue
            idindividu = self.individus[entree["nom"]]
            if not idindividu:
                if self.reglages.Is_active(entree) and individus is None:
                    self.non_importes.setdefault(entree["nom"], []).append({"date": entree["date"], "unite": creneau["unite"], "statut": "non_inscrit"})
            elif idindividu in retenus:
                cases.setdefault((idindividu, entree["date"], creneau["unite"]), []).append(dict(entree, contenu=creneau["contenu"]))

        self.operations = {}
        ordre = {pk: (unite.ordre, pk) for pk, unite in self.unites.items()}
        for (idindividu, date, idunite), entrees in sorted(cases.items(), key=lambda x: (Normaliser_texte(self.noms_individus[x[0][0]]), x[0][0], x[0][1], ordre[x[0][2]])):
            for operation in self.Traiter_case(idindividu, date, self.unites[idunite], entrees):
                operation.update({"date": date, "unite": idunite, "individu": idindividu})
                self.operations.setdefault(idindividu, []).append(operation)

    # --------------------------- Lecture d'une case ---------------------------

    def Get_demandes(self, unite=None, entrees=[]):
        """ Ce que le fichier demande pour cette case : (demandes actives, action si réservation sans présence) """
        demandes, reservation_inactive = [], None
        debuts, fins = [], []
        for entree in entrees:
            demande = {"heure_debut": None, "heure_fin": None, "quantite": None, "statut": None, "absente": self.reglages.etat,
                       "reservation": "present" if self.reglages.etat == "present" else "actualiser"}
            if self.reglages.existante == "conserver":
                demande["reservation"] = "conserver"
            active = self.reglages.Is_active(entree)
            if entree["contenu"] == "presence":
                demande["absente"], demande["reservation"] = self.reglages.Get_action(entree)
                if not active:
                    reservation_inactive = reservation_inactive or demande["reservation"]
                    continue
                if demande["absente"] in ("absentj", "absenti") or "debut" not in entree and "fin" not in entree and "quantite" not in entree:
                    demandes.append(demande)
                    continue
                # Liste avec des colonnes d'heures ou de quantité
                if unite.type in ("Horaire", "Multihoraires") and ("debut" in entree or "fin" in entree):
                    self.Lire_horaires(demande, unite, entree.get("debut", ""), entree.get("fin", ""))
                if unite.type == "Quantite" and "quantite" in entree:
                    self.Lire_quantite(demande, entree["quantite"])
                demandes.append(demande)
                continue
            if not active:
                reservation_inactive = reservation_inactive or "conserver"
                if entree["contenu"] == "debut":
                    debuts.append("")
                elif entree["contenu"] == "fin":
                    fins.append("")
                continue
            if entree["contenu"] == "quantite":
                self.Lire_quantite(demande, entree["valeur"])
                demandes.append(demande)
            elif entree["contenu"] == "plage":
                try:
                    debut, fin = lecteur.Lire_plage(entree["valeur"])
                    self.Lire_horaires(demande, unite, debut or "", fin or "")
                except ValueError:
                    demande["statut"] = "valeur_invalide"
                demandes.append(demande)
            elif entree["contenu"] == "debut":
                debuts.append(entree["valeur"])
            elif entree["contenu"] == "fin":
                fins.append(entree["valeur"])
        # Heures de début et de fin dans des créneaux différents
        nbre = max(len(debuts), len(fins))
        for debut, fin in zip(debuts + [""] * (nbre - len(debuts)), fins + [""] * (nbre - len(fins))):
            if debut or fin:
                demande = {"quantite": None, "statut": None, "absente": self.reglages.etat,
                           "reservation": "conserver" if self.reglages.existante == "conserver" else "present" if self.reglages.etat == "present" else "actualiser"}
                self.Lire_horaires(demande, unite, debut, fin)
                demandes.append(demande)
        return demandes, reservation_inactive or "conserver"

    def Lire_horaires(self, demande={}, unite=None, debut="", fin=""):
        demande["heure_debut"], demande["heure_fin"] = None, None
        try:
            debut, fin = lecteur.Lire_heure_texte(debut), lecteur.Lire_heure_texte(fin)
        except ValueError:
            demande["statut"] = "valeur_invalide"
            return
        if not debut or not fin:
            if self.reglages.heure_manquante == "unite":
                debut, fin = debut or Heure(unite.heure_debut), fin or Heure(unite.heure_fin)
            if not debut or not fin:
                demande["statut"] = "heure_manquante"
                return
        if debut >= fin:
            demande["statut"] = "valeur_invalide"
            return
        demande["heure_debut"], demande["heure_fin"] = debut, fin

    def Lire_quantite(self, demande={}, texte=""):
        texte = texte.strip() or "1"
        if not re.match(r"^\d{1,4}$", texte) or int(texte) < 1:
            demande["statut"] = "valeur_invalide"
            return
        demande["quantite"] = int(texte)

    # --------------------------- Décision ---------------------------

    def Get_inscription(self, idindividu=None, date=None, idunite=None):
        valides = [i for i in self.inscriptions.get(idindividu, []) if i["date_debut"] <= date and (not i["date_fin"] or date <= i["date_fin"])]
        if len(valides) > 1:
            # Plusieurs inscriptions (familles ou groupes différents) : celle qui a déjà une consommation
            avec = [i for i in valides if any(c["unite_id"] == idunite for c in self.consos.get((i["inscription"], date), []))]
            valides = avec if len(avec) == 1 else valides
        return valides

    def Traiter_case(self, idindividu=None, date=None, unite=None, entrees=[]):
        demandes, reservation_inactive = self.Get_demandes(unite, entrees)
        inscriptions = self.Get_inscription(idindividu, date, unite.pk)
        if len(inscriptions) != 1:
            return [{"statut": "plusieurs_inscriptions" if inscriptions else "hors_inscription"}] if demandes else []
        ligne = inscriptions[0]
        consos = [c for c in self.consos.get((ligne["inscription"], date), []) if c["unite_id"] == unite.pk]

        # Le fichier n'indique pas de présence
        if not demandes:
            operations = []
            for conso in consos:
                if conso["etat"] == "present":
                    operations.append({"statut": "ecart"})
                elif conso["etat"] in ("reservation", "apayer"):
                    if reservation_inactive == "conserver":
                        operations.append({"statut": "reservation_sans"})
                    else:
                        operations.append(self.Modifier_conso(ligne, conso, reservation_inactive))
            return operations

        # Événement du jour
        idevenement = None
        if unite.type == "Evenement":
            evenements = [e.pk for e in self.evenements.values() if e.date == date and e.unite_id == unite.pk and e.groupe_id == ligne["groupe"]]
            if len(evenements) > 1:
                avec = [pk for pk in evenements if any(c["evenement_id"] == pk for c in consos)]
                evenements = avec if len(avec) == 1 else evenements
            if len(evenements) != 1:
                return [{"statut": "evenement"}]
            idevenement = evenements[0]
            consos = [c for c in consos if c["evenement_id"] == idevenement]

        multi = unite.type == "Multihoraires"
        operations, utilisees = [], set()
        for demande in demandes:
            if demande["statut"]:
                operations.append({"statut": demande["statut"]})
                continue
            if operations and not multi:
                # L'individu apparaît plusieurs fois pour la même case (deux lignes ou deux feuilles)
                operations.append({"statut": "doublon"})
                continue
            debut, fin, quantite = demande["heure_debut"], demande["heure_fin"], demande["quantite"]
            conso = self.Chercher_conso(consos, multi, debut, fin)
            if conso is None:
                if demande["absente"] == "rien":
                    operations.append({"statut": "sans_reservation"})
                    continue
                operation = {"date": date, "unite": unite.pk, "evenement": idevenement, "multi": multi, "etat": demande["absente"], "quantite": quantite,
                             "heure_debut": debut or Heure(unite.heure_debut), "heure_fin": fin or Heure(unite.heure_fin), "inscription": ligne["inscription"], "famille": ligne["famille"]}
                if idevenement and not debut:
                    evenement = self.evenements[idevenement]
                    operation["heure_debut"], operation["heure_fin"] = Heure(evenement.heure_debut), Heure(evenement.heure_fin)
                if unite.type in ("Horaire", "Multihoraires") and not (operation["heure_debut"] and operation["heure_fin"]):
                    operations.append({"statut": "heure_manquante"})
                    continue
                # Un enfant présent est toujours importé. Une réservation respecte les places disponibles.
                self.etat, self.regle_complet = operation["etat"], "attente" if operation["etat"] == "reservation" else "forcer"
                operation["statut"] = self.Get_statut_creation(ligne, unite, date, operation, self.consos.get((ligne["inscription"], date), []))
                if operation["statut"] in ("creer", "attente"):
                    self.Reserver_place(ligne, unite, date, operation)
                    # La consommation créée est prise en compte pour les unités suivantes (incompatibilités, chevauchements)
                    self.consos.setdefault((ligne["inscription"], date), []).append({
                        "pk": None, "inscription_id": ligne["inscription"], "date": date, "unite_id": unite.pk, "evenement_id": idevenement, "heure_debut": operation["heure_debut"],
                        "heure_fin": operation["heure_fin"], "etat": operation["etat"], "forfait": None, "prestation__facture_id": None, "quantite": quantite})
                operations.append(operation)
            elif conso["pk"] in utilisees:
                operations.append({"statut": "doublon"})
            else:
                utilisees.add(conso["pk"])
                operation = self.Modifier_conso(ligne, conso, demande["reservation"], debut, fin, quantite)
                if operation["statut"] == "conservee" and demande["absente"] == "reservation":
                    operation["statut"] = "existe"
                operations.append(operation)
        return operations

    def Chercher_conso(self, consos=[], multi=False, debut=None, fin=None):
        for conso in consos:
            if not multi:
                return conso
            conso_debut, conso_fin = Heure(conso["heure_debut"]), Heure(conso["heure_fin"])
            if not (debut and fin and conso_debut and conso_fin) or (debut < conso_fin and conso_debut < fin):
                return conso
        return None

    def Modifier_conso(self, ligne={}, conso={}, action="conserver", debut=None, fin=None, quantite=None):
        """ Opération à réaliser sur une consommation existante """
        if conso["etat"] in ETATS_POINTES:
            return {"statut": "pointee"}
        if conso["etat"] not in ("reservation", "apayer"):
            return {"statut": "interdit"}
        etat = conso["etat"] if action in ("conserver", "actualiser") else action
        valeurs = {"etat": etat, "heure_debut": debut or Heure(conso["heure_debut"]), "heure_fin": fin or Heure(conso["heure_fin"]), "quantite": quantite or conso["quantite"]}
        initial = {"etat": conso["etat"], "heure_debut": Heure(conso["heure_debut"]), "heure_fin": Heure(conso["heure_fin"]), "quantite": conso["quantite"]}
        if action == "conserver":
            return {"statut": "conservee"}
        if valeurs == initial:
            return {"statut": "existe"}
        if conso["prestation__facture_id"]:
            return {"statut": "facturee"}
        if conso["forfait"]:
            return {"statut": "forfait"}
        operation = {"conso": conso["pk"], "inscription": ligne["inscription"], "famille": ligne["famille"], "evenement": conso["evenement_id"], "initial": initial}
        if action == "supprimer":
            return dict(operation, statut="supprimer", etat=conso["etat"])
        return dict(operation, statut="modifier", etat=etat, valeurs=valeurs)

    # --------------------------- Résultats ---------------------------

    def Get_resultats(self):
        totaux, lignes = Counter(), []
        controle = {}

        # Présences du fichier, par date et par unité
        cases_fichier = {}
        for entree in self.extraction.entrees:
            if self.reglages.Is_active(entree):
                creneau = self.reglages.creneaux[entree["creneau"]]
                if creneau["contenu"] == "presence" and self.reglages.Get_action(entree)[0] in ("absentj", "absenti"):
                    continue
                cases_fichier.setdefault((entree["date"], creneau["unite"]), set()).add(entree["nom"])
        for cle, noms in cases_fichier.items():
            controle[cle] = [0, len(noms)]

        def Ajouter_ligne(idindividu=None, nom="", operations=[]):
            cellules = []
            for operation in operations:
                statut = operation["statut"]
                totaux[statut] += 1
                cellules.append({"date": str(operation["date"]), "unite": operation["unite"], "statut": statut, "etat": operation.get("etat", ""), "detail": self.Get_detail(operation)})
            lignes.append({"individu": idindividu, "nom": nom, "famille": self.inscriptions[idindividu][0]["famille"] if self.inscriptions.get(idindividu) else None,
                           "cellules": cellules, "a_traiter": len([op for op in operations if op["statut"] in STATUTS_ACTION])})

        for idindividu, operations in self.operations.items():
            Ajouter_ligne(idindividu, self.noms_individus[idindividu], operations)
            for cle in {(op["date"], op["unite"]) for op in operations if op["statut"] in STATUTS_RETENUS and op.get("etat") not in ("absentj", "absenti")}:
                if cle in controle:
                    controle[cle][0] += 1
        for cle, operations in self.non_importes.items():
            Ajouter_ligne(None, self.extraction.noms[cle]["texte"], operations)
        lignes.sort(key=lambda ligne: Normaliser_texte(ligne["nom"]))

        unites = sorted(self.unites.values(), key=lambda u: (u.ordre, u.pk))
        return {
            "lignes": lignes, "totaux": dict(totaux),
            "statuts": {code: {"groupe": groupe, "label": label} for code, (groupe, label) in STATUTS.items()},
            "dates": [{"date": str(date), "label": date.strftime("%d/%m"), "jour": utils_dates.LISTE_JOURS_ABREGES[date.weekday()], "complet": utils_dates.DateComplete(date)} for date in self.dates],
            "unites": [{"id": unite.pk, "nom": unite.nom, "abrege": unite.abrege or unite.nom} for unite in unites],
            "controle": [{"date": str(date), "unite": idunite, "retenues": valeurs[0], "fichier": valeurs[1]} for (date, idunite), valeurs in controle.items()],
            "alertes": self.Get_alertes(controle, unites),
            "depassements": [d for d in sorted(self.depassements.values(), key=lambda d: (d["date"], d["libelle"]))][:20],
        }

    def Get_detail(self, operation={}):
        details = []
        valeurs = operation.get("valeurs") or (operation if operation["statut"] in ("creer", "attente") else {})
        if valeurs.get("heure_debut") and self.unites[operation["unite"]].type in ("Horaire", "Multihoraires"):
            details.append("%s - %s" % (valeurs["heure_debut"], valeurs["heure_fin"]))
        if valeurs.get("quantite") and self.unites[operation["unite"]].type == "Quantite":
            details.append("Quantité %d" % valeurs["quantite"])
        return ", ".join(details)

    def Get_alertes(self, controle={}, unites=[]):
        """ Totaux inhabituels, qui peuvent révéler une erreur de saisie ou de colonne dans le fichier """
        alertes = []
        totaux = {unite.pk: {date: controle.get((date, unite.pk), [0, 0])[1] for date in self.dates} for unite in unites}
        maximum = max([sum(valeurs.values()) for valeurs in totaux.values()] or [0])
        for unite in unites:
            valeurs = totaux[unite.pk]
            total = sum(valeurs.values())
            if total == 0:
                alertes.append("Aucune présence pour l'unité %s" % unite.nom)
            elif total <= 2 and maximum >= 20:
                alertes.append("Seulement %d présence%s pour l'unité %s" % (total, "s" if total > 1 else "", unite.nom))
            elif len(self.dates) <= 10:
                # Uniquement sur les fichiers courts : un fichier mensuel contient les jours de fermeture
                remplies = [nbre for nbre in valeurs.values() if nbre]
                if len(remplies) >= 2 and sum(remplies) / len(remplies) >= 5:
                    for date, nbre in valeurs.items():
                        if not nbre:
                            alertes.append("Aucune présence le %s pour l'unité %s" % (utils_dates.DateComplete(date).lower(), unite.nom))
        return alertes[:10]


# ---------------------------------------------- Application par paquets ----------------------------------------------

def Appliquer_paquet(parametres=None, individus=None, premier=False, dernier=False, request=None):
    """ Enregistre les consommations des individus du paquet avec la grille virtuelle """
    from consommations.utils.utils_grille_virtuelle import Grille_virtuelle
    debut = time.time()
    try:
        individus = {int(x) for x in json.loads(individus or "[]")}
    except (TypeError, ValueError):
        raise Erreur("La liste des individus n'est pas valide")
    if not individus or len(individus) > TAILLE_PAQUET * 2:
        raise Erreur("Le paquet d'individus n'est pas valide")

    simulation = Simulation(parametres, request, individus=individus)
    lot = request.session.get(CLE_SESSION_LOT)
    if premier or not lot or lot.get("activite") != simulation.activite.pk:
        lot = {"activite": simulation.activite.pk, "creees": [], "modifiees": [], "supprimees": [], "horodatage": datetime.datetime.now().isoformat(timespec="seconds")}
    if premier:
        Enregistrer_modele(simulation.p, simulation.activite, simulation.extraction.structure)
        Enregistrer_correspondances(simulation.p, simulation.activite, simulation.extraction.noms, set(simulation.noms_individus))
        utils_historique.Ajouter(titre="Import de consommations", detail="Fichier %s - %s" % (simulation.fichier["nom_fichier"], simulation.activite.nom), utilisateur=request.user, activite=simulation.activite.pk)

    resultats = {"traites": 0, "erreurs": [], "totaux": Counter()}
    for idindividu in sorted(individus & set(simulation.noms_individus), key=lambda pk: Normaliser_texte(simulation.noms_individus[pk])):
        par_inscription = {}
        for operation in simulation.operations.get(idindividu, []):
            if operation["statut"] in STATUTS_ACTION:
                par_inscription.setdefault((operation["inscription"], operation["famille"]), []).append(operation)
        erreur = False
        for (idinscription, idfamille), operations in par_inscription.items():
            try:
                pk_max = Consommation.objects.aggregate(pk_max=Max("pk"))["pk_max"] or 0
                dates = [operation["date"] for operation in operations]
                grille = Grille_virtuelle(request=request, idfamille=idfamille, idindividu=idindividu, idactivite=simulation.activite.pk, date_min=min(dates), date_max=max(dates))
                faites = []
                for operation in operations:
                    if operation["statut"] in ("creer", "attente"):
                        valeurs = {"etat": operation["etat"], "heure_debut": operation["heure_debut"], "heure_fin": operation["heure_fin"]}
                        if operation["quantite"]:
                            valeurs["quantite"] = operation["quantite"]
                        criteres = {"date": str(operation["date"]), "unite": operation["unite"], "inscription": idinscription, "evenement": operation["evenement"]}
                        if not grille.Ajouter(criteres=criteres, parametres=valeurs, plusieurs=operation["multi"]):
                            resultats["erreurs"].append({"nom": simulation.noms_individus[idindividu], "message": "%s du %s : création impossible" % (simulation.unites[operation["unite"]].nom, Date_fr(operation["date"]))})
                            continue
                    elif operation["statut"] == "modifier":
                        grille.Modifier(criteres={"pk": operation["conso"]}, modifications=operation["valeurs"])
                    elif not grille.Supprimer(criteres={"pk": operation["conso"]})[0]:
                        continue
                    faites.append(operation)
                if faites:
                    grille.Enregistrer()
            except Exception as err:
                logger.exception("%s : erreur sur l'inscription %s" % (LIBELLE_FONCTION, idinscription))
                resultats["erreurs"].append({"nom": simulation.noms_individus[idindividu], "message": "Erreur pendant l'enregistrement : %s" % err})
                erreur = True
                continue
            resultats["totaux"].update(operation["statut"] for operation in faites)

            # Mémorisation pour l'annulation
            if any(operation["statut"] in ("creer", "attente") for operation in faites):
                lot["creees"] += [list(valeurs) for valeurs in Consommation.objects.filter(pk__gt=pk_max, inscription_id=idinscription, date__in=dates).values_list("pk", "etat")]
            lot["modifiees"] += [[op["conso"], op["valeurs"]["etat"], op["initial"]] for op in faites if op["statut"] == "modifier"]
            lot["supprimees"] += [dict(op["initial"], inscription=idinscription, date=str(op["date"]), unite=op["unite"], evenement=op["evenement"]) for op in faites if op["statut"] == "supprimer"]
        if not erreur:
            resultats["traites"] += 1
    request.session[CLE_SESSION_LOT] = lot
    if dernier:
        Oublier_fichier(request, simulation.p.get("jeton"))
    resultats["annulable"] = bool(lot["creees"] or lot["modifiees"] or lot["supprimees"])
    resultats["duree"] = round(time.time() - debut, 2)
    return resultats


def Get_lot(request=None):
    """ Dernier import encore annulable """
    lot = request.session.get(CLE_SESSION_LOT)
    if not lot or not (lot["creees"] or lot["modifiees"] or lot["supprimees"]):
        return None
    return lot


def Annuler_paquet(request=None):
    """ Annule le dernier import, par paquets d'inscriptions : les consommations créées sont supprimées, les réservations
    modifiées ou supprimées sont rétablies. Ce qui a été facturé ou modifié depuis l'import est conservé. """
    from consommations.utils.utils_grille_virtuelle import Grille_virtuelle
    lot = Get_lot(request)
    if not lot:
        raise Erreur("Aucun import à annuler")
    activite = Get_activite(lot["activite"], request)
    creees, modifiees = dict(lot["creees"]), {pk: (etat, initial) for pk, etat, initial in lot["modifiees"]}

    consos = {}
    for paquet in Par_paquets(list(creees) + list(modifiees)):
        for pk, idinscription, date, etat, idfacture in Consommation.objects.filter(pk__in=paquet, activite=activite).values_list("pk", "inscription_id", "date", "etat", "prestation__facture_id"):
            consos[pk] = {"inscription": idinscription, "date": date, "etat": etat, "facture": idfacture}
    conservees = len(creees) + len(modifiees) - len(consos)

    actions = {}
    for pk, conso in consos.items():
        actions.setdefault(conso["inscription"], []).append(("creee" if pk in creees else "modifiee", pk))
    for valeurs in lot["supprimees"]:
        actions.setdefault(valeurs["inscription"], []).append(("supprimee", valeurs))

    annulees = 0
    ids = sorted(actions)[:TAILLE_PAQUET]
    inscriptions = {i.pk: i for i in Inscription.objects.filter(pk__in=ids, activite=activite)}
    for idinscription in ids:
        inscription = inscriptions.get(idinscription)
        a_faire = []
        for type_action, valeur in actions[idinscription]:
            if type_action != "supprimee":
                attendu = creees[valeur] if type_action == "creee" else modifiees[valeur][0]
                if consos[valeur]["facture"] or consos[valeur]["etat"] != attendu:
                    conservees += 1
                    continue
            a_faire.append((type_action, valeur))
        if not inscription or not a_faire:
            conservees += 0 if inscription else len(a_faire)
            continue
        dates = [consos[valeur]["date"] if type_action != "supprimee" else datetime.date.fromisoformat(valeur["date"]) for type_action, valeur in a_faire]
        grille = Grille_virtuelle(request=request, idfamille=inscription.famille_id, idindividu=inscription.individu_id, idactivite=activite.pk, date_min=min(dates), date_max=max(dates))
        for type_action, valeur in a_faire:
            if type_action == "creee":
                # La grille refuse de supprimer une consommation pointée : elle est d'abord remise en réservation
                grille.Modifier(criteres={"pk": valeur}, modifications={"etat": "reservation"})
                fait = grille.Supprimer(criteres={"pk": valeur})[0]
            elif type_action == "modifiee":
                grille.Modifier(criteres={"pk": valeur}, modifications=modifiees[valeur][1])
                fait = 1
            else:
                fait = grille.Ajouter(criteres={"date": valeur["date"], "unite": valeur["unite"], "inscription": idinscription, "evenement": valeur["evenement"]},
                                      parametres={champ: valeur[champ] for champ in ("etat", "heure_debut", "heure_fin", "quantite")}, plusieurs=True)
            annulees += 1 if fait else 0
            conservees += 0 if fait else 1
        grille.Enregistrer()

    # Ce qui reste à annuler
    restantes = set(sorted(actions)[TAILLE_PAQUET:])
    if restantes:
        lot["creees"] = [ligne for ligne in lot["creees"] if ligne[0] in consos and consos[ligne[0]]["inscription"] in restantes]
        lot["modifiees"] = [ligne for ligne in lot["modifiees"] if ligne[0] in consos and consos[ligne[0]]["inscription"] in restantes]
        lot["supprimees"] = [valeurs for valeurs in lot["supprimees"] if valeurs["inscription"] in restantes]
        request.session[CLE_SESSION_LOT] = lot
    else:
        request.session.pop(CLE_SESSION_LOT, None)
    return {"annulees": annulees, "conservees": conservees, "restantes": len(restantes)}
