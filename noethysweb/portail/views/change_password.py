# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.contrib.auth import views as auth_views
from django.urls import reverse_lazy
from django.utils.translation import gettext as _
from django.contrib.auth import update_session_auth_hash
from portail.forms.change_password import MyPasswordChangeForm
from portail.views.login import ClassCommuneLogin
from portail.utils import utils_secquest


class MyPasswordChangeView(ClassCommuneLogin, auth_views.PasswordChangeView):
    form_class = MyPasswordChangeForm
    success_url = reverse_lazy('password_change_done')
    template_name = "portail/password_change_form.html"

    def get_context_data(self, **kwargs):
        context = super(MyPasswordChangeView, self).get_context_data(**kwargs)
        # Changement imposé par l'organisme (et non mot de passe provisoire à personnaliser)
        context["changement_impose"] = self.request.user.force_reset_password and not self.request.user.date_expiration_mdp
        return context

    def form_valid(self, form):
        # Vérification de la secquest
        if "secquest" in form.cleaned_data:
            if self.request.user.categorie != "famille" or not utils_secquest.Check_secquest(famille=self.request.user.famille, reponse=form.cleaned_data["secquest"]):
                form.add_error(None, _("La réponse à la question est erronée"))
                return self.render_to_response(self.get_context_data(form=form))

        # Le nouveau mot de passe doit être différent de l'actuel (changement imposé)
        if form.user.check_password(form.cleaned_data["new_password1"]):
            form.add_error("new_password1", _("Le nouveau mot de passe doit être différent du mot de passe actuel."))
            return self.render_to_response(self.get_context_data(form=form))

        form.save()
        utilisateur = form.user

        # Enregistrement du nouveau mot de passe
        update_session_auth_hash(self.request, utilisateur)

        # Enregistre le champ force_reset_password de l'utilisateur
        utilisateur.force_reset_password = False
        utilisateur.date_expiration_mdp = None
        utilisateur.save()
        if utilisateur.categorie == "collaborateur":
            utilisateur.collaborateur.internet_mdp = "*****"
            utilisateur.collaborateur.save()
        elif utilisateur.categorie == "famille":
            utilisateur.famille.internet_mdp = "*****"
            utilisateur.famille.save()

        return super().form_valid(form)


class MyPasswordChangeDoneView(ClassCommuneLogin, auth_views.PasswordChangeDoneView):
    template_name = "portail/password_change_done.html"
