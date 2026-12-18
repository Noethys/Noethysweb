# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import datetime, json, os, uuid
from django.conf import settings
from django.db.models import F, Q, Sum, Count
from core.models import Location, Produit, Vacance, Ferie, Parametre, IndisponibiliteProduit
from locations.utils import utils_locations
from core.utils import utils_parametres, utils_fichiers

PERMISSION = "core.planning_locations"
CATEGORIE_PARAMETRES = "planning_locations"
VUES = [("jour", "Jour"), ("semaine", "Semaine"), ("mois", "Mois"), ("annee", "Année")]
PRESENTATIONS = [("produits", "Par produit"), ("calendrier", "Calendrier"), ("liste", "Liste")]
COULEURS = [("produit", "Produit"), ("famille", "Famille"), ("categorie", "Catégorie")]

PARAMETRES_DEFAUT = {
    "vue": "semaine",
    "presentation": "produits",
    "heure_min": 7,
    "heure_max": 24,
    "couleur": "produit",
    "observations": True,
    "stock": True,
    "scolaire": False,
}


def Get_parametres(utilisateur=None):
    """ Paramètres d'affichage de l'utilisateur. L'ancien planning utilisait le paramètre 'parametres' : ses réglages utiles sont repris la première fois. """
    defaut = dict(PARAMETRES_DEFAUT)
    anciens = Parametre.objects.filter(nom="parametres", categorie=CATEGORIE_PARAMETRES, utilisateur=utilisateur).first()
    if anciens:
        try:
            anciens = json.loads(anciens.parametre)
            correspondances = {"resourceTimelineWeek": ("semaine", "produits"), "dayGridMonth": ("mois", "calendrier"), "multiMonthYear": ("annee", "calendrier"),
                               "timeGridWeek": ("semaine", "calendrier"), "listWeek": ("semaine", "liste")}
            defaut["vue"], defaut["presentation"] = correspondances.get(anciens.get("vue_favorite"), (defaut["vue"], defaut["presentation"]))
            defaut["observations"] = bool(anciens.get("barre_label_observations", True))
            if (anciens.get("heure_min"), anciens.get("heure_max")) != ("00:00:00", "24:00:00"):
                defaut["heure_min"], defaut["heure_max"] = int(anciens["heure_min"][:2]), int(anciens["heure_max"][:2])
        except (KeyError, TypeError, ValueError, AttributeError):
            pass
    parametres = utils_parametres.Get(nom="affichage", categorie=CATEGORIE_PARAMETRES, utilisateur=utilisateur, valeur=defaut)
    return {**defaut, **{cle: valeur for cle, valeur in (parametres or {}).items() if cle in defaut}}


def Set_parametres(utilisateur=None, valeurs={}):
    parametres = Get_parametres(utilisateur)
    parametres.update({cle: valeur for cle, valeur in valeurs.items() if cle in PARAMETRES_DEFAUT})
    utils_parametres.Set(nom="affichage", categorie=CATEGORIE_PARAMETRES, utilisateur=utilisateur, valeur=parametres)
    return parametres


def Condition_periode(debut=None, fin=None):
    """ Locations présentes sur la période [debut, fin[ """
    return Q(date_debut__lt=fin) & (Q(date_fin__isnull=True) | Q(date_fin__gt=debut) | Q(date_debut__gte=debut))


def Formate_indisponibilites(debut=None, fin=None):
    """ Une ligne par produit indisponible """
    lignes = []
    for indisponibilite in IndisponibiliteProduit.objects.prefetch_related("produits").filter(Condition_periode(debut, fin)).order_by("date_debut"):
        for produit in indisponibilite.produits.all():
            lignes.append({"id": "i%d-%d" % (indisponibilite.pk, produit.pk), "ind": indisponibilite.pk, "p": produit.pk, "idf": 0, "f": indisponibilite.motif, "d": indisponibilite.date_debut.strftime("%Y-%m-%dT%H:%M"),
                           "e": indisponibilite.date_fin.strftime("%Y-%m-%dT%H:%M") if indisponibilite.date_fin else None, "q": utils_locations.Quantite_indisponible(indisponibilite, produit), "o": indisponibilite.observations or "",
                           "s": False, "fact": False, "m": None, "et": "INDISPONIBLE", "bl": True})
    return lignes


def Formate_options():
    """ Options à confirmer, en cours ou expirées. Elles y restent jusqu'à leur confirmation ou leur annulation. Les plus urgentes sont en premier. """
    options = Location.objects.select_related("famille", "produit").filter(etat="OPTION").order_by(F("option_limite").asc(nulls_last=True), "date_debut")
    return [{"id": option.pk, "p": option.produit_id, "f": str(option.famille), "nom": option.produit.nom, "d": option.date_debut.strftime("%Y-%m-%dT%H:%M"), "lim": str(option.option_limite) if option.option_limite else None, "exp": option.Est_expiree()} for option in options]


def Get_locations(debut=None, fin=None, produits_masques=[], idfamille=None, etats=None):
    conditions = Condition_periode(debut, fin)
    if idfamille:
        conditions &= Q(famille_id=idfamille)
    if etats is not None:
        conditions &= Q(etat__in=etats)
    return Location.objects.select_related("famille", "produit", "produit__categorie").filter(conditions).exclude(produit_id__in=produits_masques) \
        .annotate(montant_prestations=Sum("prestation__montant"), nbre_facturees=Count("prestation", filter=Q(prestation__facture__isnull=False))).order_by("date_debut", "pk")


def Formate_location(location=None):
    return {
        "id": location.pk, "p": location.produit_id, "idf": location.famille_id, "f": str(location.famille),
        "d": location.date_debut.strftime("%Y-%m-%dT%H:%M"), "e": location.date_fin.strftime("%Y-%m-%dT%H:%M") if location.date_fin else None,
        "q": location.quantite or 1, "o": location.observations or "", "s": bool(location.serie),
        "et": location.etat, "lim": str(location.option_limite) if location.option_limite else None, "exp": location.Est_expiree(), "bl": location.Est_bloquante(), "motif": location.motif_annulation or "",
        "fact": bool(location.nbre_facturees), "m": float(location.montant_prestations) if location.montant_prestations is not None else None,
    }


def Get_donnees_page():
    """ Données fixes de la page : produits, vacances et jours fériés """
    produits = Produit.objects.select_related("categorie").order_by("categorie__nom", "nom")
    return {
        "produits": [{"id": produit.pk, "nom": produit.nom, "idcat": produit.categorie_id, "cat": produit.categorie.nom, "q": produit.quantite, "c": produit.couleur} for produit in produits],
        "vacances": [[vacance.nom, str(vacance.date_debut), str(vacance.date_fin)] for vacance in Vacance.objects.order_by("date_debut")],
        "feries": [[ferie.nom, ferie.jour, ferie.mois, ferie.annee if ferie.type == "variable" else 0] for ferie in Ferie.objects.all()],
    }


def Exporter_excel(debut=None, fin=None, titre="", locations=[]):
    """ Liste des locations de la période au format Excel. Renvoie l'URL du fichier. """
    import xlsxwriter
    utils_fichiers.GetTempRep()
    rep_base = os.path.join("temp", str(uuid.uuid4()))
    os.makedirs(os.path.join(settings.MEDIA_ROOT, rep_base))
    nom_fichier = "Planning_locations_%s_%s.xlsx" % (debut.strftime("%Y%m%d"), (fin - datetime.timedelta(days=1)).strftime("%Y%m%d"))
    # Les textes commençant par = ne doivent pas être interprétés comme des formules
    classeur = xlsxwriter.Workbook(os.path.join(settings.MEDIA_ROOT, rep_base, nom_fichier), {"strings_to_formulas": False, "strings_to_urls": False})
    format_titre = classeur.add_format({"bold": True, "font_size": 14})
    format_entete = classeur.add_format({"bold": True, "bg_color": "#EEF1F5", "border": 1, "valign": "vcenter"})
    format_date = classeur.add_format({"num_format": "dd/mm/yyyy hh:mm", "align": "left"})
    format_montant = classeur.add_format({"num_format": "#,##0.00"})
    feuille = classeur.add_worksheet("Locations")
    feuille.write(0, 0, "Planning des locations : %s" % titre, format_titre)
    colonnes = [("Début", 17), ("Fin", 17), ("Catégorie", 24), ("Produit", 28), ("Quantité", 9), ("Famille", 34), ("Observations", 40), ("Montant", 11), ("Facturée", 9), ("État", 18), ("Motif d'annulation", 30)]
    for index, (label, largeur) in enumerate(colonnes):
        feuille.write(2, index, label, format_entete)
        feuille.set_column(index, index, largeur)
    ligne = 3
    for location in locations:
        feuille.write_datetime(ligne, 0, location.date_debut, format_date)
        if location.date_fin:
            feuille.write_datetime(ligne, 1, location.date_fin, format_date)
        else:
            feuille.write(ligne, 1, "Sans fin")
        feuille.write(ligne, 2, location.produit.categorie.nom)
        feuille.write(ligne, 3, location.produit.nom)
        feuille.write(ligne, 4, location.quantite or 1)
        feuille.write(ligne, 5, str(location.famille))
        feuille.write(ligne, 6, location.observations or "")
        if location.montant_prestations is not None:
            feuille.write(ligne, 7, float(location.montant_prestations), format_montant)
        feuille.write(ligne, 8, "Oui" if location.nbre_facturees else "Non")
        feuille.write(ligne, 9, "Option expirée" if location.Est_expiree() else location.get_etat_display())
        feuille.write(ligne, 10, location.motif_annulation or "")
        ligne += 1
    feuille.autofilter(2, 0, max(ligne - 1, 3), len(colonnes) - 1)
    feuille.freeze_panes(3, 0)
    classeur.close()
    return settings.MEDIA_URL + "/".join([rep_base.replace(os.sep, "/"), nom_fichier])
