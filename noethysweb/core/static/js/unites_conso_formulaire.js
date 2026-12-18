/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Formulaire des unités de consommation */

$(function () {
    const form = $("#activites_unites_conso_form"), types = form.find("input[name=type]");
    const type_initial = types.filter(":checked").val();
    const rempli = selecteur => form.find(selecteur).toArray().some(champ => champ.type === "checkbox" ? champ.checked : champ.value);

    /* Champs utiles selon le type. Un réglage déjà renseigné reste toujours visible */
    const bornes = rempli(".uc-bornes input"), fixe = rempli(".uc-fixe input"), horaires = rempli("#uc_horaires input");
    function maj_type() {
        const type = types.filter(":checked").val();
        $("#uc_horaires").toggle(type !== "Evenement" || horaires)
            .toggleClass("uc-sans-bornes", !["Horaire", "Multihoraires"].includes(type) && !bornes)
            .toggleClass("uc-sans-fixe", type !== "Horaire" && !fixe);
        $("#div_id_imposer_saisie_valeur").toggle(["Horaire", "Quantite"].includes(type) && $("#id_visible_portail").prop("checked"))
            .find("label").contents().filter((i, noeud) => noeud.nodeType === 3 && noeud.textContent.trim()).last()
            .replaceWith(type === "Quantite" ? " La famille doit saisir la quantité" : " La famille doit saisir les horaires");
        $("#uc_alerte_type").attr("hidden", type === type_initial);
    }
    types.on("change", maj_type);
    $("#id_visible_portail").on("change", maj_type);
    maj_type();

    /* Nom abrégé proposé à partir du nom */
    const abrege = $("#id_abrege");
    let propose = !abrege.val();
    abrege.on("input", () => {propose = false});
    $("#id_nom").on("input", function () {
        if (!propose) {return}
        const mots = this.value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toUpperCase().split(/[^A-Z0-9]+/).filter(mot => mot && !["DE", "DU", "DES", "LA", "LE", "LES", "ET", "AVEC", "D", "L"].includes(mot));
        abrege.val(mots.length > 1 ? mots.map(mot => mot[0]).join("") : (mots[0] || "").slice(0, 4));
    });

    /* Places */
    const places = form.find("input[name=unites_remplissage]");
    const maj_places = () => $("#uc_sans_places").attr("hidden", places.is(":checked"));
    places.on("change", maj_places);
    maj_places();

    /* Relations : une unité incompatible ne peut pas être nécessaire ou ajoutée automatiquement */
    function maj_relations() {
        const conflits = [];
        form.find(".uc-relations tbody tr").each(function () {
            const coche = champ => $(this).find("[name=" + champ + "]").prop("checked");
            const conflit = coche("incompatibilites") && (coche("dependances") || coche("solidaires"));
            $(this).toggleClass("uc-conflit", conflit);
            if (conflit) {conflits.push(this.dataset.unite)}
        });
        $("#uc_contradiction").attr("hidden", !conflits.length).text("Réglage contradictoire pour : " + conflits.join(", ") + ". Une unité incompatible ne peut pas être aussi nécessaire ou ajoutée avec.");
    }
    form.find(".uc-relations input").on("change", maj_relations);
    maj_relations();

    /* Conditions */
    form.find(".ta-choix select").each(function () {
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

    const maj_dates = () => $("#uc_aide_dates").toggle($("#id_validite_type").val() === "LIMITEE");
    $("#id_validite_type").on("change", maj_dates);
    maj_dates();

    /* Restaurateur */
    const maj_repas = () => $("#div_id_restaurateur").toggle($("#id_repas").prop("checked"));
    $("#id_repas").on("change", maj_repas);
    maj_repas();
});
