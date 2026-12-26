# Index pour les listes et le contrôle de la ventilation

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0278_index_performances"),
    ]

    operations = [
        migrations.AddIndex(
            model_name="consommation",
            index=models.Index(fields=["date_saisie"], name="conso_date_saisie_idx"),
        ),
        migrations.AddIndex(
            model_name="prestation",
            index=models.Index(
                fields=["famille", "montant"], name="presta_famille_montant_idx"
            ),
        ),
        migrations.AddIndex(
            model_name="ventilation",
            index=models.Index(
                fields=["famille", "montant"], name="ventil_famille_montant_idx"
            ),
        ),
    ]
