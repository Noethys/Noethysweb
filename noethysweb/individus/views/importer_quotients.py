# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging, json, time, datetime, decimal, io
logger = logging.getLogger(__name__)
from django.views.generic import TemplateView
from django.http import JsonResponse, HttpResponse
from django.urls import reverse_lazy
from django.shortcuts import render
from django.template import Template, RequestContext
from django.template.loader import render_to_string
from django.db import transaction
from django.db.models import Q
from django.contrib import messages
from core.models import Activite, Quotient, Famille, Inscription, Rattachement, Mail, Destinataire
from core.views.base import CustomView
from core.utils import utils_dates, utils_historique
from individus.forms.importer_quotients import Formulaire, Formulaire_parametres_enregistrer
from individus.utils import utils_api_particulier
from fiche_famille.forms.famille_quotients import Formulaire as Formulaire_quotient
from fiche_famille.views.famille_quotients import Validation_form


def Rechercher(request):
    form = Formulaire(request.POST, request=request)
    if not form.is_valid():
        html = "{% load crispy_forms_tags %} {% crispy form %}<script nonce='{% csp_nonce %}'>init_page();</script>"
        data = Template(html).render(RequestContext(request, {"form": form}))
        liste_messages_erreurs = [str(erreur[0].message) for field, erreur in form.errors.as_data().items()]
        return JsonResponse({"html": data, "erreur": "Veuillez corriger les erreurs suivantes : %s." % ", ".join(liste_messages_erreurs)}, status=401)

    parametres = form.cleaned_data

    # Si une sélection de familles uniquement
    if parametres["familles"] == "SELECTION":
        param_activites = json.loads(parametres["activites"])
        if param_activites["type"] == "groupes_activites":
            liste_activites = Activite.objects.filter(groupes_activites__in=param_activites["ids"])
        if param_activites["type"] == "activites":
            liste_activites = Activite.objects.filter(pk__in=param_activites["ids"])
        presents = utils_dates.ConvertDateRangePicker(parametres["presents"]) if parametres["presents"] else None

        # Importation des familles
        conditions = Q(activite__in=liste_activites)
        if presents:
            conditions &= Q(consommation__date__gte=presents[0], consommation__date__lte=presents[1])
        liste_familles_temp = []
        for inscription in Inscription.objects.select_related("famille").filter(conditions).distinct():
            if inscription.famille not in liste_familles_temp:
                liste_familles_temp.append(inscription.famille)

    # Si toutes les familles
    if parametres["familles"] == "TOUTES":
        liste_familles_temp = Famille.objects.filter(etat__isnull=True)

    # Si les familles ayant une inscription en cours à la date de situation
    if parametres["familles"] == "INSCRITES":
        date = parametres["date"]
        conditions = Q(statut="ok", date_debut__lte=date) & (Q(date_fin__isnull=True) | Q(date_fin__gte=date)) & (Q(activite__date_fin__isnull=True) | Q(activite__date_fin__gte=date))
        liste_familles_temp = Famille.objects.filter(etat__isnull=True, pk__in=Inscription.objects.filter(conditions).values("famille_id"))

    # Application du filtre sur les quotients
    date_situation = parametres["date"]
    familles_avec_qf = set(Quotient.objects.filter(date_debut__lte=date_situation, date_fin__gte=date_situation, famille__in=liste_familles_temp).values_list("famille_id", flat=True))
    liste_idfamilles = []
    for famille in liste_familles_temp:
        avec_qf = famille.pk in familles_avec_qf
        if parametres["filtre_quotients"] == "TOUTES" or (parametres["filtre_quotients"] == "AVEC_QF" and avec_qf) or (parametres["filtre_quotients"] == "SANS_QF" and not avec_qf):
            liste_idfamilles.append(famille.pk)

    if not liste_idfamilles:
        return JsonResponse({"erreur": "Aucune famille ne correspond aux paramètres sélectionnés"}, status=401)

    # Vérifie l'accès à l'API
    api = utils_api_particulier.Api_particulier(request=request)
    if api.erreurs_generales:
        return JsonResponse({"erreur": " ".join(api.erreurs_generales)}, status=401)

    # Recherche les fiches incomplètes avant de lancer la consultation
    fiches_incompletes = Get_fiches_incompletes(liste_idfamilles)
    html_controle = None
    if fiches_incompletes:
        html_controle = render_to_string("individus/importer_quotients_controle.html", {
            "fiches": fiches_incompletes,
            "nbre_familles": len(liste_idfamilles),
            "nbre_bloquantes": len([fiche for fiche in fiches_incompletes if fiche["bloquante"]]),
        }, request=request)

    # Les familles sont ensuite consultées par petits lots (voir Consulter_lot) pour ne pas dépasser le délai maximal du serveur
    form_enregistrer = Formulaire_parametres_enregistrer(date_situation=date_situation)
    html = render_to_string("individus/importer_quotients_selection.html", {"form_enregistrer": form_enregistrer}, request=request)
    return JsonResponse({"html": html, "html_controle": html_controle, "familles": liste_idfamilles, "date": str(date_situation), "mois": parametres["mois"]})


def Get_fiches_incompletes(liste_idfamilles=[]):
    """ Liste les familles dont les données sont insuffisantes pour l'API Particulier """
    dict_titulaires = {}
    for rattachement in Rattachement.objects.select_related("individu").filter(famille__in=liste_idfamilles, categorie=1, titulaire=True).order_by("pk"):
        dict_titulaires.setdefault(rattachement.famille_id, []).append(rattachement.individu)

    fiches = []
    for famille in Famille.objects.select_related("allocataire", "titulaire_helios").filter(pk__in=liste_idfamilles).order_by("nom"):
        fiche = {"famille": famille, "autorisation": famille.autorisation_apiparticulier, "individus": [], "sans_individu": False, "bloquante": False}
        if not famille.autorisation_apiparticulier:
            fiche["bloquante"] = True
            fiches.append(fiche)
            continue

        individus = utils_api_particulier.Api_particulier.Get_individus_famille(famille=famille, titulaires=dict_titulaires.get(famille.pk, []))
        nbre_bloques = 0
        for individu in individus:
            anomalies = utils_api_particulier.Api_particulier.Get_anomalies_individu(individu)
            if anomalies:
                nbre_bloques += 1
            # La date de naissance n'est pas bloquante mais son absence réduit les chances de trouver le dossier
            if not individu.date_naiss:
                anomalies.append("La date de naissance n'a pas été renseignée.")
            if anomalies:
                fiche["individus"].append({"individu": individu, "anomalies": anomalies})

        # La famille est bloquée uniquement si aucun de ses individus ne peut être recherché
        fiche["sans_individu"] = not individus
        fiche["bloquante"] = nbre_bloques == len(individus)
        if fiche["individus"] or fiche["bloquante"]:
            fiches.append(fiche)

    # Les familles bloquées sont affichées en premier
    return sorted(fiches, key=lambda fiche: not fiche["bloquante"])


def Consulter_lot(request):
    """ Consulte l'API Particulier pour un lot de familles et renvoie les lignes du tableau """
    liste_idfamilles = json.loads(request.POST.get("liste_familles"))
    date_situation = datetime.date.fromisoformat(request.POST.get("date"))
    annee, mois = [int(x) for x in request.POST["mois"].split("-")] if request.POST.get("mois") else (None, None)

    # Importation des familles et des quotients
    dict_familles = Famille.objects.select_related("allocataire", "titulaire_helios").in_bulk(liste_idfamilles)
    dict_quotients_actuels = {quotient.famille_id: quotient for quotient in Quotient.objects.filter(date_debut__lte=date_situation, date_fin__gte=date_situation, famille__in=liste_idfamilles).order_by("date_fin")}
    dict_quotients_precedents = {quotient.famille_id: quotient for quotient in Quotient.objects.filter(date_fin__lte=date_situation, famille__in=liste_idfamilles).order_by("date_fin")}

    api = utils_api_particulier.Api_particulier(request=request, mois=mois, annee=annee)
    liste_familles = []
    for idfamille in liste_idfamilles:
        famille = dict_familles.get(idfamille)
        if not famille:
            continue
        famille.quotient_actuel = dict_quotients_actuels.get(famille.pk)
        famille.quotient_precedent = dict_quotients_precedents.get(famille.pk)
        famille.resultat = None
        try:
            famille.resultat = api.Consulter_famille(famille=famille)
        except Exception:
            # Une fiche en anomalie ne doit pas bloquer les autres familles
            logger.exception("Erreur API Particulier pour la famille ID%d" % famille.pk)
            api.erreurs_familles.setdefault(famille.pk, []).append("Erreur inattendue lors de la consultation de cette famille.")
        if api.erreurs_generales:
            return JsonResponse({"erreur": " ".join(api.erreurs_generales)}, status=401)

        # Analyse du résultat
        famille.valeur = famille.resultat.valeur if famille.resultat else None
        famille.ecart = None
        famille.a_relancer = famille.pk in api.familles_a_relancer
        if famille.valeur is None:
            famille.etat_import = "echec"
            if famille.resultat:
                api.erreurs_familles.setdefault(famille.pk, []).append("Dossier trouvé mais aucun quotient n'a été communiqué.")
        else:
            # On compare avec le quotient actuel ou, à défaut, avec le précédent
            reference = famille.quotient_actuel or famille.quotient_precedent
            if reference and reference.quotient is not None:
                famille.ecart = decimal.Decimal(str(famille.valeur)) - reference.quotient
            if not famille.quotient_actuel:
                famille.etat_import = "nouveau"
            else:
                famille.etat_import = "inchange" if famille.ecart == 0 else "modifie"
        famille.erreurs = api.erreurs_familles.get(famille.pk, [])
        liste_familles.append(famille)

    return render(request, "individus/importer_quotients_lignes.html", {"familles": liste_familles})


def Exporter_excel(request):
    """ Export des résultats de la recherche au format Excel """
    try:
        lignes = json.loads(request.POST.get("lignes", "[]"))
    except ValueError:
        return JsonResponse({"erreur": "La liste n'est pas valide"}, status=401)

    import xlsxwriter
    # Le fichier est généré en mémoire pour ne laisser aucune donnée personnelle dans le répertoire media
    fichier = io.BytesIO()
    classeur = xlsxwriter.Workbook(fichier, {"in_memory": True})
    feuille = classeur.add_worksheet("Quotients")
    format_entete = classeur.add_format({"bold": True, "bg_color": "#efefef", "border": 1})
    format_cellule = classeur.add_format({"border": 1, "valign": "top", "text_wrap": True})
    colonnes = [("Famille", "nom", 34), ("Résultat", "etat", 16), ("Quotient importé", "valeur", 18), ("Caisse", "fournisseur", 12), ("Quotient actuel", "actuel", 18),
                ("Quotient précédent", "precedent", 18), ("Ecart", "ecart", 12), ("Remarques", "remarques", 70)]
    for num_colonne, (titre, cle, largeur) in enumerate(colonnes):
        feuille.write_string(0, num_colonne, titre, format_entete)
        feuille.set_column(num_colonne, num_colonne, largeur)
    for num_ligne, ligne in enumerate(lignes, 1):
        for num_colonne, (titre, cle, largeur) in enumerate(colonnes):
            valeur = str(ligne.get(cle, ""))[:2000]
            if cle in ("valeur", "actuel", "precedent", "ecart") and valeur:
                try:
                    feuille.write_number(num_ligne, num_colonne, float(valeur), format_cellule)
                    continue
                except (ValueError, TypeError):
                    pass
            feuille.write_string(num_ligne, num_colonne, valeur, format_cellule)
    feuille.autofilter(0, 0, max(len(lignes), 1), len(colonnes) - 1)
    feuille.freeze_panes(1, 0)
    classeur.close()
    reponse = HttpResponse(fichier.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    reponse["Content-Disposition"] = "attachment; filename=quotients_api_particulier.xlsx"
    return reponse


def Cloturer_quotients(famille=None, type_quotient=None, date_debut=None, date_fin=None):
    """ Ramène la date de fin des quotients en cours à la veille du nouveau quotient. Renvoie la liste des quotients clôturés et un message d'erreur éventuel. """
    quotients = list(Quotient.objects.filter(famille=famille, type_quotient=type_quotient, date_debut__lte=date_fin, date_fin__gte=date_debut))
    for quotient in quotients:
        periode = "du %s au %s" % (quotient.date_debut.strftime("%d/%m/%Y"), quotient.date_fin.strftime("%d/%m/%Y"))
        if quotient.date_debut >= date_debut:
            return [], "Le quotient existant %s ne peut pas être clôturé car il ne débute pas avant le nouveau." % periode
        if quotient.date_fin > date_fin:
            return [], "Le quotient existant %s ne peut pas être clôturé car il se termine après le nouveau." % periode
    for quotient in quotients:
        quotient.date_fin = date_debut - datetime.timedelta(days=1)
        quotient.save()
    return quotients, None


def Enregistrer(request):
    """ Enregistre un lot de quotients et renvoie les lignes du tableau des résultats """
    # Paramètres du formulaire
    form_parametres = Formulaire_parametres_enregistrer(json.loads(request.POST.get("form_parametres")), request=request)
    if not form_parametres.is_valid():
        liste_erreurs = ", ".join([str(erreur[0].message) for field, erreur in form_parametres.errors.as_data().items()])
        return JsonResponse({"erreur": "Veuillez corriger les paramètres : %s" % liste_erreurs}, status=401)
    parametres = form_parametres.cleaned_data

    # Récupération des familles cochées
    liste_familles = json.loads(request.POST.get("liste_familles"))
    dict_familles = Famille.objects.in_bulk([dict_temp["idfamille"] for dict_temp in liste_familles])

    resultats = []
    for dict_temp in liste_familles:
        famille = dict_familles.get(dict_temp["idfamille"])
        if not famille:
            continue
        erreur, quotients_clotures = None, []
        try:
            with transaction.atomic():
                erreur, quotients_clotures = Enregistrer_quotient(request=request, famille=famille, valeur=dict_temp["valeur"], fournisseur=dict_temp["fournisseur"], parametres=parametres)
                # En cas de refus, on annule aussi la clôture des quotients existants
                if erreur:
                    transaction.set_rollback(True)
        except Exception:
            logger.exception("Erreur d'enregistrement du quotient pour la famille ID%d" % famille.pk)
            erreur = "Erreur inattendue : quotient non enregistré"
        resultats.append({"famille": famille, "erreur": erreur, "quotients_clotures": quotients_clotures})

    return render(request, "individus/importer_quotients_resultats_lignes.html", {"resultats": resultats})


def Enregistrer_quotient(request=None, famille=None, valeur=None, fournisseur=None, parametres=None):
    """ Enregistre le quotient d'une famille. Renvoie un message d'erreur éventuel et la liste des quotients clôturés. """
    type_quotient = parametres["type_msa"] if fournisseur == "MSA" else parametres["type_cnaf"]
    if not type_quotient:
        return "Aucun type de quotient sélectionné pour la %s" % ("MSA" if fournisseur == "MSA" else "CAF"), []

    # Clôture les quotients en cours
    quotients_clotures = []
    if parametres["cloturer"]:
        quotients_clotures, erreur = Cloturer_quotients(famille=famille, type_quotient=type_quotient, date_debut=parametres["date_debut"], date_fin=parametres["date_fin"])
        if erreur:
            return erreur, []

    form = Formulaire_quotient(data={
        "famille": famille.pk,
        "date_debut": str(parametres["date_debut"]),
        "date_fin": str(parametres["date_fin"]),
        "quotient": valeur,
        "type_quotient": type_quotient.pk,
    }, idfamille=famille.pk)
    valide = form.is_valid()

    # Validation et recalcul des prestations si besoins
    if valide:
        valide, form = Validation_form(form, request=request, idfamille=famille.pk, verbe_action="Ajouter", confirmation_possible=False)
    if not valide:
        return ", ".join([str(erreur[0].message) for field, erreur in form.errors.as_data().items()]), []

    # Historique
    for quotient in quotients_clotures:
        utils_historique.Ajouter(titre="Modification d'un quotient", detail="Clôture au %s lors de l'import API Particulier" % quotient.date_fin.strftime("%d/%m/%Y"),
                                 utilisateur=request.user, famille=famille.pk, objet="Quotient", idobjet=quotient.pk, classe="Quotient")
    utils_historique.Ajouter(titre="Ajout d'un quotient", detail="Import API Particulier : %s du %s au %s" % (valeur, parametres["date_debut"].strftime("%d/%m/%Y"), parametres["date_fin"].strftime("%d/%m/%Y")),
                             utilisateur=request.user, famille=famille.pk, objet="Quotient", idobjet=form.instance.pk, classe="Quotient")
    return None, quotients_clotures


def Envoyer_emails(request):
    time.sleep(1)

    # Récupération des familles cochées
    liste_familles = json.loads(request.POST.get("liste_familles"))
    if not liste_familles:
        return JsonResponse({"erreur": "Veuillez cocher au moins une ligne dans la liste"}, status=401)

    # Création du mail
    logger.debug("Création d'un nouveau mail...")
    mail = Mail.objects.create(
        categorie="saisie_libre",
        adresse_exp=request.user.Get_adresse_exp_defaut(),
        selection="NON_ENVOYE",
        verrouillage_destinataires=True,
        utilisateur=request.user,
    )

    # Importation des familles
    dict_familles = {famille.pk: famille for famille in Famille.objects.filter(pk__in=liste_familles)}

    # Création des destinataires
    logger.debug("Enregistrement des destinataires...")
    liste_anomalies = []
    for idfamille in liste_familles:
        famille = dict_familles[idfamille]
        if famille.mail:
            destinataire = Destinataire.objects.create(categorie="famille", famille=famille, adresse=famille.mail)
            mail.destinataires.add(destinataire)
        else:
            liste_anomalies.append(famille.nom)

    if liste_anomalies:
        messages.add_message(request, messages.ERROR, "Adresses mail manquantes : %s" % ", ".join(liste_anomalies))

    # Création de l'URL pour ouvrir l'éditeur d'emails
    logger.debug("Redirection vers l'éditeur d'emails...")
    url = reverse_lazy("editeur_emails", kwargs={'pk': mail.pk})
    return JsonResponse({"url": url})


class View(CustomView, TemplateView):
    menu_code = "importer_quotients"
    template_name = "individus/importer_quotients.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context["page_titre"] = "Importer des quotients"
        context["box_titre"] = "Importer des quotients depuis l'API Particulier"
        context["box_introduction"] = "Récupérez automatiquement les quotients familiaux des familles allocataires de la CAF ou de la MSA grâce à l'API Particulier (réservée aux administrations, token à saisir dans le menu Paramétrage). Renseignez les paramètres de sélection des familles et cliquez sur le bouton Rechercher."
        context["form"] = kwargs.get("form", Formulaire(request=self.request))
        return context
