# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2026 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

import re, csv, io, html, decimal, datetime, unicodedata
from core.models import ComptaOperation

TAILLE_MAX = 5 * 1024 * 1024
FORMATS_DATES = ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y", "%Y%m%d")


class Erreur_import(Exception):
    pass


def Normaliser(texte=""):
    """ Texte sans accents, en minuscules et sans les chiffres (dates, numéros...) pour comparer deux libellés """
    texte = unicodedata.normalize("NFKD", str(texte or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z]+", " ", texte).split())


def Convertir_montant(texte=""):
    texte = re.sub(r"[^\d,.\-+]", "", str(texte or "").replace("\u2212", "-"))
    if not re.search(r"\d", texte):
        return None
    # Le dernier séparateur suivi d'un ou deux chiffres est le séparateur décimal
    if "," in texte and "." in texte:
        milliers = "." if texte.rfind(",") > texte.rfind(".") else ","
        texte = texte.replace(milliers, "")
    texte = texte.replace(",", ".")
    if texte.count(".") > 1:
        texte = texte.replace(".", "")
    try:
        return decimal.Decimal(texte).quantize(decimal.Decimal("0.01"))
    except decimal.InvalidOperation:
        return None


def Convertir_date(texte=""):
    texte = str(texte or "").strip()[:10]
    for format_date in FORMATS_DATES:
        try:
            return datetime.datetime.strptime(texte, format_date).date()
        except ValueError:
            continue
    return None


def Lire_fichier(fichier=None, compte=None):
    """ Renvoie {"lignes": [{"date", "libelle", "montant", "numero"}], "solde": Decimal ou None, "date_solde": date ou None} """
    if fichier.size > TAILLE_MAX:
        raise Erreur_import("Le fichier est trop volumineux (5 Mo maximum).")
    contenu = fichier.read()
    for encodage in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            texte = contenu.decode(encodage)
            break
        except UnicodeDecodeError:
            continue
    if "\x00" in texte or contenu[:2] == b"PK":
        raise Erreur_import("Ce fichier n'est pas un fichier OFX ou CSV.")
    resultat = Lire_ofx(texte, compte) if re.search(r"<OFX>", texte, re.I) else Lire_csv(texte)
    if not resultat["lignes"]:
        raise Erreur_import("Aucune opération n'a été trouvée dans ce fichier.")
    return resultat


def Lire_ofx(texte="", compte=None):
    def Valeur(bloc, balise):
        trouve = re.search(r"<%s>([^<\r\n]*)" % balise, bloc, re.I)
        return html.unescape(trouve.group(1)).strip() if trouve else ""

    # Un fichier peut contenir plusieurs comptes
    releves = re.findall(r"<(?:CC)?STMTRS>.*?(?=<(?:CC)?STMTRS>|\Z)", texte, re.I | re.S) or [texte]
    if len(releves) > 1:
        numeros = [re.sub(r"\W", "", str(valeur or "")).upper() for valeur in (compte.numero, compte.iban)]
        releves = [r for r in releves if Valeur(r, "ACCTID") and any(re.sub(r"\W", "", Valeur(r, "ACCTID")).upper() in numero for numero in numeros)]
        if len(releves) != 1:
            raise Erreur_import("Ce fichier contient plusieurs comptes. Exportez uniquement le compte '%s' depuis le site de votre banque, ou renseignez son numéro dans Paramétrage > Comptes bancaires." % compte.nom)
    releve = releves[0]

    lignes = []
    for bloc in re.findall(r"<STMTTRN>(.*?)(?=<STMTTRN>|</STMTTRN>|</BANKTRANLIST>|\Z)", releve, re.I | re.S):
        date, montant = Convertir_date(Valeur(bloc, "DTPOSTED")[:8]), Convertir_montant(Valeur(bloc, "TRNAMT"))
        if not date or not montant:
            continue
        nom, memo = Valeur(bloc, "NAME"), Valeur(bloc, "MEMO")
        libelle = nom if not memo or memo in nom else (memo if nom in memo else "%s %s" % (nom, memo))
        lignes.append({"date": date, "libelle": " ".join(libelle.split())[:200] or "Opération bancaire", "montant": montant, "numero": Valeur(bloc, "CHECKNUM")})

    solde = re.search(r"<LEDGERBAL>(.*?)(?=</LEDGERBAL>|<AVAILBAL>|\Z)", releve, re.I | re.S)
    return {"lignes": lignes, "solde": Convertir_montant(Valeur(solde.group(1), "BALAMT")) if solde else None,
            "date_solde": Convertir_date(Valeur(solde.group(1), "DTASOF")[:8]) if solde else None}


def Lire_csv(texte=""):
    # Le séparateur retenu est celui qui permet de trouver la ligne des titres
    for separateur in (";", "\t", ","):
        lignes = list(csv.reader(io.StringIO(texte), delimiter=separateur))
        for index, ligne in enumerate(lignes[:40]):
            titres = [Normaliser(titre) for titre in ligne]

            def Chercher(*mots):
                for mot in mots:
                    for position, titre in enumerate(titres):
                        if titre and re.search(r"\b%s" % mot, titre):
                            return position
                return None

            col_date = Chercher("date operation", "date de l operation", "date de comptabilisation", "date comptable", "date")
            col_debit, col_credit, col_montant = Chercher("debit"), Chercher("credit"), Chercher("montant", "amount", "valeur en eur")
            if col_debit is not None and col_debit == col_credit:
                col_debit = col_credit = None
            if col_date is None or (col_montant is None and (col_debit is None or col_credit is None)):
                continue
            # Avec un mauvais séparateur, tous les titres sont dans la même colonne
            if col_date in (col_montant, col_debit, col_credit):
                continue
            col_libelle = Chercher("libelle", "description", "intitule", "nature", "detail")
            col_numero = Chercher("numero de cheque", "cheque")

            resultats = []
            for valeurs in lignes[index + 1:]:
                def Cellule(colonne):
                    return valeurs[colonne].strip() if colonne is not None and colonne < len(valeurs) else ""

                date = Convertir_date(Cellule(col_date))
                if col_debit is not None and col_credit is not None:
                    debit, credit = Convertir_montant(Cellule(col_debit)), Convertir_montant(Cellule(col_credit))
                    montant = abs(credit) if credit else (-abs(debit) if debit else None)
                else:
                    montant = Convertir_montant(Cellule(col_montant))
                if date and montant:
                    resultats.append({"date": date, "libelle": " ".join(Cellule(col_libelle).split())[:200] or "Opération bancaire", "montant": montant, "numero": Cellule(col_numero)})
            return {"lignes": resultats, "solde": None, "date_solde": None}
    raise Erreur_import("Les colonnes de ce fichier n'ont pas été reconnues. La ligne des titres doit contenir une colonne Date et une colonne Montant (ou deux colonnes Débit et Crédit). Si votre banque le propose, préférez le format OFX.")


def Get_signe(operation=None):
    return operation.montant if operation.type == "credit" else -operation.montant


def Rapprocher(releve=None, lignes=[]):
    """ Associe chaque ligne de la banque à une opération du même montant.
    trouvee : une seule opération possible à une date proche ; confirmer : plusieurs possibilités ou date éloignée ; creer : aucune opération """
    operations = list(ComptaOperation.objects.filter(compte_id=releve.compte_id, releve__isnull=True)) + list(ComptaOperation.objects.filter(releve=releve))
    par_montant = {}
    for operation in operations:
        par_montant.setdefault(Get_signe(operation), []).append(operation)

    def Get_candidats(ligne):
        candidats = [op for op in par_montant.get(ligne["montant"], []) if op.pk not in utilisees and -90 <= (op.date - ligne["date"]).days <= 10]
        return sorted(candidats, key=lambda op: (abs((op.date - ligne["date"]).days), op.pk))

    utilisees = set()
    for ligne in lignes:
        ligne["operation"], ligne["candidats"] = None, []

    # On attribue les correspondances certaines jusqu'à ce qu'il n'y en ait plus : chacune peut lever un doute sur les suivantes
    modification = True
    while modification:
        modification = False
        for ligne in lignes:
            if ligne["operation"]:
                continue
            candidats = Get_candidats(ligne)
            numero = str(ligne["numero"] or "").lstrip("0")
            cheques = [op for op in candidats if numero and str(op.num_piece or "").strip().lstrip("0") == numero]
            proches = [op for op in candidats if abs((op.date - ligne["date"]).days) <= 10]
            retenue = cheques[0] if len(cheques) == 1 else (proches[0] if len(proches) == 1 else None)
            # L'opération doit aussi être la seule possibilité de l'autre côté : sinon deux lignes identiques se la disputent
            concurrentes = [l for l in lignes if l is not ligne and not l["operation"] and retenue and l["montant"] == ligne["montant"] and retenue in Get_candidats(l) and abs((retenue.date - l["date"]).days) <= 10]
            if retenue and (cheques or not concurrentes):
                ligne["operation"] = retenue
                utilisees.add(retenue.pk)
                modification = True

    for ligne in lignes:
        if ligne["operation"]:
            ligne["etat"] = "pointee" if ligne["operation"].releve_id else "trouvee"
        else:
            ligne["candidats"] = Get_candidats(ligne)
            ligne["etat"] = "confirmer" if ligne["candidats"] else "creer"
    return [op for op in operations if op.pk not in utilisees and not op.releve_id and op.date <= releve.date_fin]


def Get_habitudes(compte=None):
    """ Pour chaque libellé déjà utilisé sur ce compte : dernière opération non répartie sur plusieurs lignes """
    habitudes = {}
    for operation in ComptaOperation.objects.filter(compte=compte, virement__isnull=True).prefetch_related("comptaventilation_set").order_by("-date", "-pk")[:2000]:
        cle = (operation.type, Normaliser(operation.libelle))
        ventilations = operation.comptaventilation_set.all()
        if cle not in habitudes and len(ventilations) == 1:
            habitudes[cle] = {"categorie": ventilations[0].categorie_id, "analytique": ventilations[0].analytique_id, "tiers": operation.tiers_id, "mode": operation.mode_id}
    return habitudes
