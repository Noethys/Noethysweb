# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Moteur de l'assistant de rentrée scolaire.

Étapes : école et années -> classes de la nouvelle année -> passage des élèves -> nouveaux élèves -> enregistrement.
Rien n'est écrit en base avant l'enregistrement final, qui crée les classes et les étapes de scolarité en une transaction.
Le niveau suivant et la classe proposés pour chaque élève sont calculés dans la page à partir des données renvoyées ici.
"""

import datetime, logging, re
logger = logging.getLogger(__name__)
from django.db import transaction
from django.db.models import Count, Max
from django.urls import reverse
from core.models import Ecole, Classe, Scolarite, NiveauScolaire, Individu, Rattachement, Famille, Inscription, Activite, Vacance
from core.utils import utils_dates, utils_historique
from individus.utils.utils_inscriptions_assistant_lot import Erreur, Get_date, Get_entier, Get_liste_entiers, Lire_parametres, \
                                                            Normaliser_texte, Get_valeurs, Get_nom_complet, Par_paquets, Resoudre_liste

LIBELLE_FONCTION = "Assistant de rentrée scolaire"
CLE_SESSION = "assistant_rentree_scolaire"
NBRE_MAX_NOUVEAUX = 2000


# ---------------------------------------------- Outils ----------------------------------------------

def Get_niveaux():
    return [{"id": niveau.pk, "nom": niveau.abrege or niveau.nom, "ordre": niveau.ordre} for niveau in NiveauScolaire.objects.all().order_by("ordre", "pk")]


def Get_ecole(idecole=None):
    ecole = Ecole.objects.filter(pk=Get_entier(idecole)).first() if Get_entier(idecole) else None
    if not ecole:
        raise Erreur("Veuillez sélectionner une école")
    return ecole


def Libelle_annee(date_debut=None, date_fin=None):
    if date_fin.year == date_debut.year + 1:
        return "%d-%d" % (date_debut.year, date_fin.year)
    return "Du %s au %s" % (utils_dates.ConvertDateToFR(date_debut), utils_dates.ConvertDateToFR(date_fin))


def Ajouter_un_an(date=None):
    try:
        return date.replace(year=date.year + 1)
    except ValueError:
        return date.replace(year=date.year + 1, day=28)


def Get_vacances_ete(annee=None):
    """ Vacances d'été de l'année donnée (période paramétrée qui couvre le 15 août) """
    jour = datetime.date(annee, 8, 15)
    return Vacance.objects.filter(date_debut__lte=jour, date_fin__gte=jour).order_by("date_debut").first()


def Proposer_dates(date_debut=None, date_fin=None):
    """ Dates proposées pour l'année qui suit : déduites des vacances d'été paramétrées si possible, sinon décalées d'un an """
    annee = date_debut.year + 1
    ete_debut, ete_fin = Get_vacances_ete(annee), Get_vacances_ete(annee + 1)
    nouvelle_debut = ete_debut.date_fin + datetime.timedelta(days=1) if ete_debut else Ajouter_un_an(date_debut)
    nouvelle_fin = ete_fin.date_debut - datetime.timedelta(days=1) if ete_fin else Ajouter_un_an(date_fin)
    if ete_debut and ete_fin:
        origine = "Dates déduites des vacances d'été %d et %d paramétrées." % (annee, annee + 1)
    elif ete_debut:
        origine = "Date de début déduite des vacances d'été %d. Date de fin proposée d'après l'année de référence (vacances d'été %d non paramétrées)." % (annee, annee + 1)
    elif ete_fin:
        origine = "Date de fin déduite des vacances d'été %d. Date de début proposée d'après l'année de référence (vacances d'été %d non paramétrées)." % (annee + 1, annee)
    else:
        origine = "Dates proposées d'après l'année de référence (vacances d'été non paramétrées)."
    return nouvelle_debut, nouvelle_fin, origine + " Vérifiez-les avec le calendrier scolaire officiel."


def Incrementer_annees(nom="", reference=None, nouvelle=None):
    """ Décale les années présentes dans le nom d'une classe : 'CP 2026-2027' -> 'CP 2027-2028', 'CE1 26/27' -> 'CE1 27/28'.
        Les années sur 4 chiffres (1990 à 2099) sont toujours décalées. Les nombres sur 2 chiffres ne le sont que s'ils
        correspondent à l'année de référence ('26' pour 2026-2027), pour ne pas toucher 'Classe 12'. """
    ecart = nouvelle[0].year - reference[0].year
    if not nom or ecart <= 0:
        return nom
    annees = {reference[0].year, reference[1].year}
    def Remplacer(correspondance):
        texte = correspondance.group(0)
        valeur = int(texte)
        if len(texte) == 4 and 1990 <= valeur <= 2099:
            return str(valeur + ecart)
        if len(texte) == 2 and valeur in {annee % 100 for annee in annees}:
            return "%02d" % ((valeur + ecart) % 100)
        return texte
    return re.sub(r"(?<!\d)(\d{4}|\d{2})(?!\d)", Remplacer, nom)


def Get_annee(cle="", nom="l'année de référence"):
    """ Lit une période au format 'AAAA-MM-JJ_AAAA-MM-JJ' """
    try:
        date_debut, date_fin = str(cle or "").split("_")
    except ValueError:
        raise Erreur("Veuillez sélectionner %s" % nom)
    return Get_date(date_debut, obligatoire=True, nom=nom), Get_date(date_fin, obligatoire=True, nom=nom)


def Get_nouvelle_annee(p={}, reference=None):
    date_debut = Get_date(p.get("date_debut"), obligatoire=True, nom="la date de début de la nouvelle année")
    date_fin = Get_date(p.get("date_fin"), obligatoire=True, nom="la date de fin de la nouvelle année")
    if date_fin <= date_debut:
        raise Erreur("La date de fin de la nouvelle année doit être supérieure à sa date de début")
    if reference and date_debut <= reference[1]:
        raise Erreur("La nouvelle année doit commencer après la fin de l'année de référence (%s)" % utils_dates.ConvertDateToFR(reference[1]))
    return date_debut, date_fin


def Get_scolarites_periode(ids_individus=set(), periode=None):
    """ Retourne {idindividu: 'École · Classe · Niveau'} pour les étapes de scolarité qui chevauchent la période """
    resultats = {}
    for paquet in Par_paquets(ids_individus):
        scolarites = Scolarite.objects.filter(individu_id__in=paquet, date_debut__lte=periode[1], date_fin__gte=periode[0]) \
                                      .values_list("individu_id", "ecole__nom", "classe__nom", "niveau__abrege", "niveau__nom").order_by("date_debut")
        for idindividu, nom_ecole, nom_classe, abrege, nom_niveau in scolarites:
            niveau = abrege or nom_niveau
            if niveau and nom_classe and Normaliser_texte(niveau) == Normaliser_texte(nom_classe):
                niveau = None
            resultats[idindividu] = " · ".join([x for x in (nom_ecole, nom_classe, niveau) if x])
    return resultats


# ---------------------------------------------- Étape 1 : école et années ----------------------------------------------

def Get_infos_ecole(idecole=None):
    """ Années scolaires de l'école (de la plus récente à la plus ancienne) avec la proposition de nouvelle année """
    ecole = Get_ecole(idecole)
    annees = []
    periodes = Classe.objects.filter(ecole=ecole).values("date_debut", "date_fin").annotate(nbre_classes=Count("pk")).order_by("-date_debut", "-date_fin")
    for periode in periodes:
        nouvelle_debut, nouvelle_fin, origine_dates = Proposer_dates(periode["date_debut"], periode["date_fin"])
        nbre_eleves = Scolarite.objects.filter(ecole=ecole, classe__date_debut=periode["date_debut"], classe__date_fin=periode["date_fin"]).values("individu_id").distinct().count()
        annees.append({
            "cle": "%s_%s" % (periode["date_debut"], periode["date_fin"]),
            "label": "%s (du %s au %s)" % (Libelle_annee(periode["date_debut"], periode["date_fin"]), utils_dates.ConvertDateToFR(periode["date_debut"]), utils_dates.ConvertDateToFR(periode["date_fin"])),
            "libelle_court": Libelle_annee(periode["date_debut"], periode["date_fin"]),
            "nbre_classes": periode["nbre_classes"],
            "a_venir": periode["date_debut"] > datetime.date.today(),
            "nbre_eleves": nbre_eleves,
            "nouvelle_debut": str(nouvelle_debut),
            "nouvelle_fin": str(nouvelle_fin),
            "origine_dates": origine_dates,
        })
    return {"ecole": {"id": ecole.pk, "nom": ecole.nom}, "annees": annees}


# ---------------------------------------------- Étape 2 : classes ----------------------------------------------

def Get_classes(parametres=None):
    """ Classes proposées pour la nouvelle année : celles qui existent déjà sur la période, puis celles de l'année de référence à recréer """
    p = Lire_parametres(parametres)
    ecole = Get_ecole(p.get("idecole"))
    reference = Get_annee(p.get("reference"))
    nouvelle = Get_nouvelle_annee(p, reference)

    lignes = []
    noms_existants = {}
    existantes = Classe.objects.filter(ecole=ecole, date_debut__lte=nouvelle[1], date_fin__gte=nouvelle[0]).prefetch_related("niveaux").annotate(nbre_eleves=Count("scolarite")).order_by("nom")
    for classe in existantes:
        ligne = {"cle": "e%d" % classe.pk, "id": classe.pk, "nom": classe.nom, "niveaux": [niveau.pk for niveau in classe.niveaux.all()],
                 "effectif_max": classe.effectif_max, "existante": True, "nbre_eleves": classe.nbre_eleves, "source": "", "coche": True,
                 "periode": Libelle_annee(classe.date_debut, classe.date_fin)}
        lignes.append(ligne)
        noms_existants[Normaliser_texte(classe.nom)] = ligne

    classes_reference = Classe.objects.filter(ecole=ecole, date_debut=reference[0], date_fin=reference[1]).prefetch_related("niveaux").order_by("nom")
    niveaux_ecole = set()
    for classe in classes_reference:
        niveaux = [niveau.pk for niveau in classe.niveaux.all()]
        niveaux_ecole.update(niveaux)
        nom = Incrementer_annees(classe.nom, reference, nouvelle)
        existante = noms_existants.get(Normaliser_texte(nom)) or noms_existants.get(Normaliser_texte(classe.nom))
        if existante:
            existante["source"] = classe.nom
            continue
        lignes.append({"cle": "r%d" % classe.pk, "id": None, "nom": nom, "niveaux": niveaux, "effectif_max": classe.effectif_max,
                       "existante": False, "nbre_eleves": 0, "source": classe.nom, "coche": True})

    # Niveaux enseignés dans l'école (classes et élèves de l'année de référence)
    niveaux_ecole.update(Scolarite.objects.filter(ecole=ecole, date_debut__lte=reference[1], date_fin__gte=reference[0], niveau__isnull=False).values_list("niveau_id", flat=True).distinct())
    return {"classes": lignes, "niveaux_ecole": sorted(niveaux_ecole)}


# ---------------------------------------------- Étape 3 : élèves de l'année de référence ----------------------------------------------

def Get_eleves(parametres=None):
    p = Lire_parametres(parametres)
    ecole = Get_ecole(p.get("idecole"))
    reference = Get_annee(p.get("reference"))
    nouvelle = Get_nouvelle_annee(p, reference)

    # Dernière étape de scolarité de chaque élève dans l'école sur l'année de référence
    eleves = {}
    scolarites = Scolarite.objects.filter(ecole=ecole, date_debut__lte=reference[1], date_fin__gte=reference[0], individu__deces=False) \
                                  .values_list("individu_id", "individu__nom", "individu__prenom", "classe_id", "classe__nom", "niveau_id").order_by("date_debut", "pk")
    for idindividu, nom, prenom, idclasse, nom_classe, idniveau in scolarites:
        eleves[idindividu] = {"individu": idindividu, "nom": (nom or "").upper(), "prenom": prenom or "", "classe_ref": idclasse,
                              "classe_ref_nom": nom_classe or "Sans classe", "niveau_ref": idniveau, "deja": ""}

    # Élèves déjà affectés à une école sur la nouvelle année
    for idindividu, texte in Get_scolarites_periode(set(eleves), nouvelle).items():
        eleves[idindividu]["deja"] = texte

    lignes = sorted(eleves.values(), key=lambda ligne: (Normaliser_texte(ligne["nom"]), Normaliser_texte(ligne["prenom"])))
    return {"eleves": lignes}


# ---------------------------------------------- Étape 4 : nouveaux élèves ----------------------------------------------

def Rechercher_nouveaux(parametres=None, request=None):
    p = Lire_parametres(parametres)
    reference = Get_annee(p.get("reference"))
    nouvelle = Get_nouvelle_annee(p, reference)
    source = p.get("source")
    non_trouves, ambigus = [], []
    dates_naiss = {}
    info_source = ""

    if source == "naissance":
        annees = [annee for annee in Get_liste_entiers(p.get("annees")) if 1900 < annee < 2200]
        if not annees:
            raise Erreur("Sélectionnez au moins une année de naissance")
        enfants = set(Rattachement.objects.filter(categorie=2, individu__deces=False).values_list("individu_id", flat=True))
        dates_naiss = {idindividu: valeurs[0] for idindividu, valeurs in Get_valeurs(Individu, enfants, ["date_naiss"]).items()}
        ids = {idindividu for idindividu, date_naiss in dates_naiss.items() if date_naiss and date_naiss.year in annees}

    elif source == "ecole":
        # Élèves d'un niveau d'une autre école sur l'année de référence (ex. : les GS de la maternelle qui entrent en CP)
        ecole_source = Ecole.objects.filter(pk=Get_entier(p.get("idecole_source"))).first() if Get_entier(p.get("idecole_source")) else None
        if not ecole_source:
            raise Erreur("Veuillez sélectionner l'école d'origine")
        if ecole_source.pk == Get_entier(p.get("idecole")):
            raise Erreur("Choisissez une autre école que celle que vous préparez")
        scolarites = Scolarite.objects.filter(ecole=ecole_source, date_debut__lte=reference[1], date_fin__gte=reference[0], individu__deces=False)
        niveau = NiveauScolaire.objects.filter(pk=Get_entier(p.get("idniveau_source"))).first() if Get_entier(p.get("idniveau_source")) else None
        if not niveau:
            niveau = NiveauScolaire.objects.filter(pk__in=scolarites.values("niveau_id")).order_by("-ordre", "-pk").first()
            if not niveau:
                raise Erreur("Aucun élève de %s n'a de niveau scolaire sur l'année de référence" % ecole_source.nom)
        ids = set(scolarites.filter(niveau=niveau).values_list("individu_id", flat=True))
        info_source = "Élèves de %s · %s" % (niveau.abrege or niveau.nom, ecole_source.nom)

    elif source == "activite":
        idactivite = Get_entier(p.get("idactivite"))
        activite = Activite.objects.filter(pk=idactivite, structure__in=request.user.structures.all()).first() if idactivite else None
        if not activite:
            raise Erreur("Veuillez sélectionner une activité")
        ids = set(Inscription.objects.filter(activite=activite, statut="ok", individu__deces=False).values_list("individu_id", flat=True))

    elif source == "liste":
        if not (p.get("texte") or "").strip():
            raise Erreur("Collez une liste de noms (un individu par ligne)")
        ids, non_trouves, ambigus = Resoudre_liste(p.get("texte"))
        ids = set(Individu.objects.filter(pk__in=ids, deces=False).values_list("pk", flat=True))

    else:
        raise Erreur("Veuillez choisir comment rechercher les nouveaux élèves")

    # Mise à l'écart des élèves déjà dans la liste de l'étape précédente
    ids -= set(Get_liste_entiers(p.get("exclure")))

    # Ville de la famille (première famille de rattachement)
    familles = {}
    for paquet in Par_paquets(ids):
        for idindividu, idfamille in Rattachement.objects.filter(individu_id__in=paquet).values_list("individu_id", "famille_id").order_by("pk"):
            familles.setdefault(idindividu, idfamille)
    villes_familles = {idfamille: valeurs[0] for idfamille, valeurs in Get_valeurs(Famille, set(familles.values()), ["ville_resid"]).items()}
    villes = {idindividu: villes_familles.get(idfamille) or "" for idindividu, idfamille in familles.items()}
    filtre_villes = {Normaliser_texte(ville) for ville in (p.get("villes") or []) if Normaliser_texte(ville)}
    if filtre_villes:
        ids = {idindividu for idindividu in ids if Normaliser_texte(villes.get(idindividu)) in filtre_villes}

    # Mise à l'écart des individus déjà affectés à une école sur la nouvelle année
    deja = Get_scolarites_periode(ids, nouvelle)
    nbre_deja = len(deja)
    ids -= set(deja)
    if len(ids) > NBRE_MAX_NOUVEAUX:
        raise Erreur("%d individus correspondent : affinez la recherche (%d au maximum)" % (len(ids), NBRE_MAX_NOUVEAUX))

    # Scolarité sur l'année de référence (souvent la maternelle pour les élèves de CP)
    scolarites_reference = Get_scolarites_periode(ids, reference)
    if not dates_naiss:
        dates_naiss = {idindividu: valeurs[0] for idindividu, valeurs in Get_valeurs(Individu, ids, ["date_naiss"]).items()}
    noms = Get_valeurs(Individu, ids, ["nom", "prenom"])
    lignes = [{"individu": idindividu, "nom": (noms[idindividu][0] or "").upper(), "prenom": noms[idindividu][1] or "",
               "date_naiss": utils_dates.ConvertDateToFR(dates_naiss.get(idindividu)) if dates_naiss.get(idindividu) else "",
               "ville": villes.get(idindividu, ""), "scolarite_ref": scolarites_reference.get(idindividu, "")} for idindividu in ids if idindividu in noms]
    lignes.sort(key=lambda ligne: (Normaliser_texte(ligne["nom"]), Normaliser_texte(ligne["prenom"])))
    return {"lignes": lignes, "nbre_deja": nbre_deja, "non_trouves": non_trouves[:50], "ambigus": ambigus[:50], "info_source": info_source}


def Get_villes():
    villes = {}
    for ville in Famille.objects.values_list("ville_resid", flat=True):
        if ville and ville.strip():
            villes.setdefault(Normaliser_texte(ville), ville.strip().upper())
    return sorted(villes.values(), key=Normaliser_texte)


# ---------------------------------------------- Enregistrement ----------------------------------------------

def Enregistrer(parametres=None, request=None):
    p = Lire_parametres(parametres)
    ecole = Get_ecole(p.get("idecole"))
    reference = Get_annee(p.get("reference"))
    nouvelle = Get_nouvelle_annee(p, reference)
    niveaux_valides = {niveau["id"]: niveau["nom"] for niveau in Get_niveaux()}

    # Lecture des classes
    classes_demandees = [classe for classe in (p.get("classes") or []) if isinstance(classe, dict) and (classe.get("coche") or classe.get("existante"))]
    noms = set()
    for classe in classes_demandees:
        classe["nom"] = str(classe.get("nom") or "").strip()[:300]
        if not classe["nom"]:
            raise Erreur("Chaque classe doit avoir un nom")
        if Normaliser_texte(classe["nom"]) in noms:
            raise Erreur("Deux classes portent le même nom : %s" % classe["nom"])
        noms.add(Normaliser_texte(classe["nom"]))
        effectif_max = Get_entier(classe.get("effectif_max"))
        classe["effectif_max"] = effectif_max if effectif_max and effectif_max > 0 else None

    # Lecture des élèves
    eleves = {}
    for eleve in (p.get("eleves") or []):
        idindividu = Get_entier(eleve.get("individu"))
        if not idindividu:
            continue
        idniveau = Get_entier(eleve.get("niveau"))
        if idniveau and idniveau not in niveaux_valides:
            raise Erreur("Un des niveaux scolaires n'existe plus. Actualisez la page.")
        eleves[idindividu] = {"niveau": idniveau, "classe": str(eleve.get("classe") or ""), "origine": "nouveau" if eleve.get("nouveau") else "passage"}
    if not eleves:
        raise Erreur("Aucun élève à inscrire : cochez au moins un élève")
    individus_valides = Get_valeurs(Individu, set(eleves), ["nom", "prenom"])
    if len(individus_valides) != len(eleves):
        raise Erreur("Un des individus n'existe plus. Actualisez la page.")

    classes_utilisees = {eleve["classe"] for eleve in eleves.values() if eleve["classe"]}
    cles_classes = {str(classe.get("cle")) for classe in classes_demandees}
    if classes_utilisees - cles_classes:
        raise Erreur("Un élève est affecté à une classe qui ne sera pas créée. Vérifiez l'étape Classes.")

    with transaction.atomic():
        # Classes : mise à jour des classes existantes, création des nouvelles
        classes = {}
        classes_creees = []
        for classe in classes_demandees:
            if classe.get("existante"):
                instance = Classe.objects.filter(pk=Get_entier(classe.get("id")), ecole=ecole, date_debut__lte=nouvelle[1], date_fin__gte=nouvelle[0]).first()
                if not instance:
                    raise Erreur("La classe %s n'existe plus. Actualisez la page." % classe["nom"])
                modifications = []
                if instance.effectif_max != classe["effectif_max"] or instance.nom != classe["nom"]:
                    if instance.nom != classe["nom"]:
                        modifications.append("Nom=%s" % classe["nom"])
                    if instance.effectif_max != classe["effectif_max"]:
                        modifications.append("Effectif maximal=%s" % (classe["effectif_max"] or ""))
                    instance.effectif_max = classe["effectif_max"]
                    instance.nom = classe["nom"]
                    instance.save(update_fields=["effectif_max", "nom"])
                if "niveaux" in classe:
                    niveaux = {idniveau for idniveau in Get_liste_entiers(classe.get("niveaux")) if idniveau in niveaux_valides}
                    if niveaux != set(instance.niveaux.values_list("pk", flat=True)):
                        instance.niveaux.set(niveaux)
                        modifications.append("Niveaux=%s" % ", ".join(niveaux_valides[idniveau] for idniveau in sorted(niveaux, key=lambda idniveau: list(niveaux_valides).index(idniveau))))
                if modifications:
                    utils_historique.Ajouter(titre="Modifier une classe", detail="%s : %s (%s)" % (instance.nom, ", ".join(modifications), LIBELLE_FONCTION),
                                             utilisateur=request.user, objet="Classe", idobjet=instance.pk, classe="Classe")
            elif Classe.objects.filter(ecole=ecole, nom=classe["nom"], date_debut__lte=nouvelle[1], date_fin__gte=nouvelle[0]).exists():
                # Classe créée entre-temps (autre onglet, autre utilisateur) : elle est complétée plutôt que créée en double
                instance = Classe.objects.filter(ecole=ecole, nom=classe["nom"], date_debut__lte=nouvelle[1], date_fin__gte=nouvelle[0]).first()
            else:
                instance = Classe.objects.create(ecole=ecole, nom=classe["nom"], date_debut=nouvelle[0], date_fin=nouvelle[1], effectif_max=classe["effectif_max"])
                instance.niveaux.set([idniveau for idniveau in Get_liste_entiers(classe.get("niveaux")) if idniveau in niveaux_valides])
                classes_creees.append(instance)
                utils_historique.Ajouter(titre="Ajouter une classe", detail="%s, École=%s, Du %s au %s (%s)" % (
                    instance.nom, ecole.nom, utils_dates.ConvertDateToFR(nouvelle[0]), utils_dates.ConvertDateToFR(nouvelle[1]), LIBELLE_FONCTION),
                    utilisateur=request.user, objet="Classe", idobjet=instance.pk, classe="Classe")
            classes[str(classe.get("cle"))] = instance

        # Étapes de scolarité (les élèves déjà affectés entre-temps sont ignorés)
        deja = set(Get_scolarites_periode(set(eleves), nouvelle))
        a_creer = {idindividu: eleve for idindividu, eleve in eleves.items() if idindividu not in deja}
        pk_max = Scolarite.objects.aggregate(pk_max=Max("pk"))["pk_max"] or 0
        Scolarite.objects.bulk_create([Scolarite(individu_id=idindividu, date_debut=nouvelle[0], date_fin=nouvelle[1], ecole=ecole,
                                                 classe=classes.get(eleve["classe"]), niveau_id=eleve["niveau"]) for idindividu, eleve in a_creer.items()])
        scolarites = [scolarite for scolarite in Scolarite.objects.filter(pk__gt=pk_max, ecole=ecole, date_debut=nouvelle[0], date_fin=nouvelle[1]) if scolarite.individu_id in a_creer]

        actions = []
        for scolarite in scolarites:
            detail = "Date de début=%s, Date de fin=%s, Ecole=%s, Classe=%s, Niveau=%s (%s)" % (
                utils_dates.ConvertDateToFR(nouvelle[0]), utils_dates.ConvertDateToFR(nouvelle[1]), ecole.nom,
                classes[a_creer[scolarite.individu_id]["classe"]].nom if scolarite.classe_id else "", niveaux_valides.get(scolarite.niveau_id, ""), LIBELLE_FONCTION)
            actions.append({"titre": "Ajouter une étape de scolarité", "detail": detail, "utilisateur": request.user, "individu_id": scolarite.individu_id,
                            "objet": "Étape de scolarité", "idobjet": scolarite.pk, "classe": "Scolarite"})
        utils_historique.Ajouter_plusieurs(actions)

    # Mémorisation pour permettre l'annulation (seulement si quelque chose a été créé)
    if scolarites or classes_creees:
        request.session[CLE_SESSION] = {
            "ecole": ecole.pk,
            "scolarites": [scolarite.pk for scolarite in scolarites],
            "classes": [classe.pk for classe in classes_creees],
            "horodatage": datetime.datetime.now().isoformat(timespec="seconds"),
        }

    noms_classes = {cle: instance.nom for cle, instance in classes.items()}
    lignes = sorted([{
        "nom": Get_nom_complet(*individus_valides[scolarite.individu_id]),
        "classe": noms_classes.get(a_creer[scolarite.individu_id]["classe"], ""),
        "niveau": niveaux_valides.get(scolarite.niveau_id, ""),
        "origine": "Nouvel élève" if a_creer[scolarite.individu_id]["origine"] == "nouveau" else "Passage",
    } for scolarite in scolarites], key=lambda ligne: (Normaliser_texte(ligne["classe"]), Normaliser_texte(ligne["nom"])))

    premiere_classe = sorted(classes.values(), key=lambda classe: Normaliser_texte(classe.nom))
    return {
        "nbre": len(scolarites),
        "nbre_ignores": len(eleves) - len(scolarites),
        "classes_creees": [classe.nom for classe in classes_creees],
        "ecole": ecole.nom,
        "annee": Libelle_annee(*nouvelle),
        "url_classes": reverse("inscriptions_scolaires_liste", kwargs={"idclasse": premiere_classe[0].pk}) if premiere_classe else reverse("inscriptions_scolaires_liste"),
        "idclasse_editions": premiere_classe[0].pk if premiere_classe else None,
        "classes": [{"id": classe.pk, "nom": classe.nom} for classe in premiere_classe],
        "lignes": lignes,
    }


def Annuler(request=None):
    """ Supprime les étapes de scolarité et les classes créées par le dernier enregistrement """
    lot = request.session.get(CLE_SESSION)
    if not lot or not (lot.get("scolarites") or lot.get("classes")):
        raise Erreur("Aucune rentrée à annuler")
    with transaction.atomic():
        nbre_scolarites, _ = Scolarite.objects.filter(pk__in=lot.get("scolarites", []), ecole_id=lot.get("ecole")).delete()
        classes_conservees = set(Scolarite.objects.filter(classe_id__in=lot.get("classes", [])).values_list("classe_id", flat=True))
        classes_a_supprimer = [idclasse for idclasse in lot.get("classes", []) if idclasse not in classes_conservees]
        nbre_classes, _ = Classe.objects.filter(pk__in=classes_a_supprimer, ecole_id=lot.get("ecole")).delete()
        utils_historique.Ajouter(titre="Annuler une rentrée scolaire", detail="%d étapes de scolarité et %d classes supprimées (%s)" % (nbre_scolarites, len(classes_a_supprimer), LIBELLE_FONCTION),
                                 utilisateur=request.user, objet="Classe", classe="Classe")
    request.session.pop(CLE_SESSION, None)
    return {"nbre_scolarites": nbre_scolarites, "nbre_classes": len(classes_a_supprimer), "nbre_classes_conservees": len(classes_conservees)}
