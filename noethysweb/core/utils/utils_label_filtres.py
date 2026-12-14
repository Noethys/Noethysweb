# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Génération des libellés lisibles des filtres de listes spéciaux (inscrits, présents, scolarisés, adhérents).

Le libellé est recalculé à l'affichage à partir des paramètres du filtre (champ, condition, critères) :
il reste ainsi à jour si une activité, une école... est renommée et s'applique aux filtres déjà enregistrés.
En cas de paramètres inattendus, la fonction renvoie None et l'appelant conserve le libellé mémorisé.
"""

import datetime, logging
logger = logging.getLogger(__name__)

NBRE_MAX_ELEMENTS = 3
STATUTS_INSCRIPTIONS = {"ok": "validé", "attente": "en attente", "refus": "refusé"}
STATUTS_DEFAUT = ["ok"]
ETATS_CONSOS = {"reservation": "réservation", "present": "présent", "attente": "attente", "absentj": "absence justifiée", "absenti": "absence injustifiée"}
ETATS_DEFAUT = ["reservation", "present"]
PREFIXES_SPECIAUX = ("ipresent:", "fpresent:", "iscolarise:", "fscolarise:", "iadherent:", "fadherent:")


def Est_filtre_special(dict_filtre):
    return dict_filtre.get("champ", "").startswith(PREFIXES_SPECIAUX)


def Get_selection(critere):
    """ 'activites:1;2' -> ('activites', [1, 2]) """
    if not isinstance(critere, str) or ":" not in critere:
        return None, []
    type_selection, ids = critere.split(":", 1)
    return type_selection, [int(x) for x in ids.split(";") if x.strip().isdigit()]


def Get_selection_filtre(dict_filtre):
    """ Renvoie la sélection (type, ids) d'un filtre spécial selon la position du critère """
    criteres = dict_filtre.get("criteres", [])
    condition = dict_filtre.get("condition")
    if condition in ("ECOLES", "NIVEAUX", "ADHERENT_TYPES", "ADHERENT_UNITES", "NON_ADHERENT_TYPES"):
        index = 1
    elif condition in ("INSCRIT", "PRESENT", "EVENEMENTS", "SANS_RESA", "CLASSES"):
        index = 0
    else:
        return None, []
    return Get_selection(criteres[index]) if len(criteres) > index else (None, [])


class Noms:
    """ Charge en une requête par type les noms des éléments sélectionnés dans plusieurs filtres """
    def __init__(self, liste_filtres):
        ids_par_type = {}
        for dict_filtre in liste_filtres:
            if Est_filtre_special(dict_filtre):
                try:
                    type_selection, ids = Get_selection_filtre(dict_filtre)
                except Exception:
                    continue
                if type_selection:
                    ids_par_type.setdefault(type_selection, set()).update(ids)
        self.noms = {type_selection: self.Charger(type_selection, ids) for type_selection, ids in ids_par_type.items()}

    def Charger(self, type_selection, ids):
        from core.models import Activite, TypeGroupeActivite, Groupe, Ecole, Classe, NiveauScolaire, Evenement, TypeCotisation, UniteCotisation
        if type_selection == "activites":
            return dict(Activite.objects.filter(pk__in=ids).values_list("pk", "nom"))
        if type_selection == "groupes_activites":
            return dict(TypeGroupeActivite.objects.filter(pk__in=ids).values_list("pk", "nom"))
        if type_selection == "groupes":
            return {g.pk: "%s – %s" % (g.activite.nom, g.nom) for g in Groupe.objects.select_related("activite").filter(pk__in=ids)}
        if type_selection == "ecoles":
            return dict(Ecole.objects.filter(pk__in=ids).values_list("pk", "nom"))
        if type_selection == "classes":
            return {c.pk: "%s (%s)" % (c.nom, c.ecole.nom) for c in Classe.objects.select_related("ecole").filter(pk__in=ids)}
        if type_selection == "niveaux":
            return {n.pk: n.abrege or n.nom for n in NiveauScolaire.objects.filter(pk__in=ids)}
        if type_selection == "evenements":
            return {e.pk: "%s du %s" % (e.nom, e.date.strftime("%d/%m/%Y")) for e in Evenement.objects.filter(pk__in=ids)}
        if type_selection == "types_cotisations":
            return dict(TypeCotisation.objects.filter(pk__in=ids).values_list("pk", "nom"))
        if type_selection == "unites_cotisations":
            return {u.pk: "%s – %s" % (u.type_cotisation.nom, u.nom) for u in UniteCotisation.objects.select_related("type_cotisation").filter(pk__in=ids)}
        return {}

    def Get(self, type_selection, ids):
        dict_noms = self.noms.get(type_selection, {})
        # Un élément supprimé depuis la création du filtre reste signalé
        return [dict_noms.get(pk, "élément supprimé n°%d" % pk) for pk in ids]


def Formate_date(valeur):
    """ '2026-12-15' -> '15/12/2026' ; None ou 'None' -> None """
    if not valeur or valeur == "None":
        return None
    try:
        return datetime.datetime.strptime(str(valeur)[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return str(valeur)


def Formate_liste(noms):
    """ Renvoie (texte court, texte complet) """
    complet = Joindre(noms)
    if len(noms) <= NBRE_MAX_ELEMENTS:
        return complet, complet
    reste = len(noms) - NBRE_MAX_ELEMENTS
    return "%s et %d autre%s" % (", ".join(noms[:NBRE_MAX_ELEMENTS]), reste, "s" if reste > 1 else ""), complet


def Joindre(noms):
    noms = list(noms)
    if len(noms) <= 1:
        return "".join(noms)
    return "%s et %s" % (", ".join(noms[:-1]), noms[-1])


def Get_critere(criteres, index):
    return criteres[index] if len(criteres) > index else None


def Get_label_filtre(dict_filtre, noms=None):
    """ Renvoie (label, label_detail) pour un filtre spécial, ou None si le libellé mémorisé doit être conservé """
    if not Est_filtre_special(dict_filtre):
        return None
    try:
        return Generer_label(dict_filtre, noms or Noms([dict_filtre]))
    except Exception:
        logger.exception("Impossible de générer le libellé du filtre %s", dict_filtre)
        return None


def Generer_label(dict_filtre, noms):
    champ = dict_filtre["champ"]
    condition = dict_filtre["condition"]
    criteres = dict_filtre.get("criteres", [])
    famille = champ.startswith(("fpresent", "fscolarise"))
    sujet = "L'un des membres de la famille" if famille else "L'individu"
    if champ.startswith("fadherent"):
        sujet = "La famille ou l'un de ses membres"

    type_selection, ids = Get_selection_filtre(dict_filtre)
    if condition != "NON_SCOLARISE" and not ids:
        # Paramètres inattendus : on garde le libellé mémorisé
        return None
    court, complet = Formate_liste(noms.Get(type_selection, ids)) if type_selection else ("", "")
    complements = []

    def Periode_naiss(index):
        periode = Get_critere(criteres, index)
        if periode and periode.count("-") == 1:
            complements.append("né(e) entre le %s et le %s" % tuple(x.strip() for x in periode.split("-")))
        elif periode:
            complements.append("né(e) : %s" % periode)

    def Liste_valeurs(index, dict_labels, defaut, prefixe):
        valeurs = Get_critere(criteres, index)
        if isinstance(valeurs, list) and valeurs and sorted(valeurs) != sorted(defaut):
            complements.append("%s : %s" % (prefixe, ", ".join(dict_labels.get(v, v) for v in valeurs)))

    # Inscrits / présents
    if condition == "INSCRIT":
        debut = "%s est inscrit à : " % sujet
        fin = ""
        date = Formate_date(Get_critere(criteres, 1))
        if date:
            fin = " au %s" % date
        Liste_valeurs(2, STATUTS_INSCRIPTIONS, STATUTS_DEFAUT, "statut")
        Periode_naiss(3)
    elif condition in ("PRESENT", "SANS_RESA"):
        debut = "%s %s : " % (sujet, "a des consommations sur" if condition == "PRESENT" else "n'a aucune consommation sur")
        fin = ", du %s au %s" % (Formate_date(Get_critere(criteres, 1)), Formate_date(Get_critere(criteres, 2)))
        if condition == "PRESENT":
            Liste_valeurs(3, ETATS_CONSOS, ETATS_DEFAUT, "états")
            Periode_naiss(4)
    elif condition == "EVENEMENTS":
        debut = "%s a des consommations sur les événements : " % sujet
        fin = ""
        Liste_valeurs(1, ETATS_CONSOS, ETATS_DEFAUT, "états")
        Periode_naiss(2)

    # Scolarité
    elif condition in ("ECOLES", "NIVEAUX", "CLASSES"):
        debut = {"ECOLES": "%s est scolarisé dans : ", "NIVEAUX": "%s est en ", "CLASSES": "%s est dans la classe : "}[condition] % sujet
        date = Formate_date(Get_critere(criteres, 0)) if condition != "CLASSES" else None
        fin = " au %s" % date if date else ""
    elif condition == "NON_SCOLARISE":
        date = Formate_date(Get_critere(criteres, 0))
        label = "%s n'est pas scolarisé%s" % (sujet, " au %s" % date if date else "")
        return label, label

    # Adhésions
    elif condition in ("ADHERENT_TYPES", "ADHERENT_UNITES", "NON_ADHERENT_TYPES"):
        if condition == "NON_ADHERENT_TYPES":
            debut = "Ni la famille ni ses membres ne sont adhérents à : " if champ.startswith("fadherent") else "%s n'est adhérent à aucun de : " % sujet
        else:
            debut = "%s est adhérent à : " % sujet
        fin = ""
        date = Formate_date(Get_critere(criteres, 0))
        if date:
            complements.append("valide au %s" % date)
        if champ.startswith("iadherent") and Get_critere(criteres, 2) in (True, "True", "true"):
            complements.append("adhésions familiales incluses")
    else:
        return None

    suffixe = " (%s)" % ", ".join(complements) if complements else ""
    return debut + court + fin + suffixe, debut + complet + fin + suffixe
