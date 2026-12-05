# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

""" Double authentification des utilisateurs (hors portail) : TOTP (RFC 6238), codes de secours,
code par email en solution de repli et appareils de confiance. """

import base64, datetime, hashlib, hmac, json, logging, secrets, struct, time
from urllib.parse import quote
logger = logging.getLogger(__name__)
from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone


# Paramètres de l'instance (table Parametre, catégorie dédiée)
CATEGORIE_PARAMETRES = "double_authentification"
CLE_CACHE_PARAMETRES = "parametres_double_authentification"
PARAMETRES_DEFAUT = {
    "politique": "facultative",
    "delai_grace": 14,
    "date_debut_obligation": "",
    "date_debut_superutilisateurs": "",
    "autoriser_email": False,
    "duree_confiance": 30,
}
POLITIQUES = [
    ("desactivee", "Désactivée"),
    ("facultative", "Facultative"),
    ("superutilisateurs", "Obligatoire pour les superutilisateurs"),
    ("tous", "Obligatoire pour tous les utilisateurs (hors portail)"),
]
DUREES_CONFIANCE = [(0, "Désactivé"), (7, "7 jours"), (30, "30 jours")]

# TOTP
PERIODE_TOTP = 30
NBRE_CHIFFRES = 6
FENETRE_TOLERANCE = 1

# Codes de secours
NBRE_CODES_SECOURS = 10
ALPHABET_CODES_SECOURS = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"

# Codes par email
DUREE_VALIDITE_CODE_EMAIL = 10 * 60
DELAI_ENTRE_EMAILS = 60
NBRE_MAX_EMAILS = 5

# Session
CLE_SESSION_ATTENTE = "double_auth_attente"
CLE_SESSION_VERIFIEE = "double_auth_verifiee"
CLE_SESSION_SECRET_ENROLEMENT = "double_auth_secret_enrolement"
CLE_SESSION_RAPPEL = "double_auth_rappel_affiche"
DUREE_VALIDITE_ATTENTE = 5 * 60

# Appareils de confiance
NOM_COOKIE_CONFIANCE = "noethysweb_2fa_confiance"
SEL_COOKIE_CONFIANCE = "noethysweb.double_authentification.confiance"


# ------------------------------------------------------------------------------------------
# Paramètres
# ------------------------------------------------------------------------------------------

def Get_parametres():
    parametres = cache.get(CLE_CACHE_PARAMETRES)
    if parametres is None:
        from core.utils import utils_parametres
        parametres = dict(PARAMETRES_DEFAUT)
        parametres.update(utils_parametres.Get_categorie(categorie=CATEGORIE_PARAMETRES, parametres=PARAMETRES_DEFAUT))
        # Valeurs vides en base (False, 0...) : retour aux types attendus
        parametres["delai_grace"] = int(parametres.get("delai_grace") or 0)
        parametres["duree_confiance"] = int(parametres.get("duree_confiance") or 0)
        parametres["autoriser_email"] = bool(parametres.get("autoriser_email"))
        parametres["date_debut_obligation"] = parametres.get("date_debut_obligation") or ""
        parametres["date_debut_superutilisateurs"] = parametres.get("date_debut_superutilisateurs") or ""
        if parametres.get("politique") not in dict(POLITIQUES):
            parametres["politique"] = "facultative"
        cache.set(CLE_CACHE_PARAMETRES, parametres, 300)
    return parametres


def Set_parametres(parametres={}):
    from core.utils import utils_parametres
    utils_parametres.Set_categorie(categorie=CATEGORIE_PARAMETRES, parametres=parametres)
    cache.delete(CLE_CACHE_PARAMETRES)


def Est_activee(parametres=None):
    """ La fonctionnalité est-elle disponible dans l'instance ? """
    parametres = parametres or Get_parametres()
    return parametres["politique"] != "desactivee"


def Est_requise(utilisateur=None, parametres=None):
    """ La double authentification est-elle obligatoire pour cet utilisateur ? """
    parametres = parametres or Get_parametres()
    if utilisateur is None or utilisateur.categorie != "utilisateur":
        return False
    if parametres["politique"] == "tous":
        return True
    if parametres["politique"] == "superutilisateurs":
        return bool(utilisateur.is_superuser)
    return False


def Get_date_debut(valeur=""):
    try:
        return datetime.date.fromisoformat(valeur)
    except (TypeError, ValueError):
        return None


def Get_date_limite(parametres=None, utilisateur=None):
    """ Date à partir de laquelle l'activation est imposée (fin de la période de grâce).
        Pour un superutilisateur, l'obligation déjà en place pour les superutilisateurs est conservée
        quand elle est étendue à tous les utilisateurs (pas de nouvelle période de grâce). """
    parametres = parametres or Get_parametres()
    if parametres["politique"] not in ("superutilisateurs", "tous"):
        return None
    date_debut = Get_date_debut(parametres["date_debut_obligation"]) or datetime.date.today()
    if utilisateur is not None and utilisateur.is_superuser:
        date_debut_superutilisateurs = Get_date_debut(parametres["date_debut_superutilisateurs"])
        if date_debut_superutilisateurs:
            date_debut = min(date_debut, date_debut_superutilisateurs)
    return date_debut + datetime.timedelta(days=parametres["delai_grace"])


def Periode_grace_terminee(parametres=None, utilisateur=None):
    date_limite = Get_date_limite(parametres, utilisateur)
    return date_limite is not None and datetime.date.today() >= date_limite


# ------------------------------------------------------------------------------------------
# Compte
# ------------------------------------------------------------------------------------------

def Get_double_auth(utilisateur=None, creer=False):
    from core.models import DoubleAuthentification
    if creer:
        return DoubleAuthentification.objects.get_or_create(utilisateur=utilisateur)[0]
    return DoubleAuthentification.objects.filter(utilisateur=utilisateur).first()


def Est_active(double_auth=None):
    return bool(double_auth and double_auth.active and double_auth.secret)


def Est_bloquee(double_auth=None):
    if not double_auth or not double_auth.date_blocage:
        return False
    return timezone.now() < double_auth.date_blocage + datetime.timedelta(hours=settings.AXES_COOLOFF_TIME)


def Get_etat(utilisateur=None, double_auth=None, parametres=None):
    """ Etat affiché dans le paramétrage : active, bloquee, attente, non_requise """
    if Est_bloquee(double_auth):
        return "bloquee"
    if Est_active(double_auth):
        return "active"
    if Est_requise(utilisateur, parametres):
        return "attente"
    return "non_requise"


def Activer(double_auth=None, secret=None, pas=None):
    double_auth.secret = secret
    double_auth.active = True
    double_auth.date_activation = timezone.now()
    double_auth.dernier_pas = pas
    double_auth.nbre_echecs = 0
    double_auth.date_blocage = None
    codes = Generer_codes_secours(double_auth, enregistrer=False)
    double_auth.save()
    return codes


def Reinitialiser(double_auth=None):
    """ Supprime la configuration (téléphone perdu, départ...) et les appareils de confiance """
    if not double_auth:
        return
    double_auth.active = False
    double_auth.secret = None
    double_auth.codes_secours = None
    double_auth.dernier_pas = None
    double_auth.date_activation = None
    double_auth.nbre_echecs = 0
    double_auth.date_blocage = None
    double_auth.save()
    double_auth.utilisateur.appareils_confiance.all().delete()


def Enregistrer_succes(double_auth=None, methode=""):
    double_auth.nbre_echecs = 0
    double_auth.date_blocage = None
    double_auth.date_derniere_verification = timezone.now()
    double_auth.methode_derniere_verification = methode
    double_auth.save(update_fields=["nbre_echecs", "date_blocage", "date_derniere_verification", "methode_derniere_verification"])


def Enregistrer_echec(double_auth=None):
    """ Renvoie True si le compte vient d'être bloqué.
        Mises à jour atomiques : des requêtes simultanées ne peuvent pas contourner la limite d'essais. """
    from core.models import DoubleAuthentification
    DoubleAuthentification.objects.filter(pk=double_auth.pk).update(nbre_echecs=F("nbre_echecs") + 1)
    bloque = DoubleAuthentification.objects.filter(pk=double_auth.pk, nbre_echecs__gte=settings.AXES_FAILURE_LIMIT).update(nbre_echecs=0, date_blocage=timezone.now()) > 0
    double_auth.refresh_from_db(fields=["nbre_echecs", "date_blocage"])
    logger.warning("Double authentification : code erroné pour le compte %s" % double_auth.utilisateur)
    return bloque


def Debloquer(double_auth=None):
    double_auth.nbre_echecs = 0
    double_auth.date_blocage = None
    double_auth.save(update_fields=["nbre_echecs", "date_blocage"])


# ------------------------------------------------------------------------------------------
# TOTP (RFC 6238)
# ------------------------------------------------------------------------------------------

def Generer_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def Formater_secret(secret=""):
    return " ".join(secret[i:i + 4] for i in range(0, len(secret), 4))


def Get_pas_actuel():
    return int(time.time()) // PERIODE_TOTP


def Calculer_code(secret="", pas=0):
    cle = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    empreinte = hmac.new(cle, struct.pack(">Q", pas), hashlib.sha1).digest()
    decalage = empreinte[-1] & 0x0F
    valeur = struct.unpack(">I", empreinte[decalage:decalage + 4])[0] & 0x7FFFFFFF
    return str(valeur % (10 ** NBRE_CHIFFRES)).zfill(NBRE_CHIFFRES)


def Normaliser_code(code=""):
    return "".join(caractere for caractere in (code or "") if caractere.isalnum()).upper()


def Verifier_totp(secret="", code="", dernier_pas=None):
    """ Renvoie le pas TOTP correspondant au code, ou None. Un pas déjà utilisé est refusé (anti-rejeu). """
    code = Normaliser_code(code)
    if not secret or len(code) != NBRE_CHIFFRES or not code.isdigit():
        return None
    pas_actuel = Get_pas_actuel()
    for decalage in range(-FENETRE_TOLERANCE, FENETRE_TOLERANCE + 1):
        pas = pas_actuel + decalage
        if dernier_pas is not None and pas <= dernier_pas:
            continue
        if hmac.compare_digest(Calculer_code(secret, pas), code):
            return pas
    return None


def Get_uri(secret="", utilisateur=None):
    """ URI otpauth la plus courte possible : plus elle est courte, moins le QR code est dense et plus il est facile à scanner.
        Les paramètres par défaut (SHA1, 6 chiffres, 30 secondes) sont omis. L'émetteur est indiqué par le paramètre issuer. """
    from core.models import Organisateur
    organisateur = Organisateur.objects.filter(pk=1).first()
    emetteur = "Noethysweb - %s" % organisateur.nom if organisateur and organisateur.nom else "Noethysweb"
    emetteur = emetteur.replace(":", " ")
    if len(emetteur) > 40:
        emetteur = emetteur[:40].rsplit(" ", 1)[0].rstrip(" -")
    return "otpauth://totp/%s?secret=%s&issuer=%s" % (quote(utilisateur.username.replace(":", " ")), secret, quote(emetteur))


def Get_qrcode(uri="", marge=4):
    """ QR code au format data URL (SVG) : image vectorielle, nette quelle que soit la taille d'affichage et le zoom de l'écran.
        Le SVG est construit à partir de la matrice de pystrich (attribut disponible dans toutes les versions de la librairie). """
    from pystrich.qrcode import QRCodeEncoder
    matrice = QRCodeEncoder(uri).matrix
    taille = len(matrice) + 2 * marge
    rectangles = []
    for y, ligne in enumerate(matrice):
        x = 0
        while x < len(ligne):
            if ligne[x] == 1:
                debut = x
                while x < len(ligne) and ligne[x] == 1:
                    x += 1
                rectangles.append('<rect x="%d" y="%d" width="%d" height="1"/>' % (debut + marge, y + marge, x - debut))
            else:
                x += 1
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" shape-rendering="crispEdges"><rect width="%d" height="%d" fill="#fff"/><g fill="#000">%s</g></svg>' % (
        taille, taille, taille, taille, "".join(rectangles))
    return "data:image/svg+xml;charset=utf-8,%s" % quote(svg)


# ------------------------------------------------------------------------------------------
# Codes de secours
# ------------------------------------------------------------------------------------------

def Get_empreinte(valeur=""):
    return hmac.new(settings.SECRET_KEY.encode("utf-8"), valeur.encode("utf-8"), hashlib.sha256).hexdigest()


def Generer_codes_secours(double_auth=None, enregistrer=True):
    """ Génère de nouveaux codes (les anciens sont invalidés). Seules les empreintes sont stockées. """
    codes = []
    for x in range(NBRE_CODES_SECOURS):
        code = "".join(secrets.choice(ALPHABET_CODES_SECOURS) for y in range(8))
        codes.append("%s-%s" % (code[:4], code[4:]))
    double_auth.codes_secours = json.dumps([Get_empreinte(Normaliser_code(code)) for code in codes])
    if enregistrer:
        double_auth.save(update_fields=["codes_secours"])
    return codes


def Get_nbre_codes_secours(double_auth=None):
    try:
        return len(json.loads(double_auth.codes_secours or "[]"))
    except ValueError:
        return 0


def Verifier_code_secours(double_auth=None, code=""):
    """ Vérifie et consomme un code de secours (sans enregistrer) """
    code = Normaliser_code(code)
    if len(code) != 8:
        return False
    try:
        empreintes = json.loads(double_auth.codes_secours or "[]")
    except ValueError:
        return False
    empreinte_code = Get_empreinte(code)
    for empreinte in empreintes:
        if hmac.compare_digest(empreinte, empreinte_code):
            empreintes.remove(empreinte)
            double_auth.codes_secours = json.dumps(empreintes)
            return True
    return False


def Consommer_pas_totp(double_auth=None, pas=None):
    """ Enregistre le pas TOTP utilisé de façon atomique : un même code envoyé par deux requêtes simultanées n'est accepté qu'une fois """
    from core.models import DoubleAuthentification
    nbre = DoubleAuthentification.objects.filter(pk=double_auth.pk).filter(Q(dernier_pas__isnull=True) | Q(dernier_pas__lt=pas)).update(dernier_pas=pas)
    if nbre:
        double_auth.dernier_pas = pas
    return nbre > 0


def Consommer_code_secours(double_auth=None, code=""):
    """ Vérifie et consomme un code de secours dans une transaction (verrouillage de la ligne) """
    from core.models import DoubleAuthentification
    if len(Normaliser_code(code)) != 8:
        return False
    with transaction.atomic():
        double_auth_verrouillee = DoubleAuthentification.objects.select_for_update().get(pk=double_auth.pk)
        if not Verifier_code_secours(double_auth_verrouillee, code):
            return False
        double_auth_verrouillee.save(update_fields=["codes_secours"])
    double_auth.codes_secours = double_auth_verrouillee.codes_secours
    return True


def Verifier_code(double_auth=None, code="", attente=None):
    """ Vérifie un code saisi : TOTP, code de secours ou code reçu par email.
        Renvoie la méthode utilisée ou None. Le code utilisé est immédiatement invalidé. """
    pas = Verifier_totp(double_auth.secret, code, double_auth.dernier_pas)
    if pas is not None and Consommer_pas_totp(double_auth, pas):
        return "totp"
    if attente and Verifier_code_email(attente, code):
        return "email"
    if Consommer_code_secours(double_auth, code):
        return "secours"
    return None


# ------------------------------------------------------------------------------------------
# Connexion en deux étapes
# ------------------------------------------------------------------------------------------

def Verification_necessaire(utilisateur=None, parametres=None):
    if utilisateur is None or utilisateur.categorie != "utilisateur" or not Est_activee(parametres):
        return False
    return Est_active(Get_double_auth(utilisateur))


def Creer_attente(request=None, utilisateur=None):
    """ Mot de passe validé : l'utilisateur n'est pas encore connecté, il doit saisir son code """
    request.session[CLE_SESSION_ATTENTE] = {
        "idutilisateur": utilisateur.pk,
        "backend": getattr(utilisateur, "backend", "django.contrib.auth.backends.ModelBackend"),
        "horodatage": time.time(),
    }


def Get_attente(request=None):
    """ Renvoie (attente, utilisateur) si une vérification est en cours et valide """
    from core.models import Utilisateur
    attente = request.session.get(CLE_SESSION_ATTENTE)
    if not attente or time.time() - attente.get("horodatage", 0) > DUREE_VALIDITE_ATTENTE:
        Supprimer_attente(request)
        return None, None
    utilisateur = Utilisateur.objects.filter(pk=attente.get("idutilisateur"), is_active=True, categorie="utilisateur").first()
    if not utilisateur:
        Supprimer_attente(request)
        return None, None
    return attente, utilisateur


def Enregistrer_attente(request=None, attente=None):
    request.session[CLE_SESSION_ATTENTE] = attente
    request.session.modified = True


def Supprimer_attente(request=None):
    request.session.pop(CLE_SESSION_ATTENTE, None)


def Envoyer_code_email(request=None, utilisateur=None, attente=None):
    """ Envoie un code à usage unique par email. Renvoie un message d'erreur ou None. """
    if not utilisateur.email:
        return "Aucune adresse email n'est renseignée sur votre compte."
    maintenant = time.time()
    if attente.get("nbre_emails", 0) >= NBRE_MAX_EMAILS:
        return "Le nombre maximal d'envois est atteint. Reconnectez-vous pour recommencer."
    if maintenant - attente.get("date_email", 0) < DELAI_ENTRE_EMAILS:
        return "Un code vient de vous être envoyé. Patientez une minute avant d'en demander un nouveau."

    code = "".join(secrets.choice("0123456789") for x in range(NBRE_CHIFFRES))
    resultat = Envoyer_email(request=request, utilisateur=utilisateur, nom_template="code",
                             contexte={"code": code, "duree": DUREE_VALIDITE_CODE_EMAIL // 60})
    if resultat != 1:
        return resultat if isinstance(resultat, str) else "L'envoi de l'email a échoué."

    attente["code_email"] = Get_empreinte("email-%s-%s" % (utilisateur.pk, code))
    attente["expiration_email"] = maintenant + DUREE_VALIDITE_CODE_EMAIL
    attente["date_email"] = maintenant
    attente["nbre_emails"] = attente.get("nbre_emails", 0) + 1
    # La durée de la vérification en cours est prolongée pour laisser le temps de recevoir l'email
    attente["horodatage"] = maintenant
    Enregistrer_attente(request, attente)
    return None


def Verifier_code_email(attente=None, code=""):
    code = Normaliser_code(code)
    if not attente.get("code_email") or time.time() > attente.get("expiration_email", 0) or len(code) != NBRE_CHIFFRES:
        return False
    if hmac.compare_digest(attente["code_email"], Get_empreinte("email-%s-%s" % (attente["idutilisateur"], code))):
        # Code à usage unique
        attente.pop("code_email", None)
        return True
    return False


def Envoyer_email(request=None, utilisateur=None, nom_template="", contexte={}):
    """ Envoi d'un email système à un utilisateur (code de vérification ou relance) """
    from core.models import AdresseMail
    from core.utils import utils_portail
    from portail.utils import utils_email
    adresse_exp = utilisateur.Get_adresse_exp_defaut()
    if not adresse_exp or not adresse_exp.actif:
        idadresse_exp = utils_portail.Get_parametre(code="connexion_adresse_exp")
        adresse_exp = AdresseMail.objects.filter(pk=idadresse_exp, actif=True).first() if idadresse_exp else None
    if not adresse_exp:
        return "Aucune adresse d'expédition d'emails n'est disponible. Contactez l'administrateur."
    return utils_email.Envoyer_email(
        utilisateur=utilisateur, request=request, adresse=utilisateur.email, adresse_exp=adresse_exp,
        nom_template_sujet="core/emails/double_authentification_%s_sujet.txt" % nom_template,
        nom_template_texte="core/emails/double_authentification_%s.txt" % nom_template,
        extra_email_context=contexte)


def Valider_connexion(request=None, utilisateur=None, backend=None):
    """ Connexion effective après la vérification du code """
    from django.contrib.auth import login
    from django.contrib.auth.models import update_last_login
    Supprimer_attente(request)
    login(request, utilisateur, backend=backend)
    update_last_login(None, utilisateur)
    request.session[CLE_SESSION_VERIFIEE] = True


# ------------------------------------------------------------------------------------------
# Appareils de confiance
# ------------------------------------------------------------------------------------------

def Get_cookie_path():
    return getattr(settings, "SESSION_COOKIE_PATH", "/") or "/"


def Get_empreinte_mdp(utilisateur=None):
    """ Empreinte du mot de passe : tout changement de mot de passe invalide les appareils de confiance """
    return Get_empreinte("mdp-%s" % utilisateur.password)[:20]


def Creer_appareil_confiance(request=None, response=None, utilisateur=None, parametres=None):
    from core.models import AppareilConfiance
    parametres = parametres or Get_parametres()
    duree = parametres["duree_confiance"]
    if not duree:
        return
    jeton = secrets.token_urlsafe(32)
    AppareilConfiance.objects.create(utilisateur=utilisateur, empreinte_jeton=Get_empreinte(jeton),
                                     description=request.META.get("HTTP_USER_AGENT", "")[:250],
                                     date_expiration=timezone.now() + datetime.timedelta(days=duree))
    # Purge des appareils expirés
    AppareilConfiance.objects.filter(utilisateur=utilisateur, date_expiration__lt=timezone.now()).delete()
    response.set_signed_cookie(NOM_COOKIE_CONFIANCE, "%d:%s:%s" % (utilisateur.pk, jeton, Get_empreinte_mdp(utilisateur)), salt=SEL_COOKIE_CONFIANCE,
                               max_age=duree * 86400, path=Get_cookie_path(), secure=request.is_secure() or getattr(settings, "SESSION_COOKIE_SECURE", False),
                               httponly=True, samesite="Lax")


def Verifier_appareil_confiance(request=None, utilisateur=None, parametres=None):
    from core.models import AppareilConfiance
    parametres = parametres or Get_parametres()
    duree = parametres["duree_confiance"]
    if not duree:
        return False
    valeur = request.get_signed_cookie(NOM_COOKIE_CONFIANCE, default=None, salt=SEL_COOKIE_CONFIANCE, max_age=duree * 86400)
    if not valeur or valeur.count(":") != 2:
        return False
    idutilisateur, jeton, empreinte_mdp = valeur.split(":")
    if idutilisateur != str(utilisateur.pk) or not hmac.compare_digest(empreinte_mdp, Get_empreinte_mdp(utilisateur)):
        return False
    return AppareilConfiance.objects.filter(utilisateur=utilisateur, empreinte_jeton=Get_empreinte(jeton), date_expiration__gt=timezone.now()).exists()


# ------------------------------------------------------------------------------------------
# Historique
# ------------------------------------------------------------------------------------------

def Historiser(titre="", detail="", utilisateur=None, utilisateur_concerne=None):
    from core.utils import utils_historique
    if utilisateur_concerne and utilisateur_concerne != utilisateur:
        detail = ("Compte %s. %s" % (utilisateur_concerne.username, detail)).strip()
    utils_historique.Ajouter(titre="Double authentification : %s" % titre, detail=detail, utilisateur=utilisateur,
                             objet="Utilisateur", idobjet=utilisateur_concerne.pk if utilisateur_concerne else None, classe="Utilisateur")
