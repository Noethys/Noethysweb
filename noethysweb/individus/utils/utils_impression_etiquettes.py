# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging
logger = logging.getLogger(__name__)
from uuid import uuid4
from django.conf import settings
from django.http import JsonResponse
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.units import mm
from core.utils import utils_modeles_documents, utils_infos_individus, utils_impression, utils_fichiers
from core.models import Rattachement


def Impression(dict_options={}):

    def AfficheReperesDecoupe():
        if dict_options["reperes"] == True:
            canvas.setStrokeColor((0.9, 0.9, 0.9))
            canvas.setLineWidth(0.25)
            # Repères de colonnes
            for y1, y2 in [(dict_options["hauteur"] * mm - 4 * mm, dict_options["hauteur"] * mm - marge_haut * mm + 2 * mm), (4 * mm, (dict_options["hauteur"] - marge_haut - nbre_lignes * case_hauteur - (nbre_lignes - 1) * dict_options["espace_vertical"]) * mm - 2 * mm)]:
                x = marge_gauche * mm
                for numColonne in range(0, int(nbre_colonnes)):
                    canvas.line(x, y1, x, y2)
                    x += case_largeur * mm
                    canvas.line(x, y1, x, y2)
                    x += dict_options["espace_horizontal"] * mm
            # Repères de lignes
            for x1, x2 in [(4 * mm, marge_gauche * mm - 2 * mm), (dict_options["largeur"] * mm - 4 * mm, (marge_gauche + nbre_colonnes * case_largeur + (nbre_colonnes - 1) * dict_options["espace_horizontal"]) * mm + 2 * mm)]:
                y = dict_options["hauteur"] * mm - marge_haut * mm
                for numLigne in range(0, int(nbre_lignes)):
                    canvas.line(x1, y, x2, y)
                    y -= case_hauteur * mm
                    canvas.line(x1, y, x2, y)
                    y -= dict_options["espace_vertical"] * mm

    # Créé le répertoire temp s'il n'existe pas
    rep_temp = utils_fichiers.GetTempRep()

    # Initialisation du fichier
    nom_fichier = "/temp/%s.pdf" % uuid4()
    chemin_fichier = settings.MEDIA_ROOT + nom_fichier
    canvas = Canvas(chemin_fichier, pagesize=utils_modeles_documents.ConvertTailleModeleEnPx((float(dict_options["largeur"]), float(dict_options["hauteur"]))))
    canvas.setTitle("Etiquettes et badges")

    # Initialisation du modèle de document
    modele_doc = utils_modeles_documents.Modele_doc(IDmodele=dict_options["modele"].pk)
    taille_modele = utils_modeles_documents.ConvertTailleModeleEnPx((modele_doc.modele.largeur, modele_doc.modele.hauteur))

    # Taille d'une case de la grille : taille réelle des étiquettes pour une planche du commerce, sinon taille du modèle
    case_largeur, case_hauteur = dict_options.get("etiquette") or (modele_doc.modele.largeur, modele_doc.modele.hauteur)

    # Calcul du nbre de colonnes et de lignes
    nbre_colonnes = int((dict_options["largeur"] - dict_options["marge_gauche"] - dict_options["marge_droite"] + dict_options["espace_horizontal"]) / (case_largeur + dict_options["espace_horizontal"]) + 1e-6)
    nbre_lignes = int((dict_options["hauteur"] - dict_options["marge_haut"] - dict_options["marge_bas"] + dict_options["espace_vertical"]) / (case_hauteur + dict_options["espace_vertical"]) + 1e-6)
    if nbre_colonnes < 1 or nbre_lignes < 1:
        return JsonResponse({"erreur": "Le modèle (%g x %g mm) ne tient pas sur cette planche. Réduisez les marges ou choisissez une autre planche." % (case_largeur, case_hauteur)}, status=401)

    # Marges effectives (centrage éventuel de la grille sur la page)
    marge_gauche, marge_haut = dict_options["marge_gauche"], dict_options["marge_haut"]
    if dict_options.get("centrer") and not dict_options.get("etiquette"):
        marge_gauche += (dict_options["largeur"] - dict_options["marge_gauche"] - dict_options["marge_droite"] - (nbre_colonnes * case_largeur + (nbre_colonnes - 1) * dict_options["espace_horizontal"])) / 2
        marge_haut += (dict_options["hauteur"] - dict_options["marge_haut"] - dict_options["marge_bas"] - (nbre_lignes * case_hauteur + (nbre_lignes - 1) * dict_options["espace_vertical"])) / 2

    # Recherche les valeurs de fusion
    # Uniquement pour les familles ou individus cochés (et les familles de ces individus)
    liste_coches = [int(ID) for ID in dict_options["coches"]]
    if dict_options["categorie"] == "famille":
        perimetre = {"liste_familles": liste_coches}
    else:
        perimetre = {"liste_individus": liste_coches, "liste_familles": set(utils_infos_individus.Filtrer_par_lots(
            Rattachement.objects.values_list("famille_id", flat=True), "individu_id", liste_coches))}
    infosIndividus = utils_infos_individus.Informations(qf=True, inscriptions=True, messages=False, infosMedicales=False, cotisationsManquantes=False,
                                                        piecesManquantes=False, questionnaires=True, scolarite=True, **perimetre)
    dict_infos = infosIndividus.GetDictValeurs(mode=dict_options["categorie"], ID=None, formatChamp=True)

    # Ajoute les données de l'organisateur
    motscles_defaut = utils_impression.Get_motscles_defaut()

    # Création des étiquettes
    page_vide = False
    # Position de départ (pour réutiliser une planche entamée)
    position_depart = max(1, min(dict_options.get("position_depart") or 1, nbre_colonnes * nbre_lignes))
    numColonne = (position_depart - 1) % nbre_colonnes
    numLigne = (position_depart - 1) // nbre_colonnes
    for ID in dict_options["coches"]:
        dict_valeurs = dict_infos[ID]
        dict_valeurs.update(motscles_defaut)

        for num_copie in range(0, dict_options["nbre_copies"]):
            x = marge_gauche + ((case_largeur + dict_options["espace_horizontal"]) * numColonne)
            y = dict_options["hauteur"] - marge_haut - ((case_hauteur + dict_options["espace_vertical"]) * numLigne)

            # Positionnement sur la feuille
            canvas.saveState()
            canvas.translate(x * mm, y * mm)
            canvas.scale(1, -1)

            # Création du clipping
            p = canvas.beginPath()
            canvas.setStrokeColor((1, 1, 1))
            canvas.setLineWidth(0.25)
            p.rect(0, 0, min(modele_doc.modele.largeur, case_largeur) * mm, min(modele_doc.modele.hauteur, case_hauteur) * mm)
            canvas.clipPath(p)

            # Dessin de l'étiquette
            modele_doc.DessineFond(canvas, dict_valeurs=dict_valeurs, options={"translate": False})
            etat = modele_doc.DessineTousObjets(canvas, dict_valeurs=dict_valeurs, options={"translate": False})
            if etat == False:
                return

            # Dessin du contour de l'étiquette
            if dict_options["contours"]:
                canvas.setStrokeColor((0, 0, 0))
                canvas.setLineWidth(0.25)
                canvas.rect(0, 0, case_largeur * mm, case_hauteur * mm)

            canvas.restoreState()

            # Saut de colonne
            numColonne += 1
            # Saut de ligne
            if numColonne > nbre_colonnes - 1:
                numLigne += 1
                numColonne = 0
            # Saut de page
            if numLigne > nbre_lignes - 1:
                AfficheReperesDecoupe()
                canvas.showPage()
                numLigne = 0
                page_vide = True
            else:
                page_vide = False

    # Affichage des repères de découpe
    if not page_vide:
        AfficheReperesDecoupe()

    # Finalisation du PDF
    canvas.save()
    return JsonResponse({"nom_fichier": nom_fichier})
