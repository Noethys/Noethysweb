#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django import template
from core.utils import utils_miniatures

register = template.Library()


@register.simple_tag
def miniature(fichier, taille=104):
    """ URL d'une miniature carrée d'une image. Ex. : {% miniature individu.photo 104 %} """
    return utils_miniatures.Creer_miniature(fichier=fichier, taille=int(taille))
