# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Calendrier des ouvertures et des capacités d'une activité.

Les modifications en attente sont échangées avec la page sous la forme de deux dictionnaires :
    ouvertures      {"ouverture_2027-02-17_IDgroupe_IDunite": True/False}
    remplissages    {"remplissage_2027-02-17_IDgroupe_IDunite_remplissage": nombre de places ou None}
L'ID de groupe 0 correspond à la capacité totale (tous groupes confondus). """

import datetime, re
from django.db import transaction
from django.db.models import Q, Count, Max
from django.db.models.functions import ExtractYear, ExtractMonth
from core.models import Activite, Groupe, Unite, UniteRemplissage, Ouverture, Remplissage, Consommation, Evenement, Vacance, Ferie
from core.utils import utils_dates

# Etats des consommations comptabilisés dans les places prises (idem suivi des consommations)
ETATS_PLACES_PRISES = ("reservation", "present", "apayer")

# Nombre maximal de jours traités par une saisie par lot
NBRE_JOURS_MAX = 1100

REGEX_CLE = re.compile(r"^(ouverture|remplissage)_(\d{4}-\d{2}-\d{2})_(\d+)_(\d+)$")


def Get_activite(request=None, idactivite=None):
    """ Renvoie l'activité uniquement si elle est accessible à l'utilisateur """
    try:
        return Activite.objects.filter(pk=int(idactivite), structure__in=request.user.structures.all()).first()
    except (TypeError, ValueError):
        return None


def Formate_date(date=None):
    return "%s %d %s %d" % (utils_dates.LISTE_JOURS[date.weekday()], date.day, utils_dates.LISTE_MOIS[date.month - 1], date.year)


def Cle_ouverture(date, idgroupe, idunite):
    return "ouverture_%s_%d_%d" % (date, idgroupe, idunite)


def Cle_remplissage(date, idgroupe, idunite_remplissage):
    return "remplissage_%s_%d_%d" % (date, idgroupe or 0, idunite_remplissage)


def Convertit_places(valeur=None):
    """ Une capacité vide ou nulle signifie que le nombre de places n'est pas limité """
    try:
        return max(int(valeur), 0) or None
    except (TypeError, ValueError):
        return None


def Get_etat_places(prises=0, places=None, seuil=0):
    """ Même règle que la grille des consommations : le seuil d'alerte est celui de l'unité de remplissage """
    if not places:
        return None
    restantes = places - prises
    if restantes <= 0:
        return "complet"
    return "presque" if restantes <= (seuil or 0) else "disponible"


class Structure_activite():
    """ Groupes, unités de consommation et unités de remplissage de l'activité """
    def __init__(self, activite=None):
        self.activite = activite
        self.groupes = list(Groupe.objects.filter(activite=activite).order_by("ordre"))
        self.unites = list(Unite.objects.filter(activite=activite).order_by("ordre"))
        self.unites_remplissage = list(UniteRemplissage.objects.prefetch_related("unites").filter(activite=activite).order_by("ordre"))
        self.dict_groupes = {groupe.pk: groupe for groupe in self.groupes}
        self.dict_unites = {unite.pk: unite for unite in self.unites}
        self.dict_unites_remplissage = {unite.pk: unite for unite in self.unites_remplissage}
        # Unités de conso associées à chaque unité de remplissage
        self.unites_associees = {ur.pk: [unite.pk for unite in ur.unites.all()] for ur in self.unites_remplissage}

    def Get_dict(self):
        """ Données transmises à la page de modification """
        return {
            "groupes": [{"pk": groupe.pk, "nom": groupe.nom} for groupe in self.groupes],
            "unites": [{"pk": unite.pk, "nom": unite.nom, "abrege": unite.abrege} for unite in self.unites],
            "unites_remplissage": [{"pk": ur.pk, "nom": ur.nom, "abrege": ur.abrege, "seuil": ur.seuil_alerte or 0, "unites": self.unites_associees[ur.pk]} for ur in self.unites_remplissage],
            # Capacités définies au moins une fois dans l'année scolaire : sert à repérer les capacités oubliées
            "limites": ["%d_%d_%d" % limite for limite in Get_limites(Q(activite=self.activite))],
        }


def Get_limites(condition=None):
    """ Renvoie les capacités définies au moins une fois par année scolaire : {(année scolaire, idgroupe ou 0 pour le total, idunite_remplissage)} """
    qs = Remplissage.objects.filter(condition, places__gt=0).order_by().annotate(annee=ExtractYear("date"), mois=ExtractMonth("date"))
    return {(annee if mois >= 9 else annee - 1, idgroupe or 0, idunite) for annee, mois, idgroupe, idunite in
            qs.values_list("annee", "mois", "groupe_id", "unite_remplissage_id").distinct()}


def Get_places_prises(condition=None, structure=None):
    """ Renvoie un dict {(date, idgroupe ou 0 pour le total, idunite_remplissage): nombre de places prises} """
    remplissages_unites = {}
    for idunite_remplissage, unites in structure.unites_associees.items():
        for idunite in unites:
            remplissages_unites.setdefault(idunite, []).append(idunite_remplissage)
    resultats = {}
    for p in Consommation.objects.filter(condition, etat__in=ETATS_PLACES_PRISES).order_by().values("date", "groupe", "unite", "quantite").annotate(nbre=Count("pk")):
        quantite = p["nbre"] * (p["quantite"] or 1)
        for idunite_remplissage in remplissages_unites.get(p["unite"], []):
            for idgroupe in (p["groupe"] or 0, 0) if p["groupe"] else (0,):
                key = (p["date"], idgroupe, idunite_remplissage)
                resultats[key] = resultats.get(key, 0) + quantite
    return resultats


def Get_utilisations(condition=None):
    """ Nombre de consommations et d'événements de chaque ouverture : une ouverture utilisée ne peut pas être fermée """
    dict_conso = {Cle_ouverture(c["date"], c["groupe"], c["unite"]): c["nbre"] for c in
                  Consommation.objects.filter(condition, groupe__isnull=False, unite__isnull=False).order_by().values("date", "groupe", "unite").annotate(nbre=Count("pk"))}
    dict_evenements = {Cle_ouverture(e["date"], e["groupe"], e["unite"]): e["nbre"] for e in
                       Evenement.objects.filter(condition).order_by().values("date", "groupe", "unite").annotate(nbre=Count("pk"))}
    return dict_conso, dict_evenements


def Nettoie_modifications(modifications=None, categorie="ouverture", structure=None):
    """ Ne conserve que les modifications valides portant sur l'activité. Renvoie {(date, idgroupe, idunite): valeur} """
    resultats = {}
    for key, valeur in (modifications or {}).items():
        correspondance = REGEX_CLE.match(key)
        if not correspondance or correspondance.group(1) != categorie:
            continue
        try:
            date = datetime.date.fromisoformat(correspondance.group(2))
        except ValueError:
            continue
        idgroupe, idunite = int(correspondance.group(3)), int(correspondance.group(4))
        if categorie == "ouverture":
            if idgroupe in structure.dict_groupes and idunite in structure.dict_unites:
                resultats[(date, idgroupe, idunite)] = valeur is True
        elif (idgroupe == 0 or idgroupe in structure.dict_groupes) and idunite in structure.dict_unites_remplissage:
            resultats[(date, idgroupe, idunite)] = Convertit_places(valeur)
    return resultats


def Get_mois(activite=None, annee=None, mois=None):
    """ Données d'un mois pour la page de modification """
    structure = Structure_activite(activite)
    date_min = datetime.date(annee, mois, 1)
    date_max = (date_min + datetime.timedelta(days=32)).replace(day=1) - datetime.timedelta(days=1)
    condition = Q(activite=activite, date__range=(date_min, date_max))
    vacances = list(Vacance.objects.filter(date_fin__gte=date_min, date_debut__lte=date_max))
    feries = list(Ferie.objects.filter(mois=mois).filter(Q(annee=0) | Q(annee=annee)))

    jours = []
    for numero in range((date_max - date_min).days + 1):
        date = date_min + datetime.timedelta(days=numero)
        vacance, ferie = utils_dates.EstEnVacances(date, vacances), utils_dates.EstFerie(date, feries)
        jours.append({"date": str(date), "jour": date.weekday(), "label": Formate_date(date), "semaine": date.isocalendar()[1],
                      "vacance": vacance.nom if vacance else None, "ferie": ferie.nom if ferie else None})

    dict_conso, dict_evenements = Get_utilisations(condition)
    return {
        "jours": jours,
        "ouvertures": [Cle_ouverture(*o) for o in Ouverture.objects.filter(condition).values_list("date", "groupe_id", "unite_id").distinct()],
        "remplissages": {Cle_remplissage(*r[:3]): r[3] for r in Remplissage.objects.filter(condition, places__gt=0).values_list("date", "groupe_id", "unite_remplissage_id", "places")},
        "consommations": dict_conso,
        "evenements": dict_evenements,
        "prises": {Cle_remplissage(*key): nbre for key, nbre in Get_places_prises(condition, structure).items()},
    }


def Selectionne_dates(parametres={}):
    """ Renvoie les dates concernées par une saisie par lot et les jours fériés ignorés """
    # Dates cochées dans la grille
    if parametres.get("dates"):
        return sorted(set(parametres["dates"])), []

    date_debut, date_fin = parametres["date_debut"], parametres["date_fin"]
    vacances = list(Vacance.objects.filter(date_fin__gte=date_debut, date_debut__lte=date_fin))
    feries = list(Ferie.objects.all())
    frequence = int(parametres.get("frequence_type") or 1)
    lundi_debut = date_debut - datetime.timedelta(days=date_debut.weekday())
    dates, feries_ignores = [], []
    for numero in range((date_fin - date_debut).days + 1):
        date = date_debut + datetime.timedelta(days=numero)

        # Jours de la semaine selon la période (scolaire ou vacances)
        jours = parametres["jours_vacances"] if utils_dates.EstEnVacances(date, vacances) else parametres["jours_scolaires"]
        if str(date.weekday()) not in jours:
            continue

        # Une semaine sur 2, 3 ou 4 : la première semaine de la période est toujours incluse
        if frequence in (2, 3, 4) and ((date - lundi_debut).days // 7) % frequence != 0:
            continue

        # Semaines paires (5) ou impaires (6)
        if frequence in (5, 6) and (date.isocalendar()[1] % 2 == 0) != (frequence == 5):
            continue

        # Jours fériés
        if not parametres.get("inclure_feries") and utils_dates.EstFerie(date, feries):
            feries_ignores.append(date)
            continue

        dates.append(date)
    return dates, feries_ignores


def Calcule_lot(activite=None, parametres={}, ouvertures_modifications=None, remplissages_modifications=None):
    """ Calcule les modifications d'une saisie par lot, sans rien enregistrer.
    Les modifications en attente dans la page sont prises en compte. """
    structure = Structure_activite(activite)
    action = parametres["action_type"]
    dates, feries_ignores = Selectionne_dates(parametres)

    # Date à recopier pour chaque date
    modeles = {}
    if action == "COPIER_DATE":
        modeles = {date: parametres["date_modele"] for date in dates}
    if action == "COPIER_SEMAINE":
        lundi = parametres["date_modele"] - datetime.timedelta(days=parametres["date_modele"].weekday())
        modeles = {date: lundi + datetime.timedelta(days=date.weekday()) for date in dates}

    # Importation de l'état actuel du calendrier
    condition = Q(activite=activite)
    if dates:
        condition &= Q(date__range=(dates[0], dates[-1])) | Q(date__in=set(modeles.values()))
    else:
        condition &= Q(pk__in=[])
    ouvertes = set(Ouverture.objects.filter(condition).values_list("date", "groupe_id", "unite_id"))
    places = {(date, idgroupe or 0, idunite): nbre for date, idgroupe, idunite, nbre in
              Remplissage.objects.filter(condition, places__gt=0).values_list("date", "groupe_id", "unite_remplissage_id", "places")}
    dict_conso, dict_evenements = Get_utilisations(condition) if dates else ({}, {})

    # Application des modifications en attente
    for key, valeur in Nettoie_modifications(ouvertures_modifications, "ouverture", structure).items():
        ouvertes.add(key) if valeur else ouvertes.discard(key)
    for key, valeur in Nettoie_modifications(remplissages_modifications, "remplissage", structure).items():
        places[key] = valeur

    capacites = parametres.get("capacites", {})

    nouvelles_ouvertures, nouveaux_remplissages, bloquees = {}, {}, {}

    def Set_ouverture(date, idgroupe, idunite, etat):
        if ((date, idgroupe, idunite) in ouvertes) == etat:
            return
        key = Cle_ouverture(date, idgroupe, idunite)
        if not etat and (dict_conso.get(key) or dict_evenements.get(key)):
            # Une unité utilisée n'est jamais fermée
            bloquees.setdefault(date, []).append("%s (%s)" % (structure.dict_unites[idunite].abrege, structure.dict_groupes[idgroupe].nom))
            return
        nouvelles_ouvertures[key] = etat

    def Set_places(date, idgroupe, idunite_remplissage, valeur):
        if (places.get((date, idgroupe, idunite_remplissage)) or None) != valeur:
            nouveaux_remplissages[Cle_remplissage(date, idgroupe, idunite_remplissage)] = valeur

    for date in dates:

        # Ouverture ou fermeture d'unités
        if action in ("OUVRIR", "FERMER"):
            for idgroupe, idunite in parametres.get("cases", []):
                Set_ouverture(date, idgroupe, idunite, action == "OUVRIR")

        # Capacités
        if action in ("OUVRIR", "CAPACITES"):
            for (idgroupe, idunite_remplissage), valeur in capacites.items():
                if valeur is None and not (action == "CAPACITES" and parametres.get("vider_capacites")):
                    continue
                if action == "CAPACITES" and parametres.get("dates_ouvertes"):
                    if not any((date, g, u) in ouvertes for g in ([idgroupe] if idgroupe else structure.dict_groupes) for u in structure.unites_associees[idunite_remplissage]):
                        continue
                Set_places(date, idgroupe, idunite_remplissage, valeur)

        # Recopie ou réinitialisation
        if action in ("COPIER_DATE", "COPIER_SEMAINE", "REINIT"):
            modele = modeles.get(date)
            for idgroupe in structure.dict_groupes:
                for idunite in structure.dict_unites:
                    Set_ouverture(date, idgroupe, idunite, bool(modele) and (modele, idgroupe, idunite) in ouvertes)
            for idgroupe in [0] + list(structure.dict_groupes):
                for idunite_remplissage in structure.dict_unites_remplissage:
                    Set_places(date, idgroupe, idunite_remplissage, (places.get((modele, idgroupe, idunite_remplissage)) or None) if modele else None)

    # Vacances et jours fériés des mois concernés (pour le calendrier de l'aperçu)
    jours_vacances, jours_feries = [], []
    if dates:
        debut = dates[0].replace(day=1)
        fin = (dates[-1].replace(day=1) + datetime.timedelta(days=32)).replace(day=1)
        vacances = list(Vacance.objects.filter(date_fin__gte=debut, date_debut__lt=fin))
        feries = list(Ferie.objects.all())
        for numero in range((fin - debut).days):
            date = debut + datetime.timedelta(days=numero)
            if utils_dates.EstEnVacances(date, vacances): jours_vacances.append(date)
            if utils_dates.EstFerie(date, feries): jours_feries.append(date)

    dates_modifiees = {key.split("_")[1] for key in list(nouvelles_ouvertures) + list(nouveaux_remplissages)}
    return {
        "ouvertures": nouvelles_ouvertures,
        "remplissages": nouveaux_remplissages,
        "dates": [str(date) for date in dates],
        "dates_modifiees": sorted(dates_modifiees),
        "nbre_vacances": len(set(dates) & set(jours_vacances)),
        "jours_vacances": [str(date) for date in jours_vacances],
        "jours_feries": [str(date) for date in jours_feries],
        "feries_ignores": [date.strftime("%d/%m/%Y") for date in feries_ignores],
        "nbre_hors_validite": len([date for date in dates if not Est_valide(activite, date)]),
        "bloquees": [{"date": date.strftime("%d/%m/%Y"), "cases": ", ".join(cases)} for date, cases in sorted(bloquees.items())],
    }


def Est_valide(activite=None, date=None):
    """ Vérifie que la date est comprise dans la période de validité de l'activité """
    return not ((activite.date_debut and date < activite.date_debut) or (activite.date_fin and date > activite.date_fin))


@transaction.atomic
def Enregistre(activite=None, ouvertures_modifications=None, remplissages_modifications=None):
    """ Enregistre les modifications. Renvoie la liste des fermetures refusées (unité utilisée entre-temps). """
    structure = Structure_activite(activite)
    ouvertures = Nettoie_modifications(ouvertures_modifications, "ouverture", structure)
    remplissages = Nettoie_modifications(remplissages_modifications, "remplissage", structure)
    dates = [key[0] for key in list(ouvertures) + list(remplissages)]
    if not dates:
        return []
    condition = Q(activite=activite, date__range=(min(dates), max(dates)))

    # Ouvertures : les éventuels doublons sont supprimés au passage
    dict_conso, dict_evenements = Get_utilisations(condition)
    existantes, suppressions, refus = {}, [], []
    for pk, date, idgroupe, idunite in Ouverture.objects.filter(condition).order_by("pk").values_list("pk", "date", "groupe_id", "unite_id"):
        key = (date, idgroupe, idunite)
        if key in existantes:
            suppressions.append(pk)
        existantes.setdefault(key, []).append(pk)
    for key, etat in ouvertures.items():
        if not etat and key in existantes:
            cle = Cle_ouverture(*key)
            if dict_conso.get(cle) or dict_evenements.get(cle):
                refus.append("%s : %s (%s)" % (Formate_date(key[0]), structure.dict_unites[key[2]].nom, structure.dict_groupes[key[1]].nom))
            else:
                suppressions.extend(existantes[key])
    if suppressions:
        qs = Ouverture.objects.filter(pk__in=set(suppressions))
        qs._raw_delete(qs.db)
    Ouverture.objects.bulk_create([Ouverture(activite=activite, date=date, groupe_id=idgroupe, unite_id=idunite)
                                   for (date, idgroupe, idunite), etat in ouvertures.items() if etat and (date, idgroupe, idunite) not in existantes])

    # Capacités
    existants, suppressions, modifications = {}, [], []
    for remplissage in Remplissage.objects.filter(condition).order_by("pk"):
        existants.setdefault((remplissage.date, remplissage.groupe_id or 0, remplissage.unite_remplissage_id), []).append(remplissage)
    ajouts = []
    for key, valeur in remplissages.items():
        if not valeur:
            suppressions.extend([remplissage.pk for remplissage in existants.get(key, [])])
        elif key in existants:
            for remplissage in existants[key]:
                if remplissage.places != valeur:
                    remplissage.places = valeur
                    modifications.append(remplissage)
        else:
            ajouts.append(Remplissage(activite=activite, date=key[0], groupe_id=key[1] or None, unite_remplissage_id=key[2], places=valeur))
    if suppressions:
        qs = Remplissage.objects.filter(pk__in=suppressions)
        qs._raw_delete(qs.db)
    Remplissage.objects.bulk_create(ajouts)
    if modifications:
        Remplissage.objects.bulk_update(modifications, ["places"], batch_size=500)

    return refus


# ------------------------------------ Consultation ------------------------------------

def Get_annee_scolaire(date=None):
    return date.year if date.month >= 9 else date.year - 1


def Get_annees_defaut(activite=None):
    """ Année affichée à l'ouverture de la page, pour chaque type d'année.
    L'année en cours si elle comporte des ouvertures, sinon la plus proche (à venir, puis passée). """
    dates = list(Ouverture.objects.filter(activite=activite).order_by().values_list("date", flat=True).distinct())
    resultats = {}
    for type_annee, get_annee in (("scolaire", Get_annee_scolaire), ("civile", lambda date: date.year)):
        annees = sorted({get_annee(date) for date in dates})
        actuelle = get_annee(datetime.date.today())
        resultats[type_annee] = next((annee for annee in annees if annee >= actuelle), annees[-1] if annees else actuelle)
    return resultats


def Get_dates_periode(code=""):
    """ Convertit un code de période ('scolaire-2026' ou 'civile-2026') en dates """
    correspondance = re.match(r"^(scolaire|civile)-(\d{4})$", code or "")
    if not correspondance or not 1900 < int(correspondance.group(2)) < 3000:
        raise ValueError("Période non valide")
    annee = int(correspondance.group(2))
    if correspondance.group(1) == "scolaire":
        return datetime.date(annee, 9, 1), datetime.date(annee + 1, 8, 31)
    return datetime.date(annee, 1, 1), datetime.date(annee, 12, 31)


class Consultation():
    """ Etat des ouvertures et du remplissage d'une activité sur une période """
    def __init__(self, activite=None, date_min=None, date_max=None, idgroupe=None, idunite=None):
        self.activite, self.date_min, self.date_max = activite, date_min, date_max
        self.structure = Structure_activite(activite)
        self.idgroupe = idgroupe if idgroupe in self.structure.dict_groupes else None
        self.idunite = idunite if idunite in self.structure.dict_unites else None
        self.condition = Q(activite=activite, date__range=(date_min, date_max))

        # Ouvertures : {date: {idgroupe: {idunite, ...}}}
        self.ouvertures = {}
        for date, groupe, unite in Ouverture.objects.filter(self.condition).values_list("date", "groupe_id", "unite_id"):
            if self.idgroupe in (None, groupe) and self.idunite in (None, unite):
                self.ouvertures.setdefault(date, {}).setdefault(groupe, set()).add(unite)

        self.places = {(date, groupe or 0, unite): places for date, groupe, unite, places in
                       Remplissage.objects.filter(self.condition, places__gt=0).values_list("date", "groupe_id", "unite_remplissage_id", "places")}
        self.prises = Get_places_prises(self.condition, self.structure)
        self.vacances = list(Vacance.objects.filter(date_fin__gte=date_min, date_debut__lte=date_max))
        self.feries = list(Ferie.objects.all())
        # Capacités définies dans les années scolaires de la période
        annees_scolaires = (datetime.date(Get_annee_scolaire(date_min), 9, 1), datetime.date(Get_annee_scolaire(date_max) + 1, 8, 31))
        self.limites = Get_limites(Q(activite=activite, date__range=annees_scolaires))
        self.remplissages_unites = {}
        for idunite_remplissage, unites in self.structure.unites_associees.items():
            for unite in unites:
                self.remplissages_unites.setdefault(unite, []).append(idunite_remplissage)

    def Est_illimite(self, date=None, idgroupe=None, idunite=None):
        """ Même règle que la grille des consommations : une unité est limitée dès qu'une capacité
        est définie pour le groupe ou pour le total sur l'une de ses unités de remplissage """
        return not any(self.places.get((date, g, ur)) for ur in self.remplissages_unites.get(idunite, []) for g in (idgroupe, 0))

    def Get_capacites(self, date=None):
        """ Places prises et capacité de chaque groupe ouvert (0 = total) pour chaque unité de remplissage """
        resultats = []
        groupes_ouverts = self.ouvertures.get(date, {})
        annee_scolaire = Get_annee_scolaire(date)
        illimitees = {groupe: {unite for unite in unites if self.Est_illimite(date, groupe, unite)} for groupe, unites in groupes_ouverts.items()}
        for ur in self.structure.unites_remplissage:
            associees = set(self.structure.unites_associees[ur.pk])
            limite_total = (annee_scolaire, 0, ur.pk) in self.limites
            groupes = [groupe.pk for groupe in self.structure.groupes if groupes_ouverts.get(groupe.pk, set()) & associees]
            if groupes and not self.idgroupe:
                groupes.append(0)
            for idgroupe in groupes:
                key = (date, idgroupe, ur.pk)
                places, prises = self.places.get(key), self.prises.get(key, 0)
                # Capacité manquante : places réellement illimitées alors que cette capacité est définie à d'autres dates de l'année scolaire
                illimite = any(unites & associees for groupe, unites in illimitees.items() if idgroupe in (0, groupe))
                habituelle = (annee_scolaire, idgroupe, ur.pk) in self.limites or (idgroupe and limite_total)
                resultats.append({"groupe": idgroupe, "unite": ur.pk, "places": places, "prises": prises,
                                  "etat": Get_etat_places(prises, places, ur.seuil_alerte),
                                  "illimite": illimite, "oubli": bool(illimite and habituelle)})
        return resultats

    def Get_calendrier(self):
        jours, stats, anomalies = {}, {"ouverts": 0, "vacances": 0, "complets": 0}, {}
        for numero in range((self.date_max - self.date_min).days + 1):
            date = self.date_min + datetime.timedelta(days=numero)
            vacance, ferie = utils_dates.EstEnVacances(date, self.vacances), utils_dates.EstFerie(date, self.feries)
            jour = {}
            if vacance: jour["vacance"] = vacance.nom
            if ferie: jour["ferie"] = ferie.nom
            if date in self.ouvertures:
                capacites = self.Get_capacites(date)
                etats = [c["etat"] for c in capacites]
                if any(c["oubli"] for c in capacites): jour["etat"] = "sans_capacite"
                elif "complet" in etats: jour["etat"] = "complet"
                elif "presque" in etats: jour["etat"] = "presque"
                else: jour["etat"] = "ouvert"

                stats["ouverts"] += 1
                stats["vacances"] += 1 if vacance else 0
                stats["complets"] += 1 if "complet" in etats else 0

                for c in capacites:
                    if c["oubli"]: anomalies.setdefault("oubli", set()).add(date)
                    if c["places"] and c["prises"] > c["places"]: anomalies.setdefault("depassement", set()).add(date)
                if ferie: anomalies.setdefault("ferie", set()).add(date)
                if not Est_valide(self.activite, date): anomalies.setdefault("validite", set()).add(date)
            if jour:
                jours[str(date)] = jour
        return {"date_min": str(self.date_min), "date_max": str(self.date_max), "jours": jours, "stats": stats, "alertes": self.Get_alertes(anomalies)}

    def Get_alertes(self, anomalies={}):
        """ Points à vérifier """
        # Evénements placés sur une unité fermée
        conditions = {"groupe_id": self.idgroupe} if self.idgroupe else {}
        if self.idunite: conditions["unite_id"] = self.idunite
        for date, groupe, unite in Evenement.objects.filter(self.condition, **conditions).order_by().values_list("date", "groupe_id", "unite_id").distinct():
            if unite not in self.ouvertures.get(date, {}).get(groupe, set()):
                anomalies.setdefault("evenement", set()).add(date)

        textes = [
            ("oubli", "ouverte sans aucune capacité pour au moins un groupe, alors qu'une capacité est définie à d'autres dates", "ouvertes sans aucune capacité pour au moins un groupe, alors qu'une capacité est définie à d'autres dates"),
            ("depassement", "en dépassement de capacité", "en dépassement de capacité"),
            ("evenement", "comportant un événement sur une unité fermée", "comportant un événement sur une unité fermée"),
            ("ferie", "ouverte un jour férié", "ouvertes un jour férié"),
            ("validite", "ouverte en dehors de la période de validité de l'activité", "ouvertes en dehors de la période de validité de l'activité"),
        ]
        alertes = []
        for code, singulier, pluriel in textes:
            dates = sorted(anomalies.get(code, []))
            if dates:
                alertes.append({"code": code, "texte": "%d date%s %s." % (len(dates), "s" if len(dates) > 1 else "", pluriel if len(dates) > 1 else singulier), "dates": [str(date) for date in dates]})

        # Fin du calendrier non renseignée
        date_fin, derniere = self.activite.date_fin, Ouverture.objects.filter(activite=self.activite).aggregate(maxi=Max("date"))["maxi"]
        if derniere and date_fin and date_fin.year < 2999 and date_fin >= datetime.date.today() and (date_fin - derniere).days > 31:
            debut = derniere + datetime.timedelta(days=1)
            alertes.append({"code": "fin", "texte": "Aucune ouverture entre le %s et la fin de validité de l'activité (%s)." % (debut.strftime("%d/%m/%Y"), date_fin.strftime("%d/%m/%Y")), "debut": str(debut), "fin": str(date_fin)})
        return alertes

    def Get_detail(self, date=None):
        """ Détail d'une date """
        vacance, ferie = utils_dates.EstEnVacances(date, self.vacances), utils_dates.EstFerie(date, self.feries)
        dict_capacites = {(c["groupe"], c["unite"]): c for c in self.Get_capacites(date)}
        lignes = []
        for groupe in self.structure.groupes:
            unites = self.ouvertures.get(date, {}).get(groupe.pk, set())
            if unites:
                lignes.append({"nom": groupe.nom, "unites": [unite.abrege for unite in self.structure.unites if unite.pk in unites],
                               "capacites": [dict_capacites.get((groupe.pk, ur.pk)) for ur in self.structure.unites_remplissage]})
        if lignes and any(idgroupe == 0 and c["places"] for (idgroupe, idunite), c in dict_capacites.items()):
            lignes.append({"nom": "Total", "total": True, "unites": [], "capacites": [dict_capacites.get((0, ur.pk)) for ur in self.structure.unites_remplissage]})
        return {
            "date": str(date), "label": Formate_date(date), "lignes": lignes,
            "infos": ([ferie.nom + " (férié)"] if ferie else []) + (["Vacances : %s" % vacance.nom] if vacance else []),
            "unites_remplissage": [ur.nom for ur in self.structure.unites_remplissage],
            "evenements": list(Evenement.objects.filter(activite=self.activite, date=date).order_by("heure_debut", "nom").values_list("nom", flat=True).distinct()),
        }
