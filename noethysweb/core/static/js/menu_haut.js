/*  Menu ouvert par le bouton « Menu » de la barre supérieure (gabarit core/menu_haut.html) */

(function () {
    "use strict";

    var menu = document.getElementById("menu_haut");
    var voile = document.getElementById("menu_haut_voile");
    var bouton = document.getElementById("menu_haut_bouton");
    if (!menu || !bouton) {return}

    var filtre = document.getElementById("menu_haut_filtre");
    var titre = document.getElementById("menu_haut_titre");
    var vide = document.getElementById("menu_haut_vide");
    var onglets = Array.from(menu.querySelectorAll("[role=tab]"));
    var modules = Array.from(menu.querySelectorAll(".menu-haut-module"));
    var onglet_actif = menu.querySelector("[data-actif]") || onglets[0];

    function normaliser(texte) {
        return (texte || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
    }

    /* Affiche les commandes d'un module, ou celles de tous les modules qui correspondent au filtre */
    function actualiser() {
        var recherche = normaliser(filtre.value);
        var nbre_visibles = 0;
        modules.forEach(function (module) {
            var nbre_module = 0;
            module.querySelectorAll(".menu-haut-rubrique").forEach(function (rubrique) {
                var nbre_rubrique = 0;
                rubrique.querySelectorAll("a").forEach(function (lien) {
                    lien.hidden = recherche !== "" && normaliser(lien.textContent).indexOf(recherche) === -1;
                    if (!lien.hidden) {nbre_rubrique++}
                });
                rubrique.hidden = nbre_rubrique === 0;
                nbre_module += nbre_rubrique;
            });
            /* Les favoris sont masqués pendant une recherche : ils figurent déjà dans leur rubrique */
            module.hidden = recherche ? (nbre_module === 0 || module.dataset.favoris === "1") : !onglet_actif || module.id !== onglet_actif.getAttribute("aria-controls");
            if (!module.hidden) {nbre_visibles += nbre_module}
        });
        onglets.forEach(function (onglet) {
            var actif = !recherche && onglet === onglet_actif;
            onglet.setAttribute("aria-selected", actif ? "true" : "false");
            onglet.tabIndex = onglet === onglet_actif ? 0 : -1;
        });
        titre.textContent = recherche ? "Résultats" : (onglet_actif ? onglet_actif.textContent.trim() : "Menu");
        vide.hidden = nbre_visibles > 0;
    }

    function ouvrir() {
        filtre.value = "";
        actualiser();
        menu.hidden = false;
        voile.hidden = false;
        bouton.setAttribute("aria-expanded", "true");
        bouton.querySelector("i").className = "fa fa-times";
        menu.dispatchEvent(new Event("menu-ouvert"));
        filtre.focus({preventScroll: true});
    }

    function fermer(rendre_focus) {
        if (menu.hidden) {return}
        menu.hidden = true;
        voile.hidden = true;
        bouton.setAttribute("aria-expanded", "false");
        bouton.querySelector("i").className = "fa fa-bars";
        menu.dispatchEvent(new Event("menu-ferme"));
        if (rendre_focus) {bouton.focus({preventScroll: true})}
    }

    function choisir(onglet) {
        onglet_actif = onglet;
        filtre.value = "";
        actualiser();
        menu.querySelector(".menu-haut-contenu").scrollTop = 0;
    }

    bouton.addEventListener("click", function () {
        if (menu.hidden) {ouvrir()} else {fermer(true)}
    });
    voile.addEventListener("click", function () {fermer(true)});
    menu.querySelectorAll(".menu-haut-fermer").forEach(function (element) {
        element.addEventListener("click", function () {fermer(true)});
    });
    filtre.addEventListener("input", actualiser);
    onglets.forEach(function (onglet, index) {
        onglet.addEventListener("click", function () {choisir(onglet)});
        onglet.addEventListener("keydown", function (event) {
            var sens = {ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1}[event.key];
            if (!sens) {return}
            event.preventDefault();
            var suivant = onglets[(index + sens + onglets.length) % onglets.length];
            choisir(suivant);
            suivant.focus();
        });
    });
    /* Entrée dans le filtre : ouvre la première commande trouvée */
    filtre.addEventListener("keydown", function (event) {
        if (event.key !== "Enter") {return}
        event.preventDefault();
        var lien = filtre.value.trim() && menu.querySelector(".menu-haut-module:not([hidden]) .menu-haut-rubrique:not([hidden]) a:not([hidden])");
        if (lien) {lien.click()}
    });
    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape") {fermer(true)}
    });
    /* Le menu se referme quand le focus passe à un autre élément de la page (navigation au clavier) */
    document.addEventListener("focusin", function (event) {
        if (!menu.contains(event.target) && event.target !== bouton) {fermer(false)}
    });
})();
