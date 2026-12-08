#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging
logger = logging.getLogger(__name__)
from django.db import transaction
from django.db.models import Q
from core.models import Activite, Ouverture, Consommation, Evenement, Remplissage, UniteRemplissage
from outils.views.procedures import BaseProcedure

TAILLE_LOT = 1000


class Procedure(BaseProcedure):
    """
    Supprime les ouvertures qui remplissent les 3 conditions suivantes :
        1. Aucune consommation n'est enregistrée sur l'ouverture (même date, unité et groupe)
        2. Aucun événement n'est enregistré sur l'ouverture (même date, unité et groupe)
        3. L'ouverture est en dehors des dates de validité de l'activité

    Supprime également les remplissages devenus obsolètes :
        - situés en dehors des dates de validité de l'activité
        - et sans aucune ouverture restante à cette date pour les unités de conso associées
          à l'unité de remplissage (et pour le groupe si le remplissage concerne un groupe)

    Utilisation :
        supprimer_ouvertures --simulation         -> Affiche les éléments concernés sans les supprimer
        supprimer_ouvertures                      -> Supprime les éléments concernés
        supprimer_ouvertures --activite 12        -> Limite le traitement à l'activité ID12
    """

    def Arguments(self, parser=None):
        parser.add_argument("--simulation", action="store_true", dest="simulation", default=False, help="Afficher les éléments concernés sans les supprimer")
        parser.add_argument("--activite", type=int, dest="activite", default=None, help="ID de l'activité à traiter")

    def Executer(self, variables=None):
        # Seules les activités ayant au moins une date de validité sont concernées
        activites = Activite.objects.filter(Q(date_debut__isnull=False) | Q(date_fin__isnull=False)).order_by("nom")
        if variables.activite:
            activites = activites.filter(pk=variables.activite)

        recap, ids_ouvertures, ids_remplissages = [], [], []
        for activite in activites:
            resultat = self.Analyser_activite(activite)
            if resultat["ouvertures"] or resultat["remplissages"]:
                recap.append((activite, resultat))
                ids_ouvertures.extend(resultat["ouvertures"])
                ids_remplissages.extend(resultat["remplissages"])

        if not recap:
            return "Aucune ouverture ni aucun remplissage à supprimer."

        # Suppression
        if variables.simulation:
            message = f"<p><b>Simulation :</b> {len(ids_ouvertures)} ouverture(s) et {len(ids_remplissages)} remplissage(s) seraient supprimés. " \
                      f"Relancez la commande sans --simulation pour les supprimer.</p>"
        else:
            with transaction.atomic():
                nbre_ouvertures = Supprimer_par_lots(Ouverture, ids_ouvertures)
                nbre_remplissages = Supprimer_par_lots(Remplissage, ids_remplissages)
            logger.debug("Procédure supprimer_ouvertures : %d ouvertures et %d remplissages supprimés." % (nbre_ouvertures, nbre_remplissages))
            message = f"<p><b>{nbre_ouvertures} ouverture(s) et {nbre_remplissages} remplissage(s) supprimé(s).</b></p>"

        # Tableau récapitulatif
        lignes = []
        for activite, resultat in recap:
            lignes.append(f"""
                <tr>
                    <td>{activite.nom} (ID{activite.pk})</td>
                    <td>{Formate_date(activite.date_debut)} - {Formate_date(activite.date_fin)}</td>
                    <td>{Formate_date(resultat["date_min"])} - {Formate_date(resultat["date_max"])}</td>
                    <td>{len(resultat["ouvertures"])}</td>
                    <td>{len(resultat["remplissages"])}</td>
                </tr>
            """)
        headers = "<th>Activité</th><th>Validité de l'activité</th><th>Période concernée</th><th>Ouvertures</th><th>Remplissages</th>"
        return "%s<table class='table table-bordered text-center table-valign-middle'><tr>%s</tr>%s</table>" % (message, headers, "".join(lignes))

    def Analyser_activite(self, activite):
        # Condition : en dehors de la période de validité
        condition = Q()
        if activite.date_debut:
            condition |= Q(date__lt=activite.date_debut)
        if activite.date_fin:
            condition |= Q(date__gt=activite.date_fin)

        # Toutes les requêtes sont filtrées sur activite_id (indexé) puis sur les dates hors validité
        ouvertures = list(Ouverture.objects.filter(condition, activite_id=activite.pk).values_list("pk", "date", "unite_id", "groupe_id"))
        remplissages = list(Remplissage.objects.filter(condition, activite_id=activite.pk).values_list("pk", "date", "unite_remplissage_id", "groupe_id"))
        if not ouvertures and not remplissages:
            return {"ouvertures": [], "remplissages": []}

        # Ouvertures occupées par une conso ou un événement
        conso_groupe, conso_sans_groupe = set(), set()
        evenements = set()
        if ouvertures:
            for date, idunite, idgroupe in Consommation.objects.filter(condition, activite_id=activite.pk).values_list("date", "unite_id", "groupe_id").distinct():
                if idgroupe:
                    conso_groupe.add((date, idunite, idgroupe))
                else:
                    # Une conso sans groupe protège par précaution toutes les ouvertures de l'unité à cette date
                    conso_sans_groupe.add((date, idunite))
            evenements = set(Evenement.objects.filter(condition, activite_id=activite.pk).values_list("date", "unite_id", "groupe_id").distinct())

        ids_ouvertures = []
        restantes_groupe, restantes = set(), set()
        for idouverture, date, idunite, idgroupe in ouvertures:
            cle = (date, idunite, idgroupe)
            if cle in conso_groupe or (date, idunite) in conso_sans_groupe or cle in evenements:
                restantes_groupe.add(cle)
                restantes.add((date, idunite))
            else:
                ids_ouvertures.append(idouverture)

        # Remplissages sans ouverture restante sur les unités associées
        ids_remplissages = []
        if remplissages:
            unites_remplissage = {}
            for idunite_remplissage, idunite in UniteRemplissage.unites.through.objects.filter(
                    uniteremplissage__activite_id=activite.pk).values_list("uniteremplissage_id", "unite_id"):
                unites_remplissage.setdefault(idunite_remplissage, set()).add(idunite)

            for idremplissage, date, idunite_remplissage, idgroupe in remplissages:
                unites = unites_remplissage.get(idunite_remplissage, set())
                if idgroupe:
                    couvert = any((date, idunite, idgroupe) in restantes_groupe for idunite in unites)
                else:
                    couvert = any((date, idunite) in restantes for idunite in unites)
                if not couvert:
                    ids_remplissages.append(idremplissage)

        # Période concernée
        set_ouvertures, set_remplissages = set(ids_ouvertures), set(ids_remplissages)
        dates = [date for idouverture, date, *_ in ouvertures if idouverture in set_ouvertures]
        dates += [date for idremplissage, date, *_ in remplissages if idremplissage in set_remplissages]
        return {"ouvertures": ids_ouvertures, "remplissages": ids_remplissages,
                "date_min": min(dates) if dates else None, "date_max": max(dates) if dates else None}


def Supprimer_par_lots(modele, ids):
    total = 0
    for i in range(0, len(ids), TAILLE_LOT):
        nbre, _ = modele.objects.filter(pk__in=ids[i:i + TAILLE_LOT]).delete()
        total += nbre
    return total


def Formate_date(date):
    return date.strftime("%d/%m/%Y") if date else "-"
