# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import logging
logger = logging.getLogger(__name__)
from django.urls import reverse_lazy
from core.views.base import CustomView
from django.views.generic import TemplateView
from core.forms.change_password_utilisateur import MyPasswordChangeForm
from django.contrib.auth import views as auth_views
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.password_validation import password_validators_help_text_html
from django.contrib import messages


class View(CustomView, TemplateView, auth_views.PasswordChangeView):
    menu_code = "accueil"
    form_class = MyPasswordChangeForm
    success_url = reverse_lazy('profil_utilisateur')
    template_name = "core/change_password_utilisateur.html"

    def get_context_data(self, **kwargs):
        context = super(View, self).get_context_data(**kwargs)
        context['page_titre'] = "Profil"
        context['box_titre'] = "Modification du mot de passe"
        context['box_introduction'] = "Saisissez à deux reprises le mot de passe souhaité en tenant compte des caractéristiques énoncées ci-dessous."
        context['texte_validateurs'] = password_validators_help_text_html()
        context['changement_impose'] = self.request.user.force_reset_password
        if self.request.user.force_reset_password:
            context['box_introduction'] = "Pour des raisons de sécurité, un administrateur vous demande de choisir un nouveau mot de passe. Saisissez-le à deux reprises en tenant compte des caractéristiques énoncées ci-dessous. Vous pourrez ensuite utiliser de nouveau l'application."
        return context

    def form_valid(self, form):
        # Le nouveau mot de passe doit être différent de l'actuel
        if form.user.check_password(form.cleaned_data["new_password1"]):
            form.add_error("new_password1", "Le nouveau mot de passe doit être différent du mot de passe actuel.")
            return self.form_invalid(form)

        changement_impose = form.user.force_reset_password
        form.user.force_reset_password = False
        form.save()
        utilisateur = form.user

        # Enregistrement du nouveau mot de passe
        update_session_auth_hash(self.request, utilisateur)

        # Confirmation
        messages.add_message(self.request, messages.SUCCESS, "Le mot de passe a été modifié avec succès")

        # Après un changement imposé, retour à l'accueil (la page profil n'était pas forcément la page demandée)
        if changement_impose:
            from django.shortcuts import redirect
            return redirect("accueil")
        return super().form_valid(form)
