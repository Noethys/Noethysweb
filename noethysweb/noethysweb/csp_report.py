# -*- coding: utf-8 -*-
#  Copyright (c) 2019-2021 Ivan LUCAS.
#  Noethysweb, application de gestion multi-activités.
#  Distribué sous licence GNU GPL.

"""
Endpoint de réception des rapports de violation CSP.

Pendant la migration (politique stricte en report-only), les navigateurs
envoient ici chaque violation. On les journalise dans le logger
« csp.violations » (fichier csp_report.log) pour repérer les scripts non
noncés restants avant de basculer en mode bloquant.

Gère les deux formats émis par les navigateurs :
  - report-uri      : POST application/csp-report     -> {"csp-report": {...}}
  - Reporting API   : POST application/reports+json   -> [{"type": ..., "body": {...}}]

La vue ne renvoie jamais d'erreur (toujours 204) : un rapport malformé ne doit
pas perturber le navigateur ni polluer les logs d'erreurs.
"""
import json
import logging

from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

logger = logging.getLogger("csp.violations")

# Garde-fous : l'endpoint est public, on borne ce qu'on accepte et ce qu'on journalise.
TAILLE_MAX_RAPPORT = 16384          # Octets : au-delà, le corps est ignoré (un rapport CSP légitime est petit)
MAX_RAPPORTS_PAR_REQUETE = 20       # Nombre maximal de rapports traités par requête (format Reporting API)
LONGUEUR_MAX_CHAMP = 500            # Troncature de chaque valeur journalisée


def _nettoyer(valeur):
    """Neutralise les retours-ligne (anti-injection de log) et tronque la valeur journalisée."""
    return str(valeur).replace("\r", " ").replace("\n", " ")[:LONGUEUR_MAX_CHAMP]


def _journaliser(rapport):
    """Journalise une violation CSP de façon concise et tolérante aux deux formats."""
    if not isinstance(rapport, dict):
        return
    # report-uri : clés en kebab-case ; Reporting API : clés en camelCase.
    directive = _nettoyer(rapport.get("violated-directive") or rapport.get("effectiveDirective")
                          or rapport.get("effective-directive") or "?")
    bloque = _nettoyer(rapport.get("blocked-uri") or rapport.get("blockedURL") or "?")
    document = _nettoyer(rapport.get("document-uri") or rapport.get("documentURL") or "?")
    fichier = _nettoyer(rapport.get("source-file") or rapport.get("sourceFile") or "")
    ligne = _nettoyer(rapport.get("line-number") or rapport.get("lineNumber") or "")
    extrait = _nettoyer(rapport.get("script-sample") or rapport.get("sample") or "")
    position = (" %s:%s" % (fichier, ligne)) if fichier else ""
    logger.warning(
        "Violation CSP : directive=%s bloqué=%s page=%s%s%s",
        directive, bloque, document, position,
        (" extrait=%r" % extrait) if extrait else "",
    )


@csrf_exempt
@require_POST
def rapport_csp(request):
    """Reçoit les rapports de violation CSP (report-uri et Reporting API)."""
    # Protection anti-saturation : corps trop volumineux ignoré silencieusement.
    if len(request.body or b"") > TAILLE_MAX_RAPPORT:
        return HttpResponse(status=204)
    try:
        charge = json.loads((request.body or b"").decode("utf-8") or "{}")
    except Exception:
        return HttpResponse(status=204)

    try:
        if isinstance(charge, dict) and "csp-report" in charge:
            # Format report-uri
            _journaliser(charge.get("csp-report"))
        elif isinstance(charge, list):
            # Format Reporting API : liste de rapports {type, body} (nombre borné par requête)
            for element in charge[:MAX_RAPPORTS_PAR_REQUETE]:
                if isinstance(element, dict):
                    _journaliser(element.get("body") or element)
        elif isinstance(charge, dict):
            # Tolérance : corps déjà « à plat »
            _journaliser(charge.get("body") or charge)
    except Exception:
        logger.exception("Erreur lors du traitement d'un rapport CSP")

    return HttpResponse(status=204)
