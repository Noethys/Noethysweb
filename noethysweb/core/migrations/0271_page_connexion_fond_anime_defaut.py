from django.db import migrations


def Activer_fond_anime(apps, schema_editor):
    """ Les instances qui avaient une image de fond avant la mise à jour ont reçu automatiquement le type de fond
    Image : on leur applique le fond animé « Courant animé » avec le mode saisonnier, comme pour les autres.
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
        ("core", "0270_menu_export_ecritures_generique"),
    ]

    operations = [
        migrations.RunPython(Activer_fond_anime, migrations.RunPython.noop),
    ]
