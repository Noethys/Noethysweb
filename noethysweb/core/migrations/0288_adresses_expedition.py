# Adresses d'expédition : effacement des mots de passe et des clés enregistrés en clair dans l'historique

import re
from django.db import migrations, models

# Libellés des champs mémorisés dans l'historique : la valeur d'un secret peut contenir une virgule, elle s'arrête donc au libellé suivant
LIBELLES = {
    "AdresseMail": ("Adresse d'envoi", "Mot de passe", "Hôte", "Port", "SSL", "TLS", "Utilisateur", "Adresse affichée", "Moteur", "Paramètres", "Actif",
                    "Insérer un lien de désinscription dans les mails groupés"),
    "ConfigurationSMS": ("Moteur", "Token", "Nom de l'expéditeur", "Nbre caractères max.", "Montant unitaire", "Solde de SMS", "Nom du compte", "Identifiant", "Mot de passe"),
}
SECRETS = ("Mot de passe", "Paramètres", "Token")


def Get_regex(classe):
    return re.compile(r"(^|, )(%s)=(.*?)(?=$|, (?:%s)=)" % ("|".join(SECRETS), "|".join(re.escape(libelle) for libelle in LIBELLES[classe])), re.DOTALL)


def Masquer(match):
    return "%s%s=%s" % (match.group(1), match.group(2), "(masqué)" if match.group(3) not in ("", "None") else match.group(3))


def Masquer_historique(apps, schema_editor):
    Historique = apps.get_model("core", "Historique")
    # Le champ détail est chiffré : la recherche du texte se fait donc en Python
    for classe in LIBELLES:
        regex = Get_regex(classe)
        for action in Historique.objects.filter(classe=classe).only("pk", "detail").iterator(chunk_size=500):
            detail = regex.sub(Masquer, action.detail or "")
            if detail != (action.detail or ""):
                action.detail = detail
                action.save(update_fields=["detail"])


def Corriger_ssl(apps, schema_editor):
    """ L'option SSL était ignorée jusqu'ici : elle n'est conservée que pour le port 465, afin de ne pas modifier les connexions qui fonctionnent """
    apps.get_model("core", "AdresseMail").objects.filter(use_ssl=True).exclude(port=465, use_tls=False).update(use_ssl=False)


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0287_budget_recettes_automatiques"),
    ]

    operations = [
        migrations.AlterField(
            model_name="adressemail",
            name="nom_adresse",
            field=models.CharField(blank=True, help_text="Saisissez le nom que verront les destinataires à côté de l'adresse d'envoi (Ex: Service enfance).", max_length=300, null=True, verbose_name="Nom affiché"),
        ),
        migrations.AlterField(
            model_name="adressemail",
            name="port",
            field=models.IntegerField(blank=True, help_text="Saisissez le numéro de port (Ex: 465, 587...)", null=True, verbose_name="Port"),
        ),
        migrations.RunPython(Masquer_historique, migrations.RunPython.noop),
        migrations.RunPython(Corriger_ssl, migrations.RunPython.noop),
    ]
