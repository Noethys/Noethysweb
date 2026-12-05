# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

"""
Validateurs de mot de passe complémentaires (à déclarer dans AUTH_PASSWORD_VALIDATORS) :
- PwnedPasswordValidator : refuse les mots de passe présents dans les fuites de données connues
  (API Pwned Passwords de Have I Been Pwned, modèle k-anonymity : seuls les 5 premiers caractères
  du hash SHA-1 sont transmis, le mot de passe ne quitte jamais le serveur).
- ContextWordsValidator : refuse les mots de passe construits principalement autour du nom de l'application,
  de l'organisateur ou de sa commune (y compris avec accents retirés ou en « leet speak »). Un de ces mots
  reste accepté au sein d'une phrase de passe suffisamment longue (ex : « Ma famille est super 2024 »).
"""

import hashlib, logging, re, unicodedata
logger = logging.getLogger(__name__)
from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _


class PwnedPasswordValidator:
    """ Refuse les mots de passe apparaissant dans des fuites de données connues """

    def __init__(self, timeout=2, seuil=1, url="https://api.pwnedpasswords.com/range/"):
        self.timeout = timeout
        self.seuil = seuil
        self.url = url

    def Get_nbre_fuites(self, password):
        """ Renvoie le nombre d'apparitions du mot de passe dans les fuites, ou None si l'API est injoignable """
        import requests
        sha1 = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
        prefixe, suffixe = sha1[:5], sha1[5:]
        try:
            reponse = requests.get(self.url + prefixe, headers={"Add-Padding": "true", "User-Agent": "Noethysweb"}, timeout=self.timeout)
            reponse.raise_for_status()
        except Exception as err:
            logger.warning("Validateur de mot de passe : API Pwned Passwords injoignable, vérification ignorée (%s)." % err)
            return None
        for ligne in reponse.text.splitlines():
            hash_suffixe, _sep, nbre = ligne.strip().partition(":")
            if hash_suffixe == suffixe:
                try:
                    return int(nbre)
                except ValueError:
                    return 0
        return 0

    def validate(self, password, user=None):
        nbre = self.Get_nbre_fuites(password)
        # Si l'API est injoignable (None), on laisse passer pour ne pas bloquer les utilisateurs
        if nbre is not None and nbre >= self.seuil:
            raise ValidationError(
                _("Ce mot de passe apparaît dans des fuites de données connues. Choisissez-en un autre."),
                code="password_pwned")

    def get_help_text(self):
        return _("Votre mot de passe ne doit pas figurer dans une fuite de données connue.")


# Conversion du « leet speak » courant (P@ssw0rd, N0ethys...)
TABLE_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b", "@": "a", "$": "s", "!": "i", "€": "e"})


def Normaliser(texte):
    """ Minuscules, accents retirés, leet speak converti, lettres uniquement """
    texte = unicodedata.normalize("NFKD", texte or "").encode("ascii", "ignore").decode("ascii") if texte else ""
    texte = texte.lower().translate(TABLE_LEET)
    return re.sub(r"[^a-z]", "", texte)


def Normaliser_brut(texte):
    """ Minuscules et accents retirés, lettres uniquement (sans conversion leet) """
    texte = unicodedata.normalize("NFKD", texte or "").encode("ascii", "ignore").decode("ascii") if texte else ""
    return re.sub(r"[^a-z]", "", texte.lower())


class ContextWordsValidator:
    """ Refuse les mots de passe construits principalement autour du nom de l'application, de l'organisateur ou de sa commune.
        Le mot de passe est refusé s'il contient un mot interdit et si les caractères restants, une fois ce mot retiré,
        sont moins nombreux que reste_min : « Noethys2024! » est refusé, « Ma famille est super 2024 » est accepté. """

    MOTS_DEFAUT = ("noethys", "noethysweb", "portail", "famille", "mairie", "motdepasse", "password")

    def __init__(self, mots=None, longueur_min=4, inclure_organisateur=True, reste_min=8):
        self.mots = list(mots) if mots is not None else list(self.MOTS_DEFAUT)
        self.longueur_min = longueur_min
        self.reste_min = reste_min
        self.inclure_organisateur = inclure_organisateur

    def Get_mots_organisateur(self):
        """ Nom de l'organisateur et ville, découpés en mots """
        mots = []
        try:
            from core.models import Organisateur
            for organisateur in Organisateur.objects.all().only("nom", "ville"):
                for valeur in (organisateur.nom, organisateur.ville):
                    if not valeur:
                        continue
                    # Le nom complet compacté (ex : « saintmartin ») et chaque mot séparément
                    mots.append(valeur)
                    mots.extend(re.split(r"[\s\-'’_/.,]+", valeur))
        except Exception as err:
            logger.warning("Validateur de mot de passe : impossible de lire l'organisateur (%s)." % err)
        return mots

    def Get_mots_interdits(self):
        mots = list(self.mots)
        if self.inclure_organisateur:
            mots.extend(self.Get_mots_organisateur())
        resultat = set()
        for mot in mots:
            mot_normalise = Normaliser_brut(mot)
            if len(mot_normalise) >= self.longueur_min:
                resultat.add(mot_normalise)
        return resultat

    def validate(self, password, user=None):
        variantes = {Normaliser_brut(password), Normaliser(password)}
        # Caractères significatifs du mot de passe (les espaces ne comptent pas)
        longueur = len("".join((password or "").split()))
        # Les mots les plus longs sont testés en premier (ex : « saintmartin » avant « martin »)
        for mot in sorted(self.Get_mots_interdits(), key=len, reverse=True):
            if any(mot in variante for variante in variantes) and longueur - len(mot) < self.reste_min:
                raise ValidationError(
                    _("Le mot de passe repose trop sur « %(mot)s » (nom de l'application, de la structure ou de la commune). Ajoutez d'autres mots ou caractères."),
                    code="password_context", params={"mot": mot})

    def get_help_text(self):
        return _("Votre mot de passe ne doit pas reposer principalement sur le nom de l'application, de la structure ou de la commune.")
