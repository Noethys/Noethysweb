/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Consultation du calendrier d'une activité */

$(function () {

    const D = JSON.parse(document.getElementById("co_donnees").textContent);
    const MOIS = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"];
    const ETATS = {ouvert: "ouvert", presque: "dernières places", complet: "complet", sans_capacite: "capacité manquante"};
    const esc = (texte) => $("<div>").text(texte === null || texte === undefined ? "" : texte).html().replace(/"/g, "&quot;");
    const pad = (n) => String(n).padStart(2, "0");
    const date_fr = (iso) => iso.split("-").reverse().join("/");
    const csrf = $("#co_consultation [name=csrfmiddlewaretoken]").val();
    let numero_requete = 0, minuterie = null, donnees = null, popup = null;

    // Année affichée : "scolaire" (de septembre à août) ou "civile"
    const lire_type = () => {try {return localStorage.getItem("calendrier_activite_type_annee")} catch (e) {return null}};
    const ecrire_type = (valeur) => {try {localStorage.setItem("calendrier_activite_type_annee", valeur)} catch (e) {}};
    let type_annee = lire_type() === "scolaire" ? "scolaire" : "civile";
    let annee_affichee = D.annees_defaut[type_annee];

    function envoyer(url, data) {
        return $.ajax({
            type: "POST", url: url,
            data: Object.assign({idactivite: D.idactivite, groupe: $("#co_groupe").val(), unite: $("#co_unite").val(), csrfmiddlewaretoken: csrf}, data),
        }).fail(function (xhr) {
            toastr.error((xhr.responseJSON && xhr.responseJSON.erreur) || "Le calendrier n'a pas pu être chargé.");
        });
    }

    // ------------------------- Sélecteur d'année -------------------------

    function maj_annee(delai) {
        $("#co_valeur_annee").text(type_annee === "scolaire" ? `${annee_affichee}-${annee_affichee + 1}` : annee_affichee);
        $("#co_type_annee button").each(function () {
            const actif = $(this).data("valeur") === type_annee;
            $(this).toggleClass("active", actif).attr("aria-pressed", actif);
        });
        // Un court délai évite de charger chaque année lors de clics successifs sur les flèches
        clearTimeout(minuterie);
        minuterie = setTimeout(charger, delai || 0);
    }

    $(".co-fleches").on("click", "button", function () {
        annee_affichee += Number(this.dataset.sens);
        maj_annee(250);
    });

    $("#co_type_annee").on("click", "button", function () {
        const type = this.dataset.valeur;
        if (type === type_annee) {return}
        // Reste sur l'année en cours si elle est affichée
        const maintenant = new Date(), civile = maintenant.getFullYear(), scolaire = maintenant.getMonth() >= 8 ? civile : civile - 1;
        if (annee_affichee === (type_annee === "scolaire" ? scolaire : civile)) {annee_affichee = type === "scolaire" ? scolaire : civile}
        type_annee = type;
        ecrire_type(type);
        maj_annee();
    });

    // ------------------------- Calendrier -------------------------

    function charger() {
        const numero = ++numero_requete;
        fermer_popup();
        envoyer(D.url_calendrier, {periode: `${type_annee}-${annee_affichee}`}).done(function (data) {
            if (numero !== numero_requete) {return}
            donnees = data;
            dessiner();
        }).fail(function () {
            if (numero === numero_requete) {$("#co_annee").html("<div class='co-vide'>Calendrier indisponible</div>")}
        });
    }

    function dessiner() {
        const s = donnees.stats;
        const stats = [[s.ouverts, "jours ouverts"], [s.vacances, "dont en vacances"], [s.complets, "avec un groupe complet"], [D.fin_validite, "fin de validité"]];
        $("#co_stats").html(stats.map((x) => `<div><b>${esc(x[0])}</b><span>${x[1]}</span></div>`).join(""));

        // Points à vérifier
        const alertes = donnees.alertes;
        $("#co_alertes").prop("hidden", !alertes.length).html(`<b><i class="fa fa-exclamation-triangle margin-r-5" aria-hidden="true"></i> ${alertes.length} point${alertes.length > 1 ? "s" : ""} à vérifier</b><ul>` + alertes.map(function (alerte) {
            let liens = "";
            if (alerte.dates) {
                liens = alerte.dates.slice(0, 5).map((date) => `<button type="button" data-voir="${date}">${date_fr(date)}</button>`).join("");
                if (alerte.dates.length > 5) {liens += ` et ${alerte.dates.length - 5} autre${alerte.dates.length > 6 ? "s" : ""}`}
            } else {
                liens = ` <a href="${D.url_modifier}?lot=COPIER_SEMAINE&debut=${alerte.debut}&fin=${alerte.fin}">Compléter</a>`;
            }
            return `<li>${esc(alerte.texte)}${liens}</li>`;
        }).join("") + "</ul>");

        // Mois
        const debut = donnees.date_min.split("-").map(Number);
        let html = "";
        for (let i = 0; i < 12; i++) {
            const annee = debut[0] + Math.floor((debut[1] - 1 + i) / 12), mois = (debut[1] - 1 + i) % 12;
            html += `<div><h3>${MOIS[mois]} ${annee}</h3><div class="co-mois">` + ["L", "M", "M", "J", "V", "S", "D"].map((j) => `<b aria-hidden="true">${j}</b>`).join("");
            html += "<span></span>".repeat((new Date(annee, mois, 1).getDay() + 6) % 7);
            for (let jour = 1; jour <= new Date(annee, mois + 1, 0).getDate(); jour++) {
                const iso = `${annee}-${pad(mois + 1)}-${pad(jour)}`, infos = donnees.jours[iso] || {};
                // Le week-end est prioritaire sur les vacances, sauf si la date est ouverte
                const weekend = [0, 6].includes(new Date(annee, mois, jour).getDay());
                const classe = infos.etat || (infos.ferie ? "ferie" : weekend ? "weekend" : infos.vacance ? "vacance" : "");
                const titre = [infos.ferie, infos.vacance ? "Vacances : " + infos.vacance : null, infos.etat ? ETATS[infos.etat] : "fermé"].filter(Boolean).join(", ");
                html += `<button type="button" class="co-jour ${classe ? "co-" + classe : ""} ${infos.vacance ? "co-en-vacances" : ""}" data-date="${iso}" title="${esc(titre)}" aria-label="${jour} ${MOIS[mois]} ${annee}, ${esc(titre)}">${jour}</button>`;
            }
            html += "</div></div>";
        }
        $("#co_annee").html(html);
    }

    // ------------------------- Détail d'une date -------------------------

    function fermer_popup() {
        if (popup) {popup.remove(); popup = null}
        $(".co-jour.actif").removeClass("actif");
    }

    function cellule(c) {
        if (!c) {return "<td>-</td>"}
        if (!c.places && !c.illimite) {return `<td title="Pas de capacité à ce niveau : une autre limite s'applique">${c.prises} / <span class="co-discret">-</span></td>`}
        if (!c.places) {return `<td>${c.prises} / <span class="${c.oubli ? "co-texte-complet" : "co-discret"}" title="Nombre de places non limité">illimité</span></td>`}
        return `<td class="${c.etat === "complet" ? "co-texte-complet" : ""}">${c.prises} / ${c.places}</td>`;
    }

    function ouvrir_popup(date) {
        const case_jour = $(`.co-jour[data-date="${date}"]`);
        if (!case_jour.length) {return}
        fermer_popup();
        case_jour.addClass("actif");
        const cible = popup = $("<div class='co-popup' role='dialog' aria-label='Détail de la date' tabindex='-1'>").html("<i class='fa fa-refresh fa-spin'></i> Chargement...").appendTo("body");
        placer_popup(case_jour);
        envoyer(D.url_detail, {date: date}).done(function (data) {
            if (popup !== cible) {return}
            let html = `<button type="button" class="close" aria-label="Fermer"><span aria-hidden="true">&times;</span></button><h4>${esc(data.label)}</h4>`;
            if (data.infos.length) {html += `<div class="co-discret">${esc(data.infos.join(", "))}</div>`}
            html += "<div class='co-popup-corps'>";
            if (data.lignes.length) {
                html += "<table><tr><th>Groupe</th>" + data.unites_remplissage.map((nom) => `<th>${esc(nom)}</th>`).join("") + "</tr>" + data.lignes.map((ligne) =>
                    `<tr><td>${ligne.total ? "<b>Total</b>" : esc(ligne.nom)}<br><small>${esc(ligne.unites.join(", "))}</small></td>${ligne.capacites.map(cellule).join("")}</tr>`).join("") + "</table>";
            } else {
                html += "<div>Aucune unité ouverte.</div>";
            }
            if (data.evenements.length) {html += `<div class="mt-2"><b>Événements :</b> ${esc(data.evenements.join(", "))}</div>`}
            html += `</div><a class="btn btn-sm btn-success" href="${D.url_modifier}?date=${date}"><i class="fa fa-pencil margin-r-5"></i> Modifier</a> `;
            if (data.lignes.length) {html += `<a class="btn btn-sm btn-default" href="${D.url_modifier}?date=${date}&lot=COPIER_DATE&modele=${date}"><i class="fa fa-copy margin-r-5"></i> Recopier vers...</a>`}
            popup.html(html);
            placer_popup(case_jour);
            popup.trigger("focus");
        }).fail(fermer_popup);
    }

    function placer_popup(case_jour) {
        const position = case_jour.offset(), largeur = popup.outerWidth(), hauteur = popup.outerHeight();
        let gauche = position.left + case_jour.outerWidth() + 8, haut = position.top - 40;
        if (gauche + largeur > $(window).width() - 10) {gauche = position.left - largeur - 8}
        haut = Math.min(haut, $(window).scrollTop() + $(window).height() - hauteur - 10);
        popup.css({left: Math.max(10, gauche), top: Math.max($(window).scrollTop() + 10, haut)});
    }

    // ------------------------- Evénements -------------------------

    $("#co_annee").on("click", "button.co-jour", function () {ouvrir_popup($(this).data("date"))});
    $("#co_alertes").on("click", "[data-voir]", function () {
        const date = $(this).data("voir");
        $(`.co-jour[data-date="${date}"]`)[0].scrollIntoView({block: "center"});
        ouvrir_popup(date);
    });
    $(document).on("click", ".co-popup .close", fermer_popup);
    $(document).on("mousedown", function (e) {
        if (popup && !$(e.target).closest(".co-popup").length) {fermer_popup()}
    });
    $(document).on("keydown", function (e) {
        if (e.key === "Escape" && popup) {
            const actif = $(".co-jour.actif");
            fermer_popup();
            actif.trigger("focus");
        }
    });
    $("#co_groupe, #co_unite").on("change", charger);
    $("#co_imprimer").on("click", function () {window.print()});

    $("body").addClass("co-impression");
    maj_annee();
});
