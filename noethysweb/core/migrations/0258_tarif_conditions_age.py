from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0257_saisie_lot_deductions"),
    ]

    operations = [
        migrations.AddField(
            model_name="tarif",
            name="age_min",
            field=models.PositiveSmallIntegerField(blank=True, null=True, help_text="Âge minimal inclus (en années). Laissez vide pour ne pas fixer de minimum.", verbose_name="Âge minimal"),
        ),
        migrations.AddField(
            model_name="tarif",
            name="age_max",
            field=models.PositiveSmallIntegerField(blank=True, null=True, help_text="Âge maximal inclus (en années). Laissez vide pour ne pas fixer de maximum.", verbose_name="Âge maximal"),
        ),
    ]
