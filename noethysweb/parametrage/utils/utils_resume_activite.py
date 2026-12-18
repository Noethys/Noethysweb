# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Résumé d'une activité : état, inscriptions, prochaines ouvertures, paramétrage et points à vérifier """

import datetime
from django.db.models import Q
from django.urls import reverse
from core.models import Agrement, CategorieTarif, Evenement, Groupe, Inscription, NomTarif, Ouverture, PortailPeriode, ResponsableActivite, Unite, UniteRemplissage
from core.utils import utils_dates
from parametrage.utils import utils_calendrier_ouvertures, utils_vue_tarifs

NBRE_PROCHAINES_DATES = 4
NBRE_MOIS_MAX = 18
NBRE_NOMS_MAX = 5
MOIS = utils_vue_tarifs.MOIS


def Pluriel(nbre, singulier, pluriel=None):
    return "%d %s" % (nbre, singulier if nbre < 2 else (pluriel or singulier + "s"))


def Formate_noms(noms):
    """ Liste de noms, abrégée si elle est trop longue """
    noms = list(noms)
    if len(noms) > NBRE_NOMS_MAX:
        return "%s et %d autres" % (", ".join(noms[:NBRE_NOMS_MAX - 1]), len(noms) - NBRE_NOMS_MAX + 1)
    return ", ".join(noms)


class Resume():
    def __init__(self, activite=None):
        self.activite = activite
        self.aujourdhui = datetime.date.today()
        self.illimitee = not activite.date_fin or activite.date_fin.year == 2999
        self.terminee = not activite.Is_active()
        self.groupes = list(Groupe.objects.filter(activite=activite).order_by("ordre"))
        self.unites = list(Unite.objects.filter(activite=activite).order_by("ordre"))
        self.unites_remplissage = list(UniteRemplissage.objects.prefetch_related("unites").filter(activite=activite).order_by("ordre"))
        self.categories = list(CategorieTarif.objects.filter(activite=activite).order_by("nom"))
        self.noms_tarifs = list(NomTarif.objects.filter(activite=activite).order_by("nom"))
        self.responsables = list(ResponsableActivite.objects.filter(activite=activite).order_by("-defaut", "nom"))
        self.agrements = list(Agrement.objects.filter(activite=activite).order_by("date_debut"))
        self.periodes = list(PortailPeriode.objects.filter(activite=activite).order_by("date_debut"))
        self.vue_tarifs = utils_vue_tarifs.Vue(idactivite=activite.pk)
        self.dates = list(Ouverture.objects.filter(activite=activite).order_by("date").values_list("date", flat=True).distinct())
        self.dates_avenir = [date for date in self.dates if date >= self.aujourdhui]
        self.inscriptions = list(Inscription.objects.filter(activite=activite).values_list("groupe_id", "statut", "date_debut", "date_fin"))
        # Une seule lecture du calendrier à venir, partagée par les prochaines ouvertures et les points à vérifier
        self.consultation = utils_calendrier_ouvertures.Consultation(activite, self.aujourdhui, self.dates_avenir[-1]) if self.dates_avenir and not self.terminee else None

    def Url(self, nom):
        return reverse(nom) if nom == "suivi_inscriptions" else reverse(nom, args=[self.activite.pk])

    def Get_context(self):
        etapes = self.Get_etapes()
        self.inscrits = self.Get_inscrits()
        # Une activité qui a déjà des inscrits est utilisée : certaines n'ont volontairement ni unités ni calendrier
        self.a_terminer = not self.terminee and not self.inscriptions and not all(e["ok"] for e in etapes)
        return {
            "terminee": self.terminee, "nbre_dates": len(self.dates),
            "dates_extremes": (utils_vue_tarifs.Formate_date(self.dates[0]), utils_vue_tarifs.Formate_date(self.dates[-1])) if self.dates else None,
            "etat": self.Get_etat(), "inscrits": self.inscrits, "etapes": etapes, "nbre_etapes_faites": len([e for e in etapes if e["ok"]]),
            "a_terminer": self.a_terminer, "points": self.Get_points(),
            "ouvertures": self.Get_prochaines_ouvertures(), "rubriques": self.Get_rubriques(), "evolution": self.Get_evolution(),
            "responsable": self.responsables[0] if self.responsables else None,
            "portail": self.Get_portail(),
            "nbre_dates_avenir": len(self.dates_avenir),
            "derniere_date": utils_vue_tarifs.Formate_date(self.dates_avenir[-1]) if self.dates_avenir else None,
        }

    def Get_etat(self):
        a = self.activite
        if self.terminee:
            return {"code": "inactive", "label": "Terminée", "detail": "Depuis le %s" % utils_vue_tarifs.Formate_date(a.date_fin)}
        if a.date_debut and a.date_debut > self.aujourdhui:
            return {"code": "avenir", "label": "À venir", "detail": "Débute le %s" % utils_vue_tarifs.Formate_date(a.date_debut)}
        return {"code": "ouverte", "label": "En cours", "detail": "Durée illimitée" if self.illimitee else "Jusqu'au %s" % utils_vue_tarifs.Formate_date(a.date_fin)}

    def Get_inscrits(self):
        """ Individus actuellement inscrits (hors individus partis), par groupe """
        valides, attente, partis = {}, {}, 0
        for idgroupe, statut, debut, fin in self.inscriptions:
            if statut == "ok" and fin and fin < self.aujourdhui and not self.terminee:
                partis += 1
            elif statut == "ok":
                valides[idgroupe] = valides.get(idgroupe, 0) + 1
            elif statut == "attente":
                attente[idgroupe] = attente.get(idgroupe, 0) + 1

        def Ligne(nom, nbre, nbre_attente, maxi):
            taux = round(100 * nbre / maxi) if maxi else None
            return {"nom": nom, "nbre": nbre, "attente": nbre_attente, "max": maxi or None, "taux": taux, "largeur": min(taux or 0, 100),
                    "etat": utils_calendrier_ouvertures.Get_etat_places(nbre, maxi, 5), "restantes": max(maxi - nbre, 0) if maxi else None}

        groupes = [Ligne(g.nom, valides.get(g.pk, 0), attente.get(g.pk, 0), g.nbre_inscrits_max) for g in self.groupes]
        maxi = self.activite.nbre_inscrits_max or (sum(g.nbre_inscrits_max for g in self.groupes) if self.groupes and all(g.nbre_inscrits_max for g in self.groupes) else None)
        return {"groupes": groupes, "total": Ligne("Total", sum(valides.values()), sum(attente.values()), maxi), "partis": partis, "nbre": len(self.inscriptions)}

    def Get_evolution(self):
        """ Nombre d'individus inscrits à la fin de chaque mois """
        valides = [(debut, fin) for idgroupe, statut, debut, fin in self.inscriptions if statut == "ok"]
        if not valides:
            return []
        fin_periode = min(self.aujourdhui, self.activite.date_fin) if self.terminee else self.aujourdhui
        mois, resultats = fin_periode.replace(day=1), []
        while len(resultats) < NBRE_MOIS_MAX and mois >= min(debut for debut, fin in valides).replace(day=1):
            dernier = min((mois + datetime.timedelta(days=32)).replace(day=1) - datetime.timedelta(days=1), fin_periode)
            resultats.insert(0, {"label": "%s %d" % (MOIS[mois.month - 1], mois.year), "nbre": len([1 for debut, fin in valides if debut <= dernier and (not fin or fin >= dernier)])})
            mois = (mois - datetime.timedelta(days=1)).replace(day=1)
        return resultats

    def Get_prochaines_ouvertures(self):
        if not self.consultation:
            return {"lignes": [], "colonnes": []}
        dates, consultation = self.dates_avenir[:NBRE_PROCHAINES_DATES], self.consultation
        colonnes = self.unites_remplissage[:4]
        lignes = []
        for date in dates:
            capacites = {}
            for c in consultation.Get_capacites(date):
                capacites.setdefault(c["unite"], {})[c["groupe"]] = c
            cases = []
            for ur in colonnes:
                groupes = [c for idgroupe, c in capacites.get(ur.pk, {}).items() if idgroupe]
                if not groupes:
                    cases.append(None)
                    continue
                total = capacites[ur.pk].get(0, {})
                places = total.get("places") or (sum(c["places"] for c in groupes) if all(c["places"] for c in groupes) else None)
                etats = [c["etat"] for c in capacites[ur.pk].values()]
                cases.append({"prises": total.get("prises", 0), "places": places, "etat": "complet" if "complet" in etats else ("presque" if "presque" in etats else None),
                              "groupes": [consultation.structure.dict_groupes[c["groupe"]].nom for c in groupes if c["etat"] == "complet"]})
            lignes.append({"date": utils_calendrier_ouvertures.Formate_date(date).capitalize(), "cases": cases})
        return {"lignes": lignes, "colonnes": colonnes, "premiere": lignes[0]["date"]}

    def Get_portail(self):
        a = self.activite
        maintenant = datetime.datetime.now()
        inscriptions = a.portail_inscriptions_affichage == "TOUJOURS"
        if a.portail_inscriptions_affichage == "PERIODE" and a.portail_inscriptions_date_debut and a.portail_inscriptions_date_fin:
            inscriptions = a.portail_inscriptions_date_debut <= maintenant <= a.portail_inscriptions_date_fin
        reservations = a.portail_reservations_affichage == "TOUJOURS"
        ouvertes = [p.nom for p in self.periodes if p.Get_etat() == "OUVERTE"]
        return {"inscriptions": inscriptions, "reservations": reservations, "periodes_ouvertes": ouvertes, "reservable": reservations and bool(ouvertes)}

    def Get_etapes(self):
        """ Etapes indispensables avant de pouvoir utiliser l'activité """
        return [
            {"label": "Groupes", "ok": bool(self.groupes), "url": self.Url("activites_groupes_liste")},
            {"label": "Unités de consommation", "ok": bool(self.unites), "url": self.Url("activites_unites_conso_liste")},
            {"label": "Unités de remplissage", "ok": bool(self.unites_remplissage), "url": self.Url("activites_unites_remplissage_liste")},
            {"label": "Calendrier", "ok": bool(self.dates), "url": self.Url("activites_calendrier")},
            {"label": "Catégories de tarifs", "ok": bool(self.categories), "url": self.Url("activites_categories_tarifs_liste")},
            {"label": "Tarifs", "ok": bool(self.vue_tarifs.tarifs), "url": self.Url("activites_tarifs_liste")},
        ]

    def Get_points(self):
        """ Points à vérifier (aucun pour une activité terminée ou dont le paramétrage est à terminer) """
        points = []
        if self.terminee or self.a_terminer:
            return points

        def Ajoute(texte, url, rubrique, bloquant=False):
            points.append({"texte": texte, "url": self.Url(url), "rubrique": rubrique, "bloquant": bloquant})

        # Calendrier : à partir d'aujourd'hui
        if self.consultation:
            for alerte in self.consultation.Get_calendrier()["alertes"]:
                Ajoute(alerte["texte"], "activites_calendrier", "Calendrier")
        elif self.unites:
            Ajoute("Aucune date d'ouverture à venir.", "activites_calendrier", "Calendrier", bloquant=True)

        # Tarifs
        actifs = [tarif for tarif in self.vue_tarifs.tarifs if tarif.etat != "ancien"]
        couvertes = {categorie.pk for tarif in actifs for categorie in tarif.categories}
        absentes = [categorie for categorie in self.categories if categorie.pk not in couvertes]
        if absentes:
            # Bloquant si des individus sont inscrits dans une de ces catégories : leurs consommations ne sont pas facturées
            concernes = Inscription.objects.filter(Q(date_fin__isnull=True) | Q(date_fin__gte=self.aujourdhui), categorie_tarif__in=absentes, statut="ok").count()
            texte = "Aucun tarif en vigueur pour %s : %s" % ("la catégorie" if len(absentes) == 1 else "les catégories", Formate_noms(categorie.nom for categorie in absentes))
            Ajoute("%s%s." % (texte, " (%s)" % Pluriel(concernes, "inscrit") if concernes else ""), "activites_tarifs_liste", "Tarifs", bloquant=bool(concernes))
        conflits = self.vue_tarifs.Get_conflits()
        if conflits:
            Ajoute("%s entre des tarifs visant les mêmes unités et la même catégorie." % Pluriel(len(conflits), "conflit"), "activites_tarifs_liste", "Tarifs")

        # Groupes ayant des places libres et des individus en attente
        for groupe in self.inscrits["groupes"]:
            total = self.inscrits["total"]
            if groupe["attente"] and groupe["restantes"] and not (self.activite.nbre_inscrits_max and not total["restantes"]):
                Ajoute("%s : %s alors que %s en attente." % (groupe["nom"], Pluriel(groupe["restantes"], "place disponible", "places disponibles"),
                       "1 individu est" if groupe["attente"] == 1 else "%d individus sont" % groupe["attente"]), "suivi_inscriptions", "Suivi des inscriptions")

        # Unités jamais ouvertes ou sans contrôle des places
        ouvertes = set(Ouverture.objects.filter(activite=self.activite).order_by().values_list("unite_id", flat=True).distinct())
        associees = {unite.pk for ur in self.unites_remplissage for unite in ur.unites.all()}
        jamais = [unite.nom for unite in self.unites if unite.pk not in ouvertes]
        sans_places = [unite.nom for unite in self.unites if unite.pk in ouvertes and unite.pk not in associees]
        if jamais and self.dates:
            Ajoute("%s au calendrier : %s." % ("Unité jamais ouverte" if len(jamais) == 1 else "Unités jamais ouvertes", Formate_noms(jamais)), "activites_calendrier", "Calendrier")
        if sans_places:
            Ajoute("%s sans unité de remplissage, donc sans contrôle des places : %s." % ("Unité" if len(sans_places) == 1 else "Unités", Formate_noms(sans_places)), "activites_unites_remplissage_liste", "Unités de remplissage")

        # Généralités
        if self.agrements:
            agrement = max(self.agrements, key=lambda a: a.date_fin)
            if agrement.date_fin < self.aujourdhui:
                Ajoute("L'agrément %s a expiré le %s." % (agrement.agrement, agrement.date_fin.strftime("%d/%m/%Y")), "activites_agrements_liste", "Agréments")
        if not self.responsables:
            Ajoute("Aucun responsable n'est renseigné.", "activites_responsables_liste", "Responsables")

        # Portail
        if self.activite.portail_reservations_affichage == "TOUJOURS" and not any(p.Get_etat() in ("OUVERTE", "AVENIR") for p in self.periodes):
            Ajoute("Les réservations sont autorisées sur le portail mais aucune période de réservation n'est ouverte ou à venir.", "activites_portail_periodes_liste", "Périodes de réservation", bloquant=True)
        return sorted(points, key=lambda point: not point["bloquant"])

    def Get_rubriques(self):
        a = self.activite
        actifs = [tarif for tarif in self.vue_tarifs.tarifs if tarif.etat == "actif"]
        avenir = [tarif for tarif in self.vue_tarifs.tarifs if tarif.etat == "avenir"]
        renseignements = [texte for nbre, texte in (
            (a.pieces.count(), "pièce"), (a.cotisations.count(), "adhésion"), (a.types_consentements.count(), "consentement")) if nbre for texte in [Pluriel(nbre, texte)]]
        evenements = Evenement.objects.filter(activite=a)
        nbre_evenements = (evenements if self.terminee else evenements.filter(date__gte=self.aujourdhui)).count()
        date_agrement = a.date_fin if self.terminee else self.aujourdhui
        agrement = next((agr.agrement for agr in self.agrements if agr.date_debut <= date_agrement <= agr.date_fin), None)
        etats = [p.Get_etat() for p in self.periodes]
        periodes = [Pluriel(etats.count(code), *labels) for code, labels in (("OUVERTE", ("ouverte", "ouvertes")), ("AVENIR", ("à venir", "à venir"))) if code in etats]
        F = utils_vue_tarifs.Formate_date

        def Ligne(label, valeur, url, vide="Aucun"):
            return {"label": label, "valeur": valeur or vide, "vide": not valeur, "url": self.Url(url)}

        portail_inscriptions = {"JAMAIS": "", "TOUJOURS": "Autorisées"}.get(a.portail_inscriptions_affichage, "Sur une période définie")
        rubriques = [
            {"titre": "Généralités", "icone": "fa-info-circle", "lignes": [
                Ligne("Responsables", Formate_noms(r.nom for r in self.responsables), "activites_responsables_liste"),
                Ligne("Agrément", agrement, "activites_agrements_liste", "Aucun" if self.terminee else "Aucun en cours"),
                Ligne("Groupes", Formate_noms(g.nom for g in self.groupes), "activites_groupes_liste"),
                Ligne("Renseignements", ", ".join(renseignements), "activites_renseignements", "Aucun exigé"),
            ]},
            {"titre": "Unités", "icone": "fa-tag", "lignes": [
                Ligne("Consommation", Formate_noms(u.nom for u in self.unites), "activites_unites_conso_liste", "Aucune"),
                Ligne("Remplissage", Formate_noms(u.nom for u in self.unites_remplissage), "activites_unites_remplissage_liste", "Aucune"),
            ]},
            {"titre": "Calendrier", "icone": "fa-calendar", "lignes": [
                Ligne("Ouvertures", "%s, du %s au %s" % (Pluriel(len(self.dates), "date"), F(self.dates[0]), F(self.dates[-1])) if self.dates else "", "activites_calendrier", "Aucune"),
                Ligne("Événements", (str(nbre_evenements) if self.terminee else "%d à venir" % nbre_evenements) if nbre_evenements else "", "activites_evenements_liste", "Aucun" if self.terminee else "Aucun à venir"),
            ]},
            {"titre": "Tarifs", "icone": "fa-euro", "lignes": [
                Ligne("Catégories", Formate_noms(c.nom for c in self.categories), "activites_categories_tarifs_liste", "Aucune"),
                Ligne("Noms de tarifs", Formate_noms(n.nom for n in self.noms_tarifs), "activites_noms_tarifs_liste"),
                Ligne("Tarifs", str(len(self.vue_tarifs.tarifs) or ""), "activites_tarifs_liste") if self.terminee else
                Ligne("Tarifs", ", ".join(([("%d en vigueur" % len(actifs))] if actifs else []) + (["%d à venir" % len(avenir)] if avenir else [])), "activites_tarifs_liste", "Aucun en vigueur"),
            ]},
            {"titre": "Portail", "icone": "fa-globe", "lignes": [
                Ligne("Inscriptions", portail_inscriptions, "activites_portail_inscriptions", "Non autorisées"),
                Ligne("Réservations", "Autorisées" if a.portail_reservations_affichage == "TOUJOURS" else "", "activites_portail_reservations", "Non autorisées"),
                Ligne("Périodes", ", ".join(periodes), "activites_portail_periodes_liste", "Aucune ouverte ou à venir"),
            ]},
        ]
        # Le portail n'a plus d'intérêt pour une activité terminée
        return rubriques[:-1] if self.terminee else rubriques
