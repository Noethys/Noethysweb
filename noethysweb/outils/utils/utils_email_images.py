# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

"""
Emails HTML avec images intégrées (balises <img src="cid:...">), compatibles
avec toutes les versions de Django :

- Django < 6 : structure multipart/related obtenue via l'attribut mixed_subtype
  et des pièces MIMEImage (fonctionnement historique de Noethysweb).
- Django >= 6 : mixed_subtype n'est plus supporté et MIMEImage est déprécié.
  Les images sont ajoutées en MIMEPart, et la méthode message() les range dans
  une partie multipart/related accolée au HTML.

Dans les deux cas, les images figurent dans message.attachments avec un
Content-ID et une disposition inline : les backends anymail (Mailjet, Brevo)
les transmettent donc comme images intégrées. Les backends qui passent par
message() (SMTP, Microsoft 365) reçoivent la structure multipart/related.
"""

import io, logging, mimetypes
logger = logging.getLogger(__name__)
import django
from django.core.mail import EmailMultiAlternatives

DJANGO_6_OU_PLUS = django.VERSION >= (6, 0)


def Get_type_image(contenu=None, nom_fichier=None):
    """ Renvoie (maintype, subtype) d'une image, d'après son nom puis son contenu """
    if nom_fichier:
        mimetype = mimetypes.guess_type(nom_fichier)[0]
        if mimetype and mimetype.startswith("image/"):
            return tuple(mimetype.split("/", 1))
    try:
        from PIL import Image
        with Image.open(io.BytesIO(contenu)) as img:
            if img.format:
                mimetype = Image.MIME.get(img.format)
                if mimetype and mimetype.startswith("image/"):
                    return tuple(mimetype.split("/", 1))
    except Exception:
        pass
    return ("image", "png")


class EmailAvecImages(EmailMultiAlternatives):
    """ EmailMultiAlternatives acceptant des images intégrées (cid), quelle que soit la version de Django """

    def __init__(self, *args, **kwargs):
        super(EmailAvecImages, self).__init__(*args, **kwargs)
        self.images_integrees = []
        if not DJANGO_6_OU_PLUS:
            self.mixed_subtype = "related"

    def Ajouter_image(self, contenu=None, cid=None, nom_fichier=None, chemin=None, sous_type=None):
        """ Ajoute une image intégrée. contenu : bytes, cid : identifiant utilisé dans src="cid:...",
            sous_type : sous-type MIME connu (ex : "png"), sinon déduit du chemin ou du contenu """
        nom_fichier = nom_fichier or cid
        if sous_type:
            maintype, subtype = "image", sous_type
        else:
            maintype, subtype = Get_type_image(contenu, chemin or nom_fichier)

        if DJANGO_6_OU_PLUS:
            from email.message import MIMEPart
            piece = MIMEPart()
            piece.set_content(contenu, maintype=maintype, subtype=subtype, disposition="inline", filename=nom_fichier, cid="<%s>" % cid)
        else:
            from email.mime.image import MIMEImage
            piece = MIMEImage(contenu, _subtype=subtype)
            piece.add_header("Content-ID", "<%s>" % cid)
            piece.add_header("Content-Disposition", "inline", filename=nom_fichier)

        self.attach(piece)
        self.images_integrees.append({"piece": piece, "contenu": contenu, "maintype": maintype, "subtype": subtype, "cid": cid, "nom_fichier": nom_fichier})

    def message(self, *args, **kwargs):
        if not DJANGO_6_OU_PLUS or not self.images_integrees:
            return super(EmailAvecImages, self).message(*args, **kwargs)

        # Génère le message sans les images intégrées (qui iraient sinon dans multipart/mixed)
        pieces = [image["piece"] for image in self.images_integrees]
        toutes_pieces_jointes = self.attachments
        self.attachments = [piece for piece in toutes_pieces_jointes if not any(piece is p for p in pieces)]
        try:
            msg = super(EmailAvecImages, self).message(*args, **kwargs)
        finally:
            self.attachments = toutes_pieces_jointes

        # Rattache les images à la partie HTML dans un bloc multipart/related
        partie_html = next((partie for partie in msg.walk() if partie.get_content_type() == "text/html"), None)
        if partie_html is None:
            logger.warning("Email sans partie HTML : images intégrées envoyées en pièces jointes.")
            return super(EmailAvecImages, self).message(*args, **kwargs)
        for image in self.images_integrees:
            partie_html.add_related(image["contenu"], maintype=image["maintype"], subtype=image["subtype"],
                                    cid="<%s>" % image["cid"], disposition="inline", filename=image["nom_fichier"])
        return msg
