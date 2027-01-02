# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

"""
Balise {% csp_nonce %} : renvoie le nonce CSP de la requête courante.

Contrairement à {{ request.csp_nonce }}, elle fonctionne même quand le template
est rendu SANS request dans le contexte (widgets de formulaire rendus via
render_to_string : sélecteurs de date, summernote, select2...). Le nonce est lu
depuis le thread-local posé par CSPNonceMediaMiddleware, toujours défini pendant
le traitement de la requête.

Enregistrée comme builtin (voir TEMPLATES['OPTIONS']['builtins'] dans settings.py),
elle est donc disponible dans tous les templates sans {% load %}.
"""
from django import template
from noethysweb.csp_nonce_media import get_nonce

register = template.Library()


@register.simple_tag
def csp_nonce():
    return get_nonce()
