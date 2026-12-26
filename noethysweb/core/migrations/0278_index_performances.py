# Index sur les dates et les états : accélère le back-office, la grille, la pointeuse, les éditions et le nettoyeur

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0277_locations_options_indisponibilites"),
    ]

    operations = [
        migrations.AddIndex(
            model_name="consommation",
            index=models.Index(
                fields=["activite", "date"], name="conso_activite_date_idx"
            ),
        ),
        migrations.AddIndex(
            model_name="consommation",
            index=models.Index(fields=["groupe", "date"], name="conso_groupe_date_idx"),
        ),
        migrations.AddIndex(
            model_name="consommation",
            index=models.Index(
                fields=["etat", "activite", "date_saisie"],
                name="conso_etat_act_saisie_idx",
            ),
        ),
        migrations.AddIndex(
            model_name="historique",
            index=models.Index(
                fields=["famille", "horodatage"], name="histo_famille_horo_idx"
            ),
        ),
        migrations.AddIndex(
            model_name="historique",
            index=models.Index(
                fields=["individu", "horodatage"], name="histo_individu_horo_idx"
            ),
        ),
        migrations.AddIndex(
            model_name="prestation",
            index=models.Index(fields=["date"], name="presta_date_idx"),
        ),
        migrations.AddIndex(
            model_name="prestation",
            index=models.Index(
                fields=["forfait_date_fin", "forfait_date_debut"],
                name="presta_forfait_idx",
            ),
        ),
    ]
