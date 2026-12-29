# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, logging, datetime, decimal, re
logger = logging.getLogger(__name__)
from django.urls import reverse_lazy, reverse
from django.db.models import Count, Exists, OuterRef, Q, Sum
from django.contrib import messages
from django.http import JsonResponse
from django.template.loader import render_to_string
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from core.views.mydatatableview import MyDatatable, columns, helpers
from core.views import crud
from core.models import ComptaOperation, CompteBancaire, ComptaVentilation, ComptaRecurrence, ComptaRecurrenceVentilation, ComptaReleve, ComptaTiers
from core.utils import utils_structures
from comptabilite.forms.operations_tresorerie import Formulaire
from comptabilite.forms.operations_tresorerie_lot import Formulaire as Formulaire_lot
from comptabilite.utils import utils_cloture, utils_compta, utils_operations, utils_periodes, utils_ventilation, utils_recurrences
from comptabilite.utils.utils_rapprochements import Protection_verrouillage
from comptabilite.views.liste_par_compte import Liste_par_compte, Trier_par_date


def Get_infos_tiers(request):
    """ Dernière opération du même type pour ce tiers : sert à préremplir le formulaire """
    try:
        idtiers = int(request.GET.get("idtiers") or 0)
    except ValueError:
        idtiers = 0
    utils_structures.Verifier(request, ComptaTiers, [idtiers])
    operation = ComptaOperation.objects.prefetch_related("comptaventilation_set").filter(
        utils_structures.Get_condition(request.user, "compte__structure"), tiers_id=idtiers, type=request.GET.get("type"), virement__isnull=True).order_by("-date", "-pk").first()
    if not operation:
        return JsonResponse({"operation": None})
    return JsonResponse({"operation": {
        "date": operation.date.strftime("%d/%m/%Y"), "libelle": operation.libelle, "mode": operation.mode_id, "montant": str(operation.montant),
        "ventilation": [{"analytique": v.analytique_id, "categorie": v.categorie_id, "montant": str(v.montant)} for v in operation.comptaventilation_set.all()]}})


def Modifier_lot(request):
    """ Modifie la catégorie, le poste analytique ou le tiers des opérations cochées """
    listepk = [int(pk) for pk in json.loads(request.POST.get("operations") or "[]")]
    utils_structures.Verifier(request, ComptaOperation, listepk, "compte__structure")
    if not listepk:
        return JsonResponse({"erreur": "Cochez au moins une opération."}, status=401)
    form = Formulaire_lot(request.POST, request=request)
    if not form.is_valid():
        return JsonResponse({"erreur": " ".join([str(erreur) for erreurs in form.errors.values() for erreur in erreurs])}, status=401)
    operations = ComptaOperation.objects.select_related("compte", "releve").prefetch_related("comptaventilation_set").filter(pk__in=listepk)
    nbre, ignorees = utils_operations.Modifier_lot(operations, utilisateur=request.user, categorie=form.cleaned_data["lot_categorie"], analytique=form.cleaned_data["lot_analytique"], tiers=form.cleaned_data["lot_tiers"])
    return JsonResponse(utils_operations.Get_bilan_lot(nbre, ignorees))


def Ajouter_document(request):
    """ Associe un justificatif à une opération """
    idoperation = int(request.POST["idoperation"])
    utils_structures.Verifier(request, ComptaOperation, [idoperation], "compte__structure")
    operation = ComptaOperation.objects.select_related("compte", "releve").filter(pk=idoperation).first()
    if not operation:
        return JsonResponse({"erreur": "Cette opération n'existe plus."}, status=401)
    erreur = utils_operations.Ajouter_justificatif(operation, request.FILES.get("fichier"), remplacer=request.POST.get("remplacer") == "1", utilisateur=request.user)
    return JsonResponse({"erreur": erreur}, status=401) if erreur else JsonResponse({"succes": True})


def Get_detail(request):
    """ Détail d'une opération, affiché sous sa ligne dans la liste """
    idoperation = int(request.POST["idoperation"])
    utils_structures.Verifier(request, ComptaOperation, [idoperation], "compte__structure")
    operation = ComptaOperation.objects.select_related("compte", "releve", "tiers", "mode", "depot", "recurrence", "virement__compte_debit", "virement__compte_credit").filter(pk=idoperation).first()
    if not operation:
        return JsonResponse({"erreur": "Cette opération n'existe plus."}, status=401)
    ventilations = [{"ventilation": v, "montant": utils_compta.Formate(v.montant)} for v in operation.comptaventilation_set.select_related("categorie", "analytique").order_by("pk")]
    return JsonResponse({"html": render_to_string("comptabilite/operations_tresorerie_detail.html", {
        "operation": operation, "ventilations": ventilations, "protection": utils_operations.Get_protection(operation)}, request=request)})


class Colonne_categorie(columns.TextColumn):
    """ Recherche dans les catégories et les postes analytiques sans jointure, pour ne pas dupliquer les lignes """
    def search(self, model, term, lookup_types=None):
        return Q(Exists(ComptaVentilation.objects.filter(Q(categorie__nom__icontains=term) | Q(analytique__nom__icontains=term), operation=OuterRef("pk"))))


class Colonne_montant(columns.TextColumn):
    """ Recherche par valeur : 620 trouve aussi 620,50 ; 620,5 ou 620.50 trouvent uniquement 620,50 """
    def search(self, model, term, lookup_types=None):
        if not re.fullmatch(r"\d{1,8}([.,]\d{1,2})?", term):
            return None
        montant = decimal.Decimal(term.replace(",", "."))
        if "," in term or "." in term:
            return Q(montant=montant)
        return Q(montant__gte=montant, montant__lt=montant + 1)


class Page(crud.Page):
    model = ComptaOperation
    chemin_structure = "compte__structure"
    url_liste = "operations_tresorerie_liste"
    url_modifier = "operations_tresorerie_modifier"
    url_supprimer = "operations_tresorerie_supprimer"
    url_ajouter_debit = "operations_tresorerie_ajouter_debit"
    url_ajouter_credit = "operations_tresorerie_ajouter_credit"
    description_liste = "Voici ci-dessous la liste des opérations de trésorerie."
    description_saisie = "Saisissez toutes les informations concernant l'opération à saisir et cliquez sur le bouton Enregistrer."
    objet_singulier = "une opération de trésorerie"
    objet_pluriel = "des opérations de trésorerie"

    def get_context_data(self, **kwargs):
        """ Context data spécial pour onglet """
        context = super(Page, self).get_context_data(**kwargs)
        if getattr(self, "type", None) == "debit":
            context["box_titre"] += " au débit"
        if getattr(self, "type", None) == "credit":
            context["box_titre"] += " au crédit"
        context["categorie"] = self.Get_categorie()
        context['label_categorie'] = "Compte"
        context['liste_categories'] = [(item.pk, item.nom) for item in CompteBancaire.objects.filter(Q(structure__in=self.request.user.structures.all()) | Q(structure__isnull=True)).order_by("nom")]
        if context['liste_categories']:
            context['boutons_liste'] = [
                {"label": "Ajouter un débit", "classe": "btn btn-success", "href": reverse_lazy(self.url_ajouter_debit, kwargs={'categorie': self.Get_categorie()}), "icone": "fa fa-plus"},
                {"label": "Ajouter un crédit", "classe": "btn btn-default", "href": reverse_lazy(self.url_ajouter_credit, kwargs={'categorie': self.Get_categorie()}), "icone": "fa fa-plus"},
                {"label": "Ajouter un virement", "classe": "btn btn-default", "href": reverse_lazy("virements_ajouter"), "icone": "fa fa-plus"}, ]
        else:
            context['box_introduction'] = "Vous pouvez saisir ici des opérations de trésorerie.<br><b>Vous devez avoir enregistré au moins un compte bancaire avant de pouvoir ajouter des opérations !</b>"
        return context

    def test_func_page(self):
        # Vérifie que l'utilisateur a une permission d'accéder à ce compte
        idcompte = self.Get_categorie()
        if idcompte and idcompte not in [compte.pk for compte in CompteBancaire.objects.filter(self.Get_condition_structure())]:
            return False
        return True

    def Get_categorie(self):
        idcompte = self.kwargs.get('categorie', None)
        if idcompte:
            return idcompte
        compte = CompteBancaire.objects.filter(self.Get_condition_structure()).order_by("nom")
        return compte[0].pk if compte else 0

    def get_form_kwargs(self, **kwargs):
        form_kwargs = super(Page, self).get_form_kwargs(**kwargs)
        form_kwargs["categorie"] = self.Get_categorie()
        form_kwargs["type"] = getattr(self, "type", None)
        form_kwargs["releve"] = self.Get_releve()
        return form_kwargs

    def Get_releve(self):
        """ Relevé depuis lequel l'opération est ajoutée (page Rapprochement bancaire) """
        idreleve = self.request.GET.get("releve", "")
        return ComptaReleve.objects.filter(pk=idreleve, compte_id=self.Get_categorie(), verrouille=False).first() if idreleve.isdigit() else None

    def get_success_url(self):
        """ Renvoie vers la liste après le formulaire """
        releve = self.Get_releve()
        url = self.url_liste
        if "SaveAndNew" in self.request.POST:
            # On conserve le type (débit ou crédit) de l'opération qui vient d'être enregistrée
            type_operation = getattr(self, "type", None) or self.object.type
            url = self.url_ajouter_credit if type_operation == "credit" else self.url_ajouter_debit
        elif releve:
            return reverse("rapprochements_consulter", kwargs={"pk": releve.pk})
        elif self.request.GET.get("retour") == "tous":
            # Opération ouverte depuis la liste de tous les comptes
            return reverse(url, kwargs={"categorie": 0})
        return reverse(url, kwargs={'categorie': self.Get_categorie()}) + ("?releve=%d" % releve.pk if releve else "")

    def form_valid(self, form):
        if getattr(self, "verbe_action", None) == "Supprimer":
            return super().form_valid(form)
        
        # Sauvegarde
        self.object = form.save()
        utils_ventilation.Enregistrer(ComptaVentilation.objects, form.cleaned_data["ventilation"], self.request, operation=self.object)

        # Création de l'opération récurrente
        frequence = form.cleaned_data.get("repetition")
        if frequence:
            recurrence = ComptaRecurrence.objects.create(
                type=self.object.type, compte=self.object.compte, libelle=self.object.libelle, tiers=self.object.tiers, mode=self.object.mode, montant=self.object.montant,
                frequence=frequence, date_debut=self.object.date, date_fin=form.cleaned_data.get("repetition_fin"), derniere_echeance=self.object.date)
            for ligne in form.cleaned_data["ventilation"]:
                ComptaRecurrenceVentilation.objects.create(recurrence=recurrence, categorie_id=ligne["categorie_id"], analytique_id=ligne["analytique_id"], montant=ligne["montant"])
            self.object.recurrence = recurrence
            self.object.save()
            if recurrence.prochaine_echeance:
                messages.add_message(self.request, messages.INFO, "L'opération sera de nouveau proposée le %s." % recurrence.prochaine_echeance.strftime("%d/%m/%Y"))

        # L'opération enregistrée peut être en dehors de la période affichée dans la liste
        periode = utils_periodes.Get_periode_memorisee(self.request.user)
        if not utils_periodes.Contient(periode, self.object.date):
            messages.add_message(self.request, messages.INFO, "L'opération du %s n'est pas visible dans la liste : la période affichée est « %s »." % (self.object.date.strftime("%d/%m/%Y"), periode["label"]))

        return super().form_valid(form)


class Liste(Liste_par_compte, Page, crud.Liste):
    model = ComptaOperation
    template_name = "comptabilite/operations_tresorerie.html"

    # Filtres rapides
    FILTRES = [("", "Toutes"), ("a_pointer", "À pointer"), ("sans_ventilation", "Sans ventilation"), ("sans_justificatif", "Sans justificatif")]

    def Get_condition_filtre(self, filtre=""):
        """ Les virements internes n'ont besoin ni de ventilation ni de justificatif """
        if filtre == "a_pointer":
            return Q(releve__isnull=True)
        if filtre == "sans_ventilation":
            return Q(virement__isnull=True, avec_ventilation=False)
        if filtre == "sans_justificatif":
            return Q(virement__isnull=True) & (Q(document="") | Q(document__isnull=True))
        return Q()

    def Get_operations(self):
        """ Opérations du compte, avec les filtres personnalisés de la liste """
        return ComptaOperation.objects.annotate(avec_ventilation=Exists(ComptaVentilation.objects.filter(operation=OuterRef("pk")))).filter(self.Get_condition_comptes() & self.Get_filtres("Q"))

    def get_queryset(self):
        return self.Get_operations().select_related("tiers", "mode", "releve", "compte").prefetch_related("comptaventilation_set__categorie", "comptaventilation_set__analytique").filter(
            self.Get_condition_periode(), self.Get_condition_filtre(self.Get_filtre()))

    def get_context_data(self, **kwargs):
        context = super(Liste, self).get_context_data(**kwargs)

        # Chiffres clés. Dans la liste de tous les comptes, un virement interne n'est ni une entrée ni une sortie
        comptes = list(utils_compta.Get_comptes(self.request.user)) if self.Est_tous_comptes() else [self.Get_categorie()]
        operations = ComptaOperation.objects.filter(self.Get_condition_comptes())
        mouvements = operations.filter(self.Get_condition_periode())
        if self.Est_tous_comptes():
            mouvements = mouvements.filter(virement__isnull=True)
        stats = mouvements.aggregate(entrees=Sum("montant", filter=Q(type="credit")), sorties=Sum("montant", filter=Q(type="debit")), nbre_entrees=Count("pk", filter=Q(type="credit")), nbre_sorties=Count("pk", filter=Q(type="debit")))
        entrees, sorties = stats["entrees"] or decimal.Decimal(0), stats["sorties"] or decimal.Decimal(0)
        context["chiffres"] = {
            "solde_jour": utils_compta.Formate(utils_compta.Get_solde_comptes(comptes, datetime.date.today())),
            "solde_pointe": utils_compta.Formate(utils_compta.Get_solde_comptes(comptes, pointe=True)),
            "solde_final": utils_compta.Formate(utils_compta.Get_solde_comptes(comptes)),
            "entrees": utils_compta.Formate(entrees), "nbre_entrees": stats["nbre_entrees"], "sorties": utils_compta.Formate(sorties), "nbre_sorties": stats["nbre_sorties"],
            "difference": utils_compta.Formate(entrees - sorties, signe=True), "difference_negative": entrees < sorties,
        }

        # Compte sans aucune opération : on propose de commencer par le solde initial
        context["proposer_solde_initial"] = not self.Est_tous_comptes() and bool(self.Get_categorie()) and not operations.exists() and CompteBancaire.objects.filter(pk=self.Get_categorie(), solde_initial__isnull=True).exists()

        # Modification par lot
        context["active_checkbox"] = True
        context["bouton_supprimer"] = False
        context["boutons_coches"] = json.dumps([{"id": "bouton_modifier_lot", "action": "afficher_modifier_lot()", "title": "Modifier les opérations cochées", "label": "<i class='fa fa-pencil margin-r-5'></i>Modifier"}])
        context["form_lot"] = Formulaire_lot(request=self.request)
        context["url_modifier_lot"] = reverse("ajax_operations_tresorerie_modifier_lot")
        context["extensions_justificatif"] = ",".join([".%s" % extension for extension in utils_operations.EXTENSIONS_JUSTIFICATIF])

        # Echéances à enregistrer
        if self.request.user.has_perm("core.operations_recurrentes_liste"):
            context["nbre_recurrentes"] = utils_recurrences.Get_a_enregistrer(self.request.user).count()
        return context

    class datatable_class(MyDatatable):
        filtres = ["idoperation", "type", "date", "libelle", "mode", "releve", "num_piece", "debit", "credit", "montant"]
        check = columns.CheckBoxSelectColumn(label="")
        pointee = columns.TextColumn("Pointée", sources=None, processor="Get_pointee")
        compte = columns.TextColumn("Compte", sources=["compte__nom"])
        libelle = columns.TextColumn("Libellé", sources=["libelle"], processor="Get_libelle")
        categorie = Colonne_categorie("Catégorie", sources=None, processor="Get_categorie")
        tiers = columns.TextColumn("Tiers", sources=["tiers__nom"])
        debit = Colonne_montant("Débit", sources=["montant"], processor="Get_montant_debit")
        credit = Colonne_montant("Crédit", sources=["montant"], processor="Get_montant_credit")
        solde = columns.TextColumn("Solde", sources=None, processor="Get_solde")
        document = columns.TextColumn("Justificatif", sources=None, processor="Get_document")
        actions = columns.TextColumn("Actions", sources=None, processor='Get_actions_speciales')

        class Meta:
            structure_template = MyDatatable.structure_template
            columns = ["check", "idoperation", "pointee", "date", "compte", "libelle", "tiers", "mode", "num_piece", "releve", "categorie", "debit", "credit", "solde", "document", "actions"]
            hidden_columns = ["idoperation", "tiers", "mode", "num_piece", "releve", "solde"]
            ordering = ["-date"]
            processors = {
                "date": helpers.format_date('%d/%m/%Y'),
            }
            labels = {
                "mode": "Mode",
                "num_piece": "N° Pièce",
                "releve": "Relevé",
            }

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            # Le compte n'est utile que dans la liste de tous les comptes
            self.columns["compte"].visible = kwargs["view"].Est_tous_comptes()

        def sort(self, queryset):
            return Trier_par_date(super().sort(queryset))

        def _get_current_page(self):
            """ Calcule le solde du compte après chaque opération de la page """
            lignes = list(super()._get_current_page())
            self.soldes = {}
            view = self.config["view"] if "view" in self.config else self.view
            if lignes and not view.Est_tous_comptes():
                debut, fin = min((ligne.date, ligne.pk) for ligne in lignes), max((ligne.date, ligne.pk) for ligne in lignes)
                operations = ComptaOperation.objects.filter(compte_id=lignes[0].compte_id)
                solde = utils_compta.Get_solde_initial([lignes[0].compte_id]) + utils_compta.Get_solde(operations.filter(Q(date__lt=debut[0]) | Q(date=debut[0], pk__lt=debut[1])))
                for pk, date, type_operation, montant in operations.filter(date__range=(debut[0], fin[0])).order_by("date", "pk").values_list("pk", "date", "type", "montant"):
                    if (date, pk) >= debut:
                        solde += montant if type_operation == "credit" else -montant
                        self.soldes[pk] = solde
            return lignes

        def Get_solde(self, instance, **kwargs):
            return "%0.2f" % self.soldes[instance.pk] if instance.pk in self.soldes else ""

        def Get_pointee(self, instance, **kwargs):
            if instance.releve_id:
                return format_html("<span role='img' aria-label='Pointée' title='{}'><i class='fa fa-check-circle cpt-pointage-oui'></i><span class='cpt-export'>Pointée</span></span>", "Pointée : %s" % instance.releve.nom)
            return mark_safe("<span role='img' aria-label='À pointer' title='À pointer'><i class='fa fa-circle-o cpt-pointage-non'></i><span class='cpt-export'>À pointer</span></span>")

        def Get_libelle(self, instance, **kwargs):
            """ Le séparateur n'est visible que dans les exports """
            details = " · ".join([str(valeur) for valeur in (instance.tiers, instance.mode) if valeur] or (["Virement interne"] if instance.virement_id else []))
            details = format_html("<span class='cpt-export'> - </span><span class='cpt-ligne2'>{}</span>", details) if details else ""
            return format_html("<button type='button' class='cpt-ouvrir' aria-expanded='false' title='Afficher le détail'>{}</button>{}", instance.libelle, details)

        def Get_categorie(self, instance, **kwargs):
            ventilations = list(instance.comptaventilation_set.all())
            if not ventilations:
                return "" if instance.virement_id else mark_safe("<span class='badge text-bg-warning'>Sans ventilation</span>")

            def Resumer(noms, pluriel):
                noms = list(dict.fromkeys(noms))
                return noms[0] if len(noms) == 1 else "%d %s" % (len(noms), pluriel)

            return format_html("{}<span class='cpt-export'> - </span><span class='cpt-ligne2'>{}</span>", Resumer([v.categorie.nom for v in ventilations], "catégories"), Resumer([v.analytique.nom for v in ventilations], "postes analytiques"))

        def Get_montant_debit(self, instance, **kwargs):
            if instance.type == "debit":
                return "%0.2f" % instance.montant
            return None

        def Get_montant_credit(self, instance, **kwargs):
            if instance.type == "credit":
                return "%0.2f" % instance.montant
            return None

        def Get_document(self, instance, **kwargs):
            if instance.document:
                return self.Create_bouton(url=instance.document.url, title="Afficher le justificatif", icone="fa-paperclip", args="target='_blank' data-justificatif='1'")
            if instance.virement_id:
                return ""
            return format_html("<button type='button' class='btn btn-xs cpt-joindre' title='Joindre un justificatif : cliquez ou déposez le fichier sur la ligne' aria-label='Joindre un justificatif' onclick='choisir_justificatif({})'><i class='fa fa-fw fa-plus'></i></button>", str(instance.pk))

        def Get_cloture(self, instance):
            if not hasattr(self, "dates_cloture"):
                self.dates_cloture = utils_cloture.Get_dates()
            date_cloture = self.dates_cloture.get(instance.compte_id)
            return bool(date_cloture and instance.date <= date_cloture)

        def Get_actions_speciales(self, instance, *args, **kwargs):
            """ Inclut la catégorie dans les boutons d'actions """
            view = kwargs["view"]
            retour = "?retour=tous" if view.Est_tous_comptes() else ""
            dupliquer = self.Create_bouton_dupliquer(url="%s?dupliquer=%d%s" % (reverse(view.url_ajouter_credit if instance.type == "credit" else view.url_ajouter_debit, args=[instance.compte_id]), instance.pk, "&retour=tous" if retour else ""))
            protection = "Exercice clos" if self.Get_cloture(instance) else ("Relevé verrouillé" if instance.releve and instance.releve.verrouille else None)
            if protection:
                cadenas = format_html("<span class='btn btn-xs' role='img' title='{}' aria-label='{}'><i class='fa fa-fw fa-lock'></i></span>", protection, protection)
                return self.Create_boutons_actions([cadenas] + ([] if instance.virement_id else [dupliquer]))
            if instance.virement_id:
                html = [
                    self.Create_bouton_modifier(url=reverse("virements_modifier", args=[instance.virement_id])),
                    self.Create_bouton_supprimer(url=reverse("virements_supprimer", args=[instance.virement_id])),
                ]
            else:
                html = [
                    self.Create_bouton_modifier(url=reverse(view.url_modifier, args=[instance.compte_id, instance.pk]) + retour),
                    dupliquer,
                    self.Create_bouton_supprimer(url=reverse(view.url_supprimer, args=[instance.compte_id, instance.pk]) + retour),
                ]
            return self.Create_boutons_actions(html)


class Ajouter(Page, crud.Ajouter):
    form_class = Formulaire
    type = "debit"

    def get_form_kwargs(self, **kwargs):
        form_kwargs = super(Ajouter, self).get_form_kwargs(**kwargs)
        # Duplication d'une opération existante du même compte
        idoperation = self.request.GET.get("dupliquer", "")
        if idoperation.isdigit():
            form_kwargs["modele"] = ComptaOperation.objects.filter(pk=idoperation, compte_id=self.Get_categorie(), type=self.type, virement__isnull=True).first()
        return form_kwargs


class Modifier(Protection_verrouillage, Page, crud.Modifier):
    form_class = Formulaire


class Supprimer(Protection_verrouillage, Page, crud.Supprimer):
    pass
