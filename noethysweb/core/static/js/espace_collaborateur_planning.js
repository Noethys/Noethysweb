/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Espace collaborateur : infobulle détaillée des journées du planning (vues mois et année) */

function Initialiser_bulle_planning() {
    "use strict";

    var source = document.getElementById("ec_details_jours");
    var bulle = document.getElementById("ec_bulle");
    var tableau = document.querySelector("[data-ec-bulle]");
    if (!source || !bulle || !tableau) { return; }
    var details = JSON.parse(source.textContent);
    var cellule_active = null, minuteur = null;
    var tactile = window.matchMedia && window.matchMedia("(hover: none)").matches;

    // Tous les textes sont insérés avec textContent : aucun HTML saisi dans les évènements n'est interprété
    function Element(balise, classe, texte) {
        var el = document.createElement(balise);
        if (classe) { el.className = classe; }
        if (texte) { el.textContent = texte; }
        return el;
    }

    function Construire(jour) {
        bulle.replaceChildren();
        bulle.appendChild(Element("div", "ec-bulle-date", jour.date));
        if (jour.badges.length) {
            var badges = Element("div", "ec-bulle-badges");
            jour.badges.forEach(function (badge) { badges.appendChild(Element("span", "ec-bulle-badge " + badge.type, badge.texte)); });
            bulle.appendChild(badges);
        }
        if (!jour.evenements.length) {
            bulle.appendChild(Element("div", "ec-bulle-vide", "Aucun évènement"));
        }
        jour.evenements.forEach(function (evt) {
            var ligne = Element("div", "ec-bulle-evt");
            var barre = Element("span", "ec-bulle-barre");
            barre.style.background = evt.couleur;
            var corps = Element("div", "ec-bulle-corps");
            var tete = Element("div", "ec-bulle-tete");
            tete.appendChild(Element("span", "ec-bulle-horaire", evt.horaire));
            if (evt.duree) { tete.appendChild(Element("span", "ec-bulle-duree", evt.duree)); }
            corps.appendChild(tete);
            corps.appendChild(Element("div", "ec-bulle-cat", evt.categorie + (evt.titre ? " · " + evt.titre : "")));
            if (evt.affectation) {
                var aff = Element("div", "ec-bulle-aff");
                aff.appendChild(Element("i", "bi bi-geo-alt"));
                aff.appendChild(document.createTextNode(" " + evt.affectation));
                corps.appendChild(aff);
            }
            ligne.appendChild(barre);
            ligne.appendChild(corps);
            bulle.appendChild(ligne);
        });
        if (jour.total) {
            var total = Element("div", "ec-bulle-total");
            total.appendChild(Element("span", "", "Total compté"));
            total.appendChild(Element("strong", "", jour.total));
            bulle.appendChild(total);
        }
    }

    function Positionner(cellule) {
        // A droite de la cellule, à gauche si la place manque ; toujours dans la fenêtre
        var rect = cellule.getBoundingClientRect(), marge = 8;
        var largeur = bulle.offsetWidth, hauteur = bulle.offsetHeight;
        var cote = "droite", x = rect.right + 10;
        if (x + largeur > window.innerWidth - marge) { cote = "gauche"; x = rect.left - largeur - 10; }
        if (x < marge) { cote = "dessous"; x = Math.min(Math.max(marge, rect.left + rect.width / 2 - largeur / 2), window.innerWidth - largeur - marge); }
        var y = cote === "dessous" ? rect.bottom + 10 : rect.top + rect.height / 2 - 28;
        y = Math.min(Math.max(marge, y), window.innerHeight - hauteur - marge);
        bulle.setAttribute("data-cote", cote);
        bulle.style.setProperty("--ec-fleche", cote === "dessous" ? (rect.left + rect.width / 2 - x) + "px" : (rect.top + rect.height / 2 - y) + "px");
        bulle.style.left = (x + window.scrollX) + "px";
        bulle.style.top = (y + window.scrollY) + "px";
    }

    function Afficher(cellule) {
        var jour = details[cellule.getAttribute("data-jour")];
        if (!jour) { return; }
        clearTimeout(minuteur);
        clearTimeout(minuteur_ouverture);
        if (cellule_active) { cellule_active.classList.remove("ec-bulle-actif"); }
        cellule_active = cellule;
        cellule.classList.add("ec-bulle-actif");
        Construire(jour);
        bulle.hidden = false;
        Positionner(cellule);
    }

    function Masquer() {
        clearTimeout(minuteur);
        clearTimeout(minuteur_ouverture);
        if (!bulle.hidden) { fermee_a = Date.now(); }
        bulle.hidden = true;
        if (cellule_active) { cellule_active.classList.remove("ec-bulle-actif"); }
        cellule_active = null;
    }

    function Cellule_de(cible) { return cible && cible.closest ? cible.closest("[data-jour]") : null; }

    // La bulle est déplacée à la racine du document pour ne pas être coupée par la zone défilante
    document.body.appendChild(bulle);

    // Survol : comme une infobulle classique, la bulle n'apparaît qu'après un court arrêt sur un jour.
    // Une fois ouverte (ou tout juste refermée), elle suit la souris d'un jour à l'autre sans nouveau délai.
    var DELAI_OUVERTURE = 450, DELAI_FERMETURE = 120, DELAI_ENCHAINEMENT = 300;
    var minuteur_ouverture = null, fermee_a = 0;

    function Annuler_ouverture() { clearTimeout(minuteur_ouverture); minuteur_ouverture = null; }

    if (!tactile) {
        tableau.addEventListener("mouseover", function (e) {
            var c = Cellule_de(e.target);
            Annuler_ouverture();
            if (!c) { if (!bulle.hidden) { clearTimeout(minuteur); minuteur = setTimeout(Masquer, DELAI_FERMETURE); } return; }
            if (c === cellule_active && !bulle.hidden) { clearTimeout(minuteur); return; }
            if (!bulle.hidden || Date.now() - fermee_a < DELAI_ENCHAINEMENT) { Afficher(c); return; }
            minuteur_ouverture = setTimeout(function () { Afficher(c); }, DELAI_OUVERTURE);
        });
        tableau.addEventListener("mouseleave", function () {
            Annuler_ouverture();
            clearTimeout(minuteur);
            minuteur = setTimeout(Masquer, DELAI_FERMETURE);
        });
    }
    // Au toucher, le focus ouvre la bulle avant le clic : on mémorise si elle était déjà ouverte pour savoir s'il faut la refermer
    var deja_ouverte = false;
    tableau.addEventListener("pointerdown", function (e) { var c = Cellule_de(e.target); deja_ouverte = !!c && c === cellule_active && !bulle.hidden; });
    tableau.addEventListener("click", function (e) {
        var c = Cellule_de(e.target);
        if (!c) { return; }
        if (tactile && deja_ouverte) { Masquer(); } else { Afficher(c); }
        deja_ouverte = false;
    });
    tableau.addEventListener("focusin", function (e) { var c = Cellule_de(e.target); if (c) { Afficher(c); } });
    tableau.addEventListener("focusout", function () { minuteur = setTimeout(Masquer, DELAI_FERMETURE); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !bulle.hidden) { Masquer(); } });
    document.addEventListener("click", function (e) { if (!Cellule_de(e.target)) { Masquer(); } });
    var boite = document.querySelector(".ec-an-box");
    if (boite) { boite.addEventListener("scroll", Masquer, {passive: true}); }
    window.addEventListener("resize", Masquer);
}

// Le script est chargé dans l'en-tête de la page : on attend que le tableau existe
if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", Initialiser_bulle_planning); } else { Initialiser_bulle_planning(); }
