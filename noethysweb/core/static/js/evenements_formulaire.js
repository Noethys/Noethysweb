/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Formulaire des événements et modification par lot */

$(function () {
    const form = $("#activites_evenements_form, #activites_evenements_form_modifier_plusieurs");

    /* Choix sous la forme de boutons */
    $(".ev-choix select").each(function () {
        const select = $(this), choix = $('<div class="co-segment" role="group"></div>').attr("aria-label", $("#label_" + this.name).text() || this.name);
        select.children().each(function () {$('<button type="button"></button>').attr("data-valeur", this.value).text(this.text).appendTo(choix)});
        const maj = () => {
            choix.children().each(function () {
                const active = this.dataset.valeur === select.val();
                $(this).toggleClass("active", active).attr("aria-pressed", active);
            });
            $('.ev-detail[data-champ="' + select.attr("name") + '"]').each(function () {this.hidden = this.dataset.valeur !== select.val()});
        };
        choix.children().on("click", function () {select.val(this.dataset.valeur).trigger("change")});
        select.attr("hidden", true).after(choix).on("change", maj);
        maj();
    });

    /* Modification par lot : le champ apparaît quand sa case est cochée */
    $(".ev-lot-ligne").each(function () {
        const ligne = $(this), coche = ligne.find("> label input");
        const maj = () => {
            ligne.find(".ev-lot-champ").prop("hidden", !coche.prop("checked"));
            ligne.find(".ev-inchange").prop("hidden", coche.prop("checked"));
        };
        coche.on("change", maj);
        maj();
    });

    /* Dates */
    const mode = $("#id_mode_saisie");
    const maj_dates = () => {
        if (!mode.length) {return}
        $("#div_id_date").toggle(mode.val() === "UNIQUE");
        ["multidates_saisie", "multidates_calendrier", "multidates_planning"].forEach(nom => $("#div_id_" + nom).toggle(mode.val() === nom.toUpperCase()));
    };
    mode.on("change", maj_dates);
    maj_dates();

    /* Durée */
    const maj_duree = () => {
        const [debut, fin] = ["#id_heure_debut", "#id_heure_fin"].map(id => ($(id).val() || "").split(":").map(Number)).map(h => h.length > 1 ? h[0] * 60 + h[1] : null);
        const duree = debut !== null && fin !== null ? fin - debut : null;
        $("#ev_duree").text(duree === null ? "" : duree > 0 ? "soit " + Math.floor(duree / 60) + "h" + String(duree % 60).padStart(2, "0") : "L'heure de fin doit être supérieure à l'heure de début");
    };
    $("#id_heure_debut, #id_heure_fin").on("input change", maj_duree);
    maj_duree();

    /* Tarifs avancés */
    const tarif = $("#id_type_tarification");
    let nbre_evenements = 1;
    const maj_tarif = () => {
        $("#bouton_tarifs").prop("hidden", tarif.val() !== "AVANCE" || nbre_evenements > 1);
        $(".ev-remplacement").prop("hidden", tarif.val() === "AVANCE");
    };
    tarif.on("change", maj_tarif);
    maj_tarif();

    /* Description : nombre de caractères */
    const description = $("#activites_evenements_form #id_description");
    if (description.length) {
        const compteur = $('<small class="form-text text-muted float-right ml-3"></small>').insertAfter(description);
        const maj = () => compteur.text(description.val().length + " / 400");
        description.on("input", maj);
        maj();
    }

    /* Aperçu des événements à créer */
    const apercu = $("#ev_apercu");
    if (!apercu.length) {return}
    let minuterie = null, numero = 0, derniere = "";
    const afficher = data => {
        const total = data.evenements.length, doublons = data.evenements.filter(e => e.doublon).length, nbre = total - doublons;
        nbre_evenements = nbre;
        maj_tarif();
        apercu.prop("hidden", !total || (total === 1 && !doublons)).toggleClass("ev-attention", doublons > 0).empty();
        if (!total) {return}
        const pluriel = (n, texte) => n + " " + texte + (n > 1 ? "s" : "");
        let texte = nbre > 1 ? nbre + " événements seront créés" : nbre ? "1 événement sera créé" : "Aucun événement à créer";
        texte += " (" + pluriel(data.nbre_dates, "date") + " × " + pluriel(data.nbre_groupes, "groupe") + ")";
        if (doublons) {texte += doublons > 1 ? ". " + doublons + " existent déjà et seront ignorés" : ". 1 existe déjà et sera ignoré"}
        $("<p></p>").text(texte + ".").appendTo(apercu);
        const puces = $('<div class="ev-puces"></div>').appendTo(apercu);
        data.evenements.slice(0, 24).forEach(e => $("<span></span>").text(e.label).toggleClass("ev-doublon", e.doublon).attr("title", e.doublon ? "Cet événement existe déjà" : null).appendTo(puces));
        if (total > 24) {$("<span></span>").text("+ " + (total - 24) + " autres").appendTo(puces)}
    };
    const actualiser = () => {
        const donnees = form.serialize();
        if (donnees === derniere) {return}
        derniere = donnees;
        const demande = ++numero;
        $.post(URL_APERCU_EVENEMENTS, donnees).done(data => {if (demande === numero) {afficher(data)}});
    };
    const planifier = () => {clearTimeout(minuterie); minuterie = setTimeout(actualiser, 350)};
    form.on("input change changeDate", planifier);
    planifier();
});
