# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import hashlib, logging, os, json, time, shutil, struct, tarfile, tempfile, threading, urllib.request, zipfile
logger = logging.getLogger(__name__)
from django.conf import settings

URL_MODELE = "https://alphacephei.com/vosk/models/vosk-model-small-fr-0.22.zip"
NOM_MODELE = "vosk-model-small-fr-0.22"
FICHIER_MODELE = NOM_MODELE + ".tar.gz"
FICHIER_VOCABULAIRE = "vocabulaire-small-fr-0.22.txt"

# Moteur de reconnaissance (vosk-browser, licence Apache 2.0) : téléchargé avec le modèle, contrôlé par son empreinte
VERSION_VOSK_JS = "0.0.8"
URLS_VOSK_JS = (
    "https://cdn.jsdelivr.net/npm/vosk-browser@%s/dist/vosk.js" % VERSION_VOSK_JS,
    "https://unpkg.com/vosk-browser@%s/dist/vosk.js" % VERSION_VOSK_JS,
)
SHA256_VOSK_JS = "29504515526e974f4cb053cf08811c4de5fb2a74007c0a5a957db50eaa8d5d0c"
FICHIER_VOSK_JS = "vosk-browser-%s.js" % VERSION_VOSK_JS

FICHIERS_PUBLICS = (FICHIER_MODELE, FICHIER_VOCABULAIRE, FICHIER_VOSK_JS)

FICHIER_ETAT = "installation.json"
DELAI_INSTALLATION_BLOQUEE = 120  # Secondes sans progression au-delà desquelles une installation est considérée comme interrompue

_verrou = threading.Lock()


def Get_repertoire():
    return getattr(settings, "VOSK_REPERTOIRE", None) or os.path.join(settings.BASE_DIR, "modele_vocal")


def _Migrer_ancien_repertoire():
    """ Les premières versions stockaient le modèle dans MEDIA_ROOT/vosk : déplacement vers le nouveau répertoire """
    ancien = os.path.join(settings.MEDIA_ROOT, "vosk")
    if os.path.isdir(ancien) and not os.path.exists(Get_repertoire()):
        try:
            shutil.move(ancien, Get_repertoire())
            logger.info("Modèle vocal déplacé de %s vers %s" % (ancien, Get_repertoire()))
        except OSError:
            logger.exception("Impossible de déplacer le modèle vocal de %s" % ancien)


def Get_chemin(nom):
    return os.path.join(Get_repertoire(), nom)


def Est_installe():
    _Migrer_ancien_repertoire()
    return all(os.path.isfile(Get_chemin(nom)) for nom in FICHIERS_PUBLICS)


def Get_version_fichiers():
    """ Date de modification du modèle : ajoutée aux URL pour invalider le cache du navigateur après une réinstallation """
    try:
        return str(int(os.path.getmtime(Get_chemin(FICHIER_MODELE))))
    except OSError:
        return "0"


# ------------------------------------------- État de l'installation -------------------------------------------

def _Remplacer(source, destination, tentatives=20):
    """ os.replace avec nouvelles tentatives : sous Windows, le remplacement échoue (WinError 5) tant qu'un autre
    programme a le fichier ouvert (lecture de l'état par une autre requête, antivirus, synchronisation Dropbox...) """
    for tentative in range(tentatives):
        try:
            os.replace(source, destination)
            return
        except PermissionError:
            if tentative == tentatives - 1:
                raise
            time.sleep(0.1 + tentative * 0.05)


_dernier_etat = {"cle": None, "horodatage": 0}


def _Ecrire_etat(**etat):
    """ Enregistre l'état de l'installation (lu par les autres processus du serveur).
    Les mises à jour de progression sont limitées et ne doivent jamais interrompre l'installation. """
    final = etat.get("etat") != "installation"
    cle = (etat.get("etat"), etat.get("progression"), etat.get("message"))
    if not final and (cle == _dernier_etat["cle"] or time.time() - _dernier_etat["horodatage"] < 0.5):
        return
    etat["horodatage"] = time.time()
    try:
        os.makedirs(Get_repertoire(), exist_ok=True)
        chemin_temp = Get_chemin("%s.%d.tmp" % (FICHIER_ETAT, threading.get_ident()))
        with open(chemin_temp, "w", encoding="utf-8") as fichier:
            json.dump(etat, fichier)
        _Remplacer(chemin_temp, Get_chemin(FICHIER_ETAT), tentatives=40 if final else 5)
        _dernier_etat.update(cle=cle, horodatage=etat["horodatage"])
    except OSError:
        try:
            os.remove(chemin_temp)
        except (OSError, UnboundLocalError):
            pass
        if final:
            raise
        logger.debug("État de l'installation du modèle vocal non enregistré (fichier occupé)")


def Get_etat():
    """ Renvoie {"etat": "absent" | "installation" | "installe" | "erreur" | "inconnu", "progression": 0-100, "message": ""} """
    if Est_installe():
        return {"etat": "installe", "progression": 100, "message": ""}
    chemin = Get_chemin(FICHIER_ETAT)
    if not os.path.isfile(chemin):
        return {"etat": "absent", "progression": 0, "message": ""}
    etat = None
    for tentative in range(5):
        try:
            with open(chemin, encoding="utf-8") as fichier:
                etat = json.load(fichier)
            break
        except (OSError, ValueError):
            time.sleep(0.1)
    if etat is None:
        # Fichier momentanément inaccessible (en cours d'écriture) : le navigateur redemande un peu plus tard
        return {"etat": "inconnu", "progression": None, "message": ""}
    # Installation interrompue (redémarrage du serveur pendant le téléchargement...)
    if etat.get("etat") == "installation" and time.time() - etat.get("horodatage", 0) > DELAI_INSTALLATION_BLOQUEE:
        return {"etat": "erreur", "progression": 0, "message": "L'installation précédente a été interrompue."}
    return {"etat": etat.get("etat", "absent"), "progression": etat.get("progression", 0), "message": etat.get("message", "")}


# ------------------------------------------------ Installation ------------------------------------------------

def _Lire_table_fst(chemin):
    """ Lit la table des mots intégrée à un FST OpenFST (Gr.fst ou HCLG.fst) """
    with open(chemin, "rb") as f:
        i32 = lambda: struct.unpack("<i", f.read(4))[0]
        i64 = lambda: struct.unpack("<q", f.read(8))[0]
        chaine = lambda: f.read(i32()).decode("utf-8")
        if i32() != 2125659606:
            raise ValueError("Fichier FST invalide : %s" % chemin)
        chaine(); chaine(); i32(); flags = i32(); f.read(8); i64(); i64(); i64()
        mots = None
        for bit in (1, 2):  # Table d'entrée puis table de sortie : on garde la dernière
            if flags & bit:
                if i32() != 2125658996:
                    raise ValueError("Table de symboles invalide : %s" % chemin)
                chaine(); i64(); nbre = i64()
                table = []
                for _ in range(nbre):
                    table.append(chaine()); i64()
                mots = table
        if mots is None:
            raise ValueError("Aucune table de mots dans %s" % chemin)
        return mots


def _Trouver(racine, nom):
    for dossier, _, fichiers in os.walk(racine):
        if nom in fichiers:
            return os.path.join(dossier, nom)
    return None


def _Telecharger(url, destination, progression, debut=0, fin=85, libelle="Téléchargement"):
    with urllib.request.urlopen(url, timeout=60) as reponse, open(destination, "wb") as fichier:
        taille = int(reponse.headers.get("Content-Length") or 0)
        recu = 0
        while True:
            bloc = reponse.read(256 * 1024)
            if not bloc:
                break
            fichier.write(bloc)
            recu += len(bloc)
            if taille:
                progression(debut + int(recu * (fin - debut) / taille), "%s : %d / %d Mo" % (libelle, recu // 1000000, taille // 1000000))


def _Empreinte(chemin):
    sha = hashlib.sha256()
    with open(chemin, "rb") as fichier:
        for bloc in iter(lambda: fichier.read(1024 * 1024), b""):
            sha.update(bloc)
    return sha.hexdigest()


def _Installer_vosk_js(rep_temp, progression):
    """ Place vosk.js (moteur de reconnaissance) à côté du modèle. Ordre : déjà présent, copie locale dans
    core/static/lib/vosk (anciennes installations), puis téléchargement (VOSK_URL_JS : miroir éventuel) """
    if os.path.isfile(Get_chemin(FICHIER_VOSK_JS)):
        return
    chemin_temp = os.path.join(rep_temp, FICHIER_VOSK_JS)
    copie_locale = os.path.join(settings.BASE_DIR, "core", "static", "lib", "vosk", "vosk.js")
    if os.path.isfile(copie_locale) and _Empreinte(copie_locale) == SHA256_VOSK_JS:
        shutil.copyfile(copie_locale, chemin_temp)
    else:
        urls = [getattr(settings, "VOSK_URL_JS", None)] if getattr(settings, "VOSK_URL_JS", None) else list(URLS_VOSK_JS)
        erreurs = []
        for url in urls:
            try:
                progression(0, "Téléchargement du moteur de reconnaissance...")
                _Telecharger(url, chemin_temp, progression, debut=0, fin=5, libelle="Téléchargement du moteur")
                if _Empreinte(chemin_temp) != SHA256_VOSK_JS:
                    raise ValueError("fichier différent de vosk-browser %s (empreinte incorrecte)" % VERSION_VOSK_JS)
                break
            except Exception as erreur:
                logger.warning("Téléchargement de vosk.js depuis %s impossible : %s" % (url, erreur))
                erreurs.append("%s : %s" % (url, erreur))
                if os.path.isfile(chemin_temp):
                    os.remove(chemin_temp)
        else:
            raise ValueError("Impossible de télécharger le moteur de reconnaissance (%s)." % " ; ".join(erreurs))
    os.makedirs(Get_repertoire(), exist_ok=True)
    shutil.move(chemin_temp, Get_chemin(FICHIER_VOSK_JS + ".tmp"))
    _Remplacer(Get_chemin(FICHIER_VOSK_JS + ".tmp"), Get_chemin(FICHIER_VOSK_JS))


def Installer(source=None, progression=None):
    """ Installe le moteur vosk.js, puis télécharge (ou lit depuis source : zip ou dossier) le modèle et génère
    dans Get_repertoire() l'archive au format vosk-browser et le vocabulaire du modèle """
    progression = progression or (lambda pourcentage, message: None)
    rep_temp = tempfile.mkdtemp(prefix="vosk_")
    try:
        # Moteur de reconnaissance
        _Installer_vosk_js(rep_temp, progression)

        # Modèle déjà en place (installation antérieure sans vosk.js) : rien d'autre à faire
        if not source and all(os.path.isfile(Get_chemin(nom)) for nom in (FICHIER_MODELE, FICHIER_VOCABULAIRE)):
            with open(Get_chemin(FICHIER_VOCABULAIRE), encoding="utf-8") as fichier:
                nbre_mots = sum(1 for ligne in fichier if ligne.strip())
            progression(100, "Modèle installé")
            return {"mots": nbre_mots, "taille": os.path.getsize(Get_chemin(FICHIER_MODELE))}

        # Récupération
        if source and os.path.isdir(source):
            racine = source
        else:
            archive = source
            if not archive:
                archive = os.path.join(rep_temp, "modele.zip")
                progression(5, "Téléchargement du modèle...")
                # VOSK_URL_MODELE : miroir éventuel (serveur sans accès à alphacephei.com)
                _Telecharger(getattr(settings, "VOSK_URL_MODELE", URL_MODELE), archive, progression, debut=5, fin=85, libelle="Téléchargement du modèle")
            progression(87, "Décompression...")
            with zipfile.ZipFile(archive) as fichier_zip:
                fichier_zip.extractall(rep_temp)
            dossiers = [nom for nom in os.listdir(rep_temp) if os.path.isdir(os.path.join(rep_temp, nom)) and not nom.startswith("__")]
            if not dossiers:
                raise ValueError("L'archive du modèle est vide.")
            racine = os.path.join(rep_temp, dossiers[0])

        # Contrôles
        if not (_Trouver(racine, "final.mdl") and _Trouver(racine, "mfcc.conf")):
            raise ValueError("Le dossier téléchargé n'est pas un modèle Vosk valide.")
        if not _Trouver(racine, "HCLr.fst"):
            logger.warning("Modèle vocal sans HCLr.fst : la grammaire restreinte aux prénoms ne sera pas appliquée.")

        # Vocabulaire du modèle (sert à trouver une graphie reconnaissable pour les prénoms absents)
        progression(90, "Lecture du vocabulaire...")
        chemin_words = _Trouver(racine, "words.txt")
        if chemin_words:
            with open(chemin_words, encoding="utf-8") as fichier:
                mots = [ligne.split()[0] for ligne in fichier if ligne.strip()]
        else:
            chemin_fst = _Trouver(racine, "Gr.fst") or _Trouver(racine, "HCLG.fst")
            if not chemin_fst:
                raise ValueError("Vocabulaire du modèle introuvable.")
            mots = _Lire_table_fst(chemin_fst)
        mots = sorted({mot for mot in mots if mot and not mot.startswith(("<", "!", "#"))})

        # Fichiers générés dans le répertoire temporaire puis déplacés : jamais de fichier partiel servi aux navigateurs
        progression(93, "Préparation du modèle...")
        chemin_vocabulaire = os.path.join(rep_temp, FICHIER_VOCABULAIRE)
        with open(chemin_vocabulaire, "w", encoding="utf-8") as fichier:
            fichier.write("\n".join(mots))
        chemin_tar = os.path.join(rep_temp, FICHIER_MODELE)
        filtre = lambda info: None if os.path.basename(info.name).startswith("._") or info.name.endswith(".DS_Store") else info
        with tarfile.open(chemin_tar, "w:gz") as fichier_tar:
            fichier_tar.add(racine, arcname=NOM_MODELE, filter=filtre)

        os.makedirs(Get_repertoire(), exist_ok=True)
        for nom, chemin in ((FICHIER_VOCABULAIRE, chemin_vocabulaire), (FICHIER_MODELE, chemin_tar)):
            shutil.move(chemin, Get_chemin(nom + ".tmp"))
            _Remplacer(Get_chemin(nom + ".tmp"), Get_chemin(nom))
        progression(100, "Modèle installé")
        return {"mots": len(mots), "taille": os.path.getsize(Get_chemin(FICHIER_MODELE))}
    finally:
        shutil.rmtree(rep_temp, ignore_errors=True)


def _Nettoyer_fichiers_temporaires():
    for nom in os.listdir(Get_repertoire()):
        if nom.endswith(".tmp"):
            try:
                os.remove(Get_chemin(nom))
            except OSError:
                pass


def Lancer_installation():
    """ Lance l'installation en arrière-plan (le téléchargement peut dépasser le délai d'une requête HTTP).
    Renvoie False si une installation est déjà en cours. L'avancement est lu avec Get_etat(). """
    with _verrou:
        if Est_installe() or Get_etat()["etat"] == "installation":
            return False
        _Ecrire_etat(etat="installation", progression=0, message="Démarrage...")

    def Executer():
        try:
            Installer(progression=lambda pourcentage, message: _Ecrire_etat(etat="installation", progression=pourcentage, message=message))
            try:
                _Ecrire_etat(etat="installe", progression=100, message="")
            except OSError:
                pass  # Le modèle est en place : Get_etat() le détecte sans le fichier d'état
            logger.info("Modèle de reconnaissance vocale installé.")
            _Nettoyer_fichiers_temporaires()
        except Exception as erreur:
            logger.exception("Erreur lors de l'installation du modèle de reconnaissance vocale")
            try:
                _Ecrire_etat(etat="erreur", progression=0, message="L'installation a échoué : %s" % erreur)
            except OSError:
                logger.exception("Impossible d'enregistrer l'échec de l'installation du modèle vocal")

    threading.Thread(target=Executer, name="installation_modele_vocal", daemon=True).start()
    return True
