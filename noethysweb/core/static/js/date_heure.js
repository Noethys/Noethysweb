/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Widget date et heure (DateHeureWidget) : saisie de l'heure au clavier ou dans une grille */

// Convertit une saisie (8, 8h, 8h15, 8:15, 815...) au format HH:MM, ou renvoie null si elle est invalide.
// Mêmes règles que DateHeureWidget.Convertir_heure()
function dh_normaliser_heure(texte) {
    const r = /^([0-9]{1,2}?)\s*[:hH]?\s*([0-9]{2})?(?::[0-9]{2})?$/.exec((texte || "").trim());
    if (!r || Number(r[1]) > 23 || Number(r[2] || 0) > 59) {return null}
    return `${r[1].padStart(2, "0")}:${r[2] || "00"}`;
}

$(function () {

    const MINUTES = ["00", "15", "30", "45", "59"];
    const pad = (n) => String(n).padStart(2, "0");

    $(".dh-heure input").each(function () {
        const input = $(this), zone = input.closest(".dh-heure");
        let grille = null;

        // Le fichier peut être inclus plusieurs fois dans une même page
        if (input.data("dh_actif")) {return}
        input.data("dh_actif", true);

        function maj() {
            if (!grille) {return}
            const [heure, minutes] = (dh_normaliser_heure(input.val()) || ":").split(":");
            grille.find("button").each(function () {
                $(this).toggleClass("active", this.dataset.heure ? this.dataset.heure === heure : this.dataset.minutes === minutes);
            });
        }

        function fermer() {
            if (grille) {grille.remove()}
            grille = null;
        }

        function ouvrir() {
            if (grille) {return}
            // Les boutons sont réservés à la souris et au tactile : au clavier, l'heure se saisit directement dans le champ
            let html = "<p>Heure</p><div>";
            for (let h = 0; h < 24; h++) {html += `<button type="button" tabindex="-1" data-heure="${pad(h)}">${h}h</button>`}
            html += "</div><p>Minutes</p><div>" + MINUTES.map((m) => `<button type="button" tabindex="-1" data-minutes="${m}">${m}</button>`).join("") + "</div>";
            grille = $(`<div class="dh-grille" aria-hidden="true">${html}</div>`).appendTo(zone);
            // Décalage vers la droite si la grille dépasse du bord gauche de l'écran ou du contenu de la page
            const conteneur = zone.closest(".card")[0] || document.body, depassement = Math.max(5, conteneur.getBoundingClientRect().left) - grille[0].getBoundingClientRect().left;
            if (depassement > 0) {grille.css("right", `${-depassement}px`)}
            // Le champ garde le focus pendant les clics dans la grille
            grille.on("mousedown", (e) => e.preventDefault()).on("click", "button", function () {
                const actuelle = (dh_normaliser_heure(input.val()) || "00:00").split(":");
                input.val(this.dataset.heure ? `${this.dataset.heure}:00` : `${actuelle[0]}:${this.dataset.minutes}`).trigger("input").trigger("change");
                if (this.dataset.minutes) {fermer()}
            });
            maj();
        }

        input.on("focus click", ouvrir).on("input", maj).on("blur", function () {
            const heure = dh_normaliser_heure(input.val());
            if (heure && heure !== input.val()) {input.val(heure).trigger("change")}
            fermer();
        }).on("keydown", function (e) {
            if (e.key === "Escape") {fermer()}
        });
    });
});
