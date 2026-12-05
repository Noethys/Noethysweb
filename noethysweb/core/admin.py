#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django import forms
from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin, GroupAdmin
from django.contrib.auth.forms import UserChangeForm
from django.contrib.auth.models import Permission, Group
from django.contrib.admin.widgets import FilteredSelectMultiple, RelatedFieldWidgetWrapper
from django.db.models import Q
from core.models import Utilisateur, Structure, ModeleTableauBord


# --------------------------- Groupes d'utilisateurs ----------------------------

class GroupAdminForm(forms.ModelForm):
    permissions = forms.ModelMultipleChoiceField(
        queryset=Permission.objects.exclude(name__startswith='Can').order_by("name"), label="Permissions",
        widget=FilteredSelectMultiple('permissions', False))
    modele_tableau_bord = forms.ModelChoiceField(
        queryset=ModeleTableauBord.objects.all().order_by("nom"), label="Modèle de tableau de bord", required=False,
        help_text="Sélectionnez un modèle de tableau de bord pour les membres de ce groupe. Il est utilisé pour les utilisateurs qui n'ont ni modèle personnel ni disposition personnalisée.")

    class Meta:
        model = Group
        exclude = ()

    def __init__(self, *args, **kwargs):
        super(GroupAdminForm, self).__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["modele_tableau_bord"].initial = self.instance.modeles_tableau_bord.first()


class MyGroupAdmin(admin.ModelAdmin):
    form = GroupAdminForm

    def save_related(self, request, form, formsets, change):
        super(MyGroupAdmin, self).save_related(request, form, formsets, change)
        # Un seul modèle de tableau de bord par groupe
        modele = form.cleaned_data.get("modele_tableau_bord")
        form.instance.modeles_tableau_bord.set([modele] if modele else [])


admin.site.unregister(Group)
admin.site.register(Group, MyGroupAdmin)


# --------------------------- Modification du formulaire (permissions)  ----------------------------

class FilteredSelectMultiplePermissions(FilteredSelectMultiple):
    """ Permet de contourner le bug du label placé à droite du widget au lieu de la gauche """
    class Media:
        js = [
            "admin/js/core.js",
            "admin/js/SelectBox.js",
            "admin/js/SelectFilter2.js",
            "lib/filteredselectmultiple.js",
        ]


class UserEditForm(UserChangeForm):
    user_permissions = forms.ModelMultipleChoiceField(
        queryset=Permission.objects.exclude(name__startswith='Can').order_by("name"), label="Permissions",
        widget=FilteredSelectMultiplePermissions("permissions", is_stacked=False),
        required=False)

    structures = forms.ModelMultipleChoiceField(
        queryset=Structure.objects.all().order_by("nom"), label="Structures",
        widget=RelatedFieldWidgetWrapper(
            FilteredSelectMultiple("structures", is_stacked=False),
            rel=Utilisateur._meta.get_field("structures").remote_field, admin_site=admin.site, can_add_related=False,
        ),
        required=False)

    class Meta:
        model = Utilisateur
        exclude = []

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "force_reset_password" in self.fields:
            self.fields["force_reset_password"].label = "Changement de mot de passe imposé"
            self.fields["force_reset_password"].help_text = "Cochez cette case pour obliger l'utilisateur à choisir un nouveau mot de passe. Il pourra se connecter avec son mot de passe actuel, mais ne pourra pas utiliser l'application avant de l'avoir changé."


# --------------------------- Utilisateurs ----------------------------

@admin.action(description="Imposer un changement de mot de passe aux utilisateurs sélectionnés")
def imposer_changement_mdp(modeladmin, request, queryset):
    from core.utils import utils_mdp_impose
    nbre = utils_mdp_impose.Imposer(comptes=queryset.filter(is_active=True), utilisateur=request.user)
    modeladmin.message_user(request, "Le changement de mot de passe a été imposé à %d utilisateurs. Ils devront choisir un nouveau mot de passe avant de pouvoir utiliser l'application." % nbre, messages.SUCCESS)


@admin.action(description="Invalider le mot de passe (fuite avérée) et imposer un changement")
def invalider_mdp(modeladmin, request, queryset):
    from core.utils import utils_mdp_impose
    comptes = utils_mdp_impose.Get_comptes().filter(pk__in=queryset.values("pk")).exclude(pk=request.user.pk)
    nbre = utils_mdp_impose.Imposer(comptes=comptes, utilisateur=request.user, invalider=True)
    modeladmin.message_user(request, "Le mot de passe de %d utilisateurs a été invalidé et leurs sessions fermées. Attribuez-leur un nouveau mot de passe provisoire (bouton « Modifier le mot de passe » de la fiche) : ils devront le changer à leur connexion. Votre propre compte n'est jamais invalidé." % nbre, messages.WARNING)


@admin.action(description="Lever l'obligation de changement de mot de passe")
def lever_changement_mdp(modeladmin, request, queryset):
    from core.utils import utils_mdp_impose
    nbre = utils_mdp_impose.Lever(comptes=queryset, utilisateur=request.user)
    modeladmin.message_user(request, "L'obligation de changement de mot de passe a été levée pour %d utilisateurs." % nbre, messages.SUCCESS)


@admin.action(description="Réinitialiser la double authentification")
def reinitialiser_double_auth(modeladmin, request, queryset):
    from core.utils import utils_double_authentification as utils_2fa
    nbre = 0
    for utilisateur in queryset.select_related("double_authentification"):
        double_auth = getattr(utilisateur, "double_authentification", None)
        if utils_2fa.Est_active(double_auth):
            utils_2fa.Reinitialiser(double_auth)
            utils_2fa.Historiser(titre="Réinitialisation", detail="Depuis l'administration.", utilisateur=request.user, utilisateur_concerne=utilisateur)
            nbre += 1
    modeladmin.message_user(request, "La double authentification de %d utilisateurs a été réinitialisée. Ils pourront la configurer de nouveau depuis leur profil." % nbre, messages.SUCCESS)


@admin.action(description="Débloquer la double authentification")
def debloquer_double_auth(modeladmin, request, queryset):
    from core.utils import utils_double_authentification as utils_2fa
    nbre = 0
    for utilisateur in queryset.select_related("double_authentification"):
        double_auth = getattr(utilisateur, "double_authentification", None)
        if utils_2fa.Est_bloquee(double_auth):
            utils_2fa.Debloquer(double_auth)
            utils_2fa.Historiser(titre="Déblocage", detail="Depuis l'administration.", utilisateur=request.user, utilisateur_concerne=utilisateur)
            nbre += 1
    modeladmin.message_user(request, "%d utilisateurs ont été débloqués." % nbre, messages.SUCCESS)


class DoubleAuthentificationFilter(admin.SimpleListFilter):
    title = "double authentification"
    parameter_name = "double_auth"

    def lookups(self, request, model_admin):
        return [("activee", "Activée"), ("non_activee", "Non activée"), ("bloquee", "Bloqué")]

    def queryset(self, request, queryset):
        import datetime
        from django.conf import settings
        from django.utils import timezone
        activee = Q(double_authentification__active=True, double_authentification__secret__isnull=False)
        if self.value() == "activee":
            return queryset.filter(activee)
        if self.value() == "non_activee":
            return queryset.exclude(activee)
        if self.value() == "bloquee":
            return queryset.filter(double_authentification__date_blocage__gt=timezone.now() - datetime.timedelta(hours=settings.AXES_COOLOFF_TIME))
        return queryset


class UtilisateurAdmin(UserAdmin):
    form = UserEditForm
    actions = [imposer_changement_mdp, invalider_mdp, lever_changement_mdp, reinitialiser_double_auth, debloquer_double_auth]

    # Ajoute les colonnes is_active, force_reset_password et double authentification dans la liste des utilisateurs
    list_display = UserAdmin.list_display + ('is_active', 'changement_mdp', 'double_auth')
    list_filter = UserAdmin.list_filter + (DoubleAuthentificationFilter,)
    readonly_fields = ('etat_double_auth',)

    @admin.display(description="Mdp à changer", boolean=True, ordering="force_reset_password")
    def changement_mdp(self, obj):
        return obj.force_reset_password

    @admin.display(description="2FA")
    def double_auth(self, obj):
        from core.utils import utils_double_authentification as utils_2fa
        double_auth = getattr(obj, "double_authentification", None)
        if utils_2fa.Est_bloquee(double_auth):
            return "Bloqué"
        return "Activée" if utils_2fa.Est_active(double_auth) else "Non activée"

    @admin.display(description="État")
    def etat_double_auth(self, obj):
        """ Informations en lecture seule (le secret et les codes de secours ne sont jamais affichés) """
        from core.utils import utils_double_authentification as utils_2fa
        double_auth = getattr(obj, "double_authentification", None) if obj and obj.pk else None
        if not utils_2fa.Est_active(double_auth):
            texte = "Non activée"
        else:
            texte = "Activée le %s. Codes de secours restants : %d. Dernière vérification : %s." % (
                double_auth.date_activation.strftime("%d/%m/%Y") if double_auth.date_activation else "-",
                utils_2fa.Get_nbre_codes_secours(double_auth),
                double_auth.date_derniere_verification.strftime("%d/%m/%Y %H:%M") if double_auth.date_derniere_verification else "-")
        if utils_2fa.Est_bloquee(double_auth):
            texte += " Compte bloqué depuis le %s suite à de trop nombreux codes erronés." % double_auth.date_blocage.strftime("%d/%m/%Y %H:%M")
        return texte

    # Affichage des champs
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Informations personnelles', {'fields': ('first_name', 'last_name', 'email')}),
        ('Activation du compte', {'fields': ('is_active', 'force_reset_password')}),
        ('Double authentification', {'fields': ('etat_double_auth',), 'description': "Pour réinitialiser ou débloquer la double authentification, utilisez les actions de la liste des utilisateurs ou le menu Paramétrage > Double authentification."}),
        ('Permissions accordées', {'fields': ('is_staff', 'is_superuser', 'groups', 'user_permissions', 'voir_iban')}),
        ('Structures accessibles', {'fields': ('structures',), 'description': "Sélectionnez les structures accessibles par cet utilisateur."}),
        ('Options', {'fields': ('adresse_exp', 'signature', 'modele_tableau_bord')}),
        ('Dates importantes', {'fields': ('last_login', 'date_joined')})
    )

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.filter(categorie="utilisateur").select_related("double_authentification")


class Utilisateur_Utilisateur(Utilisateur):
    class Meta:
        proxy = True
        verbose_name = "Utilisateur"

admin.site.register(Utilisateur_Utilisateur, UtilisateurAdmin)


# --------------------------- Familles ----------------------------

class FamilleAdmin(UserAdmin):
    form = UserEditForm

    # Affiche uniquement les colonnes suivantes dans la liste
    list_display = ('username', 'email', 'is_active')

    # Affiche uniquement les filtres suivants
    list_filter = ('is_active',)

    # Affiche uniquement les champs suivants
    fieldsets = (
        (None, {'fields': ('username', 'password', 'email')}),
        ('Permissions', {'fields': ('is_active', 'user_permissions')}),
        ('Dates importantes', {'fields': ('last_login', 'date_joined')})
    )

    def get_queryset(self, request):
        """ Affiche uniquement les utilisateurs de type famille """
        qs = super().get_queryset(request)
        return qs.filter(categorie="famille")

    def has_add_permission(self, request):
        """ Empêche l'ajout d'un utilisateur famille """
        return False

    def has_delete_permission(self, request, obj=None):
        """ Empêche la suppression d'un utilisateur famille """
        return False


class Utilisateur_Famille(Utilisateur):
    class Meta:
        proxy = True
        verbose_name = "Famille"


# admin.site.register(Utilisateur_Famille, FamilleAdmin)
