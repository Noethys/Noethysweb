# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Assistant de saisie d'un lot de déductions (menu Facturation > Déductions et aides) """

import json, logging, os, uuid, datetime, decimal
logger = logging.getLogger(__name__)
from collections import Counter
from django.conf import settings
from django.http import JsonResponse
from django.views.generic import TemplateView
from django.db import transaction
from django.db.models import Q, Sum, Max
from core.views.base import CustomView
from core.utils import utils_dates, utils_texte, utils_historique
from core.models import Activite, Prestation, Deduction, Ventilation, Famille, Tarif, CategorieTarif

PERMISSION = "core.saisie_lot_deductions"
ERREUR_PERMISSION = "Vous n'avez pas la permission d'accéder à cette fonctionnalité"
NBRE_MAX_APERCU = 5000
NBRE_LABELS_RECENTS = 8
MODES_CALCUL = ("fixe", "pourcentage", "final")
CENTIME = decimal.Decimal("0.01")


class Erreur(Exception):
    """ Erreur affichée telle quelle à l'utilisateur """
    pass


def Verifier_permission(fonction):
    """ Vérifie la permission puis transforme les erreurs en réponse JSON """
    def _fonction(request, *args, **kwargs):
        if not request.user.has_perm(PERMISSION):
            return JsonResponse({"erreur": ERREUR_PERMISSION}, status=401)
        try:
            return fonction(request, *args, **kwargs)
        except Erreur as err:
            return JsonResponse({"erreur": str(err)}, status=400)
    return _fonction


# ---------------------------------------- Moteur ----------------------------------------

def Calcule_deduction(montant=decimal.Decimal(0), mode="fixe", valeur=decimal.Decimal(0), plafonner=True):
    """ Calcule le montant de la déduction à appliquer sur une prestation dont le montant actuel est donné """
    if mode == "fixe":
        deduction = valeur
    elif mode == "pourcentage":
        deduction = montant * valeur / decimal.Decimal(100)
    elif mode == "final":
        deduction = montant - valeur
    else:
        raise ValueError("Mode de calcul inconnu")
    deduction = deduction.quantize(CENTIME, rounding=decimal.ROUND_HALF_UP)
    if plafonner:
        deduction = min(deduction, montant)
    return max(deduction, decimal.Decimal(0))


def Get_montant(valeur, nom="Le montant"):
    try:
        montant = decimal.Decimal(str(valeur).replace(",", ".").strip())
    except (decimal.InvalidOperation, ValueError, TypeError):
        raise Erreur("%s n'est pas valide" % nom)
    if not montant.is_finite():
        raise Erreur("%s n'est pas valide" % nom)
    return montant.quantize(CENTIME, rounding=decimal.ROUND_HALF_UP)


def Get_liste_ids(valeurs):
    try:
        return [int(valeur) for valeur in (valeurs or [])]
    except (ValueError, TypeError):
        raise Erreur("La sélection n'est pas valide")


def Lire_json(texte, nom="Les paramètres"):
    try:
        donnees = json.loads(texte or "")
    except (ValueError, TypeError):
        raise Erreur("%s ne sont pas valides" % nom)
    return donnees


def Get_conditions_structures(request):
    """ Limite aux prestations des activités des structures de l'utilisateur (ou sans activité) """
    return Q(activite__structure__in=request.user.structures.all()) | Q(activite__isnull=True)


def Get_conditions(parametres={}, request=None):
    """ Conditions de sélection des prestations (étape 1), sans le critère sur la facturation """
    if not isinstance(parametres, dict):
        raise Erreur("Les paramètres ne sont pas valides")
    date_debut = utils_dates.ConvertDateENGtoDate(parametres.get("date_debut") or "")
    date_fin = utils_dates.ConvertDateENGtoDate(parametres.get("date_fin") or "")
    if not date_debut or not date_fin:
        raise Erreur("Veuillez renseigner la période")
    if date_fin < date_debut:
        raise Erreur("La date de fin doit être supérieure à la date de début")

    activites = Get_liste_ids(parametres.get("activites"))
    conditions_activites = Q(activite_id__in=activites)
    if parametres.get("sans_activite"):
        conditions_activites |= Q(activite__isnull=True)
    if not activites and not parametres.get("sans_activite"):
        raise Erreur("Veuillez cocher au moins une activité")

    conditions = Q(date__gte=date_debut, date__lte=date_fin, famille__isnull=False) & conditions_activites & Get_conditions_structures(request)
    if parametres.get("categorie"):
        if parametres["categorie"] not in [code for code, label in Prestation.categorie_choix]:
            raise Erreur("La catégorie n'est pas valide")
        conditions &= Q(categorie=parametres["categorie"])
    if parametres.get("label_contient"):
        conditions &= Q(label__icontains=str(parametres["label_contient"])[:200])
    if parametres.get("tarifs") is not None:
        conditions &= Q(tarif_id__in=Get_liste_ids(parametres["tarifs"]))
    if parametres.get("categories_tarifs") is not None:
        conditions &= Q(categorie_tarif_id__in=Get_liste_ids(parametres["categories_tarifs"]))
    if parametres.get("familles") is not None:
        conditions &= Q(famille_id__in=Get_liste_ids(parametres["familles"]))
    return conditions


def Get_compteurs(parametres={}, request=None):
    conditions = Get_conditions(parametres, request)
    prestations = Prestation.objects.filter(conditions)
    a_traiter = prestations.filter(facture__isnull=True)
    montants = Counter([montant for montant in a_traiter.values_list("montant", flat=True)[:NBRE_MAX_APERCU] if montant > 0])
    return {
        "nbre": a_traiter.count(),
        "nbre_familles": a_traiter.values("famille_id").distinct().count(),
        "nbre_facturees": prestations.filter(facture__isnull=False).count(),
        "montant_frequent": float(montants.most_common(1)[0][0]) if montants else None,
        "nbre_max": NBRE_MAX_APERCU,
    }


def Get_apercu(parametres={}, request=None):
    conditions = Get_conditions(parametres, request)
    prestations = (Prestation.objects.select_related("famille", "individu", "activite").filter(conditions, facture__isnull=True)
                   .order_by("date", "famille__nom", "individu__nom", "individu__prenom", "pk"))
    nbre_total = prestations.count()
    if nbre_total > NBRE_MAX_APERCU:
        raise Erreur("%d prestations correspondent à la sélection : affinez-la pour ne pas dépasser %d prestations par lot" % (nbre_total, NBRE_MAX_APERCU))
    prestations = list(prestations)

    # Déductions existantes et ventilations
    idprestations = [prestation.pk for prestation in prestations]
    dict_deductions, dict_ventilations = {}, {}
    for index in range(0, len(idprestations), 2000):
        lot = idprestations[index:index + 2000]
        dict_deductions.update(dict(Deduction.objects.filter(prestation_id__in=lot).values_list("prestation_id").annotate(total=Sum("montant"))))
        dict_ventilations.update(dict(Ventilation.objects.filter(prestation_id__in=lot).values_list("prestation_id").annotate(total=Sum("montant"))))

    lignes = []
    for prestation in prestations:
        lignes.append({
            "idprestation": prestation.pk,
            "date": str(prestation.date),
            "famille": prestation.famille.nom or "",
            "individu": prestation.individu.Get_nom() if prestation.individu else "",
            "activite": prestation.activite.nom if prestation.activite else "",
            "label": prestation.label,
            "montant": float(prestation.montant),
            "deductions": float(dict_deductions.get(prestation.pk, 0)),
            "ventile": float(dict_ventilations.get(prestation.pk, 0)),
        })
    return {"lignes": lignes}


def Get_parametres_deduction(parametres={}):
    """ Contrôle des paramètres de la déduction (étape 2) """
    if not isinstance(parametres, dict):
        raise Erreur("Les paramètres de la déduction ne sont pas valides")
    label = str(parametres.get("label") or "").strip()
    if not label:
        raise Erreur("Veuillez saisir le label de la déduction")
    if len(label) > 200:
        raise Erreur("Le label de la déduction ne doit pas dépasser 200 caractères")
    mode = parametres.get("mode")
    if mode not in MODES_CALCUL:
        raise Erreur("Le mode de calcul n'est pas valide")
    valeur = Get_montant(parametres.get("valeur"), "La valeur")
    if valeur < 0 or (mode != "final" and valeur == 0):
        raise Erreur("Veuillez saisir une valeur supérieure à zéro")
    if mode == "pourcentage" and valeur > 100:
        raise Erreur("Le pourcentage ne peut pas dépasser 100")
    return {"label": label, "mode": mode, "valeur": valeur, "plafonner": bool(parametres.get("plafonner"))}


def Enregistrer(parametres_deduction={}, lignes=[], request=None):
    """ Enregistrement des déductions. lignes = [{"idprestation": 12, "montant": "4.50"}, ...] """
    deduction_param = Get_parametres_deduction(parametres_deduction)
    if not isinstance(lignes, list) or not lignes:
        raise Erreur("Cochez au moins une prestation")
    if len(lignes) > NBRE_MAX_APERCU:
        raise Erreur("Un lot ne peut pas dépasser %d prestations" % NBRE_MAX_APERCU)

    # Montants demandés (modifiables ligne par ligne dans l'aperçu)
    montants = {}
    for ligne in lignes:
        if not isinstance(ligne, dict):
            raise Erreur("La liste des prestations n'est pas valide")
        idprestation = Get_liste_ids([ligne.get("idprestation")])[0]
        montant = Get_montant(ligne.get("montant"), "Le montant d'une déduction")
        if montant <= 0:
            raise Erreur("Le montant d'une déduction doit être supérieur à zéro")
        montants[idprestation] = montant

    chrono = datetime.datetime.now()
    resultats, ignorees, nbre_ventilations, total = [], [], 0, decimal.Decimal(0)
    liste_historique = []
    with transaction.atomic():
        # Contrôle des droits sur les structures, puis verrouillage des prestations (sans jointure, compatible avec tous les SGBD)
        idprestations_autorisees = set(Prestation.objects.filter(Get_conditions_structures(request), pk__in=montants.keys()).values_list("pk", flat=True))
        prestations = {prestation.pk: prestation for prestation in Prestation.objects.select_for_update().filter(pk__in=idprestations_autorisees).order_by("pk")}
        dict_ventilations = {}
        for ventilation in Ventilation.objects.filter(prestation_id__in=prestations.keys()).order_by("-montant"):
            dict_ventilations.setdefault(ventilation.prestation_id, []).append(ventilation)
        infos = {prestation.pk: prestation for prestation in Prestation.objects.select_related("famille", "individu", "activite").filter(pk__in=prestations.keys())}

        for idprestation, montant_deduction in montants.items():
            prestation = prestations.get(idprestation)
            info = infos.get(idprestation)
            if not prestation:
                ignorees.append({"idprestation": idprestation, "motif": "Prestation introuvable ou non autorisée"})
                continue
            nom = "%s - %s" % (info.famille.nom if info.famille else "", info.individu.Get_nom() if info.individu else "")
            if prestation.facture_id:
                ignorees.append({"idprestation": idprestation, "nom": nom, "label": prestation.label, "date": str(prestation.date), "motif": "Facturée entre-temps"})
                continue
            if not prestation.famille_id:
                ignorees.append({"idprestation": idprestation, "nom": nom, "label": prestation.label, "date": str(prestation.date), "motif": "Prestation sans famille"})
                continue
            if deduction_param["plafonner"] and montant_deduction > prestation.montant:
                ignorees.append({"idprestation": idprestation, "nom": nom, "label": prestation.label, "date": str(prestation.date), "motif": "La déduction dépasse le montant de la prestation (modifié entre-temps ?)"})
                continue

            # Enregistrement de la déduction (toujours à la date de la prestation, comme dans la fiche famille,
            # pour que la grille des consommations la retrouve et la conserve lors des recalculs)
            montant_avant = prestation.montant
            deduction = Deduction.objects.create(prestation=prestation, famille_id=prestation.famille_id, date=prestation.date, montant=montant_deduction, label=deduction_param["label"])
            prestation.montant -= montant_deduction
            prestation.save(update_fields=["montant"])
            total += montant_deduction

            # Ajustement de la ventilation si elle dépasse le nouveau montant de la prestation
            ventilation_ajustee = False
            ventilations = dict_ventilations.get(prestation.pk, [])
            a_retirer = sum([ventilation.montant for ventilation in ventilations]) - max(prestation.montant, decimal.Decimal(0))
            for ventilation in ventilations:
                if a_retirer <= 0:
                    break
                ventilation_ajustee = True
                if ventilation.montant <= a_retirer:
                    a_retirer -= ventilation.montant
                    ventilation.delete()
                else:
                    ventilation.montant -= a_retirer
                    ventilation.save(update_fields=["montant"])
                    a_retirer = decimal.Decimal(0)
            nbre_ventilations += 1 if ventilation_ajustee else 0

            resultats.append({
                "date": utils_dates.ConvertDateToFR(prestation.date), "famille": info.famille.nom if info.famille else "",
                "individu": info.individu.Get_nom() if info.individu else "", "activite": info.activite.nom if info.activite else "",
                "label": prestation.label, "montant_avant": float(montant_avant), "deduction": float(montant_deduction),
                "montant_apres": float(prestation.montant), "ventilation_ajustee": ventilation_ajustee,
            })
            liste_historique.append({
                "titre": "Ajout d'une déduction", "utilisateur": request.user, "famille_id": prestation.famille_id, "individu_id": prestation.individu_id,
                "detail": "%s de %s sur la prestation %s du %s (saisie par lot)" % (deduction_param["label"], utils_texte.Formate_montant(montant_deduction), prestation.label, utils_dates.ConvertDateToFR(prestation.date)),
                "objet": "Déduction", "idobjet": deduction.pk, "classe": "Deduction", "activite_id": prestation.activite_id,
            })

        utils_historique.Ajouter_plusieurs(liste_historique)

    logger.debug("Assistant lot de déductions : %d déductions enregistrées pour un total de %s." % (len(resultats), total))
    return {
        "nbre": len(resultats), "total": float(total), "nbre_ventilations": nbre_ventilations, "ignorees": ignorees,
        "nbre_familles": len(set([(ligne["famille"]) for ligne in resultats])), "label": deduction_param["label"],
        "duree": round((datetime.datetime.now() - chrono).total_seconds(), 1), "lignes": resultats,
    }


def Get_labels_recents():
    """ Derniers labels de déductions manuelles (sans aide associée) """
    labels = (Deduction.objects.filter(aide__isnull=True).exclude(label="").values("label").annotate(dernier=Max("pk")).order_by("-dernier")[:NBRE_LABELS_RECENTS])
    return [label["label"] for label in labels]


def Rechercher_familles(texte="", request=None):
    termes = [terme for terme in (texte or "").split() if terme]
    if not termes or len(texte.strip()) < 2:
        return []
    condition = Q()
    for terme in termes[:4]:
        condition &= Q(nom__icontains=terme)
    return [{"id": idfamille, "label": nom or "", "ville": (ville or "").upper()}
            for idfamille, nom, ville in Famille.objects.filter(condition).values_list("pk", "nom", "ville_resid").order_by("nom")[:20]]


def Get_config(request):
    """ Données de l'étape 1 : activités, tarifs et catégories de tarifs des structures de l'utilisateur """
    structures = request.user.structures.all()
    activites = Activite.objects.filter(structure__in=structures).order_by("-date_fin", "nom")
    tarifs = Tarif.objects.select_related("nom_tarif").filter(activite__structure__in=structures).order_by("nom_tarif__nom", "date_debut")
    categories = CategorieTarif.objects.filter(activite__structure__in=structures).order_by("nom")
    return {
        "activites": [{"id": activite.pk, "nom": activite.nom, "active": activite.Is_active()} for activite in activites],
        "tarifs": [{"id": tarif.pk, "activite": tarif.activite_id, "nom": "%s (à partir du %s)" % (tarif.nom_tarif.nom if tarif.nom_tarif else tarif.description or "Tarif", tarif.date_debut.strftime("%d/%m/%Y") if tarif.date_debut else "-")} for tarif in tarifs],
        "categories_tarifs": [{"id": categorie.pk, "activite": categorie.activite_id, "nom": categorie.nom} for categorie in categories],
        "categories": [{"id": code, "nom": label} for code, label in Prestation.categorie_choix],
        "labels_recents": Get_labels_recents(),
        "nbre_max_apercu": NBRE_MAX_APERCU,
    }


# ---------------------------------------- AJAX ----------------------------------------

@Verifier_permission
def Compter(request):
    return JsonResponse(Get_compteurs(Lire_json(request.POST.get("parametres")), request))


@Verifier_permission
def Apercu(request):
    return JsonResponse(Get_apercu(Lire_json(request.POST.get("parametres")), request))


@Verifier_permission
def Rechercher(request):
    return JsonResponse({"resultats": Rechercher_familles(request.POST.get("texte", ""), request)})


@Verifier_permission
def Enregistrer_lot(request):
    resultat = Enregistrer(Lire_json(request.POST.get("deduction"), "Les paramètres de la déduction"), Lire_json(request.POST.get("lignes"), "Les prestations"), request)
    return JsonResponse(resultat)


@Verifier_permission
def Exporter_excel(request):
    """ Export du compte rendu au format Excel """
    compte_rendu = Lire_json(request.POST.get("compte_rendu", "{}"), "Le compte rendu")
    if not isinstance(compte_rendu, dict):
        raise Erreur("Le compte rendu n'est pas valide")
    lignes = compte_rendu.get("lignes", []) if isinstance(compte_rendu.get("lignes", []), list) else []

    rep_temp = os.path.join("temp", str(uuid.uuid4()))
    rep_destination = os.path.join(settings.MEDIA_ROOT, rep_temp)
    os.makedirs(rep_destination, exist_ok=True)
    nom_fichier = "deductions_par_lot.xlsx"

    import xlsxwriter
    classeur = xlsxwriter.Workbook(os.path.join(rep_destination, nom_fichier))
    feuille = classeur.add_worksheet("Déductions")
    format_titre = classeur.add_format({"bold": True, "font_size": 14})
    format_entete = classeur.add_format({"bold": True, "bg_color": "#efefef", "border": 1})
    format_cellule = classeur.add_format({"border": 1})
    format_montant = classeur.add_format({"border": 1, "num_format": "#,##0.00 €"})
    feuille.write(0, 0, "Déductions enregistrées : %s" % str(compte_rendu.get("label", ""))[:200], format_titre)
    colonnes = (("Date", "date", 12), ("Famille", "famille", 30), ("Individu", "individu", 26), ("Activité", "activite", 24), ("Prestation", "label", 30),
                ("Montant avant", "montant_avant", 15), ("Déduction", "deduction", 13), ("Montant après", "montant_apres", 15), ("Ventilation ajustée", "ventilation_ajustee", 18))
    for colonne, (titre, cle, largeur) in enumerate(colonnes):
        feuille.write(2, colonne, titre, format_entete)
        feuille.set_column(colonne, colonne, largeur)
    for index, ligne in enumerate(lignes):
        if not isinstance(ligne, dict):
            continue
        for colonne, (titre, cle, largeur) in enumerate(colonnes):
            valeur = ligne.get(cle, "")
            if cle in ("montant_avant", "deduction", "montant_apres"):
                try:
                    feuille.write_number(3 + index, colonne, float(valeur), format_montant)
                except (ValueError, TypeError):
                    feuille.write_string(3 + index, colonne, "", format_cellule)
            elif cle == "ventilation_ajustee":
                feuille.write_string(3 + index, colonne, "Oui" if valeur else "", format_cellule)
            else:
                feuille.write_string(3 + index, colonne, str(valeur)[:300], format_cellule)
    feuille.autofilter(2, 0, 2 + len(lignes), len(colonnes) - 1)
    classeur.close()
    return JsonResponse({"nom_fichier": os.path.join(settings.MEDIA_URL, rep_temp, nom_fichier)})


# ---------------------------------------- Vue ----------------------------------------

class View(CustomView, TemplateView):
    menu_code = "saisie_lot_deductions"
    template_name = "facturation/saisie_lot_deductions.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context["page_titre"] = "Saisir un lot de déductions"
        context["config"] = Get_config(self.request)
        return context
