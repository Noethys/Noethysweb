/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Importation des périodes de vacances : lecture du calendrier, choix de la zone et des périodes */

$(function () {
    const form = $("#vi_form"), bouton = $("#vi_importer"), periodes = $("#vi_periodes"), attente = $("#vi_attente");
    const pluriel = (nbre, texte) => nbre + " " + texte + (nbre > 1 ? "s" : "");

    function actualiser() {
        const zone = form.find("input[name=zone]:checked").val();
        // Seules les périodes de la zone choisie sont affichées et envoyées
        periodes.find(".vi-zone").each(function () {$(this).prop({hidden: this.dataset.zone !== zone, disabled: this.dataset.zone !== zone})});
        const cases = periodes.find(".vi-zone[data-zone=" + zone + "] input[name=items]:checked");
        const ajouts = cases.filter("[data-etat=nouvelle]").length, corrections = cases.filter("[data-etat=corriger]").length;
        let texte = "Importer";
        if (ajouts) {texte += " " + pluriel(ajouts, "période") + (corrections ? " et en corriger " + corrections : "")} else if (corrections) {texte = "Corriger " + pluriel(corrections, "période")}
        bouton.prop("disabled", !cases.length).find("span").text(texte);
        periodes.find(".vi-annee").each(function () {
            const toutes = $(this).find("input[name=items]"), nbre = toutes.filter(":checked").length;
            $(this).find(".vi-tout").prop({checked: nbre > 0 && nbre === toutes.length, indeterminate: nbre > 0 && nbre < toutes.length});
        });
    }

    function charger() {
        attente.prop("hidden", false);
        bouton.prop("disabled", true);
        periodes.empty();
        $.ajax({url: window.location.pathname, data: {periodes: 1}, dataType: "html"})
            .done(html => periodes.html(html))
            .fail(() => periodes.html('<div class="co-alertes"><i class="fa fa-exclamation-triangle margin-r-5" aria-hidden="true"></i> Les périodes n\'ont pas pu être affichées. <button type="button" class="vi-reessayer">Réessayer</button></div>'))
            .always(() => {attente.prop("hidden", true); actualiser()});
    }

    form.on("change", "input[name=zone], input[name=items]", actualiser);
    form.on("change", ".vi-tout", function () {
        $(this).closest(".vi-annee").find("input[name=items]").prop("checked", this.checked);
        actualiser();
    });
    form.on("click", ".vi-reessayer", charger);
    form.on("submit", () => {bouton.prop("disabled", true)});
    charger();
});
