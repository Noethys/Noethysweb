/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Périodes de réservation d'une activité : frise de la liste et aides à la saisie du formulaire */

$(function () {

    const D = JSON.parse(document.getElementById("pr_donnees").textContent);
    const MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
    const MOIS_COURTS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
    const ETATS = {
        OUVERTE: ["Ouverte", "fa-check-circle"], AVENIR: ["À venir", "fa-clock-o"], CONSULTATION: ["Consultation seule", "fa-eye"],
        PASSEE: ["Dates passées", "fa-calendar-times-o"], TERMINEE: ["Terminée", "fa-archive"], MASQUEE: ["Masquée", "fa-eye-slash"],
    };
    const esc = (texte) => $("<div>").text(texte === null || texte === undefined ? "" : texte).html().replace(/"/g, "&quot;");
    const pad = (n) => String(n).padStart(2, "0");
    const iso = (date) => `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
    const date_fr = (texte) => texte.split("-").reverse().join("/");
    // Numéro de jour en UTC : insensible aux changements d'heure
    const num_jour = (texte) => {const [a, m, j] = texte.split("-").map(Number); return Date.UTC(a, m - 1, j) / 86400000};
    const aujourdhui = iso(new Date());

    // ------------------------- Frise (liste et formulaire) -------------------------

    // Type d'année : "civile" (par défaut) ou "scolaire" (de septembre à août), mémorisé dans le navigateur
    const lire_type = () => {try {return localStorage.getItem("periodes_reservation_type_annee")} catch (e) {return null}};
    const ecrire_type = (valeur) => {try {localStorage.setItem("periodes_reservation_type_annee", valeur)} catch (e) {}};
    let type_annee = lire_type() === "scolaire" ? "scolaire" : "civile";

    const get_annee = (date) => {const [a, m] = date.split("-").map(Number); return type_annee === "scolaire" && m < 9 ? a - 1 : a};
    const label_annee = (annee) => type_annee === "scolaire" ? `${annee}-${annee + 1}` : String(annee);
    const get_limites = (annee) => type_annee === "scolaire" ? [`${annee}-09-01`, `${annee + 1}-08-31`] : [`${annee}-01-01`, `${annee}-12-31`];

    function get_visibilite(periode, limites) {
        if (periode.affichage === "TOUJOURS") {return limites}
        if (periode.affichage === "PERIODE" && periode.affichage_debut && periode.affichage_fin) {return [periode.affichage_debut, periode.affichage_fin]}
        return null;
    }

    // Périodes à afficher pour une année. Une période toujours affichée n'apparaît que dans les années de ses dates réservables
    function get_periodes_annee(periodes, annee) {
        const limites = get_limites(annee), croise = (debut, fin) => debut <= limites[1] && fin >= limites[0];
        return periodes.filter(function (p) {
            const visibilite = p.affichage === "PERIODE" ? get_visibilite(p, limites) : null;
            return croise(p.debut, p.fin) || (visibilite && croise(visibilite[0], visibilite[1]));
        });
    }

    // Exemple : 13 → 28 févr. (l'année est précisée si les dates débordent de l'année affichée)
    function texte_dates(debut, fin, avec_annee) {
        const [a1, m1, j1] = debut.split("-").map(Number), [a2, m2, j2] = fin.split("-").map(Number);
        const jour = (j) => j === 1 ? "1er" : String(j), texte_fin = `${jour(j2)} ${MOIS_COURTS[m2 - 1]}${avec_annee ? " " + a2 : ""}`;
        if (debut === fin) {return texte_fin}
        return `${jour(j1)}${a1 === a2 && m1 === m2 ? "" : " " + MOIS_COURTS[m1 - 1]}${avec_annee && a1 !== a2 ? " " + a1 : ""} → ${texte_fin}`;
    }

    // largeur : largeur en pixels de la zone des barres, pour placer les dates du côté où elles tiennent
    function get_html_frise(periodes, annee, avec_noms, largeur) {
        const limites = get_limites(annee), debut = num_jour(limites[0]), fin = num_jour(limites[1]) + 1;
        const position = (jour) => (Math.max(debut, Math.min(fin, jour)) - debut) * 100 / (fin - debut);
        const croise = (date_debut, date_fin) => date_debut <= limites[1] && date_fin >= limites[0];
        function bloc(classe, date_debut, date_fin, titre) {
            if (!croise(date_debut, date_fin)) {return ""}
            const gauche = position(num_jour(date_debut)), largeur = position(num_jour(date_fin) + 1) - gauche;
            return `<i class="${classe}" style="left: ${gauche.toFixed(3)}%; width: ${largeur.toFixed(3)}%;"${titre ? ` title="${esc(titre)}"` : ""}></i>`;
        }

        // Fond commun : vacances, mois et date du jour
        let entete = "", fond = D.vacances.map((v) => bloc("pr-vacances", v.debut, v.fin, v.nom)).join("");
        const premier_mois = type_annee === "scolaire" ? 8 : 0;
        for (let i = 0; i < 12; i++) {
            const a = annee + Math.floor((premier_mois + i) / 12), m = (premier_mois + i) % 12;
            const date_debut = `${a}-${pad(m + 1)}-01`, date_fin = `${a}-${pad(m + 1)}-${new Date(a, m + 1, 0).getDate()}`;
            const gauche = position(num_jour(date_debut)), largeur = position(num_jour(date_fin) + 1) - gauche;
            entete += `<b style="left: ${gauche.toFixed(3)}%; width: ${largeur.toFixed(3)}%;" title="${MOIS[m]} ${a}"${aujourdhui >= date_debut && aujourdhui <= date_fin ? ` class="pr-mois-actuel"` : ""}>${MOIS_COURTS[m]}</b>`;
            fond += bloc("pr-mois", date_debut, date_fin);
        }
        const trait = croise(aujourdhui, aujourdhui) ? `<i class="pr-aujourdhui" style="left: ${position(num_jour(aujourdhui)).toFixed(3)}%;" title="Aujourd'hui"></i>` : "";

        let html = `<div class="pr-ligne pr-entete" aria-hidden="true">${avec_noms ? `<span class="pr-ligne-nom"></span>` : ""}<div class="pr-piste">${entete}</div></div>`;
        periodes.forEach(function (p) {
            const visibilite = get_visibilite(p, limites), etat = ETATS[p.etat][0];
            const titre_dates = `Dates réservables : du ${date_fr(p.debut)} au ${date_fr(p.fin)} (${etat.toLowerCase()})`;
            const titre_visible = p.affichage === "TOUJOURS" ? "Toujours visible sur le portail" : visibilite ? `Visible sur le portail du ${date_fr(visibilite[0])} au ${date_fr(visibilite[1])}` : "Non visible sur le portail";
            const code = p.etat.toLowerCase();
            const nom = avec_noms ? `<a class="pr-ligne-nom" href="${esc(p.url)}" title="${esc(p.nom)} (${etat.toLowerCase()})"><i class="pr-pastille pr-barre-${code}" aria-hidden="true"></i>${esc(p.nom)}</a>` : "";

            // Dates écrites à droite de la barre, sinon à gauche, sinon au bord droit de la frise
            let texte = "";
            if (avec_noms) {
                const repere = croise(p.debut, p.fin) ? [p.debut, p.fin] : visibilite, dates = texte_dates(p.debut, p.fin, p.debut < limites[0] || p.fin > limites[1]);
                const gauche = position(num_jour(repere[0])), droite = position(num_jour(repere[1]) + 1), besoin = (dates.length * 6.6 + 12) * 100 / largeur;
                const style = 100 - droite >= besoin ? `left: calc(${droite.toFixed(3)}% + 3px)` : gauche >= besoin ? `right: calc(${(100 - gauche).toFixed(3)}% + 3px)` : "right: 3px";
                texte = `<span class="pr-dates-frise" style="${style};">${dates}</span>`;
            }

            html += `<div class="pr-ligne">${nom}<span class="visually-hidden">${esc(titre_dates)}. ${esc(titre_visible)}.</span><div class="pr-piste" aria-hidden="true">${fond}`
                + (visibilite ? bloc(`pr-visible pr-visible-${code}`, visibilite[0], visibilite[1], titre_visible) : "")
                + bloc(`pr-barre pr-barre-${code}`, p.debut, p.fin, titre_dates) + trait + texte + "</div></div>";
        });
        return html;
    }

    // ------------------------- Liste -------------------------

    if (document.getElementById("pr_frise") && D.periodes.length) {
        let annee = get_annee(aujourdhui);

        // Périodes terminées ou masquées : cachées par défaut, choix mémorisé dans le navigateur
        const CLE_INACTIVES = "periodes_reservation_afficher_inactives";
        const est_inactive = (p) => p.etat === "TERMINEE" || p.etat === "MASQUEE";
        let afficher_inactives = false;
        try {afficher_inactives = localStorage.getItem(CLE_INACTIVES) === "1"} catch (e) {}

        function dessiner() {
            $("#pr_valeur_annee").text(label_annee(annee));
            $("#pr_type_annee button").each(function () {
                const actif = this.dataset.valeur === type_annee;
                $(this).toggleClass("active", actif).attr("aria-pressed", actif);
            });
            // Largeur de la zone des barres : le nom est à gauche, ou au-dessus sur les petits écrans
            const frise = $("#pr_frise"), largeur = frise.width() - (window.matchMedia("(max-width: 767.98px)").matches ? 0 : 225);
            const toutes = get_periodes_annee(D.periodes, annee), nbre = toutes.filter(est_inactive).length;
            const periodes = afficher_inactives ? toutes : toutes.filter((p) => !est_inactive(p));
            frise.html(periodes.length ? get_html_frise(periodes, annee, true, Math.max(1, largeur))
                : `<div class="pr-vide">Aucune période ${nbre ? "ouverte ou à venir" : "de réservation"} sur l'année ${label_annee(annee)}</div>`);

            // Lien pour afficher ou masquer les périodes inactives de l'année
            const texte = nbre > 1 ? `les ${nbre} périodes terminées ou masquées` : `la période ${toutes.some((p) => p.etat === "MASQUEE") ? "masquée" : "terminée"}`;
            $("#pr_inactives").prop("hidden", !nbre).html(`<i class="fa ${afficher_inactives ? "fa-eye-slash" : "fa-eye"} margin-r-5" aria-hidden="true"></i>${afficher_inactives ? "Masquer" : "Afficher"} ${texte}`);
        }

        $("#pr_cadre_frise").prop("hidden", false);
        $("#pr_cadre_frise .co-fleches").on("click", "button", function () {
            annee += Number(this.dataset.sens);
            dessiner();
        });
        $("#pr_type_annee").on("click", "button", function () {
            if (this.dataset.valeur === type_annee) {return}
            // Reste sur l'année en cours si elle est affichée
            const en_cours = annee === get_annee(aujourdhui);
            type_annee = this.dataset.valeur;
            ecrire_type(type_annee);
            if (en_cours) {annee = get_annee(aujourdhui)}
            dessiner();
        });
        $("#pr_inactives").on("click", function () {
            afficher_inactives = !afficher_inactives;
            try {localStorage.setItem(CLE_INACTIVES, afficher_inactives ? "1" : "0")} catch (e) {}
            dessiner();
        });
        let minuterie = null;
        $(window).on("resize", function () {
            clearTimeout(minuterie);
            minuterie = setTimeout(dessiner, 150);
        });
        dessiner();
    }

    // ------------------------- Formulaire -------------------------

    const form = $("#activites_portail_periodes_form");
    if (!form.length) {return}

    // Boutons de choix : pilotent la liste déroulante d'origine, qui reste la valeur envoyée
    const CHOIX = {
        type_date: {TOUTES: "Toutes les dates", VACANCES: "Vacances uniquement", SCOLAIRES: "Hors vacances uniquement"},
        affichage: {TOUJOURS: "Toujours", PERIODE: "Entre deux dates", JAMAIS: "Jamais"},
        mode_consultation_choix: {NON: "Non", OUI: "Oui", DATE: "À partir d'une date"},
        types_categories: {TOUTES: "Tous", AUCUNE: "Sans catégorie", SELECTION: "Sélection"},
        types_villes: {TOUTES: "Toutes", SELECTION: "Seulement", SELECTION_INVERSE: "Toutes sauf"},
    };
    $.each(CHOIX, function (champ, labels) {
        const select = $(`#id_${champ}`), label = $(`label[for=id_${champ}]`);
        if (!select.length) {return}
        const groupe = $(`<div class="co-app pr-choix"><div class="co-segment" role="group"></div></div>`), segment = groupe.children();
        label.attr("id", `label_${champ}`).removeAttr("for");
        segment.attr("aria-labelledby", `label_${champ}`);
        $.each(labels, function (valeur, texte) {
            const option = select.find("option").filter((i, o) => o.value === valeur);
            if (option.length) {$("<button type='button'>").attr({"data-valeur": valeur, title: option.text()}).text(texte).appendTo(segment)}
        });
        const maj = () => segment.children().each(function () {
            const actif = this.dataset.valeur === select.val();
            $(this).toggleClass("active", actif).attr("aria-pressed", actif);
        });
        segment.on("click", "button", function () {select.val(this.dataset.valeur).trigger("change")});
        select.on("change", maj).prop("hidden", true).hide().before(groupe);
        maj();
    });

    // Dates réservables : le widget remplit un champ vide avec la date du jour, ce qui créerait une période d'un jour par erreur.
    // Le champ reste donc vide tant qu'aucune date n'a été choisie.
    const champ_periode = $("#id_periode"), calendrier = champ_periode.data("daterangepicker");
    const ecrire_periode = (debut, fin) => champ_periode.val(`${debut} - ${fin}`).trigger("change");
    if (calendrier) {
        if (!champ_periode.prop("defaultValue")) {champ_periode.val("")}
        calendrier.autoUpdateInput = false;
        const valider = () => ecrire_periode(calendrier.startDate.format("DD/MM/YYYY"), calendrier.endDate.format("DD/MM/YYYY"));
        champ_periode.on("apply.daterangepicker", valider).on("hide.daterangepicker", function () {
            const modifiee = !calendrier.startDate.isSame(calendrier.oldStartDate) || !calendrier.endDate.isSame(calendrier.oldEndDate);
            if (modifiee) {valider()}
        });
    }

    // Préremplissage des dates avec les vacances en cours et à venir
    const vacances = D.vacances.filter((v) => v.fin >= aujourdhui).slice(0, 5);
    if (vacances.length) {
        const raccourcis = $(`<div class="pr-raccourcis">Préremplir : </div>`);
        vacances.forEach((v) => $("<button type='button'>").text(v.nom).attr("title", `Du ${date_fr(v.debut)} au ${date_fr(v.fin)}`).data("vacance", v).appendTo(raccourcis));
        $("#div_id_periode .col-md-10").append(raccourcis);
        raccourcis.on("click", "button", function () {
            const vacance = $(this).data("vacance"), nom = $("#id_nom"), ancien_nom = nom.val().trim();
            if (calendrier) {
                calendrier.setStartDate(date_fr(vacance.debut));
                calendrier.setEndDate(date_fr(vacance.fin));
            }
            ecrire_periode(date_fr(vacance.debut), date_fr(vacance.fin));
            $("#id_type_date").val("VACANCES").trigger("change");
            // Ne remplace jamais un nom saisi par l'utilisateur
            if (!ancien_nom || D.vacances.some((v) => v.nom === ancien_nom)) {nom.val(vacance.nom)}
            maj_resume();
        });
    }

    // Ouverture et fermeture sur le portail : raccourcis calculés d'après les dates réservables
    const get_periode = () => champ_periode.val().split("-").concat("").slice(0, 2).map(convertir_date);
    const DELAIS = {
        affichage_date_debut: [["Maintenant", () => moment()], ["1 mois avant", (debut) => moment(debut).subtract(1, "month")], ["15 jours avant", (debut) => moment(debut).subtract(15, "days")]],
        affichage_date_fin: [["1 semaine avant", (debut) => moment(debut).subtract(7, "days")], ["La veille", (debut) => moment(debut).subtract(1, "day")], ["Dernière date", (debut, fin) => moment(fin)]],
    };
    $.each(DELAIS, function (champ, delais) {
        const zone = $(`<div class="pr-delais" data-champ="${champ}"></div>`), date = $(`#id_${champ}`), heure = $(`#id_${champ}_heure`);
        delais.forEach(([label], index) => $("<button type='button'>").attr("data-index", index).text(label).appendTo(zone));
        $(`#position_${champ}`).before(zone);
        let heure_remplacee = null;
        heure.on("input", () => heure_remplacee = null);
        zone.on("click", "button", function () {
            const maintenant = this.textContent === "Maintenant", [debut, fin] = get_periode(), valeur = delais[this.dataset.index][1](debut, fin);
            // "Maintenant" change aussi l'heure : l'heure précédente est rétablie si un autre raccourci est choisi ensuite
            if (maintenant) {
                if (heure_remplacee === null) {heure_remplacee = heure.val()}
                heure.val(valeur.format("HH:mm"));
            } else if (heure_remplacee !== null) {
                heure.val(heure_remplacee);
                heure_remplacee = null;
            }
            if (!dh_normaliser_heure(heure.val())) {heure.val(heure.data("defaut"))}
            date.val(valeur.format("DD/MM/YYYY"));
            if (date.data("datepicker")) {date.datepicker("update")}
            date.trigger("change");
        });
    });

    function maj_delais() {
        const [debut, fin] = get_periode(), complet = debut && fin && debut <= fin;
        const ouverture = lire_date("affichage_date_debut"), fermeture = lire_date("affichage_date_fin");
        $(".pr-delais button").each(function () {
            const champ = this.parentNode.dataset.champ, delai = DELAIS[champ][this.dataset.index], date = lire_date(champ);
            const maintenant = delai[0] === "Maintenant";
            this.disabled = !maintenant && !complet;
            this.title = this.disabled ? "Sélectionnez d'abord les dates réservables" : "";
            const actif = Boolean(!maintenant && complet && date && delai[1](debut, fin).isSame(date, "day"));
            $(this).toggleClass("active", actif).attr("aria-pressed", maintenant ? null : actif);
        });

        // Position de chaque date par rapport aux dates réservables
        ["affichage_date_debut", "affichage_date_fin", "mode_consultation_date"].forEach(function (champ) {
            const date = lire_date(champ), zone = $(`#position_${champ}`);
            const inverse = champ === "affichage_date_fin" && ouverture && fermeture && fermeture < ouverture;
            let texte = "";
            if (inverse) {texte = "La fermeture doit être postérieure à l'ouverture"}
            else if (date) {
                texte = date.toLocaleDateString("fr-FR", {weekday: "long"});
                texte = texte.charAt(0).toUpperCase() + texte.slice(1);
                if (complet) {
                    const jours = num_jour(iso(debut)) - num_jour(iso(date)), s = (n) => n > 1 ? "s" : "";
                    const apres = num_jour(iso(date)) - num_jour(iso(fin));
                    if (jours > 0) {texte += `, ${jours} jour${s(jours)} avant la première date réservable`}
                    else if (jours === 0) {texte += ", jour de la première date réservable"}
                    else if (apres < 0) {texte += ", pendant les dates réservables"}
                    else if (apres === 0) {texte += ", jour de la dernière date réservable"}
                    else {texte += `, ${apres} jour${s(apres)} après la dernière date réservable`}
                }
            }
            zone.text(texte).toggleClass("text-danger", Boolean(inverse));
        });
    }

    // Résumé
    const lire_date = (champ) => convertir_date(`${$(`#id_${champ}`).val()} ${dh_normaliser_heure($(`#id_${champ}_heure`).val()) || "-"}`);
    function convertir_date(texte) {
        const r = /^(\d{2})\/(\d{2})\/(\d{4})(?: (\d{2}):(\d{2}))?$/.exec((texte || "").trim());
        if (!r) {return null}
        const date = new Date(r[3], r[2] - 1, r[1], r[4] || 0, r[5] || 0);
        return date.getDate() === Number(r[1]) && date.getMonth() === Number(r[2]) - 1 ? date : null;
    }
    const texte_date = (date) => `${date.getDate() === 1 ? "1er" : date.getDate()} ${MOIS[date.getMonth()]} ${date.getFullYear()}`;
    const texte_horodatage = (date) => `${texte_date(date)} à ${date.getHours()}h${pad(date.getMinutes())}`;
    const gras = (texte) => `<b>${esc(texte)}</b>`;
    const selection = (champ) => $(`#id_${champ} option:selected`).map(function () {return $(this).text()}).get().join(", ");

    function maj_resume() {
        const [debut, fin] = get_periode(), resume = $("#pr_resume");
        if (!debut || !fin) {
            resume.prop("hidden", false).html("<h3>En résumé</h3><p>Saisissez les dates réservables pour afficher le résumé de la période.</p>");
            return;
        }
        if (debut > fin) {
            resume.prop("hidden", false).html("<h3>En résumé</h3><p>La date de fin doit être postérieure à la date de début.</p>");
            return;
        }
        const affichage = $("#id_affichage").val(), vis_debut = lire_date("affichage_date_debut"), vis_fin = lire_date("affichage_date_fin");
        const consultation = $("#id_mode_consultation_choix").val(), consultation_date = lire_date("mode_consultation_date");
        const maintenant = new Date(), incomplet = affichage === "PERIODE" && (!vis_debut || !vis_fin || vis_debut > vis_fin);

        // Etat : mêmes règles que PortailPeriode.Get_etat()
        let etat = "OUVERTE";
        if (affichage === "JAMAIS" || incomplet) {etat = "MASQUEE"}
        else if (affichage === "PERIODE" && maintenant < vis_debut) {etat = "AVENIR"}
        else if (affichage === "PERIODE" && maintenant > vis_fin) {etat = "TERMINEE"}
        else if (iso(fin) < aujourdhui) {etat = "PASSEE"}
        else if (consultation === "OUI" || (consultation === "DATE" && consultation_date && maintenant > consultation_date)) {etat = "CONSULTATION"}

        // Familles et dates
        const types_categories = $("#id_types_categories").val(), types_villes = $("#id_types_villes").val(), categories = selection("categories");
        const villes = $("#id_villes").val().split(",").map((ville) => ville.trim()).filter(Boolean).join(", ");
        let familles = "Les familles";
        if (types_categories === "AUCUNE") {familles += " sans catégorie de compte internet"}
        if (types_categories === "SELECTION" && categories) {familles += ` de catégorie ${gras(categories)}`}
        if (types_villes !== "TOUTES" && villes) {familles += ` ${types_villes === "SELECTION" ? "résidant" : "ne résidant pas"} à ${gras(villes)}`}
        const type_date = {VACANCES: "les dates de vacances", SCOLAIRES: "les dates hors vacances"}[$("#id_type_date").val()] || "les dates ouvertes";
        const unites = selection("unites");
        let html = `<h3>En résumé${incomplet ? "" : ` <span class="pr-etat pr-etat-${etat.toLowerCase()}"><i class="fa ${ETATS[etat][1]}" aria-hidden="true"></i> ${ETATS[etat][0]}</span>`}</h3>`;
        html += `<p>${familles} peuvent ${consultation === "OUI" ? "consulter" : "réserver"} ${type_date} ${gras(iso(debut) === iso(fin) ? "du " + texte_date(debut) : `du ${texte_date(debut)} au ${texte_date(fin)}`)}${unites ? ` pour les unités ${gras(unites)}` : ""}.</p>`;

        // Visibilité
        if (affichage === "JAMAIS") {html += "<p>La période n'est pas affichée sur le portail.</p>"}
        else if (incomplet) {html += "<p>Les dates d'affichage sur le portail sont à compléter.</p>"}
        else {
            html += `<p>La période est affichée sur le portail ${affichage === "TOUJOURS" ? gras("en permanence") : gras(`du ${texte_horodatage(vis_debut)} au ${texte_horodatage(vis_fin)}`)}.`;
            if (consultation === "DATE" && consultation_date) {html += ` Les réservations ne sont plus modifiables à partir du ${gras(texte_horodatage(consultation_date))}.`}
            html += "</p>";
        }

        // Frise de l'année des dates réservables
        const annee = get_annee(iso(debut));
        html += `<div class="pr-frise"><p>Année ${type_annee} ${label_annee(annee)}</p>` + get_html_frise([{
            debut: iso(debut), fin: iso(fin), etat: etat, affichage: incomplet ? "JAMAIS" : affichage,
            affichage_debut: vis_debut && iso(vis_debut), affichage_fin: vis_fin && iso(vis_fin),
        }], annee, false) + `<div class="pr-legende" aria-hidden="true"><span><i class="pr-visible-${etat.toLowerCase()}"></i>Ouvert aux réservations</span><span><i class="pr-barre-${etat.toLowerCase()}"></i>Dates réservables</span><span><i class="pr-vacances"></i>Vacances</span></div></div>`;
        resume.prop("hidden", false).html(html);
    }

    $("#div_id_mode_consultation_date .dh-champs").after(`<div class="pr-position" id="position_mode_consultation_date" aria-live="polite"></div>`);
    form.on("change input changeDate", function () {
        maj_delais();
        maj_resume();
    });
    maj_delais();
    maj_resume();
});
