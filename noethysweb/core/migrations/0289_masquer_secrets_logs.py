# Masque les mots de passe et les clés enregistrés en clair dans les fichiers debug.log

import sys
from django.db import migrations


def Masquer_logs(apps, schema_editor):
    # Les fichiers de log ne sont pas modifiés par la création des bases de test
    if "test" in sys.argv:
        return
    from core.utils import utils_logs
    nbre, erreurs = utils_logs.Masquer_secrets()
    if nbre:
        print("\n    %d mot(s) de passe ou clé(s) masqué(s) dans les fichiers de log" % nbre)
    if erreurs:
        # Une erreur sur un fichier de log ne doit pas bloquer la mise à jour
        print("\n    Fichiers de log inaccessibles : %s. Relancez la commande : python manage.py masquer_secrets_logs" % ", ".join(erreurs))


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0288_adresses_expedition"),
    ]

    operations = [
        migrations.RunPython(Masquer_logs, migrations.RunPython.noop),
    ]
