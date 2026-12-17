/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Vue d'ensemble des tarifs d'une activité : recherche, noms de tarifs et impression */

$(function () {
    const simplifie = texte => texte.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

    // Recherche et filtre par catégorie
    function filtrer() {
        const mots = simplifie($("#ta_recherche").val()).split(/\s+/).filter(Boolean), categorie = $("#ta_categorie").val(), actif = mots.length > 0 || categorie !== "";
        let nbre = 0;
        $(".ta-nom").each(function () {
            const titre = simplifie($(this).find("h3").text());
            let visibles = 0;
            $(this).find(".ta-tarif").each(function () {
                const texte = titre + " " + simplifie($(this).find(".ta-recherchable, .ta-montants").text());
                const visible = mots.every(mot => texte.includes(mot)) && (!categorie || this.dataset.categories.includes(" " + categorie + " "));
                this.hidden = !visible;
                visibles += visible ? 1 : 0;
            });
            const anciens = $(this).find(".ta-anciens"), anciens_visibles = anciens.find(".ta-tarif:not([hidden])").length;
            anciens.prop("hidden", actif && !anciens_visibles);
            if (mots.length) {anciens.prop("open", anciens_visibles > 0)}
            $(this).find(".ta-absentes").prop("hidden", actif);
            const vide = !$(this).find(".ta-tarif").length && !categorie && mots.every(mot => titre.includes(mot));
            this.hidden = actif && !visibles && !vide;
            nbre += this.hidden ? 0 : 1;
        });
        $("#ta_aucun").prop("hidden", nbre > 0 || !actif);
    }
    $("#ta_recherche, #ta_categorie").on("input change", filtrer);
    if ($("#ta_recherche").length) {filtrer()}

    // Ajout ou modification d'un nom de tarif
    $("[data-nom-tarif]").on("click", function () {
        $("#nom_tarif_id").val(this.dataset.nomTarif);
        $("#nom_tarif_nom").val(this.dataset.nom || "");
        $("#nom_tarif_renommage").prop("hidden", !this.dataset.nomTarif);
        $("#modal_nom_tarif .modal-title strong").text(this.dataset.nomTarif ? "Renommer un nom de tarif" : "Nouveau nom de tarif");
        $("#modal_nom_tarif").modal("show");
    });
    $("#modal_nom_tarif").on("shown.bs.modal", function () {$("#nom_tarif_nom").trigger("focus")});

    // Impression
    $("#ta_imprimer").on("click", function () {window.print()});
    $("body").addClass("co-impression");
});
