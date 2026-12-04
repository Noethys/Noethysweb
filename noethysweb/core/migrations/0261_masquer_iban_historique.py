# Masque les IBAN déjà enregistrés en clair dans l'historique (seuls les 4 derniers caractères sont conservés)

import re
from django.db import migrations

# "IBAN=", "Numéro IBAN=" ou "IBAN DFT=", mais pas "Clé IBAN="
REGEX_IBAN = re.compile(r"(?<!Clé )((?:Numéro )?IBAN(?: DFT)?=)([^,]+)")


def Masquer_iban(match):
    iban = match.group(2).strip().replace(" ", "")
    return match.group(1) + "*" * max(len(iban) - 4, 0) + iban[-4:]


def Masquer_historique(apps, schema_editor):
    Historique = apps.get_model("core", "Historique")
    # Le champ détail est chiffré : la recherche du texte se fait donc en Python
    for action in Historique.objects.filter(classe__in=("Mandat", "CompteBancaire")).only("pk", "detail").iterator(chunk_size=500):
        if not action.detail or "IBAN" not in action.detail:
            continue
        detail = REGEX_IBAN.sub(Masquer_iban, action.detail)
        if detail != action.detail:
            action.detail = detail
            action.save(update_fields=["detail"])


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0260_menu_pointage_temps_reel"),
    ]

    operations = [
        migrations.RunPython(Masquer_historique, migrations.RunPython.noop),
    ]
