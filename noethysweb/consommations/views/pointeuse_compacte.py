# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import json, os, io, logging
logger = logging.getLogger(__name__)
from django.core.files.base import ContentFile
from django.http import JsonResponse, FileResponse, Http404, HttpResponseForbidden
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_POST
from core.models import Inscription
from core.utils import utils_parametres, utils_modele_vocal, utils_historique, utils_miniatures
from consommations.views import pointeuse
from consommations.forms.pointeuse_compacte_options import Formulaire as form_options_compacte

# Options propres à la pointeuse compacte (mémorisées avec les options de la pointeuse, par utilisateur)
OPTIONS_DEFAUT_COMPACTE = {"pointage_horaires": "arrivee_depart", "afficher_photos": "oui"}

# Le moteur Vosk (Emscripten) tourne dans un Web Worker créé depuis un blob, qui hérite de la CSP de la page
# et compile du WebAssembly : ces directives ne sont ajoutées qu'à cette page, et seulement si le modèle vocal est installé
# Photo prise depuis la pointeuse : portrait carré enregistré dans la fiche de l'individu
TAILLE_PHOTO = 200
TAILLE_MAX_ENVOI = 5 * 1024 * 1024

CSP_RECHERCHE_VOCALE = {
    "script-src": ("'unsafe-eval'", "'wasm-unsafe-eval'"),
    "worker-src": ("'self'", "blob:"),
}


class View(pointeuse.View):
    """ Pointeuse compacte : affichage en liste adapté aux smartphones et tablettes.
    Le moteur reste celui de la pointeuse classique (mode de grille "pointeuse") : mêmes contrôles,
    même facturation et même enregistrement immédiat. Seul l'affichage change. """
    menu_code = "pointeuse_compacte"
    template_name = "consommations/pointeuse_compacte.html"

    def Get_data_grille(self, kwargs={}):
        data = super(View, self).Get_data_grille(kwargs=kwargs)
        if self.request.POST:
            # Les options envoyées par le formulaire sont déjà enregistrées par le gestionnaire
            for nom, valeur in OPTIONS_DEFAUT_COMPACTE.items():
                if not data["options"].get(nom):
                    data["options"][nom] = valeur
        else:
            data["options"].update(utils_parametres.Get_categorie(categorie="gestionnaire_%s" % self.mode_grille, utilisateur=self.request.user, parametres=OPTIONS_DEFAUT_COMPACTE))
        data["options_json"] = mark_safe(json.dumps(data["options"]))
        return data

    def dispatch(self, request, *args, **kwargs):
        reponse = super(View, self).dispatch(request, *args, **kwargs)
        if getattr(self, "recherche_vocale_active", False):
            # Compléments de CSP lus par le middleware de django-csp (même mécanisme que le décorateur csp_update)
            reponse._csp_update = CSP_RECHERCHE_VOCALE
        return reponse

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context['page_titre'] = "Pointeuse compacte"
        context['form_options'] = form_options_compacte(initial=context["data"]["options"])
        context['tri_prenom'] = context["data"]["options"].get("tri", "nom") == "prenom"
        context['afficher_photos'] = context["data"]["options"].get("afficher_photos", "oui") == "oui"
        context['pc_date_url'] = context["data"]["date_min"].strftime("%Y-%m-%d")
        # Recherche vocale : le bouton micro est toujours affiché, il propose l'installation du modèle si besoin
        modele_installe = utils_modele_vocal.Est_installe()
        self.recherche_vocale_active = modele_installe
        context['recherche_vocale'] = {
            "installe": modele_installe,
            "peut_installer": self.request.user.is_superuser,
            "url_modele": "%s?v=%s" % (reverse("pointeuse_compacte_modele_vocal_fichier", args=[utils_modele_vocal.FICHIER_MODELE]), utils_modele_vocal.Get_version_fichiers()),
            "url_vocabulaire": "%s?v=%s" % (reverse("pointeuse_compacte_modele_vocal_fichier", args=[utils_modele_vocal.FICHIER_VOCABULAIRE]), utils_modele_vocal.Get_version_fichiers()),
            "url_vosk": reverse("pointeuse_compacte_modele_vocal_fichier", args=[utils_modele_vocal.FICHIER_VOSK_JS]),
            "url_etat": reverse("pointeuse_compacte_modele_vocal_etat"),
            "url_installer": reverse("pointeuse_compacte_modele_vocal_installer"),
        }
        context['recherche_vocale_json'] = mark_safe(json.dumps(context['recherche_vocale']))
        # Prise de photo : un appui sur l'avatar ouvre la caméra
        context['photo_pointeuse'] = {"url_enregistrer": reverse("pointeuse_compacte_enregistrer_photo"), "taille": TAILLE_PHOTO}
        context['photo_pointeuse_json'] = mark_safe(json.dumps(context['photo_pointeuse']))
        return context


# ----------------------------------------- Photo de l'individu -----------------------------------------

@require_POST
def Enregistrer_photo(request):
    """ Enregistre la photo prise depuis la pointeuse dans la fiche de l'individu (requête AJAX) """
    if not request.user.has_perm("core.%s" % View.menu_code):
        return JsonResponse({"erreur": "Vous n'avez pas l'autorisation d'enregistrer une photo."}, status=403)

    # L'individu doit être inscrit à une activité d'une structure de l'utilisateur
    try:
        idindividu = int(request.POST.get("idindividu", 0))
    except (TypeError, ValueError):
        idindividu = 0
    inscription = Inscription.objects.select_related("individu").filter(individu_id=idindividu, activite__structure__in=request.user.structures.all()).first()
    if not inscription:
        return JsonResponse({"erreur": "Individu introuvable."}, status=404)
    individu = inscription.individu

    fichier = request.FILES.get("photo")
    if not fichier or fichier.size > TAILLE_MAX_ENVOI:
        return JsonResponse({"erreur": "La photo reçue n'est pas valide."}, status=400)

    # L'image est entièrement relue et réencodée : seul un JPEG carré propre est enregistré
    try:
        from PIL import Image, ImageOps
        img = Image.open(fichier)
        img.load()
        img = ImageOps.exif_transpose(img).convert("RGB")
        img = ImageOps.fit(img, (TAILLE_PHOTO, TAILLE_PHOTO), method=Image.LANCZOS)
        tampon = io.BytesIO()
        img.save(tampon, format="JPEG", quality=88, optimize=True)
    except Exception as err:
        logger.warning("Photo de la pointeuse illisible : %s" % err)
        return JsonResponse({"erreur": "La photo reçue est illisible."}, status=400)

    # L'ancien fichier est supprimé par django-cleanup lors de l'enregistrement
    individu.photo.save("photo.jpg", ContentFile(tampon.getvalue()), save=False)
    individu.save()

    utils_historique.Ajouter(titre="Modification de la photo", detail="Photo prise depuis la pointeuse compacte", utilisateur=request.user,
                             famille=inscription.famille_id, individu=individu.pk, objet="Individu", idobjet=individu.pk, classe="Individu")

    return JsonResponse({"url": utils_miniatures.Creer_miniature(fichier=individu.photo, taille=104)})


# ----------------------------------------- Modèle de reconnaissance vocale -----------------------------------------

def Get_etat_modele_vocal(request):
    """ Avancement de l'installation du modèle (requête AJAX) """
    return JsonResponse(utils_modele_vocal.Get_etat())


@require_POST
def Installer_modele_vocal(request):
    """ Lance l'installation du modèle en arrière-plan (requête AJAX, superutilisateurs uniquement) """
    if not request.user.is_superuser:
        return HttpResponseForbidden()
    utils_modele_vocal.Lancer_installation()
    return JsonResponse(utils_modele_vocal.Get_etat())


def Get_fichier_modele_vocal(request, nom=""):
    """ Sert le modèle et son vocabulaire aux utilisateurs connectés (le modèle est stocké hors des fichiers statiques) """
    if not request.user.is_authenticated or request.user.categorie != "utilisateur":
        return HttpResponseForbidden()
    if nom not in utils_modele_vocal.FICHIERS_PUBLICS or not os.path.isfile(utils_modele_vocal.Get_chemin(nom)):
        raise Http404
    types = {".gz": "application/gzip", ".js": "text/javascript; charset=utf-8"}
    reponse = FileResponse(open(utils_modele_vocal.Get_chemin(nom), "rb"), content_type=types.get(os.path.splitext(nom)[1], "text/plain; charset=utf-8"))
    # URL versionnée (date du modèle, version de vosk.js dans le nom) : le navigateur garde les fichiers en cache
    reponse["Cache-Control"] = "private, max-age=31536000, immutable"
    return reponse
