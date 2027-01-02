# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging, json, decimal, copy, operator
from functools import reduce
from operator import attrgetter
logger = logging.getLogger(__name__)
import dateutil.parser
from django.views.generic.edit import CreateView, UpdateView, DeleteView
from django.views.generic import TemplateView
from django.urls import reverse_lazy
from django.db.models import Q, Count, ProtectedError
from django.contrib.admin.utils import NestedObjects
from django.contrib import messages
from django.http import HttpResponseRedirect
from django.forms import Form
from core.views.base import CustomView
from core.views.mydatatableview import MyDatatableView, MyMultipleDatatableView
from core.utils import utils_texte, utils_historique, utils_dates, utils_formule_filtres, utils_label_filtres
from core.data import data_civilites

# Champs dont seuls les 4 derniers caractères sont mémorisés dans l'historique et les logs
CHAMPS_IBAN = ("iban", "dft_iban")
# Champs dont la valeur n'est jamais mémorisée dans l'historique et les logs
CHAMPS_SECRETS = ("motdepasse", "token", "token_api_particulier", "secret", "internet_mdp")
from core.models import FiltreListe, Parametre, Consommation, Inscription, Scolarite, Individu, LISTE_ETATS_CONSO, QuestionnaireReponse, Cotisation, Rattachement

# Catégorie des paramètres qui mémorisent le mode de combinaison des filtres de chaque liste
CATEGORIE_MODE_FILTRES = "filtres_listes_mode"
CATEGORIE_FORMULE_FILTRES = "filtres_listes_formule"


class Page(CustomView):

    def get_context_data(self, **kwargs):
        context = super(Page, self).get_context_data(**kwargs)
        context['page_titre'] = "Gestion %s" % getattr(self, "objet_pluriel", "")
        context['url_liste'] = getattr(self, "url_liste", "")
        context['url_ajouter'] = getattr(self, "url_ajouter", "")
        # Définit l'URL de suppression groupée
        if getattr(self, "url_supprimer_plusieurs", ""):
            if "url_supprimer_plusieurs" not in context:
                context['url_supprimer_plusieurs'] = reverse_lazy(self.url_supprimer_plusieurs, kwargs={"listepk": "xxx"})
        return context


class Liste_commun():
    template_name = "core/crud/liste_in_box.html"

    def Get_condition_structure(self):
        """ Retourne une condition sql pour sélectionner les données associées à une structure ou toutes les structures """
        condition = Q(structure__in=self.request.user.structures.all()) | Q(structure__isnull=True)
        return condition

    def Get_nom_liste_filtres(self):
        """ Nom sous lequel sont enregistrés les filtres de la liste """
        nom_liste = str(self)[1:str(self).find(" object ")]
        return nom_liste.replace(".Liste", "")

    def Get_mode_filtres(self):
        """ Mode de combinaison des filtres de la liste : 'ET' (par défaut), 'OU' ou 'FORMULE' """
        if not hasattr(self, "mode_filtres"):
            parametre = Parametre.objects.filter(categorie=CATEGORIE_MODE_FILTRES, nom=self.Get_nom_liste_filtres(), utilisateur=self.request.user).first()
            self.mode_filtres = parametre.parametre if parametre and parametre.parametre in ("OU", "FORMULE") else "ET"
        return self.mode_filtres

    def Get_arbre_formule(self):
        """ Formule avancée sous forme d'arbre (numéros des filtres), ou None si le mode n'est pas 'FORMULE' """
        if self.Get_mode_filtres() != "FORMULE":
            return None
        if not hasattr(self, "arbre_formule"):
            parametre = Parametre.objects.filter(categorie=CATEGORIE_FORMULE_FILTRES, nom=self.Get_nom_liste_filtres(), utilisateur=self.request.user).first()
            ids_filtres = [filtre["idfiltre"] for filtre in self.Get_filtres()]
            self.arbre_formule = utils_formule_filtres.Charger(parametre.parametre if parametre else None, ids_filtres)
        return self.arbre_formule

    def Get_texte_formule(self):
        """ Formule à afficher dans le champ de saisie (formule enregistrée ou, par défaut, tous les filtres en ET) """
        parametre = Parametre.objects.filter(categorie=CATEGORIE_FORMULE_FILTRES, nom=self.Get_nom_liste_filtres(), utilisateur=self.request.user).first()
        ids_filtres = [filtre["idfiltre"] for filtre in self.Get_filtres()]
        return utils_formule_filtres.Texte(utils_formule_filtres.Charger(parametre.parametre if parametre else None, ids_filtres))

    def Get_filtres(self, mode=None, filtres=None):
        # Importe la liste des filtres
        if not hasattr(self, "filtres_liste"):
            nom_liste = self.Get_nom_liste_filtres()
            self.filtres_liste = []
            # Tri par ID : l'ordre donne les numéros utilisés dans la formule avancée
            for numero, item in enumerate(FiltreListe.objects.filter(nom=nom_liste, utilisateur=self.request.user).order_by("pk"), 1):
                dict_filtre = json.loads(item.parametres)
                dict_filtre.update({"idfiltre": item.pk, "numero": numero})
                self.filtres_liste.append(dict_filtre)

            # Libellés des filtres spéciaux recalculés (noms des activités, écoles... à jour)
            noms = utils_label_filtres.Noms(self.filtres_liste)
            for dict_filtre in self.filtres_liste:
                labels = utils_label_filtres.Get_label_filtre(dict_filtre, noms)
                if labels:
                    dict_filtre["label_filtre"], dict_filtre["label_detail"] = labels

        # Conversion en filtre Q
        if mode == "Q":
            conditions = Q()
            mode_filtres = self.Get_mode_filtres()
            # La formule utilise les numéros de la liste complète : sur une sélection de filtres, on revient au ET
            if mode_filtres == "FORMULE" and filtres is not None:
                mode_filtres = "ET"
            conditions_filtres = []
            for filtre in (self.filtres_liste if filtres is None else filtres):
                # Condition propre à ce filtre, combinée ensuite en ET ou en OU avec les précédentes
                condition_filtre = Q()
                champ = filtre["champ"]
                criteres = filtre.get("criteres", [])

                # Filtre spécial : Prélèvement actif
                if "fprelevement_actif" in champ:
                    champ = champ.split(":")[1]
                    if filtre["condition"] == "FAUX":
                        condition_filtre &= ~Q(**{champ: True})
                        filtre["condition"] = ""

                # Filtre spécial : Date de naissance
                if filtre["champ"].startswith("datenaiss:"):
                    type_champ, champ = champ.split(":")
                    resultats = [individu.pk for individu in Individu.objects.all() if self.appliquer_condition(valeur=str(individu.date_naiss or ""), criteres=criteres, filtre=filtre)]
                    condition_filtre &= Q(**{champ + "__in": resultats})
                    filtre["condition"] = ""

                # Filtre spécial : Age
                if filtre["champ"].startswith("age:"):
                    type_champ, champ = champ.split(":")
                    resultats = [individu.pk for individu in Individu.objects.all() if self.appliquer_condition(valeur=individu.Get_age() or 0, criteres=list(map(int, criteres)), filtre=filtre)]
                    condition_filtre &= Q(**{champ + "__in": resultats})
                    filtre["condition"] = ""

                # Filtre spécial : Genre (déduit de la civilité)
                if filtre["champ"].startswith("genre:"):
                    type_champ, champ = champ.split(":")
                    sexe = criteres[0] if criteres and filtre["condition"] in ("EGAL", "DIFFERENT") else None
                    civilites = [idcivilite for idcivilite, civilite in data_civilites.GetDictCivilites().items() if civilite["sexe"] == sexe]
                    condition_genre = Q(**{champ + "__in": Individu.objects.filter(civilite__in=civilites).values("pk")})
                    condition_filtre &= ~condition_genre if filtre["condition"] in ("DIFFERENT", "EST_PAS_NUL") else condition_genre
                    filtre["condition"] = ""

                # Filtre spécial : Etat d'une consommation
                if filtre["champ"] == "etat":
                    for code, label in LISTE_ETATS_CONSO:
                        if label == criteres[0]:
                            criteres[0] = code

                # Filtre spécial : Questionnaire individu ou famille
                if filtre["champ"].startswith("iquestion") or filtre["champ"].startswith("fquestion"):
                    type_champ, champ = champ.split(":")
                    reponses = QuestionnaireReponse.objects.select_related("question").filter(question_id=int(type_champ[9:]))
                    # L'identifiant est lu sur la réponse selon le type de question (et non selon le nom du champ de la liste,
                    # qui peut être "pk", "idfamille", "inscription__famille"...)
                    attribut_reponse = "famille_id" if type_champ.startswith("fquestion") else "individu_id"
                    dict_reponses = {getattr(reponse, attribut_reponse): reponse.Get_reponse_for_ctrl() for reponse in reponses}
                    resultats = [id for id, reponse in dict_reponses.items() if self.appliquer_condition(valeur=reponse, criteres=criteres, filtre=filtre)]
                    condition_filtre &= Q(**{champ + "__in": resultats})
                    filtre["condition"] = ""

                # Filtre générique : datetime
                for index_critere, critere in enumerate(criteres):
                    if isinstance(critere, str) and "-" in critere and ":" in critere:
                        criteres[index_critere] = dateutil.parser.parse(critere, dayfirst=False)

                # Filtres génériques
                if filtre["condition"] == "EGAL": condition_filtre &= Q(**{champ: criteres[0]})
                if filtre["condition"] == "DIFFERENT": condition_filtre &= ~Q(**{champ: criteres[0]})
                if filtre["condition"] == "CONTIENT": condition_filtre &= Q(**{champ + "__icontains": criteres[0]})
                if filtre["condition"] == "NE_CONTIENT_PAS": condition_filtre &= ~Q(**{champ + "__icontains": criteres[0]})
                if filtre["condition"] == "EST_VIDE": condition_filtre &= (Q(**{champ: ''}) | Q(**{champ + "__isnull": True}))
                if filtre["condition"] == "EST_PAS_VIDE": condition_filtre &= (~Q(**{champ: ''}) & Q(**{champ + "__isnull": False}))
                if filtre["condition"] == "EST_NUL": condition_filtre &= Q(**{champ + "__isnull": True})
                if filtre["condition"] == "EST_PAS_NUL": condition_filtre &= Q(**{champ + "__isnull": False})
                if filtre["condition"] == "SUPERIEUR": condition_filtre &= Q(**{champ + "__gt": criteres[0]})
                if filtre["condition"] == "SUPERIEUR_EGAL": condition_filtre &= Q(**{champ + "__gte": criteres[0]})
                if filtre["condition"] == "INFERIEUR": condition_filtre &= Q(**{champ + "__lt": criteres[0]})
                if filtre["condition"] == "INFERIEUR_EGAL": condition_filtre &= Q(**{champ + "__lte": criteres[0]})
                if filtre["condition"] == "COMPRIS": condition_filtre &= (Q(**{champ + "__gte": criteres[0]}) & Q(**{champ + "__lte": criteres[1]}))
                if filtre["condition"] == "VRAI": condition_filtre &= Q(**{champ: True})
                if filtre["condition"] == "FAUX": condition_filtre &= Q(**{champ: False})

                # Filtres spéciaux : Inscrit/Présent et Scolarisé
                if filtre["condition"] in ("INSCRIT", "PRESENT", "EVENEMENTS", "SANS_RESA", "ECOLES", "CLASSES", "NIVEAUX", "NON_SCOLARISE"):
                    type_champ, champ = champ.split(":")
                    try:
                        if filtre["condition"] in ("ECOLES", "NIVEAUX"):
                            date_reference = criteres[0]
                            type_criteres, liste_criteres = criteres[1].split(":")
                        else:
                            type_criteres, liste_criteres = criteres[0].split(":")
                        liste_criteres = [int(x) for x in liste_criteres.split(";")]
                    except:
                        type_criteres, liste_criteres, condition = None, [], Q(pk=None)

                    if type_criteres == "groupes_activites": condition = Q(activite__groupes_activites__in=liste_criteres)
                    if type_criteres == "activites": condition = Q(activite__in=liste_criteres)
                    if type_criteres == "groupes": condition = Q(groupe__in=liste_criteres)
                    if type_criteres == "ecoles": condition = Q(date_debut__lte=date_reference, date_fin__gte=date_reference, ecole__in=liste_criteres)
                    if type_criteres == "classes": condition = Q(classe__in=liste_criteres)
                    if type_criteres == "niveaux": condition = Q(date_debut__lte=date_reference, date_fin__gte=date_reference, niveau__in=liste_criteres)
                    if type_criteres == "evenements": condition = Q(evenement_id__in=liste_criteres)

                    # Recherche les inscrits ou les présents
                    if filtre["condition"] == "INSCRIT":
                        donnee = "famille" if type_champ == "fpresent" else "individu"
                        if len(criteres) > 1 and criteres[1] and criteres[1] != "None":
                            date_reference = criteres[1]
                            condition &= Q(date_debut__lte=date_reference) & (Q(date_fin__gte=date_reference) | Q(date_fin__isnull=True))
                        if len(criteres) > 2:
                            condition &= Q(statut__in=criteres[2])
                        else:
                            condition &= Q(statut__in=["ok",])
                        if len(criteres) > 3 and criteres[3]:
                            date_debut, date_fin = utils_dates.ConvertPeriodeFrToDate(criteres[3])
                            liste_individus = [individu.pk for individu in Individu.objects.all() if (individu.date_naiss and (date_debut <= individu.date_naiss <= date_fin))]
                            condition &= Q(individu_id__in=liste_individus)
                        resultats = [resultat[donnee] for resultat in Inscription.objects.values(donnee).filter(condition).annotate(nbre=Count('pk'))]
                    if filtre["condition"] == "PRESENT":
                        donnee = "inscription__famille" if type_champ == "fpresent" else "individu"
                        condition &= Q(date__gte=criteres[1]) & Q(date__lte=criteres[2])
                        if len(criteres) > 3:
                            condition &= Q(etat__in=criteres[3])
                        else:
                            condition &= Q(etat__in=["reservation", "present"])
                        if len(criteres) > 4 and criteres[4]:
                            date_debut, date_fin = utils_dates.ConvertPeriodeFrToDate(criteres[4])
                            liste_individus = [individu.pk for individu in Individu.objects.all() if (individu.date_naiss and (date_debut <= individu.date_naiss <= date_fin))]
                            condition &= Q(individu_id__in=liste_individus)
                        resultats = [resultat[donnee] for resultat in Consommation.objects.values(donnee).filter(condition).annotate(nbre=Count('pk'))]
                    if filtre["condition"] == "EVENEMENTS":
                        donnee = "inscription__famille" if type_champ == "fpresent" else "individu"
                        condition &= Q(etat__in=criteres[1])
                        if len(criteres) > 2 and criteres[2]:
                            date_debut, date_fin = utils_dates.ConvertPeriodeFrToDate(criteres[2])
                            liste_individus = [individu.pk for individu in Individu.objects.all() if (individu.date_naiss and (date_debut <= individu.date_naiss <= date_fin))]
                            condition &= Q(individu_id__in=liste_individus)
                        resultats = [resultat[donnee] for resultat in Consommation.objects.values(donnee).filter(condition).annotate(nbre=Count('pk'))]
                    if filtre["condition"] == "SANS_RESA":
                        donnee = "famille" if type_champ == "fpresent" else "individu"
                        inscrits = [resultat[donnee] for resultat in Inscription.objects.values(donnee).filter(condition).annotate(nbre=Count('pk'))]
                        donnee = "inscription__famille" if type_champ == "fpresent" else "individu"
                        condition &= Q(date__gte=criteres[1]) & Q(date__lte=criteres[2])
                        presents = [resultat[donnee] for resultat in Consommation.objects.values(donnee).filter(condition).annotate(nbre=Count('pk'))]
                        resultats = [pk for pk in inscrits if pk not in presents]
                    if filtre["condition"] in ("ECOLES", "CLASSES", "NIVEAUX"):
                        donnee = "individu__rattachement__famille" if type_champ == "fscolarise" else "individu"
                        resultats = [resultat[donnee] for resultat in Scolarite.objects.values(donnee).filter(condition).annotate(nbre=Count('pk'))]
                    if filtre["condition"] == "NON_SCOLARISE":
                        date_reference = criteres[0]
                        donnee = "rattachement__famille" if type_champ == "fscolarise" else "pk"
                        resultats = [resultat[donnee] for resultat in Individu.objects.values(donnee).exclude(Q(scolarite__date_debut__lte=date_reference, scolarite__date_fin__gte=date_reference)).annotate(nbre=Count('pk'))]

                    # Création de la condition
                    condition_filtre &= Q(**{champ + "__in": resultats})

                # Filtres spéciaux : Adhérent
                if filtre["condition"] in ("ADHERENT_TYPES", "ADHERENT_UNITES", "NON_ADHERENT_TYPES"):
                    type_champ, champ = champ.split(":")
                    condition_adhesion = Q(pk=None)
                    try:
                        type_criteres, liste_criteres = criteres[1].split(":")
                        liste_criteres = [int(x) for x in liste_criteres.split(";") if x]
                        if type_criteres == "types_cotisations": condition_adhesion = Q(type_cotisation__in=liste_criteres)
                        if type_criteres == "unites_cotisations": condition_adhesion = Q(unite_cotisation__in=liste_criteres)
                    except:
                        pass

                    # Date de validité facultative
                    if criteres and criteres[0] and criteres[0] != "None":
                        condition_adhesion &= Q(date_debut__lte=criteres[0], date_fin__gte=criteres[0])

                    adhesions = Cotisation.objects.filter(condition_adhesion)
                    adhesions_individuelles = adhesions.filter(individu__isnull=False)
                    if type_champ == "fadherent":
                        # Familles adhérentes + familles dont au moins un membre est adhérent
                        resultats = set(adhesions.filter(famille__isnull=False).values_list("famille_id", flat=True))
                        resultats |= set(Rattachement.objects.filter(individu__in=adhesions_individuelles.values("individu"), famille__isnull=False).values_list("famille_id", flat=True))
                    else:
                        # Individus adhérents
                        resultats = set(adhesions_individuelles.values_list("individu_id", flat=True))
                        # Option : inclure les adhésions familiales des familles de l'individu
                        if len(criteres) > 2 and criteres[2] in (True, "True", "true"):
                            adhesions_familiales = adhesions.filter(individu__isnull=True, famille__isnull=False)
                            resultats |= set(Rattachement.objects.filter(famille__in=adhesions_familiales.values("famille"), individu__isnull=False).values_list("individu_id", flat=True))

                    # Création de la condition
                    if filtre["condition"] == "NON_ADHERENT_TYPES":
                        condition_filtre &= ~Q(**{champ + "__in": resultats})
                    else:
                        condition_filtre &= Q(**{champ + "__in": resultats})

                # Filtre pour champ crypté
                if "*" in filtre["condition"]:
                    champs_temp = champ.split("__")

                    # Restreint le balayage Python aux lignes qui correspondent déjà aux conditions
                    # non cryptées accumulées jusqu'ici (au lieu de tout le tableau à chaque fois).
                    # Ne supprime pas le balayage complet quand ce filtre crypté est seul, mais réduit
                    # fortement le volume dès qu'il est combiné à d'autres critères (date, famille, etc.),
                    # et limite la mémoire/la charge CPU (déchiffrement) via .only()/.iterator().
                    # En mode OU, les conditions précédentes ne restreignent pas ce filtre
                    queryset_base = self.model.objects.filter(conditions if mode_filtres == "ET" else Q())
                    if len(champs_temp) > 1:
                        queryset_base = queryset_base.select_related(champs_temp[0])
                    else:
                        queryset_base = queryset_base.only("pk", champs_temp[0])
                    tous_objets = queryset_base.iterator(chunk_size=2000)

                    def Get_objet(objet):
                        try:
                            return attrgetter(".".join(champs_temp))(objet)
                        except:
                            return None
                    if filtre["condition"] == "*EGAL": resultats = [objet.pk for objet in tous_objets if Get_objet(objet) == criteres[0]]
                    if filtre["condition"] == "*DIFFERENT": resultats = [objet.pk for objet in tous_objets if Get_objet(objet) != criteres[0]]
                    if filtre["condition"] == "*CONTIENT": resultats = [objet.pk for objet in tous_objets if criteres[0] in (Get_objet(objet) or "")]
                    if filtre["condition"] == "*NE_CONTIENT_PAS": resultats = [objet.pk for objet in tous_objets if criteres[0] not in (Get_objet(objet) or "")]
                    if filtre["condition"] == "*EST_VIDE": resultats = [objet.pk for objet in tous_objets if Get_objet(objet) in ("", None)]
                    if filtre["condition"] == "*EST_PAS_VIDE": resultats = [objet.pk for objet in tous_objets if Get_objet(objet) not in ("", None)]
                    if filtre["condition"] == "*EST_NUL": resultats = [objet.pk for objet in tous_objets if Get_objet(objet) == None]
                    if filtre["condition"] == "*EST_PAS_NUL": resultats = [objet.pk for objet in tous_objets if Get_objet(objet) != None]
                    condition_filtre &= Q(pk__in=resultats)

                # Combinaison avec les filtres précédents
                conditions_filtres.append(condition_filtre)
                if condition_filtre:
                    if mode_filtres == "OU":
                        conditions = (conditions | condition_filtre) if conditions else condition_filtre
                    elif mode_filtres == "ET":
                        conditions &= condition_filtre

            # Formule avancée : 1 ET (2 OU 3)...
            if mode_filtres == "FORMULE":
                arbre = self.Get_arbre_formule()
                if not arbre:
                    return reduce(operator.and_, conditions_filtres, Q())
                # Un filtre sans condition est neutre : toujours vrai, y compris sous un NON
                return utils_formule_filtres.Evaluer(arbre, feuille=lambda numero: conditions_filtres[numero - 1] or None, et=operator.and_, ou=operator.or_, non=operator.inv, vrai=Q(pk__isnull=False))

            return conditions
        else:
            return self.filtres_liste

    def Get_filtres_custom(self):
        """ Pour les CustomListe : renvoie (conditions Q des filtres spéciaux, filtres à transmettre à CustomDatatable).
        Les filtres spéciaux (fpresent:, fscolarise:, fadherent:, iquestion...) ne correspondent à aucune colonne
        et doivent être appliqués en SQL, les autres sont appliqués sur les lignes par CustomDatatable.
        Tous les filtres sont transmis à CustomDatatable (qui ignore les filtres spéciaux) pour conserver
        les numéros de la formule avancée. """
        filtres = self.Get_filtres()
        filtres_speciaux = [copy.deepcopy(filtre) for filtre in filtres if ":" in filtre["champ"]]
        conditions = self.Get_filtres(mode="Q", filtres=filtres_speciaux) if filtres_speciaux else Q()
        return conditions, filtres

    def appliquer_condition(self, valeur=None, criteres=[], filtre=None):
        """ Sert aux filtres spéciaux date de naissance, âge et questionnaire """
        # Convertit les critères au format de la valeur si besoin
        for type_valeur in (int, float, decimal.Decimal):
            if criteres and isinstance(valeur, type_valeur):
                criteres = list(map(type_valeur, criteres))

        # Convertit une liste en chaîne séparée par des virgules
        if isinstance(valeur, list):
            valeur = ",".join(valeur)

        if filtre["condition"] == "EGAL": return valeur == criteres[0]
        if filtre["condition"] == "DIFFERENT": return valeur != criteres[0]
        if filtre["condition"] == "CONTIENT": return criteres[0] in valeur
        if filtre["condition"] == "NE_CONTIENT_PAS": return criteres[0] not in valeur
        if filtre["condition"] == "EST_VIDE": return valeur in (None, "")
        if filtre["condition"] == "EST_PAS_VIDE": return valeur not in (None, "")
        if filtre["condition"] == "EST_NUL": return valeur in (None, "")
        if filtre["condition"] == "EST_PAS_NUL": return valeur not in (None, "")
        if filtre["condition"] == "SUPERIEUR" and valeur: return valeur > criteres[0]
        if filtre["condition"] == "SUPERIEUR_EGAL" and valeur: return valeur >= criteres[0]
        if filtre["condition"] == "INFERIEUR" and valeur: return valeur < criteres[0]
        if filtre["condition"] == "INFERIEUR_EGAL" and valeur: return valeur <= criteres[0]
        if filtre["condition"] == "COMPRIS": return criteres[0] <= valeur <= criteres[1]
        if filtre["condition"] == "VRAI": return valeur == True
        if filtre["condition"] == "FAUX": return valeur == False
        return False

    def Get_selections_filtres(self, noms=[], filtres=[]):
        conditions = Q()
        for filtre in filtres.children:
            try:
                if filtre[0] in noms:
                    conditions &= Q(**{filtre[0]: filtre[1]})
            except:
                pass
        return conditions

    def get_context_data(self, **kwargs):
        context = super(Liste_commun, self).get_context_data(**kwargs)
        context['box_introduction'] = getattr(self, "description_liste", "")
        context['box_titre'] = "Liste %s" % getattr(self, "objet_pluriel", "")
        context['impression_titre'] = "Liste %s" % getattr(self, "objet_pluriel", "")
        context['boutons_liste'] = getattr(self, "boutons_liste", [])
        context['totaux'] = getattr(self, "totaux", [])
        context['active_deplacements'] = False
        context['colonne_regroupement'] = None
        context['filtres_liste'] = self.Get_filtres()
        context['mode_filtres'] = self.Get_mode_filtres()
        context['formule_filtres'] = self.Get_texte_formule() if len(context['filtres_liste']) > 1 else ""
        context['nom_liste_filtres'] = self.Get_nom_liste_filtres()
        return context


class Liste(Liste_commun, MyDatatableView):
    pass

class ListeMultiple(Liste_commun, MyMultipleDatatableView):
    pass

class CustomListe(Liste_commun, TemplateView):
    pass



class BaseView():

    def get_context_data(self, **kwargs):
        context = super(BaseView, self).get_context_data(**kwargs)
        context['box_titre'] = "%s %s" % (self.verbe_action, getattr(self, "objet_singulier", ""))
        context['box_introduction'] = getattr(self, "description_saisie", "")
        return context

    def get_form_kwargs(self, **kwargs):
        """ Ajoute le request pour pouvoir accéder à la structure actuelle de l'utilisateur en cours """
        form_kwargs = super(BaseView, self).get_form_kwargs(**kwargs)
        form_kwargs['request'] = getattr(self, "request", None)
        form_kwargs["mode"] = getattr(self, "mode", None)
        return form_kwargs

    def get_success_url(self):
        if "SaveAndNew" in self.request.POST:
            return reverse_lazy(self.url_ajouter)
        next = self.request.POST.get('next')
        if next:
            return next
        return reverse_lazy(self.url_liste)

    def Get_condition_structure(self):
        """ Retourne une condition sql pour sélectionner les données associées à une structure ou toutes les structures """
        condition = Q(structure__in=self.request.user.structures.all()) | Q(structure__isnull=True)
        return condition

    def save_historique(self, instance=None, titre=None, detail=None, form=None):
        # Titre
        if not titre:
            if hasattr(self, "Get_titre_historique"):
                titre = self.Get_titre_historique(instance)
            elif hasattr(self, "titre_historique"):
                titre = getattr(self, "titre_historique")
            else:
                titre = "%s %s" % (self.verbe_action, getattr(self, "objet_singulier", ""))

        # Détail
        if not detail:
            if hasattr(self, "Get_detail_historique"):
                detail = self.Get_detail_historique(instance)
            elif hasattr(self, "detail_historique"):
                detail = getattr(self, "detail_historique", str(instance)).format(instance)
            else:
                details = []
                if form:
                    for nom_champ in form.changed_data:
                        try:
                            label_champ = form.instance._meta.get_field(nom_champ).verbose_name
                            valeur_champ = getattr(form.instance, nom_champ)
                            if nom_champ in CHAMPS_IBAN:
                                valeur_champ = utils_texte.Masquer_iban(valeur_champ)
                            if nom_champ in CHAMPS_SECRETS:
                                valeur_champ = "(masqué)" if valeur_champ else ""
                            details.append("%s=%s" % (label_champ, valeur_champ))
                        except:
                            pass
                else:
                    details.append(str(instance))
                detail = ", ".join(details)

        utilisateur = self.request.user
        objet = instance._meta.verbose_name.capitalize()
        idobjet = instance.pk
        classe = instance._meta.object_name
        famille = getattr(instance, "famille_id", None)
        if classe == "Famille":
            famille = instance.pk
        individu = getattr(instance, "individu_id", None)
        if classe == "Individu":
            individu = instance.pk
        collaborateur = getattr(instance, "collaborateur_id", None)
        if classe == "Collaborateur":
            collaborateur = instance.pk
        utils_historique.Ajouter(titre=titre, detail=detail, utilisateur=utilisateur, famille=famille, individu=individu,
                                 collaborateur=collaborateur, objet=objet, idobjet=idobjet, classe=classe)

        # Ecriture dans le log
        if famille:
            detail += " Famille=%s" % famille
        try:
            logger.debug("%s : %s (%s)" % (utilisateur, titre, detail))
        except:
            pass

class Ajouter(BaseView, CreateView):
    template_name = "core/crud/edit.html"
    texte_confirmation = 'Ajout enregistré'
    verbe_action = "Ajouter"

    def form_valid(self, form):
        # Enregistre l'objet
        self.object = form.save()

        # Affiche un message de réussite
        messages.add_message(self.request, messages.SUCCESS, self.texte_confirmation)

        # Mémorisation dans l'historique
        self.save_historique(instance=self.object, form=form)

        if hasattr(self, "Apres_form_valid"):
            self.Apres_form_valid(form=form, instance=self.object)

        return HttpResponseRedirect(self.get_success_url())

    def Supprimer_defaut_autres_objets(self, form):
        """ Supprime le défaut des autres objects """
        if form.instance.defaut == True:
            self.model.objects.filter(defaut=True).update(defaut=False)


class Modifier(BaseView, UpdateView):
    template_name = "core/crud/edit.html"
    texte_confirmation = "Modification enregistrée"
    verbe_action = "Modifier"

    def form_valid(self, form):
        # Affiche un message de réussite
        messages.add_message(self.request, messages.SUCCESS, self.texte_confirmation)

        # Mémorisation dans l'historique
        if form.changed_data:
            self.save_historique(instance=form.instance, form=form)

        if hasattr(self, "Apres_form_valid"):
            self.Apres_form_valid(form=form, instance=form.instance)

        return super(Modifier, self).form_valid(form)

    def Supprimer_defaut_autres_objets(self, form):
        """ Supprime le défaut des autres objects """
        if form.instance.defaut == True:
            self.model.objects.filter(defaut=True).update(defaut=False)



def Formate_liste_objets(objets=[]):
    dict_objets = {}

    # Regroupement par table
    for instance in objets:
        if instance._meta not in dict_objets:
            dict_objets[instance._meta] = 0
        dict_objets[instance._meta] += 1

    # Affichage des objets liés protégés
    liste_resultats = []
    for meta, nbre in dict_objets.items():
        if nbre == 1:
            label = meta.verbose_name
        else:
            label = meta.verbose_name_plural
        liste_resultats.append("%d %s" % (nbre, label))

    texte_resultats = utils_texte.Convert_liste_to_texte_virgules(liste_resultats)
    return texte_resultats


class Formulaire_supprimer(Form):
    """ Pour la compatibilité avec django 4 """
    def __init__(self, *args, **kwargs):
        # On retire les kwargs personnalisés pour éviter un bug sur le form
        for key in list(kwargs.keys()):
            if key not in ("initial", "prefix", "data", "next", "files"):
                kwargs.pop(key, None)
        super(Formulaire_supprimer, self).__init__(*args, **kwargs)


class Supprimer(BaseView, DeleteView):
    template_name = "core/crud/confirm_delete_in_box.html"
    verbe_action = "Supprimer"
    nom_action = "Suppression"
    check_protections = True
    manytomany_associes = []
    form_class = Formulaire_supprimer

    def get_context_data(self, **kwargs):
        context = super(Supprimer, self).get_context_data(**kwargs)
        context['box_introduction'] = None
        context['erreurs_protection'] = []
        context['verbe_action'] = self.verbe_action
        context['nom_action'] = self.nom_action

        if self.check_protections:

            # Recherche si des protections existent
            collector = NestedObjects(using='default')
            collector.collect([self.get_object()])
            protected_objects = collector.protected

            if hasattr(self, "Get_objets_supprimables"):
                for objet_supprimable in self.Get_objets_supprimables(objet=self.get_object()):
                    if objet_supprimable in protected_objects:
                        protected_objects.remove(objet_supprimable)

            if protected_objects:
                context['erreurs_protection'].append("Il est rattaché aux données suivantes : %s." % Formate_liste_objets(objets=protected_objects))

            # Autres protections
            if hasattr(self, "Check_protections"):
                protections = self.Check_protections(objet=self.get_object())
                if protections:
                    context['erreurs_protection'].append("Protection contre la suppression : %s." % utils_texte.Convert_liste_to_texte_virgules(protections))

            # Vérifie si des champs ManyToMany ne sont pas associés
            for label, related_name in self.manytomany_associes:
                resultat = self.model.objects.filter(pk=self.get_object().pk).aggregate(nbre=Count(related_name))
                if resultat["nbre"] > 0:
                    context['erreurs_protection'].append("Il est rattaché aux données suivantes : %d %s." % (resultat["nbre"], label))

        return context

    def get_form_kwargs(self, **kwargs):
        """ Pour compatibilité avec Django 4 """
        form_kwargs = super(BaseView, self).get_form_kwargs(**kwargs)
        return form_kwargs

    def form_valid(self, form):
        """ Pour compatibilité avec Django 4 """
        response = self.delete(self.request)
        return response

    def delete(self, request, *args, **kwargs):
        instance = self.get_object()
        pk = instance.pk

        # Fonction bonus
        if hasattr(self, "Avant_suppression"):
            if not self.Avant_suppression(objet=instance):
                return HttpResponseRedirect(self.get_success_url(), status=303)

        # Suppression
        try:
            message_erreur = instance.delete()
            if isinstance(message_erreur, str):
                messages.add_message(request, messages.ERROR, message_erreur)
                return HttpResponseRedirect(self.get_success_url(), status=303)

        except ProtectedError as e:
            texte_resultats = Formate_liste_objets(objets=e.protected_objects)
            messages.add_message(request, messages.ERROR, "La suppression est impossible car cet élément est rattaché aux données suivantes : %s." % texte_resultats)
            return HttpResponseRedirect(self.get_success_url(), status=303)

        # Enregistrement dans l'historique
        instance.pk = pk
        self.save_historique(instance)

        # Confirmation de la suppression
        messages.add_message(self.request, messages.SUCCESS, 'Suppression effectuée avec succès')

        # Fonction bonus
        if hasattr(self, "Apres_suppression"):
            self.Apres_suppression(objet=instance)

        return HttpResponseRedirect(self.get_success_url())

    def Attribuer_defaut(self):
        """ Réattribue le défaut à une autre objet """
        # Si le défaut a été supprimé, on le réattribue à une autre objet
        if len(self.model.objects.filter(defaut=True)) == 0:
            objet = self.model.objects.first()
            if objet != None:
                objet.defaut = True
                objet.save()

    def Reordonner(self, champ_ordre="ordre"):
        """ Attribuer un numéro d'ordre à chaque ligne après suppression """
        # On ajuste l'ordre de chaque ligne
        for ordre, objet in enumerate(self.model.objects.all().order_by(champ_ordre), start=1):
            if objet.ordre != ordre:
                objet.ordre = ordre
                objet.save()





class Supprimer_plusieurs(BaseView, CustomView, TemplateView):
    template_name = "core/crud/confirm_delete_in_box.html"
    verbe_action = "Supprimer"
    nom_action = "Suppression"
    check_protections = True

    def get_context_data(self, **kwargs):
        context = super(Supprimer_plusieurs, self).get_context_data(**kwargs)
        context['box_titre'] = "Supprimer %s" % self.objet_pluriel
        context['box_introduction'] = None
        context['selection_multiple'] = True
        context['liste_objets'] = self.get_objets()
        context['model'] = self.model
        context['erreurs_protection'] = []
        context['verbe_action'] = self.verbe_action
        context['nom_action'] = self.nom_action

        if self.check_protections:

            # Recherche si des protections existent
            collector = NestedObjects(using='default')
            collector.collect(self.get_objets())
            if collector.protected:
                context['erreurs_protection'].append("Ils sont rattachés aux données suivantes : %s." % Formate_liste_objets(objets=collector.protected))

            # Autres protections
            if hasattr(self, "Check_protections"):
                protections = self.Check_protections(objets=self.get_objets())
                if protections:
                    context['erreurs_protection'].append("Protection contre la suppression : %s." % utils_texte.Convert_liste_to_texte_virgules(protections))

        return context

    def get_objets(self):
        listepk = [int(id) for id in self.kwargs.get("listepk").split(";")]
        liste_objets = self.model.objects.filter(pk__in=listepk)
        return liste_objets

    def post(self, request, **kwargs):
        liste_objets = []

        # Fonction bonus
        if hasattr(self, "Avant_suppression"):
            if not self.Avant_suppression(objets=self.get_objets()):
                return HttpResponseRedirect(self.get_success_url(), status=303)

        # Suppression des objets
        for objet in self.get_objets():
            liste_objets.append(objet)
            pk = objet.pk

            # Suppression de l'objet
            try:
                message_erreur = objet.delete()
                if isinstance(message_erreur, str):
                    messages.add_message(request, messages.ERROR, message_erreur)
                    return HttpResponseRedirect(self.get_success_url(), status=303)
            except ProtectedError as e:
                texte_resultats = Formate_liste_objets(objets=e.protected_objects)
                messages.add_message(request, messages.ERROR, "La suppression de '%s' est impossible car cet élément est rattaché aux données suivantes : %s." % (objet, texte_resultats))
                return HttpResponseRedirect(self.get_success_url(), status=303)

            # Enregistrement dans l'historique
            objet.pk = pk
            self.save_historique(objet)

        # Confirmation de la suppression
        messages.add_message(self.request, messages.SUCCESS, 'Suppressions effectuées avec succès')

        # Fonction bonus
        if hasattr(self, "Apres_suppression"):
            self.Apres_suppression(objets=liste_objets)

        return HttpResponseRedirect(self.get_success_url())



class Dupliquer(CustomView, TemplateView):
    template_name = "core/crud/confirm_dupliquer_in_box.html"

    def get_context_data(self, **kwargs):
        context = super(Dupliquer, self).get_context_data(**kwargs)
        context['box_titre'] = "Dupliquer %s" % self.objet_singulier
        self.object = self.model.objects.get(pk=self.kwargs.get("pk", None))
        context['object'] = self.object
        return context

    def get_success_url(self):
        next = self.request.POST.get('next')
        if next:
            return next
        return reverse_lazy(self.url_liste)

    def post(self, request, **kwargs):
        """ A surcharger """
        # Duplication basique d'objet ci-dessous :
        objet = self.model.objects.get(pk=kwargs.get("pk", None))
        nouvel_objet = objet
        nouvel_objet.pk = None
        nouvel_objet.save()
        return self.Redirection()

    def Redirection(self, url=None):
        messages.add_message(self.request, messages.SUCCESS, "Duplication effectuée avec succès")
        if url:
            messages.add_message(self.request, messages.INFO, "L'objet dupliqué vient d'être ouvert")
        return HttpResponseRedirect(url if url else self.get_success_url())
