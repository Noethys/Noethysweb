# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, decimal, datetime
from django.contrib import messages
from django.db import transaction
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.views.generic import TemplateView
from core.models import ComptaReleve, ComptaOperation, ComptaVentilation
from core.views.base import CustomView
from comptabilite.utils import utils_cloture, utils_import_releve, utils_rapprochements, utils_compta


class View(CustomView, TemplateView):
    menu_code = "rapprochements_liste"
    model = ComptaReleve
    chemin_structure = "compte__structure"
    template_name = "comptabilite/rapprochements_import.html"

    def get(self, request, *args, **kwargs):
        return self.Verifier_releve() or super().get(request, *args, **kwargs)

    def Verifier_releve(self):
        self.releve = ComptaReleve.objects.select_related("compte").get(pk=self.kwargs["pk"])
        if self.releve.verrouille:
            messages.add_message(self.request, messages.ERROR, "Ce relevé est verrouillé.")
            return self.Retour()

    def Retour(self):
        return HttpResponseRedirect(reverse("rapprochements_consulter", args=[self.kwargs["pk"]]))

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context["page_titre"] = "Rapprochement bancaire"
        context["box_titre"] = "Importer le fichier de la banque"
        context["box_introduction"] = "Chaque ligne de la banque est rapprochée d'une opération du même montant et de date proche. Vérifiez les propositions puis validez." if "lignes" in context \
            else "Téléchargez le relevé depuis le site de votre banque au format OFX (recommandé) ou CSV, puis sélectionnez-le ici."
        context["releve"] = self.releve
        return context

    def post(self, request, *args, **kwargs):
        retour = self.Verifier_releve()
        if retour:
            return retour
        if "lignes" in request.POST:
            return self.Valider()
        return self.Analyser()

    def Analyser(self):
        fichier = self.request.FILES.get("fichier")
        try:
            if not fichier:
                raise utils_import_releve.Erreur_import("Sélectionnez un fichier.")
            resultat = utils_import_releve.Lire_fichier(fichier, self.releve.compte)
            lignes = [ligne for ligne in resultat["lignes"] if self.releve.date_debut <= ligne["date"] <= self.releve.date_fin]
            if not lignes:
                raise utils_import_releve.Erreur_import("Aucune opération du fichier n'est comprise dans la période du relevé (%s au %s)." % (self.releve.date_debut.strftime("%d/%m/%Y"), self.releve.date_fin.strftime("%d/%m/%Y")))
        except utils_import_releve.Erreur_import as erreur:
            messages.add_message(self.request, messages.ERROR, str(erreur))
            return self.render_to_response(self.get_context_data())

        lignes.sort(key=lambda ligne: ligne["date"])
        absentes = utils_import_releve.Rapprocher(self.releve, lignes)
        habitudes = utils_import_releve.Get_habitudes(self.releve.compte)
        date_cloture, date_ouverture = utils_cloture.Get_date(self.releve.compte_id), self.releve.compte.date_solde_initial
        for ligne in lignes:
            # Une opération ne peut pas être créée dans un exercice clos
            if ligne["etat"] == "creer" and date_cloture and ligne["date"] <= date_cloture:
                ligne["etat"] = "clos"
            elif ligne["etat"] == "creer" and date_ouverture and ligne["date"] < date_ouverture:
                ligne["etat"] = "anterieur"
            type_operation = "credit" if ligne["montant"] > 0 else "debit"
            ligne["type"] = type_operation
            ligne["montant_texte"] = utils_compta.Formate(ligne["montant"], signe=True)
            ligne["habitude"] = habitudes.get((type_operation, utils_import_releve.Normaliser(ligne["libelle"])))
            ligne["coche"] = ligne["etat"] == "trouvee" or (ligne["etat"] == "creer" and bool(ligne["habitude"]))
            ligne["valeur"] = json.dumps({"date": str(ligne["date"]), "libelle": ligne["libelle"], "montant": str(ligne["montant"]), "numero": ligne["numero"]})

        # Le solde du fichier n'est repris que s'il correspond à la fin du relevé
        solde = resultat["solde"]
        if any(ligne["date"] > self.releve.date_fin for ligne in resultat["lignes"]) or (resultat["date_solde"] and resultat["date_solde"] < lignes[-1]["date"]):
            solde = None
        return self.render_to_response(self.get_context_data(
            nom_fichier=fichier.name, lignes=lignes, nbre_ignorees=len(resultat["lignes"]) - len(lignes), solde=solde, solde_texte=utils_compta.Formate(solde),
            absentes=[{"operation": op, "montant": utils_compta.Formate(op.montant)} for op in absentes],
            categories_debit=utils_compta.Get_categories(self.request.user, "debit"), categories_credit=utils_compta.Get_categories(self.request.user, "credit"),
            analytiques=utils_compta.Get_analytiques(self.request.user)))

    def Valider(self):
        try:
            nbre_pointees, nbre_creees = self.Enregistrer(json.loads(self.request.POST["lignes"]))
        except (ValueError, KeyError, TypeError, decimal.InvalidOperation):
            messages.add_message(self.request, messages.ERROR, "Les données transmises ne sont pas valides. Recommencez l'import.")
            return self.Retour()
        except utils_import_releve.Erreur_import as erreur:
            messages.add_message(self.request, messages.ERROR, "%s Aucune ligne n'a été enregistrée." % erreur)
            return self.Retour()
        messages.add_message(self.request, messages.SUCCESS, "%d opération%s pointée%s, dont %d créée%s" % (
            nbre_pointees, "s" if nbre_pointees > 1 else "", "s" if nbre_pointees > 1 else "", nbre_creees, "s" if nbre_creees > 1 else ""))
        return self.Retour()

    @transaction.atomic
    def Enregistrer(self, lignes):
        idcategories = {type_operation: set(utils_compta.Get_categories(self.request.user, type_operation).values_list("pk", flat=True)) for type_operation in ("debit", "credit")}
        idanalytiques = set(utils_compta.Get_analytiques(self.request.user).values_list("pk", flat=True))
        habitudes = utils_import_releve.Get_habitudes(self.releve.compte)
        date_cloture = utils_cloture.Get_date(self.releve.compte_id)
        operations, nbre_creees = {}, 0

        for ligne in lignes:
            montant = decimal.Decimal(ligne["montant"])
            date = datetime.datetime.strptime(ligne["date"], "%Y-%m-%d").date()
            type_operation = "credit" if montant > 0 else "debit"

            if ligne.get("idoperation"):
                # Opération existante
                operation = ComptaOperation.objects.filter(pk=int(ligne["idoperation"]), compte_id=self.releve.compte_id, releve__isnull=True).first()
                if not operation or utils_import_releve.Get_signe(operation) != montant:
                    raise utils_import_releve.Erreur_import("L'opération associée à la ligne '%s' a été modifiée entre-temps." % ligne["libelle"])
                if operation.pk in operations:
                    raise utils_import_releve.Erreur_import("L'opération '%s' est associée à plusieurs lignes de la banque." % operation.libelle)
            else:
                # Nouvelle opération
                if utils_cloture.Est_clos(self.releve.compte_id, date) and not (date_cloture and date <= date_cloture):
                    raise utils_import_releve.Erreur_import("La ligne '%s' ne peut pas être créée car sa date est antérieure au solde initial du compte." % ligne["libelle"])
                if date_cloture and date <= date_cloture:
                    raise utils_import_releve.Erreur_import("La ligne '%s' ne peut pas être créée car sa date est comprise dans un exercice clos." % ligne["libelle"])
                categorie, analytique = int(ligne.get("categorie") or 0), int(ligne.get("analytique") or 0)
                if not montant or categorie not in idcategories[type_operation] or analytique not in idanalytiques:
                    raise utils_import_releve.Erreur_import("Sélectionnez une catégorie et un poste analytique pour la ligne '%s'." % ligne["libelle"])
                habitude = habitudes.get((type_operation, utils_import_releve.Normaliser(ligne["libelle"])), {})
                operation = ComptaOperation.objects.create(type=type_operation, date=date, libelle=ligne["libelle"][:200] or "Opération bancaire", montant=abs(montant), compte_id=self.releve.compte_id,
                                                           num_piece=(ligne.get("numero") or "")[:200] or None, tiers_id=habitude.get("tiers"), mode_id=habitude.get("mode"))
                ComptaVentilation.objects.create(operation=operation, categorie_id=categorie, analytique_id=analytique, montant=abs(montant), date_budget=date)
                nbre_creees += 1
            operations[operation.pk] = operation

        utils_rapprochements.Affecter_releve(operations=list(operations.values()), releve=self.releve)

        # Solde de fin lu dans le fichier
        if self.request.POST.get("solde") and self.releve.solde_fin is None:
            self.releve.solde_fin = decimal.Decimal(self.request.POST["solde"])
            self.releve.save()
        return len(operations), nbre_creees
