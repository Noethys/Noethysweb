# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.http import JsonResponse

MESSAGE_REFUS = "Votre compte utilisateur n'a pas la permission de voir les IBAN"


def Peut_voir_iban(utilisateur=None):
    """ Indique si l'utilisateur est habilité à voir les IBAN complets (case 'Voir les IBAN' du compte utilisateur) """
    return bool(getattr(utilisateur, "voir_iban", False))


def Refus_ajax(cle="erreur", html=False):
    """ Réponse renvoyée aux requêtes AJAX lorsque l'utilisateur n'est pas habilité à voir les IBAN """
    message = MESSAGE_REFUS
    if html:
        message = """
            <div class='text-red'><i class='fa fa-lock margin-r-5'></i>%s.</div>
            <div class="buttonHolder">
                <div class="modal-footer" style="padding-bottom:0px;padding-right:0px;padding-left:0px;">
                    <button type="button" class="btn btn-danger" data-bs-dismiss="modal"><i class='fa fa-times margin-r-5'></i>Fermer</button>
                </div>
            </div>
        """ % MESSAGE_REFUS
    return JsonResponse({cle: message}, status=401)
