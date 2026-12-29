from parametrage.forms.releves_bancaires import Formulaire as Formulaire_releve
from comptabilite.utils import utils_compta, utils_rapprochements


class Formulaire(Formulaire_releve):
    url_annuler = "{% url 'rapprochements_liste' %}"
    ajouter = False

    def __init__(self, *args, **kwargs):
        precedent = kwargs.pop("precedent", None)
        super(Formulaire, self).__init__(*args, **kwargs)
        if precedent:
            for champ, valeur in utils_rapprochements.Get_valeurs_suivantes(precedent).items():
                self.fields[champ].initial = valeur
            # Le solde de début reste vide : il suit ainsi les corrections éventuelles du relevé précédent
            if precedent.solde_fin is not None:
                self.fields["solde_debut"].help_text = "Laissez vide pour reprendre automatiquement le solde de fin de '%s' : %s." % (precedent.nom, utils_compta.Formate(precedent.solde_fin))
