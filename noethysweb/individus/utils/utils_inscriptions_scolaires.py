# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Moteur de la page Individus > Inscriptions scolaires.

Effectif et répartition des classes, ajout rapide d'élèves, enfants sans classe, ajout de plusieurs élèves avec un niveau
par élève, actions groupées (changement de classe ou de niveau, clôture), listes de classe, liste croisée avec les
activités et trombinoscope. Les vues AJAX reçoivent et renvoient du JSON.
"""

import datetime, logging
logger = logging.getLogger(__name__)
from django.db import transaction
from django.db.models import Q, Count
from core.models import Ecole, Classe, Scolarite, NiveauScolaire, Individu, Rattachement, Famille, Inscription, Activite, \
                        Consommation, ContactUrgence, Information
from core.utils import utils_dates, utils_historique, utils_miniatures
from individus.utils.utils_inscriptions_assistant_lot import Erreur, Get_date, Get_entier, Get_liste_entiers, Normaliser_texte, \
                                                            Get_valeurs, Get_nom_complet, Par_paquets, Calculer_age

PERMISSION = "core.inscriptions_scolaires_liste"
PERMISSION_MEDICAL = "core.individu_medical"
NBRE_MAX_SANS_CLASSE = 500
NBRE_MAX_RECHERCHE = 15
ETATS_CONSO_PRESENTS = ("reservation", "present")

# Âge (au 31/12 de l'année de rentrée) habituel de chaque niveau, utilisé pour proposer un niveau quand on ne connaît pas la scolarité précédente
AGES_NIVEAUX = {"TPS": 2, "PS": 3, "MS": 4, "GS": 5, "CP": 6, "CE1": 7, "CE2": 8, "CM1": 9, "CM2": 10,
                "6EME": 11, "5EME": 12, "4EME": 13, "3EME": 14, "2NDE": 15, "1ERE": 16, "TERM": 17, "TLE": 17}

# Colonnes disponibles pour la liste de classe : (code, label, largeur Excel, réservée aux utilisateurs autorisés à voir le médical)
COLONNES_LISTE = [
    ("nom", "Nom", 18, False), ("prenom", "Prénom", 16, False), ("niveau", "Niveau", 9, False), ("date_naiss", "Date de naissance", 13, False),
    ("age", "Âge", 6, False), ("sexe", "Sexe", 6, False), ("adresse", "Adresse", 36, False), ("ville", "Ville", 18, False),
    ("representants", "Représentants", 30, False), ("telephones", "Téléphones", 30, False), ("emails", "Emails", 32, False),
    ("regimes", "Régimes alimentaires", 22, False), ("informations", "Informations personnelles", 36, True),
    ("contacts_sortie", "Personnes autorisées à récupérer", 34, False), ("activites", "Activités inscrites", 30, False),
    ("medecin", "Médecin", 20, False),
]
COLONNES_DEFAUT = ["nom", "prenom", "niveau", "date_naiss", "ville", "representants", "telephones"]


# ---------------------------------------------- Outils ----------------------------------------------

def Get_niveau_label(niveau=None):
    return (niveau.abrege or niveau.nom) if niveau else ""


def Get_cle_periode(date_debut=None, date_fin=None):
    return "%s_%s" % (date_debut.isoformat(), date_fin.isoformat())


def Lire_cle_periode(cle=""):
    """ Contrôle et lecture de la période transmise sous la forme AAAA-MM-JJ_AAAA-MM-JJ """
    morceaux = str(cle or "").split("_")
    if len(morceaux) != 2:
        raise Erreur("La période n'est pas valide")
    date_debut = Get_date(morceaux[0], obligatoire=True, nom="la date de début de la période")
    date_fin = Get_date(morceaux[1], obligatoire=True, nom="la date de fin de la période")
    if date_debut > date_fin:
        raise Erreur("La période n'est pas valide")
    return date_debut, date_fin


def Libelle_periode(date_debut=None, date_fin=None):
    if date_fin.year == date_debut.year + 1:
        texte = "Année %d-%d" % (date_debut.year, date_fin.year)
    else:
        texte = "Du %s au %s" % (utils_dates.ConvertDateToFR(date_debut), utils_dates.ConvertDateToFR(date_fin))
    if date_debut <= datetime.date.today() <= date_fin:
        texte += " (en cours)"
    return texte


def Get_classe(idclasse=None):
    classe = Classe.objects.select_related("ecole").filter(pk=Get_entier(idclasse)).first() if Get_entier(idclasse) else None
    if not classe:
        raise Erreur("Veuillez sélectionner une classe")
    return classe


def Get_date_reference(classe=None):
    """ Date à laquelle l'effectif est calculé : aujourd'hui, ramené dans la période de la classe """
    return min(max(datetime.date.today(), classe.date_debut), classe.date_fin)


def Get_niveaux_classe(classe=None):
    return list(classe.niveaux.all().order_by("ordre", "pk"))


def Get_familles(ids_individus=set()):
    """ {idindividu: idfamille} : première famille de rattachement """
    familles = {}
    for paquet in Par_paquets(ids_individus):
        for idindividu, idfamille in Rattachement.objects.filter(individu_id__in=paquet).values_list("individu_id", "famille_id").order_by("pk"):
            familles.setdefault(idindividu, idfamille)
    return familles


def Get_villes(ids_individus=set()):
    """ {idindividu: ville de la famille} """
    familles = Get_familles(ids_individus)
    villes_familles = {idfamille: valeurs[0] for idfamille, valeurs in Get_valeurs(Famille, set(familles.values()), ["ville_resid"]).items()}
    villes = {idindividu: villes_familles.get(idfamille) or "" for idindividu, idfamille in familles.items()}
    # À défaut, ville de résidence de l'individu
    sans_ville = {idindividu for idindividu in ids_individus if not villes.get(idindividu)}
    for idindividu, valeurs in Get_valeurs(Individu, sans_ville, ["ville_resid"]).items():
        villes[idindividu] = valeurs[0] or ""
    return villes


def Get_sexe(civilite=None):
    if civilite in (1, 4):
        return "M"
    if civilite in (2, 3, 5):
        return "F"
    return ""


def Libelle_scolarite(scolarite=None):
    """ 'Classe (2025-2026)' ou 'École (2025-2026)' """
    nom = scolarite.classe.nom if scolarite.classe_id else scolarite.ecole.nom
    if scolarite.date_fin.year == scolarite.date_debut.year + 1:
        return "%s (%d-%d)" % (nom, scolarite.date_debut.year, scolarite.date_fin.year)
    return "%s (%s)" % (nom, utils_dates.ConvertDateToFR(scolarite.date_fin))


# ---------------------------------------------- Paramètres de la page ----------------------------------------------

def Get_periodes(idecole=None):
    """ Périodes des classes de l'école, la plus récente en premier, avec la période en cours présélectionnée """
    periodes = Classe.objects.filter(ecole_id=Get_entier(idecole)).values("date_debut", "date_fin").annotate(nbre_classes=Count("pk")).order_by("-date_debut")
    aujourdhui = datetime.date.today()
    resultats, defaut = [], None
    for periode in periodes:
        cle = Get_cle_periode(periode["date_debut"], periode["date_fin"])
        resultats.append({"cle": cle, "label": Libelle_periode(periode["date_debut"], periode["date_fin"]), "nbre_classes": periode["nbre_classes"]})
        if periode["date_debut"] <= aujourdhui <= periode["date_fin"] and not defaut:
            defaut = cle
    if not defaut and resultats:
        # Sinon la prochaine période à venir, à défaut la plus récente
        futures = [p for p in periodes if p["date_debut"] > aujourdhui]
        defaut = Get_cle_periode(futures[-1]["date_debut"], futures[-1]["date_fin"]) if futures else resultats[0]["cle"]
    return {"periodes": resultats, "defaut": defaut}


def Get_effectifs(classes=[]):
    """ {idclasse: effectif} : élèves présents dans la classe à la date de référence ou arrivant plus tard """
    effectifs = {}
    for classe in classes:
        effectifs[classe.pk] = Scolarite.objects.filter(classe=classe, date_fin__gte=Get_date_reference(classe)).values("individu_id").distinct().count()
    return effectifs


def Get_classes(idecole=None, cle_periode=None):
    date_debut, date_fin = Lire_cle_periode(cle_periode)
    classes = list(Classe.objects.filter(ecole_id=Get_entier(idecole), date_debut=date_debut, date_fin=date_fin).order_by("nom"))
    effectifs = Get_effectifs(classes)
    return {"classes": [{"id": classe.pk, "nom": classe.nom, "effectif": effectifs[classe.pk], "effectif_max": classe.effectif_max} for classe in classes]}


def Get_classes_destination(classe=None):
    """ Classes de la même période (toutes écoles) pour un changement de classe """
    classes = list(Classe.objects.select_related("ecole").filter(date_debut__lte=classe.date_fin, date_fin__gte=classe.date_debut).exclude(pk=classe.pk).order_by("ecole__nom", "nom"))
    effectifs = Get_effectifs(classes)
    return [{"id": c.pk, "nom": c.nom, "ecole": c.ecole.nom, "meme_ecole": c.ecole_id == classe.ecole_id,
             "effectif": effectifs[c.pk], "effectif_max": c.effectif_max} for c in classes]


def Get_synthese(classe=None):
    """ Effectif, places, répartition par niveau et garçons/filles de la classe """
    date_reference = Get_date_reference(classe)
    scolarites = list(Scolarite.objects.filter(classe=classe).values_list("individu_id", "niveau__abrege", "niveau__nom", "niveau__ordre", "date_fin", "individu__civilite"))
    actifs = {}
    departs = set()
    for idindividu, abrege, nom_niveau, ordre, date_fin, civilite in scolarites:
        if date_fin >= date_reference:
            actifs[idindividu] = (abrege or nom_niveau or "Sans niveau", ordre if ordre is not None else 999, civilite)
        else:
            departs.add(idindividu)
    departs -= set(actifs)
    niveaux = {}
    for label, ordre, civilite in actifs.values():
        niveaux.setdefault((ordre, label), 0)
        niveaux[(ordre, label)] += 1
    sexes = [Get_sexe(civilite) for label, ordre, civilite in actifs.values()]
    effectif = len(actifs)
    return {
        "effectif": effectif, "effectif_max": classe.effectif_max,
        "places": (classe.effectif_max - effectif) if classe.effectif_max else None,
        "taux": min(100, round(100.0 * effectif / classe.effectif_max)) if classe.effectif_max else None,
        "niveaux": [{"label": label, "nbre": nbre} for (ordre, label), nbre in sorted(niveaux.items())],
        "garcons": sexes.count("M"), "filles": sexes.count("F"), "departs": len(departs),
        "date_reference": utils_dates.ConvertDateToFR(date_reference),
    }


# ---------------------------------------------- Proposition du niveau ----------------------------------------------

class Proposeur_niveau():
    """ Propose un niveau pour un élève dans une classe : niveau suivant de sa dernière scolarité, à défaut d'après son âge """
    def __init__(self, classe=None):
        self.classe = classe
        self.niveaux_classe = Get_niveaux_classe(classe)
        self.niveaux = list(NiveauScolaire.objects.all().order_by("ordre", "pk"))
        self.candidats = self.niveaux_classe or self.niveaux

    def Get_suivant(self, niveau=None):
        suivants = [n for n in self.niveaux if n.ordre > niveau.ordre]
        return suivants[0] if suivants else None

    def Proposer(self, niveau_precedent=None, date_naiss=None, redoublement=False):
        if len(self.niveaux_classe) == 1:
            return self.niveaux_classe[0]
        if niveau_precedent:
            if redoublement and niveau_precedent in self.candidats:
                return niveau_precedent
            suivant = self.Get_suivant(niveau_precedent)
            if suivant and suivant in self.candidats:
                return suivant
            if niveau_precedent in self.candidats:
                return niveau_precedent
        if date_naiss:
            age = self.classe.date_debut.year - date_naiss.year
            for niveau in self.candidats:
                if AGES_NIVEAUX.get(Normaliser_texte(niveau.abrege or niveau.nom).replace(" ", "").replace("È", "E")) == age:
                    return niveau
        return self.niveaux_classe[0] if self.niveaux_classe else None


def Get_scolarites_precedentes(ids_individus=set(), avant=None):
    """ {idindividu: dernière scolarité terminée avant la date} """
    resultats = {}
    for paquet in Par_paquets(ids_individus):
        for scolarite in Scolarite.objects.select_related("classe", "ecole", "niveau").filter(individu_id__in=paquet, date_fin__lt=avant).order_by("date_fin", "pk"):
            resultats[scolarite.individu_id] = scolarite
    return resultats


def Get_scolarites_chevauchantes(ids_individus=set(), date_debut=None, date_fin=None, exclure=[]):
    """ {idindividu: scolarité qui chevauche la période} """
    resultats = {}
    for paquet in Par_paquets(ids_individus):
        for scolarite in Scolarite.objects.select_related("classe", "ecole").filter(individu_id__in=paquet, date_debut__lte=date_fin, date_fin__gte=date_debut).exclude(pk__in=exclure).order_by("date_debut"):
            resultats.setdefault(scolarite.individu_id, scolarite)
    return resultats


# ---------------------------------------------- Ajout d'élèves ----------------------------------------------

def Rechercher_eleves(classe=None, texte=""):
    """ Recherche nominative pour l'ajout rapide : état de chaque individu sur la période de la classe et niveau proposé """
    termes = [terme for terme in (texte or "").split() if terme][:4]
    if not termes or len((texte or "").strip()) < 2:
        return {"resultats": []}
    condition = Q(deces=False)
    for terme in termes:
        condition &= (Q(nom__icontains=terme) | Q(prenom__icontains=terme))
    individus = list(Individu.objects.filter(condition).order_by("nom", "prenom")[:NBRE_MAX_RECHERCHE])
    ids = {individu.pk for individu in individus}
    chevauchantes = Get_scolarites_chevauchantes(ids, classe.date_debut, classe.date_fin)
    precedentes = Get_scolarites_precedentes(ids, classe.date_debut)
    villes = Get_villes(ids)
    proposeur = Proposeur_niveau(classe)
    resultats = []
    for individu in individus:
        scolarite = chevauchantes.get(individu.pk)
        if scolarite and scolarite.classe_id == classe.pk:
            etat, texte_etat = "classe", "Déjà dans cette classe"
        elif scolarite:
            etat, texte_etat = "autre", "Déjà en %s" % (scolarite.classe.nom if scolarite.classe_id else scolarite.ecole.nom)
        else:
            etat, texte_etat = "libre", "Sans classe"
        precedente = precedentes.get(individu.pk)
        niveau = proposeur.Proposer(niveau_precedent=precedente.niveau if precedente else None, date_naiss=individu.date_naiss)
        age = Calculer_age(individu.date_naiss, datetime.date.today())
        details = []
        if age is not None:
            details.append("%d ans" % age)
        if individu.date_naiss:
            details.append("%s le %s" % ("née" if Get_sexe(individu.civilite) == "F" else "né", utils_dates.ConvertDateToFR(individu.date_naiss)))
        if villes.get(individu.pk):
            details.append(villes[individu.pk])
        resultats.append({
            "id": individu.pk, "nom": (individu.nom or "").upper(), "prenom": individu.prenom or "", "details": " · ".join(details),
            "initiales": ((individu.prenom or " ")[0] + (individu.nom or " ")[0]).upper().strip(),
            "etat": etat, "texte_etat": texte_etat, "idscolarite": scolarite.pk if scolarite else None, "idclasse_source": scolarite.classe_id if scolarite else None,
            "niveau": niveau.pk if niveau else None, "niveau_label": Get_niveau_label(niveau),
        })
    return {"resultats": resultats}


def Ajouter_eleves(classe=None, lignes=[], request=None, detail_historique=""):
    """ Inscrit des individus dans la classe. lignes = [{"individu": id, "niveau": id}]. Les élèves déjà scolarisés sur la période sont ignorés. """
    niveaux_classe = Get_niveaux_classe(classe)
    niveaux = {niveau.pk: niveau for niveau in NiveauScolaire.objects.all()}
    demandes = {}
    for ligne in lignes or []:
        idindividu = Get_entier(ligne.get("individu")) if isinstance(ligne, dict) else None
        if idindividu:
            demandes[idindividu] = niveaux.get(Get_entier(ligne.get("niveau")))
    if not demandes:
        raise Erreur("Sélectionnez au moins un élève")

    individus = {individu.pk: individu for individu in Individu.objects.filter(pk__in=list(demandes), deces=False).only("pk", "nom", "prenom")}
    familles = Get_familles(set(individus))
    inscrits, ignores, nouvelles = [], [], []
    with transaction.atomic():
        chevauchantes = Get_scolarites_chevauchantes(set(individus), classe.date_debut, classe.date_fin)
        for idindividu in demandes:
            individu = individus.get(idindividu)
            if not individu:
                ignores.append({"nom": "Individu ID%d" % idindividu, "motif": "Individu introuvable ou décédé"})
                continue
            nom = Get_nom_complet(individu.nom, individu.prenom)
            scolarite = chevauchantes.get(idindividu)
            if scolarite:
                ignores.append({"nom": nom, "motif": "Déjà scolarisé en %s du %s au %s" % (
                    scolarite.classe.nom if scolarite.classe_id else scolarite.ecole.nom,
                    utils_dates.ConvertDateToFR(scolarite.date_debut), utils_dates.ConvertDateToFR(scolarite.date_fin))})
                continue
            niveau = demandes[idindividu]
            if niveaux_classe and niveau not in niveaux_classe:
                niveau = niveaux_classe[0] if len(niveaux_classe) == 1 else None
                if not niveau:
                    ignores.append({"nom": nom, "motif": "Le niveau choisi n'est pas un niveau de la classe"})
                    continue
            nouvelles.append(Scolarite(individu_id=idindividu, date_debut=classe.date_debut, date_fin=classe.date_fin, ecole_id=classe.ecole_id,
                                       classe=classe, niveau=niveau))
            inscrits.append({"nom": nom, "niveau": Get_niveau_label(niveau)})
        Scolarite.objects.bulk_create(nouvelles)
        utils_historique.Ajouter_plusieurs([{
            "titre": "Inscription scolaire", "utilisateur": request.user, "famille_id": familles.get(scolarite.individu_id),
            "individu_id": scolarite.individu_id, "objet": "Etape de scolarité", "idobjet": scolarite.pk, "classe": "Scolarite",
            "detail": "Classe %s (%s) du %s au %s%s" % (classe.nom, Get_niveau_label(scolarite.niveau), utils_dates.ConvertDateToFR(classe.date_debut),
                                                     utils_dates.ConvertDateToFR(classe.date_fin), detail_historique),
        } for scolarite in nouvelles])
    return Get_compte_rendu(classe, inscrits, ignores)


def Get_compte_rendu(classe=None, valides=[], ignores=[], titre_valides="Inscrits"):
    synthese = Get_synthese(classe)
    depassement = synthese["effectif"] - classe.effectif_max if classe.effectif_max and synthese["effectif"] > classe.effectif_max else 0
    return {"valides": valides, "ignores": ignores, "titre_valides": titre_valides, "classe": classe.nom, "synthese": synthese, "depassement": depassement}


def Get_sans_classe(classe=None, filtres={}, request=None):
    """ Enfants (rattachés comme enfants, non décédés) sans aucune scolarité sur la période de la classe """
    enfants = set(Rattachement.objects.filter(categorie=2, individu__deces=False).values_list("individu_id", flat=True))
    dates_naiss = {idindividu: valeurs[0] for idindividu, valeurs in Get_valeurs(Individu, enfants, ["date_naiss"]).items()}

    # Années de naissance : celles saisies, à défaut celles des niveaux de la classe
    annees = [annee for annee in Get_liste_entiers(filtres.get("annees")) if 1900 < annee < 2200]
    annees_defaut = []
    for niveau in Get_niveaux_classe(classe):
        age = AGES_NIVEAUX.get(Normaliser_texte(niveau.abrege or niveau.nom).replace(" ", "").replace("È", "E"))
        if age:
            annees_defaut.append(classe.date_debut.year - age)
    # Une année de part et d'autre pour les élèves en avance ou en retard
    if annees_defaut:
        annees_defaut = list(range(min(annees_defaut) - 1, max(annees_defaut) + 2))
    if not annees and filtres.get("annees") is None:
        annees = annees_defaut
    ids = {idindividu for idindividu, date_naiss in dates_naiss.items() if not annees or (date_naiss and date_naiss.year in annees)}

    # Activité
    idactivite = Get_entier(filtres.get("activite"))
    if idactivite:
        activite = Activite.objects.filter(pk=idactivite, structure__in=request.user.structures.all()).first()
        if not activite:
            raise Erreur("L'activité n'est pas accessible")
        inscrits = set(Inscription.objects.filter(activite=activite, statut="ok", date_debut__lte=classe.date_fin).filter(
            Q(date_fin__isnull=True) | Q(date_fin__gte=classe.date_debut)).values_list("individu_id", flat=True))
        ids &= inscrits

    # Mise à l'écart des enfants déjà scolarisés sur la période
    ids -= set(Get_scolarites_chevauchantes(ids, classe.date_debut, classe.date_fin))

    # Ville
    villes = Get_villes(ids)
    toutes_villes = sorted({ville for ville in villes.values() if ville}, key=Normaliser_texte)
    filtre_ville = Normaliser_texte(filtres.get("ville") or "")
    if filtre_ville:
        ids = {idindividu for idindividu in ids if Normaliser_texte(villes.get(idindividu)) == filtre_ville}

    if len(ids) > NBRE_MAX_SANS_CLASSE:
        raise Erreur("%d enfants correspondent : affinez la recherche avec les filtres (%d au maximum)" % (len(ids), NBRE_MAX_SANS_CLASSE))

    precedentes = Get_scolarites_precedentes(ids, classe.date_debut)
    proposeur = Proposeur_niveau(classe)
    noms = Get_valeurs(Individu, ids, ["nom", "prenom"])
    lignes = []
    for idindividu in ids:
        if idindividu not in noms:
            continue
        precedente = precedentes.get(idindividu)
        date_naiss = dates_naiss.get(idindividu)
        niveau = proposeur.Proposer(niveau_precedent=precedente.niveau if precedente else None, date_naiss=date_naiss)
        age = Calculer_age(date_naiss, datetime.date.today())
        lignes.append({
            "individu": idindividu, "nom": (noms[idindividu][0] or "").upper(), "prenom": noms[idindividu][1] or "",
            "date_naiss": ("%s (%d ans)" % (utils_dates.ConvertDateToFR(date_naiss), age)) if date_naiss else "",
            "ville": villes.get(idindividu, ""), "precedente": Libelle_scolarite(precedente) if precedente else "",
            "niveau": niveau.pk if niveau else None,
        })
    lignes.sort(key=lambda ligne: (Normaliser_texte(ligne["nom"]), Normaliser_texte(ligne["prenom"])))
    return {"lignes": lignes, "annees": annees, "annees_defaut": annees_defaut, "villes": toutes_villes,
            "niveaux": [{"id": n.pk, "label": Get_niveau_label(n)} for n in (proposeur.niveaux_classe or proposeur.niveaux)]}


def Get_eleves_classes(classe=None, ids_classes=[], mode_niveau="suivant", idniveau_unique=None):
    """ Élèves des classes d'origine pour 'Ajouter plusieurs' avec le niveau proposé pour chacun """
    classes_source = list(Classe.objects.filter(pk__in=Get_liste_entiers(ids_classes)))
    if not classes_source:
        return {"lignes": []}
    niveau_unique = NiveauScolaire.objects.filter(pk=Get_entier(idniveau_unique)).first() if Get_entier(idniveau_unique) else None
    proposeur = Proposeur_niveau(classe)
    scolarites = list(Scolarite.objects.select_related("individu", "niveau", "classe").filter(classe__in=classes_source, individu__deces=False).order_by("individu__nom", "individu__prenom", "date_fin"))
    derniere = {}
    for scolarite in scolarites:
        derniere[scolarite.individu_id] = scolarite
    chevauchantes = Get_scolarites_chevauchantes(set(derniere), classe.date_debut, classe.date_fin)
    lignes = []
    for idindividu, scolarite in derniere.items():
        if mode_niveau == "unique" and niveau_unique:
            niveau = niveau_unique
        else:
            niveau = proposeur.Proposer(niveau_precedent=scolarite.niveau, date_naiss=scolarite.individu.date_naiss, redoublement=(mode_niveau == "meme"))
        deja = chevauchantes.get(idindividu)
        lignes.append({
            "individu": idindividu, "nom": (scolarite.individu.nom or "").upper(), "prenom": scolarite.individu.prenom or "",
            "classe_origine": scolarite.classe.nom if scolarite.classe_id else "", "niveau_origine": Get_niveau_label(scolarite.niveau),
            "niveau": niveau.pk if niveau else None,
            "deja": ("Déjà dans cette classe" if deja.classe_id == classe.pk else "Déjà en %s" % (deja.classe.nom if deja.classe_id else deja.ecole.nom)) if deja else "",
        })
    lignes.sort(key=lambda ligne: (Normaliser_texte(ligne["nom"]), Normaliser_texte(ligne["prenom"])))
    return {"lignes": lignes}


# ---------------------------------------------- Actions groupées ----------------------------------------------

def Get_scolarites_selection(classe=None, ids=[]):
    scolarites = list(Scolarite.objects.select_related("individu", "niveau", "classe", "ecole").filter(classe=classe, pk__in=Get_liste_entiers(ids)).order_by("individu__nom", "individu__prenom"))
    if not scolarites:
        raise Erreur("Cochez au moins un élève dans la liste")
    return scolarites


def Changer_classe(classe=None, ids=[], idclasse_destination=None, date=None, conserver_niveau=True, request=None):
    """ Transfère les élèves cochés vers une autre classe à partir d'une date : l'étape en cours se termine la veille et une nouvelle commence """
    destination = Get_classe(idclasse_destination)
    if destination.pk == classe.pk:
        raise Erreur("Choisissez une autre classe que la classe actuelle")
    date = Get_date(date, obligatoire=True, nom="la date du changement")
    if not destination.date_debut <= date <= destination.date_fin:
        raise Erreur("La date doit être comprise dans la période de la classe %s (du %s au %s)" % (
            destination.nom, utils_dates.ConvertDateToFR(destination.date_debut), utils_dates.ConvertDateToFR(destination.date_fin)))
    scolarites = Get_scolarites_selection(classe, ids)
    familles = Get_familles({s.individu_id for s in scolarites})
    niveaux_destination = Get_niveaux_classe(destination)
    proposeur = Proposeur_niveau(destination)
    valides, ignores, historique = [], [], []
    with transaction.atomic():
        for scolarite in scolarites:
            nom = scolarite.individu.Get_nom()
            if date > scolarite.date_fin:
                ignores.append({"nom": nom, "motif": "Sa scolarité dans la classe se termine avant le %s" % utils_dates.ConvertDateToFR(date)})
                continue
            date_fin_nouvelle = min(scolarite.date_fin, destination.date_fin)
            debut_nouvelle = max(date, destination.date_debut)
            exclure = [scolarite.pk]
            autre = Get_scolarites_chevauchantes({scolarite.individu_id}, debut_nouvelle, date_fin_nouvelle, exclure=exclure).get(scolarite.individu_id)
            if autre:
                ignores.append({"nom": nom, "motif": "Déjà scolarisé en %s sur cette période" % (autre.classe.nom if autre.classe_id else autre.ecole.nom)})
                continue
            niveau = scolarite.niveau
            if not (conserver_niveau and niveau and (not niveaux_destination or niveau in niveaux_destination)):
                niveau = proposeur.Proposer(date_naiss=scolarite.individu.date_naiss) or (None if niveaux_destination else niveau)
            ancienne_classe = scolarite.classe.nom if scolarite.classe_id else scolarite.ecole.nom
            if date <= scolarite.date_debut:
                # Changement dès le début de l'étape : modification de l'étape existante
                scolarite.classe, scolarite.ecole_id, scolarite.niveau = destination, destination.ecole_id, niveau
                scolarite.date_debut, scolarite.date_fin = debut_nouvelle, date_fin_nouvelle
                scolarite.save()
                idobjet = scolarite.pk
            else:
                scolarite.date_fin = date - datetime.timedelta(days=1)
                scolarite.save(update_fields=["date_fin"])
                nouvelle = Scolarite.objects.create(individu_id=scolarite.individu_id, date_debut=debut_nouvelle, date_fin=date_fin_nouvelle,
                                                    ecole_id=destination.ecole_id, classe=destination, niveau=niveau)
                idobjet = nouvelle.pk
            valides.append({"nom": nom, "niveau": Get_niveau_label(niveau)})
            historique.append({"titre": "Changement de classe scolaire", "utilisateur": request.user, "famille_id": familles.get(scolarite.individu_id),
                               "individu_id": scolarite.individu_id, "objet": "Etape de scolarité", "idobjet": idobjet, "classe": "Scolarite",
                               "detail": "%s -> %s (%s) à partir du %s" % (ancienne_classe, destination.nom, Get_niveau_label(niveau), utils_dates.ConvertDateToFR(date)),
                               "old": ancienne_classe})
        utils_historique.Ajouter_plusieurs(historique)
    compte_rendu = Get_compte_rendu(destination, valides, ignores, titre_valides="Transférés")
    compte_rendu["classe"] = destination.nom
    return compte_rendu


def Changer_niveau(classe=None, ids=[], idniveau=None, request=None):
    niveau = NiveauScolaire.objects.filter(pk=Get_entier(idniveau)).first() if Get_entier(idniveau) else None
    if not niveau:
        raise Erreur("Veuillez sélectionner un niveau")
    niveaux_classe = Get_niveaux_classe(classe)
    if niveaux_classe and niveau not in niveaux_classe:
        raise Erreur("Ce niveau n'est pas un niveau de la classe %s" % classe.nom)
    scolarites = Get_scolarites_selection(classe, ids)
    familles = Get_familles({s.individu_id for s in scolarites})
    valides, ignores, historique = [], [], []
    with transaction.atomic():
        for scolarite in scolarites:
            if scolarite.niveau_id == niveau.pk:
                ignores.append({"nom": scolarite.individu.Get_nom(), "motif": "Déjà en %s" % Get_niveau_label(niveau)})
                continue
            ancien = Get_niveau_label(scolarite.niveau) or "Sans niveau"
            scolarite.niveau = niveau
            scolarite.save(update_fields=["niveau"])
            valides.append({"nom": scolarite.individu.Get_nom(), "niveau": Get_niveau_label(niveau)})
            historique.append({"titre": "Changement de niveau scolaire", "utilisateur": request.user, "famille_id": familles.get(scolarite.individu_id),
                               "individu_id": scolarite.individu_id, "objet": "Etape de scolarité", "idobjet": scolarite.pk, "classe": "Scolarite",
                               "detail": "Classe %s : %s -> %s" % (classe.nom, ancien, Get_niveau_label(niveau)), "old": ancien})
        utils_historique.Ajouter_plusieurs(historique)
    return Get_compte_rendu(classe, valides, ignores, titre_valides="Modifiés")


def Cloturer(classe=None, ids=[], date=None, motif="", request=None):
    """ Termine la scolarité des élèves cochés à une date (départ, déménagement...) sans supprimer l'étape """
    date = Get_date(date, obligatoire=True, nom="la date de fin")
    motif = (motif or "").strip()[:100]
    scolarites = Get_scolarites_selection(classe, ids)
    familles = Get_familles({s.individu_id for s in scolarites})
    valides, ignores, historique = [], [], []
    with transaction.atomic():
        for scolarite in scolarites:
            nom = scolarite.individu.Get_nom()
            if date < scolarite.date_debut:
                ignores.append({"nom": nom, "motif": "La date est antérieure au début de sa scolarité (%s)" % utils_dates.ConvertDateToFR(scolarite.date_debut)})
                continue
            if date >= scolarite.date_fin:
                ignores.append({"nom": nom, "motif": "Sa scolarité se termine déjà le %s" % utils_dates.ConvertDateToFR(scolarite.date_fin)})
                continue
            ancienne = utils_dates.ConvertDateToFR(scolarite.date_fin)
            scolarite.date_fin = date
            scolarite.save(update_fields=["date_fin"])
            valides.append({"nom": nom, "niveau": Get_niveau_label(scolarite.niveau)})
            historique.append({"titre": "Clôture de scolarité", "utilisateur": request.user, "famille_id": familles.get(scolarite.individu_id),
                               "individu_id": scolarite.individu_id, "objet": "Etape de scolarité", "idobjet": scolarite.pk, "classe": "Scolarite",
                               "detail": "Classe %s : fin au %s%s" % (classe.nom, utils_dates.ConvertDateToFR(date), (" (%s)" % motif) if motif else ""),
                               "old": ancienne})
        utils_historique.Ajouter_plusieurs(historique)
    return Get_compte_rendu(classe, valides, ignores, titre_valides="Clôturés")


# ---------------------------------------------- Éditions ----------------------------------------------

def Get_colonnes_autorisees(request=None):
    medical = request.user.has_perm(PERMISSION_MEDICAL)
    return [{"code": code, "label": label} for code, label, largeur, reserve in COLONNES_LISTE if medical or not reserve]


def Get_eleves_edition(classes=[], date_reference=None):
    """ Élèves présents dans les classes à la date de référence (ou arrivant plus tard) """
    scolarites = list(Scolarite.objects.select_related("individu", "niveau", "classe", "individu__medecin").filter(
        classe__in=classes, date_fin__gte=date_reference, individu__deces=False))
    eleves = {}
    for scolarite in sorted(scolarites, key=lambda s: s.date_debut):
        eleves[(scolarite.classe_id, scolarite.individu_id)] = scolarite
    return list(eleves.values())


def Get_donnees_liste(classe=None, parametres={}, request=None):
    """ Lignes de la liste de classe selon les colonnes choisies """
    codes_autorises = [colonne["code"] for colonne in Get_colonnes_autorisees(request)]
    colonnes = [code for code in (parametres.get("colonnes") or COLONNES_DEFAUT) if code in codes_autorises]
    if not colonnes:
        raise Erreur("Cochez au moins une colonne")
    classes = [classe]
    if parametres.get("toutes_classes"):
        classes = list(Classe.objects.filter(ecole=classe.ecole, date_debut=classe.date_debut, date_fin=classe.date_fin).order_by("nom"))
    date_reference = Get_date_reference(classe)
    scolarites = Get_eleves_edition(classes, date_reference)
    ids = {s.individu_id for s in scolarites}

    # Données complémentaires
    representants, contacts, regimes, informations, activites = {}, {}, {}, {}, {}
    if {"representants", "telephones", "emails"} & set(colonnes):
        familles_enfant = {}
        for paquet in Par_paquets(ids):
            for idindividu, idfamille in Rattachement.objects.filter(individu_id__in=paquet, categorie=2).values_list("individu_id", "famille_id"):
                familles_enfant.setdefault(idindividu, []).append(idfamille)
        parents_famille = {}
        for rattachement in Rattachement.objects.select_related("individu").filter(famille_id__in={f for l in familles_enfant.values() for f in l}, categorie=1):
            parents_famille.setdefault(rattachement.famille_id, []).append(rattachement.individu)
        for idindividu, idfamilles in familles_enfant.items():
            representants[idindividu] = [parent for idfamille in idfamilles for parent in parents_famille.get(idfamille, [])]
    if "contacts_sortie" in colonnes:
        for contact in ContactUrgence.objects.filter(individu_id__in=ids, autorisation_sortie=True):
            contacts.setdefault(contact.individu_id, []).append(contact)
    if "regimes" in colonnes:
        for individu in Individu.objects.filter(pk__in=ids).prefetch_related("regimes_alimentaires"):
            regimes[individu.pk] = ", ".join(regime.nom for regime in individu.regimes_alimentaires.all())
    if "informations" in colonnes:
        for information in Information.objects.filter(individu_id__in=ids):
            informations.setdefault(information.individu_id, []).append(information.intitule)
    if "activites" in colonnes:
        conditions = Q(individu_id__in=ids, statut="ok", activite__structure__in=request.user.structures.all(), date_debut__lte=date_reference) & (Q(date_fin__isnull=True) | Q(date_fin__gte=date_reference))
        for inscription in Inscription.objects.select_related("activite").filter(conditions):
            activites.setdefault(inscription.individu_id, set()).add(inscription.activite.nom)

    def Valeur(code, scolarite):
        individu = scolarite.individu
        if code == "nom": return (individu.nom or "").upper()
        if code == "prenom": return individu.prenom or ""
        if code == "niveau": return Get_niveau_label(scolarite.niveau)
        if code == "date_naiss": return utils_dates.ConvertDateToFR(individu.date_naiss) if individu.date_naiss else ""
        if code == "age":
            age = Calculer_age(individu.date_naiss, datetime.date.today())
            return str(age) if age is not None else ""
        if code == "sexe": return Get_sexe(individu.civilite)
        if code == "adresse": return individu.Get_adresse()["adresse_complete"] or ""
        if code == "ville": return individu.Get_adresse()["ville"] or ""
        if code == "representants": return " | ".join(parent.Get_nom() for parent in representants.get(individu.pk, []))
        if code == "telephones":
            return " | ".join("%s : %s" % (parent.prenom or parent.nom, " / ".join(t for t in (parent.tel_mobile, parent.tel_domicile) if t))
                              for parent in representants.get(individu.pk, []) if parent.tel_mobile or parent.tel_domicile)
        if code == "emails": return " | ".join(parent.mail for parent in representants.get(individu.pk, []) if parent.mail)
        if code == "regimes": return regimes.get(individu.pk, "")
        if code == "informations": return " | ".join(informations.get(individu.pk, []))
        if code == "contacts_sortie":
            return " | ".join("%s%s" % (contact, (" (%s)" % contact.tel_mobile) if contact.tel_mobile else "") for contact in contacts.get(individu.pk, []))
        if code == "activites": return ", ".join(sorted(activites.get(individu.pk, [])))
        if code == "medecin": return individu.medecin.Get_nom() if individu.medecin else ""
        return ""

    # Tri et regroupement
    def Cle_tri(scolarite):
        ordre_niveau = scolarite.niveau.ordre if scolarite.niveau else 999
        cle_nom = (Normaliser_texte(scolarite.individu.nom), Normaliser_texte(scolarite.individu.prenom))
        return (scolarite.classe.nom, ordre_niveau) + cle_nom if parametres.get("tri") != "nom" else (scolarite.classe.nom,) + cle_nom
    scolarites.sort(key=Cle_tri)
    groupes = []
    for scolarite in scolarites:
        titre = scolarite.classe.nom
        if parametres.get("par_niveau"):
            titre += " - %s" % (Get_niveau_label(scolarite.niveau) or "Sans niveau")
        if not groupes or groupes[-1]["titre"] != titre:
            groupes.append({"titre": titre, "lignes": []})
        groupes[-1]["lignes"].append([Valeur(code, scolarite) for code in colonnes])
    labels = {code: (label, largeur) for code, label, largeur, reserve in COLONNES_LISTE}
    return {"colonnes": [{"code": code, "label": labels[code][0], "largeur": labels[code][1]} for code in colonnes], "groupes": groupes,
            "titre": "Liste de classe - %s" % (classe.ecole.nom if parametres.get("toutes_classes") else classe.nom)}


def Get_donnees_croisee(classe=None, parametres={}, request=None):
    """ Élèves de la classe croisés avec les consommations du jour ou les inscriptions aux activités """
    date = Get_date(parametres.get("date"), obligatoire=True, nom="la date")
    activites = list(Activite.objects.filter(pk__in=Get_liste_entiers(parametres.get("activites")), structure__in=request.user.structures.all()).order_by("nom"))
    if not activites:
        raise Erreur("Sélectionnez au moins une activité")
    mode = "inscriptions" if parametres.get("mode") == "inscriptions" else "consommations"
    scolarites = list(Scolarite.objects.select_related("individu", "niveau").filter(classe=classe, date_debut__lte=date, date_fin__gte=date, individu__deces=False))
    scolarites.sort(key=lambda s: (Normaliser_texte(s.individu.nom), Normaliser_texte(s.individu.prenom)))
    ids = {s.individu_id for s in scolarites}

    colonnes, coches = [], {}
    if mode == "consommations":
        consommations = Consommation.objects.select_related("unite", "activite").filter(date=date, individu_id__in=ids, activite__in=activites, etat__in=ETATS_CONSO_PRESENTS)
        unites = {}
        for conso in consommations:
            unites[conso.unite_id] = conso.unite
            coches.setdefault(conso.individu_id, set()).add(conso.unite_id)
        unites_triees = sorted(unites.values(), key=lambda u: (u.activite.nom if u.activite_id else "", u.ordre))
        plusieurs_activites = len({u.activite_id for u in unites_triees}) > 1
        colonnes = [{"id": u.pk, "label": ("%s - %s" % (u.activite.nom, u.nom)) if plusieurs_activites else u.nom} for u in unites_triees]
    else:
        conditions = Q(individu_id__in=ids, activite__in=activites, statut="ok", date_debut__lte=date) & (Q(date_fin__isnull=True) | Q(date_fin__gte=date))
        for inscription in Inscription.objects.filter(conditions):
            coches.setdefault(inscription.individu_id, set()).add(inscription.activite_id)
        colonnes = [{"id": activite.pk, "label": activite.nom} for activite in activites]

    regimes = {individu.pk: ", ".join(r.nom for r in individu.regimes_alimentaires.all()) for individu in Individu.objects.filter(pk__in=ids).prefetch_related("regimes_alimentaires")}
    infos = {}
    if request.user.has_perm(PERMISSION_MEDICAL):
        for information in Information.objects.filter(individu_id__in=ids).filter(Q(diffusion_listing_conso=True) | Q(diffusion_listing_repas=True)):
            infos.setdefault(information.individu_id, []).append(information.intitule)

    lignes = []
    totaux = [0] * len(colonnes)
    for scolarite in scolarites:
        valeurs = []
        for index, colonne in enumerate(colonnes):
            present = colonne["id"] in coches.get(scolarite.individu_id, set())
            valeurs.append(present)
            totaux[index] += 1 if present else 0
        lignes.append({"nom": (scolarite.individu.nom or "").upper(), "prenom": scolarite.individu.prenom or "", "niveau": Get_niveau_label(scolarite.niveau),
                       "valeurs": valeurs, "regimes": regimes.get(scolarite.individu_id, ""), "infos": " | ".join(infos.get(scolarite.individu_id, []))})
    return {"colonnes": colonnes, "lignes": lignes, "totaux": totaux, "mode": mode, "date": utils_dates.ConvertDateToFR(date),
            "titre": "%s - %s le %s" % (classe.nom, "Consommations" if mode == "consommations" else "Inscriptions", utils_dates.ConvertDateToFR(date)),
            "infos_autorisees": request.user.has_perm(PERMISSION_MEDICAL)}


def Get_donnees_trombinoscope(classe=None, par_niveau=False, toutes_classes=False):
    """ Trombinoscope de la classe, ou de toutes les classes de l'école sur la période (une page par classe en PDF) """
    classes = [classe]
    if toutes_classes:
        classes = list(Classe.objects.filter(ecole=classe.ecole, date_debut=classe.date_debut, date_fin=classe.date_fin).order_by("nom"))
    groupes = []
    for classe_groupe in classes:
        scolarites = Get_eleves_edition([classe_groupe], Get_date_reference(classe_groupe))
        scolarites.sort(key=lambda s: ((s.niveau.ordre if s.niveau else 999) if par_niveau else 0, Normaliser_texte(s.individu.nom), Normaliser_texte(s.individu.prenom)))
        eleves = []
        for scolarite in scolarites:
            individu = scolarite.individu
            eleves.append({"id": individu.pk, "nom": (individu.nom or "").upper(), "prenom": individu.prenom or "", "niveau": Get_niveau_label(scolarite.niveau),
                           "photo": utils_miniatures.Creer_miniature(fichier=individu.photo, taille=200) if individu.photo else "",
                           "initiales": ((individu.prenom or " ")[0] + (individu.nom or " ")[0]).upper().strip()})
        groupes.append({"titre": "Trombinoscope - %s" % classe_groupe.nom, "eleves": eleves})
    tous = [eleve for groupe in groupes for eleve in groupe["eleves"]]
    return {"eleves": tous, "groupes": groupes, "nbre_sans_photo": len([e for e in tous if not e["photo"]]),
            "titre": "Trombinoscopes - %s" % classe.ecole.nom if toutes_classes else "Trombinoscope - %s" % classe.nom}
