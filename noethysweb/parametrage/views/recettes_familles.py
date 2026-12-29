# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, datetime
from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.views.generic import TemplateView
from core.models import Activite, CategorieProduit, ComptaAssociationRecette, TypeCotisation
from core.utils import utils_historique, utils_structures
from core.views.base import CustomView
from comptabilite.utils import utils_compta, utils_recettes

CHAMPS = {"activite": "activite_id", "cotisation": "type_cotisation_id", "location": "categorie_produit_id"}


class View(CustomView, TemplateView):
    """ Associe les recettes des familles à une catégorie et à un poste analytique """
    menu_code = "recettes_familles"
    template_name = "parametrage/recettes_familles.html"

    def Get_objets(self):
        """ [(origine, titre du groupe, objets accessibles à l'utilisateur)] """
        return [
            ("activite", "Activités", Activite.objects.filter(structure__in=self.request.user.structures.all()).order_by("-date_fin", "nom")),
            ("cotisation", "Adhésions", TypeCotisation.objects.filter(utils_structures.Get_condition(self.request.user)).order_by("nom")),
            ("location", "Locations", CategorieProduit.objects.order_by("nom")),
        ]

    def Get_listes(self):
        return utils_compta.Get_categories(self.request.user, "credit"), utils_compta.Get_analytiques(self.request.user)

    def get_context_data(self, saisie=None, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context["page_titre"] = "Recettes familles"
        context["box_titre"] = "Associer les recettes"
        context["box_introduction"] = "Associez chaque activité, adhésion ou location à une catégorie et à un poste analytique. Ces recettes seront comptées dans les budgets qui utilisent la source « Recettes familles »."
        context["annee"] = annee = datetime.date.today().year
        debut_annee = datetime.date(annee, 1, 1)
        facture = utils_recettes.Get_facture(debut_annee, datetime.date(annee, 12, 31))
        associations = utils_recettes.Get_associations()
        categories, analytiques = self.Get_listes()

        # Suggestions selon les codes saisis dans le paramétrage des activités et des adhésions
        dict_analytiques = {texte.strip().lower(): analytique for analytique in analytiques for texte in (analytique.nom, analytique.abrege) if texte}
        dict_categories = {}
        for categorie in categories.select_related("compte_comptable"):
            if categorie.compte_comptable and categorie.compte_comptable.numero:
                dict_categories.setdefault(categorie.compte_comptable.numero.strip().lower(), categorie)

        groupes = []
        for origine, titre, objets in self.Get_objets():
            lignes = []
            for objet in objets:
                montant = facture.get((origine, objet.pk), (0, 0))[0]
                terminee = origine == "activite" and bool(objet.date_fin and objet.date_fin < debut_annee) and not montant
                lignes.append(self.Get_ligne(origine, objet.pk, objet.nom, self.Get_detail(origine, objet), montant, associations, saisie, terminee,
                                             dict_categories.get((getattr(objet, "code_comptable", None) or "").strip().lower()),
                                             dict_analytiques.get((getattr(objet, "code_analytique", None) or "").strip().lower())))
            if lignes:
                groupes.append({"titre": titre, "lignes": lignes})
        groupes.append({"titre": "Autres", "lignes": [self.Get_ligne("autre", 0, utils_recettes.LABEL_AUTRES, "Prestations saisies à la main dans les fiches familles", facture.get(("autre", 0), (0, 0))[0], associations, saisie)]})
        context["groupes"] = groupes

        # Les catégories et postes déjà utilisés restent proposés même s'ils ne sont plus accessibles
        utilisees = [associations[cle] for cle in associations]
        context["categories"] = sorted({(c.pk, c.nom) for c in list(categories) + [a.categorie for a in utilisees]}, key=lambda x: x[1].lower())
        context["analytiques"] = sorted({(a.pk, a.nom) for a in list(analytiques) + [a.analytique for a in utilisees]}, key=lambda x: x[1].lower())
        non_associes = [ligne for groupe in groupes for ligne in groupe["lignes"] if ligne["montant"] and not ligne["association"]]
        context["non_associes"] = {"nbre": len(non_associes), "montant": utils_compta.Formate(sum([ligne["montant"] for ligne in non_associes]))} if non_associes else None
        return context

    def Get_detail(self, origine="", objet=None):
        if origine == "activite":
            detail = "Activité illimitée"
            if objet.date_debut and objet.date_fin and objet.date_fin.year < 2999:
                detail = "Du %s au %s" % (objet.date_debut.strftime("%d/%m/%Y"), objet.date_fin.strftime("%d/%m/%Y"))
        elif origine == "cotisation":
            detail = objet.get_type_display()
        else:
            detail = "Catégorie de produits"
        codes = [(label, getattr(objet, champ, None)) for label, champ in (("code comptable", "code_comptable"), ("code analytique", "code_analytique"))]
        return ", ".join([detail] + ["%s : %s" % (label, code) for label, code in codes if code])

    def Get_ligne(self, origine="", pk=0, nom="", detail="", montant=0, associations={}, saisie=None, terminee=False, categorie=None, analytique=None):
        association, cle = associations.get((origine, pk)), "%s_%d" % (origine, pk)
        valeurs = {"categorie": association.categorie_id if association else None, "analytique": association.analytique_id if association else None}
        if saisie and cle in saisie:
            valeurs = saisie[cle]
        suggestion = {"categorie": categorie, "analytique": analytique} if not association and categorie and analytique else None
        return {"cle": cle, "nom": nom, "detail": detail, "montant": montant, "montant_texte": utils_compta.Formate(montant), "association": association, "terminee": terminee, "suggestion": suggestion, **valeurs}

    def post(self, request, *args, **kwargs):
        try:
            saisie = {str(cle): {champ: int(valeurs.get(champ) or 0) or None for champ in ("categorie", "analytique")} for cle, valeurs in json.loads(request.POST.get("associations") or "{}").items()}
        except (ValueError, TypeError, AttributeError):
            messages.add_message(request, messages.ERROR, "Les données transmises ne sont pas valides.")
            return HttpResponseRedirect(reverse("recettes_familles"))

        # Seuls les éléments accessibles à l'utilisateur sont modifiables
        accessibles = {"%s_%d" % (origine, pk): (origine, pk) for origine, titre, objets in self.Get_objets() for pk in objets.values_list("pk", flat=True)}
        accessibles["autre_0"] = ("autre", 0)
        associations = utils_recettes.Get_associations()
        categories, analytiques = self.Get_listes()
        idcategories, idanalytiques = set(categories.values_list("pk", flat=True)), set(analytiques.values_list("pk", flat=True))
        modifications = []
        for cle, valeurs in saisie.items():
            if cle not in accessibles:
                continue
            association = associations.get(accessibles[cle])
            actuelle = (association.categorie_id, association.analytique_id) if association else (None, None)
            nouvelle = (valeurs["categorie"], valeurs["analytique"])
            if nouvelle == actuelle:
                continue
            if bool(nouvelle[0]) != bool(nouvelle[1]):
                messages.add_message(request, messages.ERROR, "Sélectionnez à la fois une catégorie et un poste analytique, ou aucun des deux. Aucune modification n'a été enregistrée.")
                return self.render_to_response(self.get_context_data(saisie=saisie))
            if nouvelle[0] and (nouvelle[0] not in idcategories | {actuelle[0]} or nouvelle[1] not in idanalytiques | {actuelle[1]}):
                messages.add_message(request, messages.ERROR, "Une catégorie ou un poste analytique n'est plus disponible. Aucune modification n'a été enregistrée.")
                return self.render_to_response(self.get_context_data(saisie=saisie))
            modifications.append((accessibles[cle], nouvelle))

        with transaction.atomic():
            for (origine, pk), (idcategorie, idanalytique) in modifications:
                # Aucune origine renseignée pour les autres prestations
                filtre = Q(**{CHAMPS[origine]: pk}) if origine in CHAMPS else Q(activite__isnull=True, type_cotisation__isnull=True, categorie_produit__isnull=True)
                if not idcategorie:
                    ComptaAssociationRecette.objects.filter(filtre).delete()
                elif not ComptaAssociationRecette.objects.filter(filtre).update(categorie_id=idcategorie, analytique_id=idanalytique):
                    ComptaAssociationRecette.objects.create(categorie_id=idcategorie, analytique_id=idanalytique, **({CHAMPS[origine]: pk} if origine in CHAMPS else {}))
            if modifications:
                utils_historique.Ajouter(titre="Modification des associations des recettes familles", detail="%d élément%s" % (len(modifications), "s" if len(modifications) > 1 else ""), utilisateur=request.user)
        messages.add_message(request, messages.SUCCESS, "Associations enregistrées" if modifications else "Aucune modification à enregistrer")
        return HttpResponseRedirect(reverse("recettes_familles"))
