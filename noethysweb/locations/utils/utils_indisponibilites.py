# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Indisponibilités des produits : conséquences affichées pendant la saisie """

from types import SimpleNamespace
from locations.utils.utils_locations import Calcule_reste, Get_occupations
from locations.utils.utils_saisie_location import INFINI, Format_heure, Format_jour

NBRE_MAX_LOCATIONS = 8


def Texte_indisponibilite(indisponibilite=None):
    produits = ", ".join([produit.nom for produit in indisponibilite.produits.order_by("nom")])
    fin = "au %s" % indisponibilite.date_fin.strftime("%d/%m/%Y %H:%M") if indisponibilite.date_fin else "sans date de fin"
    return "%s : %s%s, du %s %s" % (indisponibilite.motif, produits, " (quantité : %d)" % indisponibilite.quantite if indisponibilite.quantite else "", indisponibilite.date_debut.strftime("%d/%m/%Y %H:%M"), fin)


def Texte_location(occupation=None, produit=None):
    """ Exemple : Théâtre du Bourg : Salle polyvalente, mer. 30 déc. 19h-22h """
    debut, fin = occupation.date_debut, occupation.date_fin
    if not fin:
        periode = "à partir du %s" % Format_jour(debut)
    elif debut.date() == fin.date():
        periode = "%s %s-%s" % (Format_jour(debut), Format_heure(debut), Format_heure(fin))
    else:
        periode = "du %s %s au %s %s" % (Format_jour(debut), Format_heure(debut), Format_jour(fin), Format_heure(fin))
    return "%s : %s%s, %s%s" % (occupation.location.famille, produit.nom, " × %d" % occupation.quantite if produit.quantite > 1 else "", periode, " (option)" if occupation.location.etat == "OPTION" else "")


def Apercu(form=None):
    """ Locations déjà prévues sur la période, ou quantité encore disponible """
    donnees = form.cleaned_data
    produits, debut = donnees.get("liste_produits") or [], donnees.get("indispo_debut")
    resultat = {"stock": produits[0].quantite if len(produits) == 1 else 1}
    erreurs = [erreur for nom in ("quantite", "indispo_debut", "indispo_fin") for erreur in form.errors.get(nom, [])]
    if not produits:
        return dict(resultat, etat="attente", titre="", message="Sélectionnez les produits concernés.")
    if erreurs:
        return dict(resultat, etat="attente", titre="", message=erreurs[0])

    fin = donnees.get("indispo_fin") or INFINI
    occupations = Get_occupations(debut, donnees.get("indispo_fin"), produits=produits, indisponibilite_exclue=form.instance.pk)
    en_conflit, reste = [], 0
    for produit in produits:
        liste = occupations.get(produit.pk, [])
        quantite = donnees["quantite"] or max(1, produit.quantite)
        reste = Calcule_reste(produit.quantite, liste + [SimpleNamespace(date_debut=debut, date_fin=donnees.get("indispo_fin"), quantite=quantite)], debut, fin)
        if reste < 0:
            en_conflit.extend([(occupation, produit) for occupation in liste if occupation.location])
    if en_conflit:
        en_conflit.sort(key=lambda element: element[0].date_debut)
        s = len(en_conflit) > 1
        textes = [Texte_location(occupation, produit) for occupation, produit in en_conflit[:NBRE_MAX_LOCATIONS]]
        if len(en_conflit) > NBRE_MAX_LOCATIONS:
            textes.append("et %d autres" % (len(en_conflit) - NBRE_MAX_LOCATIONS) if len(en_conflit) > NBRE_MAX_LOCATIONS + 1 else "et 1 autre")
        return dict(resultat, etat="ko", titre="%d locations existent déjà" % len(en_conflit) if s else "1 location existe déjà", liste=textes,
                    message="sur cette période. Elles sont conservées : prévenez les familles ou déplacez-les." if s else "sur cette période. Elle est conservée : prévenez la famille ou déplacez-la.")
    if donnees["quantite"]:
        reste = max(0, reste)
        return dict(resultat, etat="ok", titre="%d sur %d" % (reste, produits[0].quantite), message="%s à la location pendant cette période." % ("restent disponibles" if reste > 1 else "reste disponible"))
    return dict(resultat, etat="ok", titre="Aucune location", message="n'est prévue sur cette période.")
