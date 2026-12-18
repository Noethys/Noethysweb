/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Fonctions communes aux formulaires des unités de consommation et des unités de remplissage */

$(function () {
    /* Nom abrégé proposé à partir du nom */
    const abrege = $("#id_abrege");
    let propose = !abrege.val();
    abrege.on("input", () => {propose = false});
    $("#id_nom").on("input", function () {
        if (!propose) {return}
        const mots = this.value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toUpperCase().split(/[^A-Z0-9]+/).filter(mot => mot && !["DE", "DU", "DES", "LA", "LE", "LES", "ET", "AVEC", "D", "L"].includes(mot));
        abrege.val(mots.length > 1 ? mots.map(mot => mot[0]).join("") : (mots[0] || "").slice(0, 4));
    });

    /* Conditions */
    $(".ta-choix select").each(function () {
        const select = $(this), choix = $('<div class="co-segment" role="group"></div>').attr("aria-labelledby", "label_" + this.name);
        select.children().each(function () {$('<button type="button"></button>').attr("data-valeur", this.value).text(["TOUS", "ILLIMITEE"].includes(this.value) ? "Sans limite" : "Limiter").appendTo(choix)});
        const maj = () => {
            choix.children().each(function () {
                const active = this.dataset.valeur === select.val();
                $(this).toggleClass("active", active).attr("aria-pressed", active);
            });
            select.closest(".ta-condition").find(".ta-detail").toggle(!["TOUS", "ILLIMITEE"].includes(select.val()));
        };
        choix.children().on("click", function () {select.val(this.dataset.valeur).trigger("change")});
        select.attr("hidden", true).after(choix).on("change", maj);
        maj();
    });
});
