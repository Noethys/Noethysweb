# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Recettes d'un budget estimées selon la fréquentation : quantité x montant unitaire x taux, avec un plafond facultatif.

Les paramètres sont mémorisés dans ComptaCategorieBudget.parametres (JSON) :
    quantite    : code de QUANTITES
    activites, unites (vide = toutes), etats, regimes, age_min, age_max, communes : fréquentation à compter
    profil, colonne : profil Fréquentation CAF et colonne à utiliser (uniquement si quantite vaut "profil")
    montant, taux, plafond : textes de nombres décimaux

Le calcul ne dépend pas de l'utilisateur qui consulte le budget : le contrôle des accès est fait à l'enregistrement (Normaliser). """

import json, decimal, datetime, hashlib, unicodedata
from django.core.exceptions import ValidationError
from django.db.models import Count, Q, Sum
from django.db.models.functions import Coalesce
from core.models import Activite, Consommation, ComptaCategorieBudget, Individu, Parametre, Regime, Unite
from comptabilite.utils import utils_compta

ZERO = decimal.Decimal(0)
CENTIME = decimal.Decimal("0.01")

QUANTITES = [
    ("heures", "Heures", "h"),
    ("profil", "Heures (profil Fréquentation CAF)", "h"),
    ("journees", "Journées enfants (jours de présence)", "journées"),
    ("equivalences", "Journées enfants (équivalences des unités)", "journées"),
    ("consommations", "Consommations", "consommations"),
    ("individus", "Enfants différents", "enfants"),
]
UNITES_QUANTITES = {code: unite for code, label, unite in QUANTITES}
LABELS_COURTS = {"heures": "heures", "profil": "heures CAF", "journees": "journées", "equivalences": "journées", "consommations": "consommations", "individus": "enfants"}
ETATS = [("present", "Présent"), ("reservation", "Réservation"), ("absenti", "Absence injustifiée"), ("absentj", "Absence justifiée")]
ETATS_DEFAUT = ["present", "reservation"]
COLONNES_PROFIL = [("realise", "Heures réalisées"), ("facture", "Heures facturées")]

# Durée de validité d'un calcul mémorisé, et nombre de calculs conservés par ligne (réalisé, année précédente...)
DUREE_VALIDITE = datetime.timedelta(hours=24)
NBRE_CALCULS = 6


class Erreur_calcul(Exception):
    pass


# ---------------------------------------- Paramètres ----------------------------------------

def Lire(texte=None):
    try:
        parametres = json.loads(texte or "{}")
        return parametres if isinstance(parametres, dict) else {}
    except ValueError:
        return {}


def Lire_nombre(texte="", label="", maximum=10 ** 8, decimales=2):
    texte = "".join(str(texte if texte is not None else "").split()).replace(",", ".")
    if not texte:
        return None
    try:
        nombre = decimal.Decimal(texte)
        if not nombre.is_finite() or nombre < 0 or nombre >= maximum:
            raise decimal.InvalidOperation
        return nombre.quantize(decimal.Decimal(10) ** -decimales)
    except decimal.InvalidOperation:
        raise ValidationError("%s : le nombre saisi n'est pas valide." % label)


def Get_profils(utilisateur=None):
    """ Profils Fréquentation CAF accessibles à l'utilisateur """
    from consommations.forms.frequentation_caf import CATEGORIE_PROFIL
    return Parametre.objects.filter(Q(categorie=CATEGORIE_PROFIL) & (Q(utilisateur=utilisateur) | Q(utilisateur__isnull=True)) & (Q(structure__in=utilisateur.structures.all()) | Q(structure__isnull=True))).order_by("nom")


def Get_parametres_enregistres(budget=None):
    """ Paramètres des calculs déjà enregistrés dans le budget """
    return [Lire(texte) for texte in ComptaCategorieBudget.objects.filter(budget=budget, source="calcul").values_list("parametres", flat=True)] if budget and budget.pk else []


def Get_activites(utilisateur=None, budget=None):
    """ Activités accessibles à l'utilisateur et activités déjà utilisées dans le budget """
    deja = {idactivite for parametres in Get_parametres_enregistres(budget) for idactivite in parametres.get("activites", [])}
    return Activite.objects.filter(Q(structure__in=utilisateur.structures.all()) | Q(pk__in=deja)).order_by("-date_fin", "nom")


def Normaliser(donnees=None, utilisateur=None, budget=None):
    """ Contrôle les paramètres transmis par le navigateur. Lève ValidationError """
    donnees = donnees if isinstance(donnees, dict) else {}

    def Lire_ids(cle):
        try:
            return sorted({int(pk) for pk in donnees.get(cle) or []})
        except (ValueError, TypeError):
            raise ValidationError("Les paramètres du calcul ne sont pas valides.")

    quantite = donnees.get("quantite")
    if quantite not in UNITES_QUANTITES:
        raise ValidationError("Sélectionnez la quantité à utiliser.")
    parametres = {"quantite": quantite}

    if quantite == "profil":
        # Les activités, unités, états et filtres sont ceux du profil
        idprofil = Lire_id(donnees.get("profil"))
        deja = {p.get("profil") for p in Get_parametres_enregistres(budget)}
        if not idprofil or not (idprofil in deja or Get_profils(utilisateur).filter(pk=idprofil).exists()):
            raise ValidationError("Sélectionnez un profil Fréquentation CAF.")
        parametres["profil"] = idprofil
        parametres["colonne"] = donnees.get("colonne") if donnees.get("colonne") in dict(COLONNES_PROFIL) else "realise"
    else:
        parametres["activites"] = list(Get_activites(utilisateur, budget).filter(pk__in=Lire_ids("activites")).order_by("pk").values_list("pk", flat=True))
        if not parametres["activites"]:
            raise ValidationError("Sélectionnez au moins une activité.")
        parametres["unites"] = list(Unite.objects.filter(pk__in=Lire_ids("unites"), activite__in=parametres["activites"]).order_by("pk").values_list("pk", flat=True))
        parametres["etats"] = [code for code, label in ETATS if code in (donnees.get("etats") or [])]
        if not parametres["etats"]:
            raise ValidationError("Cochez au moins un état.")
        # Filtres facultatifs
        parametres["regimes"] = list(Regime.objects.filter(pk__in=Lire_ids("regimes")).order_by("pk").values_list("pk", flat=True))
        for cle, label in (("age_min", "Âge minimum"), ("age_max", "Âge maximum")):
            age = Lire_nombre(donnees.get(cle), label, maximum=121, decimales=0)
            parametres[cle] = int(age) if age is not None else None
        if parametres["age_min"] is not None and parametres["age_max"] is not None and parametres["age_min"] > parametres["age_max"]:
            raise ValidationError("L'âge minimum doit être inférieur ou égal à l'âge maximum.")
        parametres["communes"] = ", ".join([commune.strip() for commune in str(donnees.get("communes") or "").split(",") if commune.strip()])[:500]

    # Calcul
    montant = Lire_nombre(donnees.get("montant"), "Montant unitaire", decimales=5)
    if not montant:
        raise ValidationError("Saisissez le montant unitaire.")
    taux = Lire_nombre(donnees.get("taux"), "Taux", maximum=1001)
    plafond = Lire_nombre(donnees.get("plafond"), "Plafond")
    parametres["montant"] = Formater_nombre(montant).replace(",", ".")
    parametres["taux"] = Formater_nombre(taux if taux is not None else decimal.Decimal(100)).replace(",", ".")
    parametres["plafond"] = str(plafond) if plafond else ""
    return parametres


def Lire_id(valeur=None):
    try:
        return int(valeur or 0)
    except (ValueError, TypeError):
        return 0


# ---------------------------------------- Fréquentation ----------------------------------------

def Normaliser_commune(texte=""):
    texte = unicodedata.normalize("NFKD", str(texte or "")).encode("ascii", "ignore").decode().lower()
    texte = " ".join("".join(caract if caract.isalnum() else " " for caract in texte).split())
    return " ".join(["saint" if mot == "st" else "sainte" if mot == "ste" else mot for mot in texte.split()])


def Get_individus_communes(communes="", idindividus=None):
    """ Individus qui résident dans l'une des communes (l'adresse peut être celle d'un autre individu) """
    recherche = {Normaliser_commune(commune) for commune in communes.split(",") if commune.strip()}
    adresses = {}
    # La ville est chiffrée dans la base de données : la comparaison ne peut pas être faite par la requête
    for idindividu, idadresse, ville in Individu.objects.values_list("pk", "adresse_auto", "ville_resid"):
        adresses[idindividu] = (idadresse, ville)
    resultats = set()
    for idindividu in idindividus:
        idadresse, ville = adresses.get(idindividu, (None, None))
        if idadresse and idadresse in adresses:
            ville = adresses[idadresse][1]
        if Normaliser_commune(ville) in recherche:
            resultats.add(idindividu)
    return resultats


def Calculer_quantite(parametres={}, date_debut=None, date_fin=None):
    """ Lève Erreur_calcul si la quantité ne peut pas être calculée """
    if date_debut > date_fin:
        return ZERO
    if parametres.get("quantite") == "profil":
        return Calculer_heures_profil(parametres, date_debut, date_fin)

    consommations = Consommation.objects.filter(activite__in=parametres.get("activites", []), date__range=(date_debut, date_fin), etat__in=parametres.get("etats", []), individu__isnull=False)
    if parametres.get("unites"):
        consommations = consommations.filter(unite__in=parametres["unites"])
    if parametres.get("regimes"):
        consommations = consommations.filter(inscription__famille__caisse__regime__in=parametres["regimes"])

    # Filtres qui ne peuvent pas être traités par la requête
    age_min, age_max, communes = parametres.get("age_min"), parametres.get("age_max"), parametres.get("communes")
    quantite = parametres.get("quantite")
    if communes:
        consommations = consommations.filter(individu__in=Get_individus_communes(communes, set(consommations.order_by().values_list("individu_id", flat=True).distinct())))
    avec_age = age_min is not None or age_max is not None

    # Sans filtre sur l'âge, les quantités simples sont calculées par la base de données
    if not avec_age and quantite != "heures":
        consommations = consommations.order_by()
        if quantite == "consommations":
            return decimal.Decimal(consommations.aggregate(total=Sum(Coalesce("quantite", 1)))["total"] or 0)
        if quantite == "individus":
            return decimal.Decimal(consommations.aggregate(total=Count("individu", distinct=True))["total"])
        if quantite == "journees":
            return decimal.Decimal(consommations.values("individu", "date").distinct().count())

    total, distincts = 0, set()
    champs = ("individu_id", "date", "quantite", "heure_debut", "heure_fin", "unite__equiv_heures", "unite__equiv_journees", "evenement__equiv_heures", "individu__date_naiss")
    for idindividu, date, nbre, heure_debut, heure_fin, unite_heures, unite_journees, evenement_heures, date_naiss in consommations.order_by().values_list(*champs).iterator(chunk_size=5000):
        if avec_age:
            if not date_naiss:
                continue
            age = date.year - date_naiss.year - ((date.month, date.day) < (date_naiss.month, date_naiss.day))
            if (age_min is not None and age < age_min) or (age_max is not None and age > age_max):
                continue
        nbre = nbre or 1
        if quantite == "heures":
            # Temps réel ou, à défaut, équivalence paramétrée dans l'évènement ou l'unité (en minutes)
            if heure_debut and heure_fin and heure_fin > heure_debut:
                total += ((heure_fin.hour - heure_debut.hour) * 60 + heure_fin.minute - heure_debut.minute) * nbre
            else:
                equivalence = evenement_heures or unite_heures
                if equivalence:
                    total += (equivalence.hour * 60 + equivalence.minute) * nbre
        elif quantite == "consommations":
            total += nbre
        elif quantite == "equivalences":
            total += decimal.Decimal(str(unite_journees or 0)) * nbre
        elif quantite == "individus":
            distincts.add(idindividu)
        elif quantite == "journees":
            distincts.add((idindividu, date))
    if quantite in ("individus", "journees"):
        return decimal.Decimal(len(distincts))
    if quantite == "heures":
        return (decimal.Decimal(total) / 60).quantize(CENTIME, rounding=decimal.ROUND_HALF_UP)
    return decimal.Decimal(total).quantize(CENTIME, rounding=decimal.ROUND_HALF_UP)


def Calculer_heures_profil(parametres={}, date_debut=None, date_fin=None):
    """ Heures calculées par la fonction Fréquentation CAF avec les paramètres d'un profil. Seule la période est remplacée """
    from consommations.utils import utils_frequentation_caf as moteur
    profil = Parametre.objects.filter(pk=parametres.get("profil")).first()
    if not profil:
        raise Erreur_calcul("Le profil Fréquentation CAF n'existe plus.")
    donnees = Lire(profil.parametre)
    colonne = parametres.get("colonne")
    if not donnees.get("colonnes", {}).get(colonne, {}).get("active"):
        raise Erreur_calcul("La colonne « %s » n'est pas activée dans le profil '%s'." % (dict(COLONNES_PROFIL).get(colonne), profil.nom))
    # Les options de présentation ne changent pas le total : on retient les plus rapides à calculer
    donnees.update({
        "date_debut": str(date_debut), "date_fin": str(date_fin), "colonnes": {colonne: donnees["colonnes"][colonne]}, "regroupement_principal": "aucun",
        "regroupement_age": "", "tranches_qf_perso": "", "ventilation_periodes": "mercredis", "regroupement_regime": False,
    })
    try:
        calcul = moteur.Calcul(moteur.Normaliser_parametres(donnees))
        resultats = calcul.Calculer()
    except moteur.Erreur_parametres as erreur:
        raise Erreur_calcul("Profil '%s' : %s" % (profil.nom, erreur))
    if calcul.erreurs:
        raise Erreur_calcul("Profil '%s' : %s" % (profil.nom, calcul.erreurs[0]))
    secondes = decimal.Decimal(resultats["kpi"]["totaux"][colonne].total_seconds())
    return (secondes / 3600).quantize(CENTIME, rounding=decimal.ROUND_HALF_UP)


# ---------------------------------------- Montant ----------------------------------------

def Formater_nombre(nombre=ZERO):
    """ 0.60000 -> 0,60 ; 95.00 -> 95 """
    texte = format(nombre.normalize(), "f")
    entier, separateur, decimales = texte.partition(".")
    return "%s,%s" % (entier, decimales.ljust(2, "0")) if decimales else entier


def Formater_quantite(quantite=ZERO, parametres={}):
    texte = utils_compta.Formate(quantite, symbole=False)
    if parametres.get("quantite") not in ("heures", "profil") and texte.endswith(",00"):
        texte = texte[:-3]
    return "%s %s" % (texte, UNITES_QUANTITES.get(parametres.get("quantite"), ""))


def Get_facteurs(parametres={}):
    """ Montant unitaire et taux sous forme de texte : 0,60 € x 95 % """
    symbole = utils_compta.Formate(0).split()[-1]
    montant, taux = decimal.Decimal(parametres.get("montant") or 0), decimal.Decimal(parametres.get("taux") or 100)
    texte = Formater_nombre(montant)
    texte = "%s %s" % (texte if "," in texte else "%s,00" % texte, symbole)
    return texte + (" × %s %%" % Formater_nombre(taux) if taux != 100 else "")


def Get_resume(parametres={}):
    """ Description courte affichée dans la page Budget """
    texte = "%s × %s" % (LABELS_COURTS.get(parametres.get("quantite"), "?"), Get_facteurs(parametres))
    return texte + (", max. %s" % utils_compta.Formate(decimal.Decimal(parametres["plafond"])) if parametres.get("plafond") else "")


def Calculer_montant(quantite=ZERO, parametres={}):
    """ Renvoie (montant, détail du calcul) """
    brut = (quantite * decimal.Decimal(parametres["montant"]) * decimal.Decimal(parametres["taux"]) / 100).quantize(CENTIME, rounding=decimal.ROUND_HALF_UP)
    detail = "%s × %s" % (Formater_quantite(quantite, parametres), Get_facteurs(parametres))
    plafond = decimal.Decimal(parametres["plafond"]) if parametres.get("plafond") else None
    if plafond is not None and brut > plafond:
        return plafond, "%s = %s, ramené au plafond" % (detail, utils_compta.Formate(brut))
    return brut, detail


# ---------------------------------------- Mémorisation ----------------------------------------

def Get_cle(parametres={}, date_debut=None, date_fin=None):
    """ Seuls les paramètres qui changent la quantité sont pris en compte, dont le contenu du profil """
    frequentation = {cle: valeur for cle, valeur in parametres.items() if cle not in ("montant", "taux", "plafond")}
    if parametres.get("profil"):
        frequentation["contenu"] = Parametre.objects.filter(pk=parametres["profil"]).values_list("parametre", flat=True).first()
    texte = json.dumps([frequentation, str(date_debut), str(date_fin)], sort_keys=True)
    return hashlib.sha256(texte.encode("utf8")).hexdigest()[:24]


def Get_quantite(ligne=None, date_debut=None, date_fin=None, actualiser=False):
    """ Quantité d'une ligne de budget, reprise du dernier calcul s'il est récent. Renvoie (quantité, date du calcul) """
    parametres, calculs = Lire(ligne.parametres), Lire(ligne.calculs)
    cle, maintenant = Get_cle(parametres, date_debut, date_fin), datetime.datetime.now().replace(microsecond=0)
    if not actualiser and cle in calculs:
        horodatage = datetime.datetime.fromisoformat(calculs[cle][1])
        if datetime.timedelta(0) <= maintenant - horodatage < DUREE_VALIDITE:
            return decimal.Decimal(calculs[cle][0]), horodatage
    quantite = Calculer_quantite(parametres, date_debut, date_fin)
    calculs[cle] = [str(quantite), maintenant.isoformat()]
    recents = sorted(calculs.items(), key=lambda item: item[1][1], reverse=True)[:NBRE_CALCULS]
    ligne.calculs = json.dumps(dict(recents))
    ComptaCategorieBudget.objects.filter(pk=ligne.pk).update(calculs=ligne.calculs)
    return quantite, maintenant
