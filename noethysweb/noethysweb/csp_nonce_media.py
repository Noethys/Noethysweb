# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

"""
Ajoute le nonce CSP aux balises <script> générées hors des templates Noethys.

Avec 'strict-dynamic', la directive script-src ignore 'self' : les scripts
insérés dans le HTML doivent porter le nonce de la requête pour être exécutés.
Deux sources échappent aux templates (donc à la migration des nonces) :

  - form.media (datepicker, moment, select2, summernote...) : balises
    <script src> générées par Django ;
  - le widget django-summernote : 2 <script> inline (initSummernote_...)
    rendus par un template interne au paquet, dans site-packages.

Ni l'un ni l'autre ne reçoit de nonce par défaut, et 'strict-dynamic' ne
couvre pas les <script> inline insérés par l'analyseur HTML. Ce module :
  - pose le nonce de la requête dans un thread-local (via un middleware) ;
  - patche Media.render_js pour noncer les <script> de form.media ;
  - patche le render du widget summernote pour noncer ses <script> inline.

Les patches visent des points présents dans toutes les versions (l'API interne,
elle, varie). Ils sont appliqués à l'instanciation du middleware (après
chargement des apps) et enveloppés dans un try/except large : ils ne doivent
jamais empêcher le démarrage. Sans nonce (ex. django-csp 3.x en mode
permissif), le comportement est inchangé.
"""
import re
import threading

_local = threading.local()
_patch_media_applique = False
_patch_summernote_applique = False

# <script ...> sans attribut nonce (évite le double-noncage).
_MOTIF_SCRIPT = re.compile(r"<script\b(?![^>]*\bnonce\b)", re.IGNORECASE)


def set_nonce(valeur):
    _local.nonce = valeur or ""


def clear_nonce():
    _local.nonce = ""


def get_nonce():
    return getattr(_local, "nonce", "")


def _noncer_scripts(html, nonce):
    """Injecte nonce="..." sur chaque <script> sans nonce. Renvoie une safe string."""
    from django.utils.safestring import mark_safe
    remplacement = '<script nonce="%s"' % nonce
    return mark_safe(_MOTIF_SCRIPT.sub(remplacement, str(html)))


def _appliquer_patch_media():
    """Patche Media.render_js pour noncer les <script src> de form.media."""
    global _patch_media_applique
    if _patch_media_applique:
        return
    _patch_media_applique = True
    try:
        from django.forms.widgets import Media

        _orig_render_js = Media.render_js

        def render_js(self, *args, **kwargs):
            tags = _orig_render_js(self, *args, **kwargs)
            nonce = get_nonce()
            if not nonce:
                return tags
            return [_noncer_scripts(tag, nonce) for tag in tags]

        Media.render_js = render_js
    except Exception:
        # Ne jamais empêcher le démarrage si l'API des médias change.
        pass


def _appliquer_patch_summernote():
    """Patche le render du widget django-summernote pour noncer ses <script> inline.

    summernote rend 2 <script> inline (initSummernote_... et son appel) depuis
    un template interne au paquet, hors de templates/. On enveloppe le render
    des classes de widget qui en définissent un ; les sous-classes sans render
    propre héritent du render patché de la base.
    """
    global _patch_summernote_applique
    if _patch_summernote_applique:
        return
    _patch_summernote_applique = True
    try:
        from django_summernote import widgets as sn_widgets

        noms = ["SummernoteWidgetBase", "SummernoteWidget", "SummernoteInplaceWidget"]
        classes = []
        for nom in noms:
            cls = getattr(sn_widgets, nom, None)
            if cls is not None and "render" in cls.__dict__:
                classes.append(cls)
        if not classes:
            base = getattr(sn_widgets, "SummernoteWidgetBase", None)
            if base is not None and hasattr(base, "render"):
                classes = [base]

        def _envelopper(orig):
            def render(self, *args, **kwargs):
                html = orig(self, *args, **kwargs)
                nonce = get_nonce()
                if not nonce:
                    return html
                return _noncer_scripts(html, nonce)
            render._nonce_patched = True
            return render

        for cls in classes:
            orig = cls.__dict__.get("render", None) or cls.render
            if getattr(orig, "_nonce_patched", False):
                continue
            cls.render = _envelopper(orig)
    except Exception:
        # summernote absent ou API changée : démarrage inchangé.
        pass


class CSPNonceMediaMiddleware:
    """Expose le nonce CSP de la requête à form.media et summernote (thread-local)."""

    def __init__(self, get_response):
        self.get_response = get_response
        _appliquer_patch_media()
        _appliquer_patch_summernote()

    def __call__(self, request):
        # request.csp_nonce (django-csp) est un objet paresseux dont bool() vaut
        # False tant qu'il n'est pas évalué : il faut le forcer avec str(), jamais
        # via « or "" » (qui court-circuiterait vers une chaîne vide).
        nonce = ""
        try:
            valeur = getattr(request, "csp_nonce", None)
            if valeur is not None:
                nonce = str(valeur)
        except Exception:
            nonce = ""
        set_nonce(nonce)
        try:
            return self.get_response(request)
        finally:
            clear_nonce()
