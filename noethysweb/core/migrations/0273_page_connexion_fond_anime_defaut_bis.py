from django.db import migrations


def Activer_fond_anime(apps, schema_editor):
    """ La migration 0271 ne s'appliquait qu'aux paramètres déjà créés en base. Sur les instances mises à jour
    directement, les paramètres sont créés à la première ouverture de la page de connexion, après la migration,
    et reprenaient l'ancienne image du portail. On leur applique ici le fond animé « Courant animé » saisonnier.
    L'image reste présélectionnée si l'utilisateur choisit de nouveau le type Image. """
    Parametre = apps.get_model("core", "Parametre")
    parametres = Parametre.objects.filter(categorie="page_connexion", utilisateur__isnull=True)
    if not parametres.filter(nom="type_fond", parametre="image").exists():
        return
    for nom, valeur in (("type_fond", "anime"), ("fond_anime", "courant"), ("saisonnier", "True")):
        if not parametres.filter(nom=nom).update(parametre=valeur):
            Parametre.objects.create(categorie="page_connexion", nom=nom, parametre=valeur)
    try:
        from django.core.cache import cache
        cache.delete("parametres_page_connexion")
    except Exception:
        pass


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0272_alter_utilisateur_options"),
    ]

    operations = [
        migrations.RunPython(Activer_fond_anime, migrations.RunPython.noop),
    ]
