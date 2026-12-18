/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Formulaire des unités de remplissage. Complète unites_formulaire.js */

$(function () {
    const form = $("#activites_unites_remplissage_form"), unites = form.find(".ur-unites input"), bilan = $("#ur_bilan");
    const liste = (noms, liaison) => noms.length > 1 ? noms.slice(0, -1).join(", ") + " " + liaison + " " + noms[noms.length - 1] : noms[0] || "";

    /* Bilan des places occupées et double comptage possible */
    function maj_bilan() {
        const cochees = unites.filter(":checked").toArray(), textes = [], conflits = [];
        const noms = types => cochees.filter(unite => types.includes(unite.dataset.type)).map(unite => "«\u00a0" + unite.dataset.nom + "\u00a0»");
        cochees.forEach((unite, i) => cochees.slice(i + 1).forEach(autre => {
            if (!unite.dataset.incompatibles.split(" ").includes(autre.value)) {conflits.push("«\u00a0" + unite.dataset.nom + "\u00a0» et «\u00a0" + autre.dataset.nom + "\u00a0»")}
        }));
        const simples = noms(["Unitaire", "Horaire"]), multiples = noms(["Multihoraires", "Evenement"]), quantites = noms(["Quantite"]);
        if (!cochees.length) {textes.push("Cochez au moins une unité de consommation.")}
        if (simples.length) {textes.push((conflits.length ? "Chaque consommation de " : "Un individu prévu en ") + liste(simples, "ou") + " occupe 1 place.")}
        if (multiples.length) {textes.push("Chaque consommation de " + liste(multiples, "ou") + " occupe 1 place.")}
        if (quantites.length) {textes.push("Pour " + liste(quantites, "et") + ", le nombre de places occupées est la quantité saisie.")}
        if (conflits.length) {
            textes.push("Double comptage possible : " + conflits.slice(0, 3).join(", ") + (conflits.length > 3 ? "..." : "") + " peuvent être saisis le même jour. " +
                "Un individu réservé sur les deux occupe alors 2 places. Si ce n'est pas voulu, décochez une unité ou rendez-les incompatibles.");
        }
        bilan.toggleClass("ur-attention", !cochees.length || conflits.length > 0).empty();
        textes.forEach(texte => $("<p></p>").text(texte).appendTo(bilan));
    }
    unites.on("change", maj_bilan);
    if (unites.length) {maj_bilan()}

    /* Exemple de couleurs selon le seuil d'alerte */
    const seuil = $("#id_seuil_alerte");
    function maj_seuil() {
        const valeur = Math.max(0, parseInt(seuil.val(), 10) || 0);
        $("#ur_disponible").text(valeur ? (valeur + 1) + " places ou plus : disponible" : "1 place ou plus : disponible");
        $("#ur_dernieres").attr("hidden", !valeur).text(valeur > 1 ? "De 1 à " + valeur + " places : dernières places" : "1 place : dernière place");
    }
    seuil.on("input", maj_seuil);
    maj_seuil();

    /* Aides des conditions */
    form.find(".ur-aide").each(function () {
        const aide = $(this), select = $("#id_" + this.dataset.condition);
        const maj = () => aide.toggle(!["TOUS", "ILLIMITEE"].includes(select.val()));
        select.on("change", maj);
        maj();
    });
});
