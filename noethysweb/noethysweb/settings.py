#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import os
import crispy_forms

# Build paths inside the project like this: os.path.join(BASE_DIR, ...)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# URLS
#  URL racine pour héberger plusieurs instances sur un même domaine
URL_ROOT = ""
URL_GESTION = "administrateur/"
URL_BUREAU = "utilisateur/"
URL_PORTAIL = ""
PORTAIL_ACTIF = True

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = 'cle_secrete_a_modifier_imperativement'
SECRET_EXPORT_DESK = None

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = False
MODE_DEMO = False
ALLOWED_HOSTS = []

X_FRAME_OPTIONS = 'SAMEORIGIN'
LOGIN_REDIRECT_URL = "accueil"
# LOGIN_URL = "connexion"
# LOGOUT_REDIRECT_URL = "connexion"

# AXES
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = 24
# Blocage sur le couple identifiant + adresse IP (et non plus sur l'adresse IP seule) :
# une IP partagée ne bloque plus les autres comptes, et une connexion réussie remet le compteur à zéro
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_RESET_ON_SUCCESS = True

# Portail : nombre maximal d'échecs de connexion par compte, toutes adresses IP confondues, et durée du blocage en heures
PORTAIL_LIMITE_ECHECS_COMPTE = 20
PORTAIL_DUREE_BLOCAGE_COMPTE = 24
AXES_LOCKOUT_URL = '/locked'

# CAPTCHA
CAPTCHA_FONT_SIZE = 30
CAPTCHA_IMAGE_SIZE = (90, 40)
CAPTCHA_LETTER_ROTATION = (-55, 55)
CAPTCHA_CHALLENGE_FUNCT = "core.utils.utils_captcha.random_digit_challenge"
CAPTCHA_FLITE_PATH = "/usr/bin/flite"

# ENVOI DE PHOTOS (albums, importation de photos individuelles)
PHOTOS_TAILLE_MAX_MO = 10           # Taille maximale d'une photo après réduction
PHOTOS_DIMENSION_MAX = 2000         # Les photos plus grandes sont réduites dans le navigateur avant l'envoi
PHOTOS_PIXELS_MAX = 40000000        # Refus des images dont la taille décodée dépasserait 40 mégapixels

# DIVERS
DEFAULT_AUTO_FIELD = 'django.db.models.AutoField'
AUTH_USER_MODEL = 'core.Utilisateur'
DUREE_VALIDITE_MDP = 60*60*168
CORRECTEUR_JOURS_RETROACTION = 30
PURGE_HISTORIQUE_JOURS = 365
ATTRIBUTION_TARIF_FRATERIE_AINES = True
ATTRIBUTION_TARIF_FRATERIE_TARIF_IDENTIQUE = True
PORTAIL_AUTORISER_AJOUT_REGIME = True

# CONFIGURATION ACCUEIL
CONFIG_ACCUEIL_DEFAUT = [
    [[6, "citation", "anniversaires"], [6, "celebrations", "anniversaires_demain"]],
    [[8, "notes", "taches", "suivi_consommations", "suivi_inscriptions", "suivi_reservations"], [4, "graphe_individus", "messages", "mes_favoris", "astuce"]],
]

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    # 'django.contrib.auth',
    'core.apps.CustomAuth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Apps
    'core.apps.Core',
    'parametrage.apps.Parametrage',
    'fiche_famille.apps.FicheFamille',
    'fiche_individu.apps.FicheIndividu',
    'individus.apps.Individus',
    'locations.apps.Locations',
    'cotisations.apps.Cotisations',
    'consommations.apps.Consommations',
    'facturation.apps.Facturation',
    'outils.apps.Outils',
    'reglements.apps.Reglements',
    'comptabilite.apps.Comptabilite',
    'collaborateurs.apps.Collaborateurs',
    'aide.apps.Aide',
    'portail.apps.Portail',

    # Autres librairies
    'datatableview',
    'crispy_forms',
    'debug_toolbar',
    'django_select2',
    'django_summernote',
    'anymail',
    'formtools',
    'axes',
    'captcha',
    'django_extensions',
    'dbbackup',
    'django_crontab',
    'django_cleanup.apps.CleanupConfig',
]

# Ajout de crispy_bootstrap5 si version de crispy forms > 2
if int(crispy_forms.__version__.split(".")[0]) >= 2:
    INSTALLED_APPS.append("crispy_bootstrap5")

# Liste des plugins
PLUGINS = []

# Ajouté pour permettre l'affichage de la debugtoolbar
INTERNAL_IPS = [
    '127.0.0.1',
]

MIDDLEWARE = [
    # Doit être placé avant tout pour préfixer les URLs générées
    'core.middleware.URLPrefixReverseMiddleware',
    # Doit être en 2ème pour gérer le préfixe URL_ROOT dans les URLs entrantes
    'core.middleware.URLPrefixMiddleware',
    'debug_toolbar.middleware.DebugToolbarMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'core.middleware.GeoBlockMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.locale.LocaleMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'axes.middleware.AxesMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'csp.middleware.CSPMiddleware',
    'noethysweb.csp_nonce_media.CSPNonceMediaMiddleware',
    'noethysweb.middleware.CustomMiddleware',
]

ROOT_URLCONF = 'noethysweb.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [
            # os.path.join(BASE_DIR, "portail", "templates"),
        ],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'django.template.context_processors.media',
                'core.context_processors.url_root',
                'core.context_processors.monnaie',
            ],
            # Rend {% csp_nonce %} disponible dans tous les templates sans {% load %}
            'builtins': [
                'core.templatetags.csp_tags',
            ],
        },
    },
]

WSGI_APPLICATION = 'noethysweb.wsgi.application'

AUTHENTICATION_BACKENDS = [
    'axes.backends.AxesBackend',
    'django.contrib.auth.backends.ModelBackend',
]

# Database
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': os.path.join(BASE_DIR, 'db.sqlite3'),
    }
}

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 12}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',},
    # Refuse le nom de l'application, de l'organisateur et de sa commune
    {'NAME': 'core.utils.utils_validateurs_mdp.ContextWordsValidator',},
    # Refuse les mots de passe ayant fuité (API Pwned Passwords, k-anonymity). Nécessite un accès HTTPS sortant
    # vers api.pwnedpasswords.com : si l'API est injoignable, la vérification est ignorée (le mot de passe est accepté).
    {'NAME': 'core.utils.utils_validateurs_mdp.PwnedPasswordValidator', 'OPTIONS': {'timeout': 2}},
]

# Internationalization
LANGUAGE_CODE = 'fr'
TIME_ZONE = 'Europe/Paris'
USE_I18N = True
USE_L10N = True
USE_TZ = False
DATE_FORMAT = "d/m/Y"
TELEPHONE_FORMAT_FR = True

# Monnaie
MONNAIE_SYMBOLE = "€"
MONNAIE_CODE_ISO = "EUR"
MONNAIE_SINGULIER = "Euro"
MONNAIE_PLURIEL = "Euros"
MONNAIE_DIVISION = "Centime"

LANGUAGES = (
    ("en", "English"),
    ("fr", "Français"),
)
LOCALE_PATHS = (
    os.path.join(BASE_DIR, "locale"),
)

# Stockage
STORAGE_PROBLEME = "django.core.files.storage.FileSystemStorage"
STORAGE_PIECE = "django.core.files.storage.FileSystemStorage"
STORAGE_QUOTIENT = "django.core.files.storage.FileSystemStorage"
STORAGE_ASSURANCE = "django.core.files.storage.FileSystemStorage"
STORAGE_PHOTO = "django.core.files.storage.FileSystemStorage"
STORAGE_PIECE_COLLABORATEUR = "django.core.files.storage.FileSystemStorage"

# Crispy forms
CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap5"
CRISPY_TEMPLATE_PACK = 'bootstrap5'

# Select2 : fichiers locaux fournis par Django (django-select2 7.x les charge par défaut depuis cdnjs)
SELECT2_JS = "admin/js/vendor/select2/select2.full.min.js"
SELECT2_CSS = "admin/css/vendor/select2/select2.min.css"
SELECT2_I18N_PATH = "admin/js/vendor/select2/i18n"

# Summernote
SUMMERNOTE_THEME = 'bs5'
# Sécurité : l'envoi d'images par l'éditeur est réservé aux utilisateurs connectés (sinon n'importe qui peut déposer des fichiers sur le serveur)
SUMMERNOTE_CONFIG = {"attachment_require_authentication": True}

# Django-resize
DJANGORESIZED_DEFAULT_SIZE = [500, 500]
DJANGORESIZED_DEFAULT_QUALITY = 95
DJANGORESIZED_DEFAULT_KEEP_META = True
DJANGORESIZED_DEFAULT_FORMAT_EXTENSIONS = {'JPEG': ".jpg", 'PNG': ".png"}
DJANGORESIZED_DEFAULT_NORMALIZE_ROTATION = True

# Logging
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'complet': {
            'format': '[{levelname} {asctime} {module}]  {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },
    'filters': {
        'require_debug_true': {
            '()': 'django.utils.log.RequireDebugTrue',
        },
        'require_debug_false': {
            '()': 'django.utils.log.RequireDebugFalse'
        },
    },
    'handlers': {
        'console': {
            'level': 'DEBUG',
            'filters': ['require_debug_true'],
            'class': 'logging.StreamHandler',
            'formatter': 'complet',
        },
        'file': {
            'level': 'DEBUG',
            'class': 'logging.handlers.RotatingFileHandler',
            'formatter': 'complet',
            'filename': os.path.join(BASE_DIR, 'debug.log'),
            'backupCount': 10,
            'maxBytes': 20971520, # 20*1024*1024 bytes (20MB)
        },
        'mail_admins': {
            'level': 'ERROR',
            'filters': ['require_debug_false'],
            'class': 'django.utils.log.AdminEmailHandler',
            'include_html': True,
        },
        'csp_file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'formatter': 'complet',
            'filename': os.path.join(BASE_DIR, 'csp_report.log'),
            'backupCount': 5,
            'maxBytes': 5242880,  # 5 MB
            'encoding': 'utf-8',
        },
    },
    'loggers': {
        # Violations CSP (phase de migration) : fichier dédié csp_report.log.
        'csp.violations': {
            'handlers': ['csp_file', 'console'],
            'level': 'INFO',
            'propagate': False,
        },
    },
    'root': {
        'handlers': ['console', 'file', 'mail_admins'],
        'level': 'DEBUG',
    },
}

# Migration du script-src vers les nonces :
#   True  -> politique STRICTE en report-only (test sans rien casser) ; le bloquant
#            conserve 'unsafe-inline' sur script-src.
#   False -> politique STRICTE appliquée (plus de 'unsafe-inline' sur script-src).
# Peut être redéfini par instance dans settings_production.py (la politique est calculée après son chargement).
CSP_MIGRATION_NONCE = True

# Chargement des settings génériques
try:
    from noethysweb_settings_generic import *
except:
    pass

# Chargement des settings de production
try:
    from .settings_production import *
except:
    print("Settings en production non trouvés : Utilisation des settings par défaut.")

# === Content Security Policy ===
# Politique unique, compatible django-csp 3.x ET 4.x (donc Django jusqu'à 6).
# La version de django-csp installée décide du format émis (aiguillage ci-dessous).
# A placer APRES le chargement de settings_production.py, qui peut redéfinir URL_ROOT,
# CSP_MIGRATION_NONCE, ou la politique elle-même (elle est alors conservée).
from importlib.metadata import version as _pkg_version

# Chemin de l'endpoint de report (préfixé par URL_ROOT si défini), pour collecter
# les violations pendant la phase report-only. Voir noethysweb/csp_report.py.
_CSP_REPORT_URI = ("/%s/csp-report/" % URL_ROOT.strip("/")) if URL_ROOT.strip("/") else "/csp-report/"

# Directives communes (script-src est géré à part, selon la phase).
_CSP_BASE = {
    "default-src": ("'self'", "https://data.geopf.fr/", "https://particulier.api.gouv.fr/"),
    "img-src": ("'self'", "data:", "blob:", "https://*.openstreetmap.org",
                "https://data.geopf.fr/", "https://particulier.api.gouv.fr/"),
    "font-src": ("'self'", "data:"),
    "style-src": ("'self'", "'unsafe-inline'"),
    "script-src-attr": ("'unsafe-inline'",),  # conserve les gestionnaires inline (onclick=...)
    "frame-src": ("'self'", "https://www.youtube.com"),
    "frame-ancestors": ("'self'",),
}
# Origines autorisées pour les scripts (hors 'unsafe-inline'/nonce, ajoutés selon la phase).
# Aucun CDN : les librairies JS/CSS doivent être hébergées dans core/static/lib.
_CSP_SCRIPT_HOSTS = ("'self'",)

try:
    _CSP_MAJOR = int(_pkg_version("django-csp").split(".")[0])
except Exception:
    _CSP_MAJOR = 3

if _CSP_MAJOR >= 4:
    # --- django-csp 4.x : format dictionnaire ---
    from csp.constants import NONCE

    def _csp4(script_src, report_uri=None):
        directives = {k: list(v) for k, v in _CSP_BASE.items()}
        directives["script-src"] = list(script_src)
        if report_uri:
            directives["report-uri"] = [report_uri]
        return {"DIRECTIVES": directives}

    if "CONTENT_SECURITY_POLICY" in globals():
        pass  # Politique définie dans settings_production.py
    elif CSP_MIGRATION_NONCE:
        CONTENT_SECURITY_POLICY = _csp4((*_CSP_SCRIPT_HOSTS, "'unsafe-inline'"))
        CONTENT_SECURITY_POLICY_REPORT_ONLY = _csp4(
            (*_CSP_SCRIPT_HOSTS, NONCE, "'strict-dynamic'"), report_uri=_CSP_REPORT_URI)
    else:
        CONTENT_SECURITY_POLICY = _csp4(
            (*_CSP_SCRIPT_HOSTS, NONCE, "'strict-dynamic'"), report_uri=_CSP_REPORT_URI)
else:
    # --- django-csp 3.x : réglages CSP_* ---
    for _directive, _valeur in _CSP_BASE.items():
        globals().setdefault("CSP_" + _directive.upper().replace("-", "_"), _valeur)
    CSP_REPORT_URI = (_CSP_REPORT_URI,)
    if "CSP_SCRIPT_SRC" in globals():
        pass  # Politique définie dans settings_production.py
    elif CSP_MIGRATION_NONCE:
        CSP_SCRIPT_SRC = (*_CSP_SCRIPT_HOSTS, "'unsafe-inline'")
    else:
        CSP_SCRIPT_SRC = (*_CSP_SCRIPT_HOSTS, "'strict-dynamic'")
        CSP_INCLUDE_NONCE_IN = ("script-src",)

# Modification pour prendre en compte URL_ROOT
_URL_ROOT_STRIPPED = URL_ROOT.strip("/")
_URL_ROOT_PREFIX = f"/{_URL_ROOT_STRIPPED}" if _URL_ROOT_STRIPPED else ""

# Static files (CSS, JavaScript, Images)
STATIC_ROOT = os.path.join(BASE_DIR, 'static')
# Modification pour prendre en compte URL_ROOT dans les chemins static
STATIC_URL = f"{_URL_ROOT_PREFIX}/static/" if _URL_ROOT_PREFIX else '/static/'

# Media files
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')
# Modification pour prendre en compte URL_ROOT dans les chemins media
MEDIA_URL = f"{_URL_ROOT_PREFIX}/media/" if _URL_ROOT_PREFIX else '/media/'

AXES_LOCKOUT_URL = (
    f"{_URL_ROOT_PREFIX}/locked" if _URL_ROOT_PREFIX else '/locked'
)

# Définir le chemin des cookies pour qu'il corresponde uniquement à URL_ROOT
SESSION_COOKIE_PATH = f"{_URL_ROOT_PREFIX}/" if _URL_ROOT_PREFIX else '/'
CSRF_COOKIE_PATH = f"{_URL_ROOT_PREFIX}/" if _URL_ROOT_PREFIX else '/'

# Intégration des plugins
for nom_plugin in PLUGINS:
    INSTALLED_APPS.append("plugins.%s.apps.%s" % (nom_plugin, nom_plugin))

# --- Compatibilité ascendante : ancien format DBBACKUP -> nouveau format STORAGES ---
try:
    from importlib.metadata import version as _pkg_version
    _dbbackup_needs_migration = tuple(map(int, _pkg_version("django-dbbackup").split(".")[:3])) >= (5, 0, 0)
except Exception:
    _dbbackup_needs_migration = False
if _dbbackup_needs_migration:
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage",},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",},
    }
    _dbbackup_storage_legacy = globals().pop("DBBACKUP_STORAGE", None)
    _dbbackup_storage_options_legacy = globals().pop("DBBACKUP_STORAGE_OPTIONS", None)
    if _dbbackup_storage_legacy:
        STORAGES["dbbackup"] = {
            "BACKEND": _dbbackup_storage_legacy,
            "OPTIONS": _dbbackup_storage_options_legacy or {},
        }

# --- Fichiers statiques versionnés (évite le CTRL+F5 après une mise à jour) ---
import django
if django.VERSION >= (4, 2):
    STORAGES = globals().get("STORAGES", {"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"}})
    # Reprise d'un éventuel DEFAULT_FILE_STORAGE (incompatible avec STORAGES à partir de Django 4.2)
    _default_file_storage_legacy = globals().pop("DEFAULT_FILE_STORAGE", None)
    if _default_file_storage_legacy:
        STORAGES["default"] = {"BACKEND": _default_file_storage_legacy}
    globals().pop("STATICFILES_STORAGE", None)
    STORAGES["staticfiles"] = {"BACKEND": "core.utils.utils_static.StaticFilesVersionnes"}
else:
    STATICFILES_STORAGE = "core.utils.utils_static.StaticFilesVersionnes"
