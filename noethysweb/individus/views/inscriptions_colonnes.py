# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe
from core.utils import utils_dates
from individus.utils import utils_inscriptions_activite as moteur


class Colonnes_inscriptions():
    """ Colonnes calculées communes à la liste des inscriptions et à la liste des inscriptions à une activité """

    def Get_date_naiss(self, instance, *args, **kwargs):
        return utils_dates.ConvertDateToFR(instance.individu.date_naiss)

    def Get_age(self, instance, *args, **kwargs):
        return instance.individu.Get_age()

    def Get_individu(self, instance, *args, **kwargs):
        """ Nom avec la photo ou les initiales, l'âge et la date de naissance. Les compléments sont placés dans des attributs
        affichés par la feuille de style : les exports et les impressions ne contiennent ainsi que le nom. """
        individu = instance.individu
        infos = []
        if individu.date_naiss:
            age = individu.Get_age()
            infos = ["%d an%s" % (age, "s" if age > 1 else ""), utils_dates.ConvertDateToFR(individu.date_naiss)]
        initiales = "".join(texte[0] for texte in (individu.nom, individu.prenom) if texte).upper()
        style = format_html(" style=\"--ia-photo: url('{}')\"", individu.Get_photo()) if individu.photo else ""
        return format_html("<span class='ia-individu ia-couleur-{}{}' data-initiales='{}' data-infos='{}'{}>{}</span>",
                           individu.pk % 5, " ia-photo" if individu.photo else "", "" if individu.photo else initiales, " · ".join(infos) or "Âge inconnu", style, individu.Get_nom())

    def Get_responsables(self, instance, *args, **kwargs):
        """ Un responsable par ligne : prénom, téléphone et email """
        lignes = []
        for parent, numero, type_tel in self.Get_parents(instance):
            if not numero:
                tel = mark_safe("<small class='ia-discret'>Aucun téléphone</small>")
            elif type_tel == "portable":
                tel = numero
            else:
                label, icone = moteur.TYPES_TEL[type_tel]
                tel = format_html("{} <i class='fa {} ia-discret' title='{}' aria-label='{}'></i>", numero, icone, label, label)
            email = format_html("<a href='mailto:{0}' title='{0}' aria-label='Ecrire à {0}'><i class='fa fa-envelope-o' aria-hidden='true'></i></a>", parent.mail) if parent.mail else ""
            lignes.append((parent.prenom or "", tel, email))
        return format_html_join("", "<div class='ia-responsable'><span>{}</span> {} {}</div>", lignes)

    def _get_current_page(self):
        """ Conserve les lignes de la page pour charger les responsables en une seule requête """
        self.lignes_page = list(super(Colonnes_inscriptions, self)._get_current_page())
        return self.lignes_page

    def Get_parents(self, instance=None):
        """ Responsables de l'enfant : [(individu, numéro, type de téléphone)] """
        if not hasattr(self, "dict_responsables"):
            self.dict_responsables = moteur.Get_responsables({ligne.famille_id for ligne in getattr(self, "lignes_page", [instance])})
        return [ligne for ligne in self.dict_responsables.get((instance.famille_id, instance.individu_id), []) if ligne[0].pk != instance.individu_id]

    def Formate_statut(self, instance, *args, **kwargs):
        if instance.statut == "attente":
            return "<span class='ia-pastille ia-orange'><i class='fa fa-hourglass-2' aria-hidden='true'></i> En attente</span>"
        if instance.statut == "refus":
            return "<span class='ia-pastille ia-rouge'><i class='fa fa-times' aria-hidden='true'></i> Refusée</span>"
        if moteur.Is_terminee(instance):
            return format_html("<span class='ia-pastille ia-gris' title='Terminée le {}'><i class='fa fa-sign-out' aria-hidden='true'></i> Terminée</span>", utils_dates.ConvertDateToFR(instance.date_fin))
        return "<span class='ia-pastille ia-vert'><i class='fa fa-check' aria-hidden='true'></i> Validée</span>"

    def Get_mail(self, instance, *args, **kwargs):
        return self.Echapper(instance.individu.mail)

    def Get_mobile(self, instance, *args, **kwargs):
        return self.Echapper(instance.individu.tel_mobile)

    def Get_ville_individu(self, instance, *args, **kwargs):
        return self.Echapper(instance.individu.ville_resid)

    def Get_ville_famille(self, instance, *args, **kwargs):
        return self.Echapper(instance.famille.ville_resid)

    def Get_tel_parents(self, instance, *args, **kwargs):
        return self.Echapper(" | ".join(["%s : %s" % (parent.prenom, numero) for parent, numero, type_tel in self.Get_parents(instance) if numero]))

    def Get_mail_parents(self, instance, *args, **kwargs):
        return self.Echapper(" | ".join(["%s : %s" % (parent.prenom, parent.mail) for parent, numero, type_tel in self.Get_parents(instance) if parent.mail]))

    def Get_mail_famille(self, instance, *args, **kwargs):
        return self.Echapper(instance.famille.mail)
