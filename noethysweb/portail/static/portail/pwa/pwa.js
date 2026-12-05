/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Portail installable (PWA) : enregistrement du service worker, bouton "Installer l'application"
 *  et bouton "Actualiser" dans l'application installée.
 */
(function () {
    "use strict";

    var script = document.currentScript;
    if (!script) return;
    var URL_SW = script.getAttribute("data-sw");
    var SCOPE = script.getAttribute("data-scope");
    var CLE_MASQUER = "noethysweb_pwa_masquer:" + SCOPE;
    var DUREE_MASQUAGE = 30 * 24 * 3600 * 1000;
    var DELAI_RECHARGEMENT = 30 * 60 * 1000;
    var invite_installation = null;

    // Enregistrement du service worker
    if ("serviceWorker" in navigator) {
        window.addEventListener("load", function () {
            navigator.serviceWorker.register(URL_SW, {scope: SCOPE}).catch(function () {});
        });
    }

    function Est_installee() {
        return window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone === true;
    }

    function Est_ios() {
        var ua = window.navigator.userAgent;
        return /iphone|ipad|ipod/i.test(ua) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
    }

    function Carte_masquee() {
        try {
            var date = parseInt(localStorage.getItem(CLE_MASQUER) || "0", 10);
            return date && (Date.now() - date) < DUREE_MASQUAGE;
        } catch (e) {
            return false;
        }
    }

    function Afficher(visible) {
        document.querySelectorAll("[data-pwa-installer]").forEach(function (bouton) {
            bouton.hidden = !visible;
        });
        document.querySelectorAll("[data-pwa-carte]").forEach(function (carte) {
            carte.hidden = !visible || Carte_masquee();
        });
    }

    function Ouvrir_aide_ios() {
        var modal = document.getElementById("modal_pwa_ios");
        if (modal && window.bootstrap && window.bootstrap.Modal) {
            window.bootstrap.Modal.getOrCreateInstance(modal).show();
        }
    }

    // Recharge la page par une nouvelle requête GET : location.reload() renverrait
    // un éventuel formulaire POST (risque de double réservation ou de double envoi)
    function Actualiser() {
        window.location.replace(window.location.href.split("#")[0]);
    }

    // Application installée : pas de bouton d'actualisation du navigateur, on affiche celui du portail
    function Initialiser_actualisation() {
        document.querySelectorAll("[data-pwa-actualiser-item]").forEach(function (item) {
            item.hidden = false;
        });
        document.querySelectorAll("[data-pwa-actualiser]").forEach(function (bouton) {
            bouton.addEventListener("click", Actualiser);
        });

        // Retour dans l'application après une longue absence : rechargement automatique,
        // sauf si la famille a commencé à remplir un formulaire
        var date_masquage = null;
        var saisie_en_cours = false;
        document.addEventListener("input", function () { saisie_en_cours = true; }, true);
        document.addEventListener("visibilitychange", function () {
            if (document.visibilityState === "hidden") {
                date_masquage = Date.now();
            } else if (date_masquage && !saisie_en_cours && (Date.now() - date_masquage) > DELAI_RECHARGEMENT) {
                Actualiser();
            }
        });
    }

    function Initialiser() {
        if (Est_installee()) {
            Afficher(false);
            Initialiser_actualisation();
            return;
        }

        // iPhone / iPad : pas d'invite automatique, on affiche la marche à suivre
        if (Est_ios()) {
            Afficher(true);
        }

        document.querySelectorAll("[data-pwa-installer]").forEach(function (bouton) {
            bouton.addEventListener("click", function () {
                if (invite_installation) {
                    invite_installation.prompt();
                    invite_installation.userChoice.then(function () {
                        invite_installation = null;
                        Afficher(false);
                    });
                } else if (Est_ios()) {
                    Ouvrir_aide_ios();
                }
            });
        });

        document.querySelectorAll("[data-pwa-masquer]").forEach(function (bouton) {
            bouton.addEventListener("click", function () {
                try { localStorage.setItem(CLE_MASQUER, String(Date.now())); } catch (e) {}
                Afficher(!!invite_installation || Est_ios());
            });
        });
    }

    // Android (Chrome, Edge, Samsung Internet) : le navigateur signale que l'installation est possible
    window.addEventListener("beforeinstallprompt", function (event) {
        event.preventDefault();
        invite_installation = event;
        Afficher(true);
    });

    window.addEventListener("appinstalled", function () {
        invite_installation = null;
        Afficher(false);
    });

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", Initialiser);
    } else {
        Initialiser();
    }
}());
