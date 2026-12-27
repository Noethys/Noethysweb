#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

from django.db import migrations


def Reinitialiser_colonnes(apps, schema_editor):
    """ Les colonnes de la liste des inscriptions à une activité ont été refondues : les choix de colonnes mémorisés
    par les utilisateurs feraient apparaître les coordonnées et l'âge en double """
    apps.get_model("core", "Parametre").objects.filter(nom="individus.views.inscriptions_activite_liste", categorie__in=["hidden_columns", "ordre_colonnes"]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0279_index_performances_listes'),
    ]

    operations = [
        migrations.RunPython(Reinitialiser_colonnes, migrations.RunPython.noop),
    ]
