# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging, requests, time
logger = logging.getLogger(__name__)
from django.core.cache import cache
from django.template import Template, RequestContext
from core.models import Organisateur, Famille, Rattachement
from core.data import data_civilites
from fiche_famille.forms.famille_quotients import Formulaire_saisie_api_particulier

URL_API = "https://particulier.api.gouv.fr"
DELAI_MAX_REPONSE = 15  # en secondes
INTERVALLE_REQUETES = 0.06  # en secondes (la volumétrie est limitée à 20 requêtes par seconde)
NBRE_MAX_ESSAIS = 3  # si l'API répond qu'elle reçoit trop de requêtes (code 429)


def Check_token(token):
    headers = {"Authorization": "Bearer %s" % token, "Accept": "application/json"}
    reponse = requests.get(URL_API + "/api/introspect", headers=headers, params={"token": token})
    return reponse.status_code == 200


class Resultat:
    def __init__(self, request=None, famille=None, individu=None, reponse=None, erreurs=[], relancable=False):
        self.request = request
        self.famille = famille
        self.individu = individu
        self.code_reponse = reponse.status_code if reponse != None else None
        self.json_reponse = reponse.json() if reponse != None else {}
        self.succes = self.code_reponse == 200
        self.data = self.json_reponse.get("data", {}) if self.json_reponse else None
        # relancable : l'échec vient de l'API et non de la fiche, la recherche peut donc être retentée
        self.relancable = relancable or self.code_reponse == 429 or (self.code_reponse or 0) >= 500
        # La valeur peut être égale à 0 : il faut la distinguer d'une absence de valeur
        self.valeur = ((self.data or {}).get("quotient_familial") or {}).get("valeur") if self.succes else None
        if erreurs:
            # Erreurs données manuellement
            self.erreurs = erreurs
        else:
            # Erreurs retournées par l'API
            self.erreurs = ["%s : %s. %s." % (individu, erreur["title"], erreur["detail"]) for erreur in self.json_reponse.get("errors", [])]

    def Get_html_erreurs(self):
        return self.individu.Get_nom() + " <ul class='p-0 m-0' style='list-style-type:none;'>%s</ul>" % "".join(["<li><i class='icon fa fa-warning text-danger'></i> %s</li>" % erreur for erreur in self.erreurs])

    def Get_html_detail(self):
        context = {
            "individu": self.individu,
            "data": self.data,
        }
        html = """
        <div class="row">
            <div class="col-7">
                <p><i class='fa fa-check-circle text-success margin-r-5'></i>Dossier trouvé avec l'identité de {{ individu }}</p>
                <dl>
                    {% if data.allocataires %}
                        <dt>Allocataires</dt>
                        <dd>
                            {% for allocataire in data.allocataires %}
                                <div>
                                    {{ allocataire.prenoms|title }} {{ allocataire.nom_naissance }}{% if allocataire.nom_usage %} ({{ allocataire.nom_usage }}){% endif %}, 
                                    né{% if allocataire.sexe == "F" %}e{% endif %} le {{ allocataire.date_naissance|date_eng_fr }}
                                </div>
                            {% endfor %}
                        </dd>
                    {% endif %}
                    {% if data.enfants %}
                        <dt>Enfants</dt>
                        <dd>
                            {% for enfant in data.enfants %}
                                <div>
                                    {{ enfant.prenoms|title }} {{ enfant.nom_naissance }}{% if enfant.nom_usage %} ({{ enfant.nom_usage }}){% endif %}, 
                                    né{% if enfant.sexe == "F" %}e{% endif %} le {{ enfant.date_naissance|date_eng_fr }}
                                </div>
                            {% endfor %}
                        </dd>
                    {% endif %}
                    {% if data.adresse %}
                        <dt>Adresse déclarée</dt>
                        <dd>
                            {% if data.adresse.numero_libelle_voie %}{{ data.adresse.numero_libelle_voie|title }}{% endif %}
                            {% if data.adresse.lieu_dit %}{{ data.adresse.lieu_dit|title }}{% endif %}
                            {{ data.adresse.code_postal_ville }} 
                            {{ data.adresse.pays }}
                        </dd>
                    {% endif %}
                </dl>
            </div>
            <div class="col-5">
                <div class="small-box bg-info">
                    <div class="inner">
                        <h3>{{ data.quotient_familial.valeur }}</h3>
                        <p>{{ data.quotient_familial.fournisseur }}</p>
                    </div>
                    <div class="icon"><i class="fa fa-euro"></i></div>
                    <span class="small-box-footer">
                        <div>Quotient en {{ data.quotient_familial.mois|nom_mois|lower }} {{ data.quotient_familial.annee }}</div>
                        <div>Dernier recalcul en {{ data.quotient_familial.mois_calcul|nom_mois|lower }} {{ data.quotient_familial.annee_calcul }}</div>
                    </span>
                </div>
            </div>
        </div>
        """
        return Template(html).render(RequestContext(self.request, context))

    def Get_html_resultat(self):
        context = {
            "individu": self.individu,
            "data": self.data,
            "form": Formulaire_saisie_api_particulier(idfamille=self.famille.pk, data_quotient=self.data["quotient_familial"]),
        }
        html = self.Get_html_detail()
        html += """
        {% load crispy_forms_tags %}
        <div style="border-top: 1px solid #e9ecef;padding-top: 1rem;">
            {% crispy form %}
        </div>
        <div class="buttonHolder">
            <div class="modal-footer" style="padding-bottom:0px;padding-right:0px;padding-left:0px;">
                {% if data.quotient_familial.valeur is not None %}
                    <button type="button" class="btn btn-primary" onclick="enregistrer_quotient()"><i class="fa fa-check margin-r-5"></i> Enregistrer ce quotient</button>
                {% endif %}
                <button type="button" class="btn btn-danger" data-bs-dismiss="modal"><i class='fa fa-ban margin-r-5'></i> Annuler</button>
            </div>
        </div>
        """
        return Template(html).render(RequestContext(self.request, context))


class Api_particulier:
    def __init__(self, request=None, mois=None, annee=None):
        """ mois et annee : Mois de situation en option """
        self.request = request
        self.erreurs_generales = []
        self.erreurs_familles = {}
        self.familles_a_relancer = set()
        self.mois = mois
        self.annee = annee
        self.heure_derniere_requete = 0
        self.Initialisation()

    def Initialisation(self):
        # Importation du numéro SIRET
        organisateur = cache.get("organisateur", None)
        if not organisateur:
            organisateur = cache.get_or_set("organisateur", Organisateur.objects.filter(pk=1).first())
        self.num_siret = organisateur.num_siret
        if not self.num_siret:
            self.erreurs_generales.append("Vous devez renseigner le numéro SIRET de la collectivité dans le menu Paramétrage > Organisateur > Numéro SIRET.")

        # Importation du token
        self.token = self.request.user.token_api_particulier
        if not self.token:
            self.erreurs_generales.append("Vous devez saisir votre jeton API Particulier dans le menu Paramétrage > API Particulier.")
        else:
            # Importation du mot de passe API Particulier
            mdp = cache.get("mdp_api_particulier_user%d" % self.request.user.pk)
            if not mdp:
                self.erreurs_generales.append("Vous n'avez pas saisi votre mot de passe API Particulier.")
            else:
                self.token += mdp

    @staticmethod
    def Get_individus_famille(famille=None, titulaires=None):
        """ Individus à rechercher dans l'ordre : Allocataire, titulaire hélios, représentants """
        if titulaires is None:
            titulaires = [r.individu for r in Rattachement.objects.select_related("individu").filter(famille=famille, categorie=1, titulaire=True).order_by("pk")]
        individus = []
        for individu in [famille.allocataire, famille.titulaire_helios] + titulaires:
            if individu and individu not in individus:
                individus.append(individu)
        return individus

    @staticmethod
    def Get_anomalies_individu(individu=None):
        """ Renvoie les données manquantes qui empêchent la recherche d'un individu """
        anomalies = []
        if not (data_civilites.GetCiviliteForIndividu(individu) or {}).get("sexe"):
            anomalies.append("La civilité ne permet pas de déterminer le sexe de l'individu.")
        if (individu.pays_naiss_insee or "99100") == "99100" and not individu.ville_naiss_insee:
            anomalies.append("La ville de naissance n'a pas été renseignée ou le code INSEE de cette ville n'a pas été trouvée.")
        return anomalies

    def Consulter_famille(self, famille=None):
        """ famille = objet Famille ou idfamille """
        if self.erreurs_generales:
            return None

        # Importation de la famille
        if isinstance(famille, int):
            famille = Famille.objects.get(pk=famille)

        # Vérifie autorisation de consultation
        if not famille.autorisation_apiparticulier:
            self.erreurs_familles[famille.pk] = ["Autorisation de consultation désactivée pour cette famille (Voir fiche famille > Rubrique Caisse).",]
            return None

        # Recherche QF pour chaque individu
        individus = self.Get_individus_famille(famille=famille)
        if not individus:
            self.erreurs_familles[famille.pk] = ["Aucun allocataire ni représentant titulaire dans cette famille."]
        for individu in individus:
            if not self.erreurs_generales:
                resultat = self.Consulter_individu(famille=famille, individu=individu)
                if resultat:
                    if resultat.succes:
                        self.familles_a_relancer.discard(famille.pk)
                        return resultat
                    else:
                        self.erreurs_familles.setdefault(famille.pk, [])
                        self.erreurs_familles[famille.pk] += resultat.erreurs
                        if resultat.relancable:
                            self.familles_a_relancer.add(famille.pk)

        return None

    def Consulter_individu(self, famille=None, individu=None):
        logger.debug("Consultation API Particulier pour %s..." % individu)
        if self.erreurs_generales:
            return None

        # Paramètres de base
        parametres = {
            "recipient": self.num_siret,
            "codeCogInseePaysNaissance": individu.pays_naiss_insee or "99100",
            "sexeEtatCivil": (data_civilites.GetCiviliteForIndividu(individu) or {}).get("sexe"),
            "nomNaissance": individu.nom_jfille or individu.nom,
            "prenoms[]": individu.prenom.split(" ") if individu.prenom else [],
        }

        # Si on souhaite une situation sur un mois donné
        if self.mois and self.annee:
            parametres["mois"] = self.mois
            parametres["annee"] = self.annee

        # Si naissance en France, on doit fournir le COG de la ville de naissance
        if parametres["codeCogInseePaysNaissance"] == "99100":
            parametres["codeCogInseeCommuneNaissance"] = individu.ville_naiss_insee

        # Si date de naissance existante
        if individu.date_naiss:
            parametres["moisDateNaissance"] = individu.date_naiss.month
            parametres["anneeDateNaissance"] = individu.date_naiss.year

        # Recherche d'erreurs avant la requête
        erreurs_preventives = ["%s : %s" % (individu, anomalie) for anomalie in self.Get_anomalies_individu(individu)]
        if erreurs_preventives:
            return Resultat(request=self.request, famille=famille, individu=individu, erreurs=erreurs_preventives)

        return self.Envoi_requete(famille=famille, individu=individu, parametres=parametres)

    def Envoi_requete(self, famille=None, individu=None, parametres=None):
        headers = {
            "Authorization": "Bearer %s" % self.token,
            "Accept": "application/json"
        }

        # Appel HTTP
        try:
            for num_essai in range(1, NBRE_MAX_ESSAIS + 1):
                # Espace les requêtes pour respecter la volumétrie
                time.sleep(max(0, INTERVALLE_REQUETES - (time.monotonic() - self.heure_derniere_requete)))
                self.heure_derniere_requete = time.monotonic()
                reponse = requests.get(URL_API + "/v3/dss/quotient_familial/identite", headers=headers, params=parametres, timeout=DELAI_MAX_REPONSE)
                if reponse.status_code != 429 or num_essai == NBRE_MAX_ESSAIS:
                    break
                # Trop de requêtes : on attend le délai demandé par l'API avant de réessayer (10 secondes au maximum)
                try:
                    attente = int(reponse.headers.get("Retry-After", 2))
                except ValueError:
                    attente = 2
                time.sleep(min(max(attente, 1), 10))
        except requests.exceptions.RequestException as err:
            logger.error("API Particulier injoignable : %s" % type(err).__name__)
            return Resultat(request=self.request, famille=famille, individu=individu, erreurs=["%s : L'API Particulier n'a pas répondu. Réessayez plus tard." % individu], relancable=True)

        # Vérifie que la réponse est bien un JSON (une page HTML peut être renvoyée en cas d'incident)
        try:
            json_reponse = reponse.json()
        except ValueError:
            logger.error("Réponse illisible de l'API Particulier (code %s)" % reponse.status_code)
            return Resultat(request=self.request, famille=famille, individu=individu, erreurs=["%s : Réponse illisible de l'API Particulier (code %s). Réessayez plus tard." % (individu, reponse.status_code)], relancable=True)

        if reponse.status_code in (401, 403):
            erreur = (json_reponse.get("errors") or [{}])[0]
            self.erreurs_generales.append("%s : %s" % (erreur.get("title", "Accès refusé"), erreur.get("detail", "code %s" % reponse.status_code)))
            return None

        return Resultat(request=self.request, famille=famille, individu=individu, reponse=reponse)

    def Get_html_erreurs(self, idfamille=None):
        context = {"erreurs": self.erreurs_generales}
        if idfamille:
            context["erreurs"] += self.erreurs_familles.get(idfamille, [])
        html = """
        <ul class='p-0' style='list-style-type:none;'>
            {% for erreur in erreurs %}
                <li><i class='icon fa fa-warning text-danger'></i> {{ erreur }}</li>
            {% endfor %}
        </ul>
        <div class="buttonHolder">
            <div class="modal-footer" style="padding-bottom:0px;padding-right:0px;padding-left:0px;">
                <button type="button" class="btn btn-danger" data-bs-dismiss="modal"><i class='fa fa-ban margin-r-5'></i> Fermer</button>
            </div>
        </div>
        """
        return Template(html).render(RequestContext(self.request, context))

    def Get_html_erreurs_famille(self, idfamille=None):
        context = {"erreurs": self.erreurs_familles.get(idfamille, [])}
        html = """
        <ul class='p-0 m-0' style='list-style-type:none;'>
            {% for erreur in erreurs %}
                <li><i class='icon fa fa-warning text-danger'></i> {{ erreur }}</li>
            {% endfor %}
        </ul>
        """
        return Template(html).render(RequestContext(self.request, context))
