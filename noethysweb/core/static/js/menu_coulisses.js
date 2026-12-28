/*  Menus « Coulisses » et « Aube » (styles d'interface dont la clé menu vaut "coulisses" ou "aube") : écarte la page quand le menu s'ouvre.
    Avec « Aube », la barre supérieure reste en place : seul le contenu de la page se déplace.
    Le contenu du menu est géré par menu_haut.js, qui envoie les événements menu-ouvert et menu-ferme.
    L'apparence est définie dans css/styles_interface/_menu_coulisses.css et _menu_aube.css */

(function () {
    "use strict";

    var menu = document.getElementById("menu_haut");
    var page = document.querySelector(".app-wrapper");
    if (!menu || !page || !document.getElementById("menu_haut_bouton")) {return}

    var aube = menu.classList.contains("menu-aube");
    var volet = page;       /* partie qui se déplace */
    var defilement = 0;
    var minuteur = null;

    /* Pendant l'animation, la page est figée dans un cadre de la taille de l'écran, à la même largeur et à la même hauteur de défilement */
    menu.addEventListener("menu-ouvert", function () {
        clearTimeout(minuteur);
        if (aube) {volet = page.querySelector(".app-main") || page}
        if (!document.body.classList.contains("coulisses-ouvertes")) {
            defilement = window.scrollY;
            page.style.width = document.documentElement.clientWidth + "px";
            document.body.classList.add("coulisses-ouvertes");
            page.style.setProperty("--defilement", defilement + "px");
            page.scrollTop = defilement;
            volet.getBoundingClientRect();
        }
        volet.inert = true;
        document.body.classList.add("coulisses-ecart");
    });

    menu.addEventListener("menu-ferme", function () {
        volet.inert = false;
        document.body.classList.remove("coulisses-ecart");
        clearTimeout(minuteur);
        minuteur = setTimeout(liberer, parseFloat(getComputedStyle(volet).transitionDuration) * 1000 || 0);
    });

    function liberer() {
        document.body.classList.remove("coulisses-ouvertes");
        page.style.width = "";
        window.scrollTo({top: defilement, behavior: "instant"});
    }

    /* La largeur figée n'est plus la bonne si la fenêtre change de taille */
    window.addEventListener("resize", function () {
        if (page.style.width) {page.style.width = "100vw"}
    });

    if (aube) {
        /* Sur un petit écran, la ligne des modules défile : le module actif est amené au centre */
        var modules = menu.querySelector(".menu-haut-modules");
        menu.addEventListener("menu-ouvert", function () {
            var actif = modules.querySelector("[aria-selected=true]");
            if (actif) {modules.scrollLeft = actif.parentNode.offsetLeft - (modules.clientWidth - actif.parentNode.offsetWidth) / 2}
        });
        return;
    }

    /* Survoler un module affiche ses commandes, sauf pendant une recherche, ou si le module s'est affiché sous une souris immobile */
    var filtre = document.getElementById("menu_haut_filtre");
    var survol = null;
    var souris = null;
    document.addEventListener("pointermove", function (event) {souris = [event.screenX, event.screenY]}, true);
    var souris_ouverture = null;
    menu.addEventListener("menu-ouvert", function () {souris_ouverture = souris});
    menu.querySelectorAll("[role=tab]").forEach(function (onglet) {
        onglet.addEventListener("pointermove", function (event) {
            if (souris_ouverture && Math.abs(event.screenX - souris_ouverture[0]) + Math.abs(event.screenY - souris_ouverture[1]) < 4) {return}
            souris_ouverture = null;
            clearTimeout(survol);
            if (event.pointerType !== "mouse" || filtre.value || onglet.getAttribute("aria-selected") === "true") {return}
            survol = setTimeout(function () {onglet.click()}, 110);
        });
        onglet.addEventListener("pointerleave", function () {clearTimeout(survol)});
    });
})();
