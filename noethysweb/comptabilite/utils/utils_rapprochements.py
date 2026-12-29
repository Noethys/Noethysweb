# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import calendar, datetime, decimal, re
from django.contrib import messages
from django.db import transaction
from django.db.models import Q, Sum
from django.http import HttpResponseRedirect
from django.urls import reverse
from core.models import ComptaOperation, ComptaVirement, ComptaReleve, CompteBancaire
from comptabilite.utils import utils_cloture, utils_compta


@transaction.atomic
def Affecter_releve(operations=[], releve=None):
    """ Associe des opérations à un relevé bancaire (ou les en retire si releve=None).
    Le relevé est également reporté sur les virements dont sont issues ces opérations. """
    for operation in operations:
        operation.releve = releve
        if operation.virement_id:
            champ = "releve_debit" if operation.type == "debit" else "releve_credit"
            ComptaVirement.objects.filter(pk=operation.virement_id).update(**{champ: releve})
    ComptaOperation.objects.bulk_update(operations, ["releve"], batch_size=50)


def Get_solde_debut(releve=None):
    """ Solde saisi ou, à défaut, solde de fin du relevé précédent ou solde initial du compte et total des opérations déjà pointées sur les relevés précédents """
    if releve.solde_debut is not None:
        return releve.solde_debut
    precedents = ComptaReleve.objects.filter(compte_id=releve.compte_id, date_debut__lt=releve.date_debut).exclude(pk=releve.pk)
    precedent = precedents.order_by("-date_debut", "-pk").first()
    if precedent and precedent.solde_fin is not None:
        return precedent.solde_fin
    return utils_compta.Get_solde_initial([releve.compte_id]) + utils_compta.Get_solde(ComptaOperation.objects.filter(releve__in=precedents))


def Get_stats(releve=None):
    """ Soldes du relevé """
    pointees = ComptaOperation.objects.filter(releve=releve)
    mouvements = utils_compta.Get_solde(pointees)
    solde_debut = Get_solde_debut(releve)
    solde_pointe = solde_debut + mouvements
    ecart = releve.solde_fin - solde_pointe if releve.solde_fin is not None else None
    return {
        "nbre_pointees": pointees.count(),
        "mouvements": utils_compta.Formate(mouvements, signe=True),
        "solde_debut": utils_compta.Formate(solde_debut),
        "solde_pointe": utils_compta.Formate(solde_pointe),
        "solde_fin": utils_compta.Formate(releve.solde_fin) if releve.solde_fin is not None else None,
        "ecart": utils_compta.Formate(ecart, signe=True) if ecart is not None else None,
        "equilibre": ecart is not None and ecart == decimal.Decimal(0),
    }


def Get_ecarts(releves=[]):
    """ Ecart de chaque relevé, avec les mêmes règles que Get_stats mais en trois requêtes : {idreleve: écart ou None sans solde de fin} """
    idcomptes = {releve.compte_id for releve in releves}
    mouvements = {ligne["releve"]: (ligne["credit"] or decimal.Decimal(0)) - (ligne["debit"] or decimal.Decimal(0)) for ligne in
                  ComptaOperation.objects.filter(releve__compte__in=idcomptes).order_by().values("releve").annotate(credit=Sum("montant", filter=Q(type="credit")), debit=Sum("montant", filter=Q(type="debit")))}
    soldes_initiaux = dict(CompteBancaire.objects.filter(pk__in=idcomptes, solde_initial__isnull=False).values_list("pk", "solde_initial"))
    precedents = {idcompte: [] for idcompte in idcomptes}
    for releve in ComptaReleve.objects.filter(compte__in=idcomptes).order_by("date_debut", "pk"):
        precedents[releve.compte_id].append(releve)
    ecarts = {}
    for releve in releves:
        if releve.solde_fin is None:
            ecarts[releve.pk] = None
            continue
        solde_debut = releve.solde_debut
        if solde_debut is None:
            anterieurs = [r for r in precedents[releve.compte_id] if r.date_debut < releve.date_debut and r.pk != releve.pk]
            solde_debut = anterieurs[-1].solde_fin if anterieurs and anterieurs[-1].solde_fin is not None else sum([mouvements.get(r.pk, 0) for r in anterieurs], soldes_initiaux.get(releve.compte_id, decimal.Decimal(0)))
        ecarts[releve.pk] = (releve.solde_fin - solde_debut - mouvements.get(releve.pk, 0)).quantize(decimal.Decimal("0.01"))
    return ecarts


NOMS_MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")


def Get_valeurs_suivantes(releve=None):
    """ Valeurs proposées pour le relevé qui suit : même compte, période suivante de même durée """
    date_debut = releve.date_fin + datetime.timedelta(days=1)
    if releve.date_debut.day == 1 and date_debut.day == 1:
        # Mois entiers : on conserve le nombre de mois
        nbre_mois = (releve.date_fin.year - releve.date_debut.year) * 12 + releve.date_fin.month - releve.date_debut.month
        annee, mois = divmod(date_debut.year * 12 + date_debut.month - 1 + nbre_mois, 12)
        date_fin = datetime.date(annee, mois + 1, calendar.monthrange(annee, mois + 1)[1])
    else:
        date_fin = date_debut + (releve.date_fin - releve.date_debut)

    # Le mois et l'année du nom sont décalés : Relevé décembre 2026 devient Relevé janvier 2027. Sinon, un numéro final est augmenté de 1
    ancien, nouveau = "%s %d" % (NOMS_MOIS[releve.date_debut.month - 1], releve.date_debut.year), "%s %d" % (NOMS_MOIS[date_debut.month - 1], date_debut.year)
    nom = re.sub(re.escape(ancien), lambda texte: nouveau.capitalize() if texte.group()[0].isupper() else nouveau, releve.nom, flags=re.IGNORECASE)
    if nom == releve.nom:
        nom = re.sub(r"(\d{1,3})$", lambda texte: str(int(texte.group()) + 1).zfill(len(texte.group())), releve.nom)
    return {"compte": releve.compte_id, "date_debut": date_debut, "date_fin": date_fin, "nom": nom if nom != releve.nom else ""}


def Est_dernier(releve=None):
    """ Indique si aucun relevé du compte ne commence après celui-ci """
    return not ComptaReleve.objects.filter(compte_id=releve.compte_id, date_debut__gt=releve.date_debut).exists()


class Protection_verrouillage():
    """ A placer en premier dans les pages de modification et de suppression : bloque les données d'un relevé verrouillé ou d'un exercice clos.
    La page peut surcharger Get_releves_proteges (relevés à contrôler). """
    def Get_releves_proteges(self):
        objet = self.get_object()
        if isinstance(objet, ComptaReleve):
            return [objet]
        if isinstance(objet, ComptaVirement):
            return [operation.releve for operation in (objet.operation_debit, objet.operation_credit) if operation]
        return [getattr(objet, "releve", None)]

    def Verifier_verrouillage(self):
        for releve in self.Get_releves_proteges():
            if releve and releve.verrouille:
                messages.add_message(self.request, messages.ERROR, "Action impossible : le relevé '%s' est verrouillé. Déverrouillez-le depuis la page Rapprochement bancaire." % releve.nom)
                return HttpResponseRedirect(self.Get_url_verrouillage())
        message = utils_cloture.Get_blocage(self.get_object(), suppression=getattr(self, "verbe_action", None) == "Supprimer")
        if message:
            messages.add_message(self.request, messages.ERROR, "Action impossible : %s" % message)
            return HttpResponseRedirect(self.Get_url_verrouillage())
        return None

    def Get_url_verrouillage(self):
        if "categorie" in self.kwargs:
            return reverse(self.url_liste, kwargs={"categorie": self.kwargs["categorie"]})
        return reverse(self.url_liste)

    def get(self, request, *args, **kwargs):
        return self.Verifier_verrouillage() or super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        return self.Verifier_verrouillage() or super().post(request, *args, **kwargs)
