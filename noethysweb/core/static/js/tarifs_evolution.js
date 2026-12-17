/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Evolution des tarifs d'une activité : calcul des nouveaux montants, contrôles et envoi.
    Les montants sont calculés en millièmes d'euro (nombres entiers) pour éviter les erreurs d'arrondi. */

$(function () {
    const form = $("#ta_evolution"), bouton = $("#ta_creer"), initiale = JSON.parse($("#ta_saisie_initiale").text());
    if (!$("#ta_valeur").length) {return}

    // Nombre saisi avec une virgule ou un point (null si vide ou incorrect)
    function nombre(texte) {
        const propre = String(texte).replace(/\s/g, "").replace(",", ".");
        return /^-?\d*\.?\d+$|^-?\d+\.$/.test(propre) ? Number(propre) : null;
    }
    const milliemes = texte => {const valeur = nombre(texte); return valeur === null ? null : Math.round(valeur * 1000)};
    const formate = valeur => (valeur / 1000).toFixed(valeur % 10 ? 3 : 2).replace(".", ",");
    const get_date = () => {const date = moment($("#id_date").val(), "DD/MM/YYYY", true); return date.isValid() ? date.format("YYYY-MM-DD") : null};

    /* ---------------- Calcul ---------------- */

    function calculer_montant(ancien) {
        const valeur = nombre($("#ta_valeur").val());
        if (valeur === null || valeur === 0 || ancien === 0) {return ancien}
        // Arrondi au millième pour les montants qui comportent déjà des millièmes (tarif à la minute par exemple)
        const pas = ancien % 10 ? 1 : Math.round(Number($("#ta_arrondi").val()) * 1000);
        const brut = $("#ta_mode").val() === "POURCENTAGE" ? ancien * (100 + valeur) / 100 : ancien + valeur * 1000;
        return Math.max(0, Math.round(Number((brut / pas).toFixed(6))) * pas);
    }
    function maj_ecart(ligne) {
        const nouveau = milliemes(ligne.find("input").val()), ancien = milliemes(ligne.data("valeur")), ecart = nouveau - ancien, valide = nouveau !== null && nouveau >= 0;
        ligne.find("input").toggleClass("is-invalid", !valide);
        ligne.find(".ta-ecart").text(!valide ? "" : (ecart === 0 ? "=" : (ecart > 0 ? "+" : "−") + formate(Math.abs(ecart)) + " €"));
    }
    function calculer() {
        $("#ta_unite").text($("#ta_mode").val() === "POURCENTAGE" ? "%" : "€");
        $("#ta_valeur").toggleClass("is-invalid", nombre($("#ta_valeur").val()) === null);
        form.find("tr[data-cle]").each(function () {
            $(this).find("input").val(formate(calculer_montant(milliemes(this.dataset.valeur))));
            maj_ecart($(this));
        });
        maj_selection();
    }

    /* ---------------- Sélection ---------------- */

    const case_tarif = tbody => $(tbody).find(".ta-titre input");
    function maj_selection() {
        const date = get_date();
        $("#id_date").toggleClass("is-invalid", !date);
        let nbre = 0, disponibles = 0, invalides = 0, changements = 0;
        form.find("tbody[data-tarif]").each(function () {
            const indisponible = date !== null && this.dataset.debut >= date, coche = !indisponible && case_tarif(this).prop("checked");
            case_tarif(this).prop("disabled", indisponible);
            $(this).find(".ta-indisponible").prop("hidden", !indisponible);
            $(this).find("tr[data-cle]").prop("hidden", !coche);
            disponibles += indisponible ? 0 : 1;
            nbre += coche ? 1 : 0;
            const lignes = $(this).find("tr[data-cle]");
            invalides += coche ? lignes.find(".is-invalid").length : 0;
            // Les tarifs sans montant (taux d'effort, formule) sont repris à l'identique : ils comptent comme un changement
            changements += coche ? (lignes.length ? lignes.filter(function () {return milliemes($(this).find("input").val()) !== milliemes(this.dataset.valeur)}).length : 1) : 0;
        });
        $("#ta_tout").prop({checked: nbre > 0 && nbre === disponibles, indeterminate: nbre > 0 && nbre < disponibles});
        bouton.prop("disabled", !nbre || !date || invalides > 0 || !changements).attr("title", nbre && !changements ? "Indiquez une évolution ou modifiez au moins un montant" : "").find("span").text(nbre > 1 ? "Créer " + nbre + " nouveaux tarifs" : (nbre ? "Créer 1 nouveau tarif" : "Créer les nouveaux tarifs"));
    }

    $("#ta_valeur, #ta_mode, #ta_arrondi").on("input change", calculer);
    $("#id_date").on("input change changeDate", maj_selection);
    $("#ta_tout").on("change", function () {
        const coche = this.checked;
        form.find("tbody[data-tarif]").each(function () {if (!case_tarif(this).prop("disabled")) {case_tarif(this).prop("checked", coche)}});
        maj_selection();
    });
    form.on("change", ".ta-titre input", maj_selection);
    form.on("input", "tr[data-cle] input", function () {maj_ecart($(this).closest("tr")); maj_selection()});
    // La touche Entrée ne valide pas la page depuis un champ de saisie
    form.on("keydown", "input[type=text]", function (event) {if (event.key === "Enter") {event.preventDefault()}});

    /* ---------------- Envoi ---------------- */

    form.on("submit", function () {
        const tarifs = {};
        form.find("tbody[data-tarif]").each(function () {
            if (case_tarif(this).prop("checked") && !case_tarif(this).prop("disabled")) {
                tarifs[this.dataset.tarif] = Object.fromEntries($(this).find("tr[data-cle]").get().map(ligne => [ligne.dataset.cle, $(ligne).find("input").val()]));
            }
        });
        $("#ta_saisie").val(JSON.stringify({mode: $("#ta_mode").val(), valeur: $("#ta_valeur").val(), arrondi: $("#ta_arrondi").val(), tarifs: tarifs}));
        bouton.prop("disabled", true);
    });
    // Retour avec le bouton Précédent du navigateur
    $(window).on("pageshow", maj_selection);

    /* ---------------- Initialisation ---------------- */

    if (initiale) {
        // Réaffichage de la saisie après une erreur
        $("#ta_mode").val(initiale.mode || "POURCENTAGE");
        $("#ta_valeur").val(initiale.valeur || "0");
        $("#ta_arrondi").val(initiale.arrondi || "0.05");
        calculer();
        form.find("tbody[data-tarif]").each(function () {
            const montants = (initiale.tarifs || {})[this.dataset.tarif];
            case_tarif(this).prop("checked", montants !== undefined);
            $(this).find("tr[data-cle]").each(function () {
                if (montants && montants[this.dataset.cle] !== undefined) {
                    $(this).find("input").val(montants[this.dataset.cle]);
                    maj_ecart($(this));
                }
            });
        });
        maj_selection();
    } else {
        calculer();
    }
});
