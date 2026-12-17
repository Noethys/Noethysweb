/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Modification du calendrier d'une activité : ouvertures, capacités et saisie par lot */

$(function () {

    const D = JSON.parse(document.getElementById("co_donnees").textContent);
    const JOURS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."];
    const MOIS = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"];
    const NBRE_GROUPES_COMPACTE = 4;
    const csrf = $("#form_calendrier_ouvertures [name=csrfmiddlewaretoken]").val();

    const esc = (texte) => $("<div>").text(texte === null || texte === undefined ? "" : texte).html().replace(/"/g, "&quot;");
    const pad = (n) => String(n).padStart(2, "0");
    const iso = (date) => `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
    const en_date = (texte) => {const [a, m, j] = texte.split("-").map(Number); return new Date(a, m - 1, j)};
    const date_fr = (texte) => texte.split("-").reverse().join("/");
    const pluriel = (nbre, singulier, plusieurs) => `${nbre} ${nbre > 1 ? (plusieurs || singulier + "s") : singulier}`;
    const parametres_url = new URLSearchParams(window.location.search);

    function lire_option(nom) {try {return localStorage.getItem("calendrier_ouvertures_" + nom)} catch (e) {return null}}
    function ecrire_option(nom, valeur) {try {localStorage.setItem("calendrier_ouvertures_" + nom, valeur)} catch (e) {}}

    // Etat enregistré, par mois chargé
    const base = {jours: {}, ouvertures: {}, remplissages: {}, consommations: {}, evenements: {}, prises: {}};
    // Modifications en attente
    const modifs = {ouverture: {}, remplissage: {}};
    const limites = new Set(D.limites);
    const selection = new Set();
    let historique = [], operation = null, copie = null, mois_affiche = null, numero_mois = 0, enregistrement = false, derniere_coche = null;
    let cible = parametres_url.get("date");
    let filtre = lire_option("jours") || "semaine";
    let vue = lire_option("vue") || (D.groupes.length <= NBRE_GROUPES_COMPACTE ? "compacte" : "groupe");

    const groupes_total = D.groupes.concat([{pk: 0, nom: "Total"}]);

    function envoyer(url, data) {
        return $.ajax({type: "POST", url: url, data: Object.assign({idactivite: D.idactivite, csrfmiddlewaretoken: csrf}, data)});
    }

    function erreur(xhr, defaut) {
        toastr.error((xhr.responseJSON && xhr.responseJSON.erreur) || defaut);
    }

    // ------------------------- Données -------------------------

    const cle_ouverture = (date, g, u) => `ouverture_${date}_${g}_${u}`;
    const cle_places = (date, g, r) => `remplissage_${date}_${g}_${r}`;
    const mois_charge = (date) => date.slice(0, 7) in base.jours;
    const est_ouvert = (cle) => cle in modifs.ouverture ? modifs.ouverture[cle] : !!base.ouvertures[cle];
    const get_places = (cle) => (cle in modifs.remplissage ? modifs.remplissage[cle] : base.remplissages[cle]) || null;
    const est_verrouille = (cle) => !!(base.consommations[cle] || base.evenements[cle]);

    function est_groupe_ouvert(date, idgroupe, unite_remplissage) {
        const groupes = idgroupe ? [idgroupe] : D.groupes.map((g) => g.pk);
        return groupes.some((g) => unite_remplissage.unites.some((u) => est_ouvert(cle_ouverture(date, g, u))));
    }

    const get_annee_scolaire = (date) => Number(date.slice(0, 4)) - (Number(date.slice(5, 7)) >= 9 ? 0 : 1);

    // Même règle que la grille des consommations : une unité est limitée dès qu'une capacité
    // est définie pour le groupe ou pour le total sur l'une de ses unités de remplissage
    function est_illimite(date, idgroupe, unite_remplissage) {
        const groupes = idgroupe ? [idgroupe] : D.groupes.map((g) => g.pk);
        return groupes.some((g) => unite_remplissage.unites.some((u) => est_ouvert(cle_ouverture(date, g, u)) &&
            !D.unites_remplissage.some((r) => r.unites.includes(u) && (get_places(cle_places(date, g, r.pk)) || get_places(cle_places(date, 0, r.pk))))));
    }

    function est_date_ouverte(date) {
        return D.groupes.some((g) => D.unites.some((u) => est_ouvert(cle_ouverture(date, g.pk, u.pk))));
    }

    // Regroupe plusieurs modifications pour qu'elles soient défaites en une seule fois
    function operer(fonction) {
        if (operation) {return fonction()}
        operation = [];
        try {
            fonction();
        } finally {
            if (operation.length) {historique.push(operation)}
            operation = null;
        }
        maj_modifs();
    }

    function poser(type, cle, valeur) {
        const actuel = type === "ouverture" ? est_ouvert(cle) : get_places(cle);
        if (actuel === valeur && (cle in modifs[type] || mois_charge(cle.split("_")[1]))) {return}
        operation.push([type, cle, modifs[type][cle]]);
        const enregistre = type === "ouverture" ? !!base.ouvertures[cle] : (base.remplissages[cle] || null);
        if (mois_charge(cle.split("_")[1]) && enregistre === valeur) {
            delete modifs[type][cle];
        } else {
            modifs[type][cle] = valeur;
        }
        if (type === "remplissage" && valeur) {
            const [, date, g, r] = cle.split("_");
            limites.add(`${get_annee_scolaire(date)}_${g}_${r}`);
        }
    }

    // Renvoie false si la fermeture est impossible
    function set_ouverture(cle, etat) {
        if (!etat && est_verrouille(cle)) {return !est_ouvert(cle)}
        poser("ouverture", cle, etat);
        return true;
    }

    function defaire() {
        const derniere = historique.pop();
        if (!derniere) {return}
        derniere.reverse().forEach(function ([type, cle, valeur]) {
            if (valeur === undefined) {delete modifs[type][cle]} else {modifs[type][cle] = valeur}
        });
        maj_modifs();
        dessiner();
    }

    function get_cles_modifs() {
        return Object.keys(modifs.ouverture).concat(Object.keys(modifs.remplissage));
    }

    function maj_modifs() {
        const cles = get_cles_modifs(), dates = new Set(cles.map((cle) => cle.split("_")[1]));
        $("#co_modifs").prop("hidden", !cles.length && !historique.length);
        $("#co_modifs_texte").text(cles.length ? `${pluriel(cles.length, "modification non enregistrée", "modifications non enregistrées")} sur ${pluriel(dates.size, "date")}` : "Aucune modification en attente");
        $("#co_defaire").prop("disabled", !historique.length);
        $("#co_voir_modifs").prop("disabled", !cles.length);
    }

    function charger_mois(code) {
        const numero = ++numero_mois;
        mois_affiche = code;
        if (code in base.jours) {dessiner(); return}
        $("#co_cadre").html("<div class='co-attente'><i class='fa fa-refresh fa-spin margin-r-5'></i> Chargement des données...</div>");
        envoyer(D.url_mois, {annee: code.slice(0, 4), mois: Number(code.slice(5, 7))}).done(function (data) {
            base.jours[code] = data.jours;
            data.ouvertures.forEach((cle) => {base.ouvertures[cle] = true});
            ["remplissages", "consommations", "evenements", "prises"].forEach((nom) => Object.assign(base[nom], data[nom]));
            if (numero === numero_mois) {dessiner()}
        }).fail(function (xhr) {
            erreur(xhr, "Les données du mois n'ont pas pu être chargées.");
            if (numero === numero_mois) {$("#co_cadre").html("<div class='co-vide'>Données indisponibles</div>")}
        });
    }

    // ------------------------- Grille -------------------------

    function get_jours_affiches() {
        return (base.jours[mois_affiche] || []).filter(function (jour) {
            if (jour.date === cible) {return true}
            if (filtre === "semaine") {return jour.jour < 5 || est_date_ouverte(jour.date)}
            return filtre === "ouverts" ? est_date_ouverte(jour.date) : true;
        });
    }

    // Etat d'affichage d'une case d'ouverture
    function infos_ouverture(cle) {
        const ouvert = est_ouvert(cle), nbre_conso = base.consommations[cle] || 0, nbre_evenements = base.evenements[cle] || 0;
        const details = [ouvert ? "Ouvert" : "Fermé"];
        if (nbre_conso) {details.push(pluriel(nbre_conso, "consommation"))}
        if (nbre_evenements) {details.push(pluriel(nbre_evenements, "événement"))}
        let contenu = "";
        if (nbre_evenements) {contenu = "<i class='fa fa-star' aria-hidden='true'></i>" + (nbre_conso ? " " + nbre_conso : "")}
        else if (nbre_conso) {contenu = nbre_conso}
        else if (ouvert) {contenu = "<i class='fa fa-check' aria-hidden='true'></i>"}
        return {
            classe: "co-case" + (ouvert ? " ouvert" : "") + (nbre_conso || nbre_evenements ? " verrou" : "") + (cle in modifs.ouverture ? " modif" : ""),
            contenu: contenu, titre: details.join(", "), ouvert: ouvert,
        };
    }

    // Etat d'affichage d'une case de capacité. Le seuil est celui de l'unité de remplissage.
    function infos_places(cle) {
        const [, date, g, r] = cle.split("_"), idgroupe = Number(g), unite = D.unites_remplissage.find((x) => x.pk === Number(r));
        const places = get_places(cle), prises = base.prises[cle] || 0, ouvert = est_groupe_ouvert(date, idgroupe, unite);
        let etat = "", titre = "", indication = "";
        if (!ouvert) {
            etat = " ferme";
            titre = "Aucune unité ouverte";
        } else if (!places) {
            const illimite = est_illimite(date, idgroupe, unite);
            etat = illimite && limites.has(`${get_annee_scolaire(date)}_${g}_${r}`) ? " oubli" : "";
            titre = `${pluriel(prises, "place prise", "places prises")}, ` + (illimite ? "nombre de places non limité" : "pas de capacité à ce niveau mais une autre limite s'applique") + (etat ? " alors qu'une capacité est définie à d'autres dates" : "");
            indication = illimite ? "∞" : "-";
        } else {
            const restantes = places - prises;
            etat = restantes <= 0 ? " complet" : restantes <= unite.seuil ? " presque" : "";
            titre = `${pluriel(prises, "place prise", "places prises")} sur ${places}`;
        }
        const afficher_prises = ouvert || prises > 0;
        return {
            classe: "co-places" + etat + (afficher_prises ? "" : " sans-prises") + (cle in modifs.remplissage ? " modif" : ""),
            places: places, prises: afficher_prises ? prises : null, titre: titre, indication: indication,
            taux: ouvert && places ? Math.min(100, Math.round(prises * 100 / places)) : 0,
        };
    }

    function html_ouverture(jour, groupe, unite) {
        const cle = cle_ouverture(jour.date, groupe.pk, unite.pk), x = infos_ouverture(cle);
        return `<td class="${x.classe}" data-cle="${cle}" data-contenu="${esc(x.contenu)}" tabindex="0" role="checkbox" aria-checked="${x.ouvert}" aria-label="${esc(`${jour.label}, ${groupe.nom}, ${unite.nom}`)}" title="${esc(`${unite.nom} : ${x.titre}`)}">${x.contenu}</td>`;
    }

    function html_places(jour, groupe, unite, derniere) {
        const cle = cle_places(jour.date, groupe.pk, unite.pk), x = infos_places(cle);
        return `<td class="${x.classe}${derniere ? " co-fin" : ""}" data-cle="${cle}" title="${esc(`${unite.nom} : ${x.titre}`)}"><span>${x.prises === null ? "" : x.prises + "/"}</span><input type="text" class="${x.places > 999 ? "co-large" : ""}" inputmode="numeric" maxlength="5" value="${x.places || ""}" placeholder="${x.indication}" aria-label="${esc(`Nombre de places, ${jour.label}, ${groupe.nom}, ${unite.nom}`)}"><u style="width: ${x.taux}%"></u></td>`;
    }

    function html_cellules(jour, groupe) {
        let html = "";
        if (groupe.pk) {
            html += D.unites.map((unite) => html_ouverture(jour, groupe, unite)).join("");
        } else if (vue === "groupe" && D.unites.length) {
            html += `<td class="co-indisponible" colspan="${D.unites.length}"></td>`;
        }
        return html + D.unites_remplissage.map((unite, index) => html_places(jour, groupe, unite, index === D.unites_remplissage.length - 1)).join("");
    }

    function html_date(jour, texte) {
        const classe = jour.ferie ? "co-ferie" : jour.vacance ? "co-vacance" : "";
        const titre = [jour.label, jour.ferie ? jour.ferie + " (férié)" : null, jour.vacance ? "Vacances : " + jour.vacance : null].filter(Boolean).join(", ");
        return `<th scope="row" class="co-entete co-fin ${classe}" title="${esc(titre)}"><div class="co-ligne-jour"><label><input type="checkbox" class="co-coche" value="${jour.date}" ${selection.has(jour.date) ? "checked" : ""} aria-label="Sélectionner le ${esc(jour.label)}">${esc(texte)}</label><button type="button" class="co-bouton-menu" data-date="${jour.date}" aria-haspopup="menu" aria-label="Actions sur le ${esc(jour.label)}"><i class="fa fa-ellipsis-v" aria-hidden="true"></i></button></div></th>`;
    }

    function html_colonnes() {
        return D.unites.map((u) => `<th scope="col" class="co-unite" title="${esc(u.nom)}">${esc(u.abrege)}</th>`).join("") + html_colonnes_places();
    }

    function html_colonnes_places() {
        return D.unites_remplissage.map((u, i) => `<th scope="col" class="${i === D.unites_remplissage.length - 1 ? "co-fin" : ""}" title="Nombre de places : ${esc(u.nom)}">${esc(u.abrege)}</th>`).join("");
    }

    function dessiner() {
        if (!(mois_affiche in base.jours)) {return}
        fermer_menu();
        $("#co_jours button").each(function () {$(this).toggleClass("active", $(this).data("valeur") === filtre).attr("aria-pressed", $(this).data("valeur") === filtre)});
        $("#co_vue button").each(function () {$(this).toggleClass("active", $(this).data("valeur") === vue).attr("aria-pressed", $(this).data("valeur") === vue)});

        const cadre = $("#co_cadre"), jours = get_jours_affiches(), nbre_u = D.unites.length, nbre_r = D.unites_remplissage.length;
        if (!D.groupes.length || !nbre_u) {
            cadre.html("<div class='co-vide'>Vous devez d'abord créer au moins un groupe et une unité de consommation.</div>");
            return;
        }
        if (!jours.length) {
            cadre.html("<div class='co-vide'>Aucune date à afficher sur ce mois avec le filtre choisi.</div>");
            maj_selection();
            return;
        }

        const tout = "<label><input type='checkbox' id='co_tout' aria-label='Sélectionner toutes les dates affichées'>Date</label>";
        let html = "<table class='co-grille'>", semaine = null;
        if (vue === "compacte") {
            html += `<thead><tr><th class="co-entete co-fin"></th>${D.groupes.map((g) => `<th scope="colgroup" class="co-fin" colspan="${nbre_u + nbre_r}">${esc(g.nom)}</th>`).join("")}${nbre_r ? `<th scope="colgroup" class="co-fin" colspan="${nbre_r}">Total</th>` : ""}</tr>`;
            html += `<tr><th class="co-entete co-fin">${tout}</th>${D.groupes.map(html_colonnes).join("")}${html_colonnes_places()}</tr></thead><tbody>`;
            const largeur = 1 + D.groupes.length * (nbre_u + nbre_r) + nbre_r;
            jours.forEach(function (jour) {
                if (jour.semaine !== semaine) {
                    semaine = jour.semaine;
                    html += `<tr class="co-semaine"><td colspan="${largeur}">Semaine ${semaine}</td></tr>`;
                }
                html += `<tr data-date="${jour.date}" class="${jour.date === cible ? "co-cible" : ""}">${html_date(jour, `${JOURS[jour.jour]} ${Number(jour.date.slice(8))}`)}${groupes_total.map((g) => html_cellules(jour, g)).join("")}</tr>`;
            });
        } else {
            html += `<thead><tr><th class="co-entete co-fin"></th><th colspan="${nbre_u}">Ouvertures</th>${nbre_r ? `<th class="co-fin" colspan="${nbre_r}">Nombre de places</th>` : ""}</tr><tr><th class="co-entete co-fin">${tout}</th>${html_colonnes()}</tr></thead><tbody>`;
            jours.forEach(function (jour) {
                html += `<tr data-date="${jour.date}" class="co-date-groupes ${jour.date === cible ? "co-cible" : ""}">${html_date(jour, jour.label)}<th colspan="${nbre_u + nbre_r}" class="co-fin"></th></tr>`;
                groupes_total.forEach(function (g) {
                    if (g.pk || nbre_r) {html += `<tr><th scope="row" class="co-entete co-fin">${g.pk ? esc(g.nom) : "<b>Total</b>"}</th>${html_cellules(jour, g)}</tr>`}
                });
            });
        }

        const defilement = [cadre.scrollTop(), cadre.scrollLeft()];
        cadre.html(html + "</tbody></table>");
        cadre.scrollTop(defilement[0]).scrollLeft(defilement[1]);
        maj_selection();
    }

    // Met à jour les cases affichées sans redessiner la grille (pour conserver le focus)
    function maj_date(date) {
        $("#co_cadre [data-cle]").each(function () {
            const cle = this.dataset.cle;
            if (cle.split("_")[1] !== date) {return}
            const fin = this.classList.contains("co-fin") ? " co-fin" : "";
            if (cle.startsWith("ouverture")) {
                const x = infos_ouverture(cle), unite = D.unites.find((u) => u.pk === Number(cle.split("_")[3]));
                this.className = x.classe + fin;
                // Le contenu n'est remplacé que s'il change : sinon le navigateur perd la fin du glisser
                if (this.dataset.contenu !== String(x.contenu)) {this.innerHTML = this.dataset.contenu = x.contenu}
                this.title = `${unite.nom} : ${x.titre}`;
                this.setAttribute("aria-checked", x.ouvert);
            } else {
                const x = infos_places(cle), unite = D.unites_remplissage.find((u) => u.pk === Number(cle.split("_")[3]));
                this.className = x.classe + fin;
                this.title = `${unite.nom} : ${x.titre}`;
                this.children[0].textContent = x.prises === null ? "" : x.prises + "/";
                this.children[1].value = x.places || "";
                this.children[1].className = x.places > 999 ? "co-large" : "";
                this.children[1].placeholder = x.indication;
                this.children[2].style.width = x.taux + "%";
            }
        });
    }

    // ------------------------- Clic et glisser sur les ouvertures -------------------------

    let glisser = null;
    const cadre = $("#co_cadre");

    function message_verrou() {
        toastr.error("Vous ne pouvez pas fermer une unité déjà associée à une consommation ou un événement");
    }

    function appliquer_case(cle, etat) {
        const possible = set_ouverture(cle, etat);
        maj_date(cle.split("_")[1]);
        return possible;
    }

    function finir_glisser() {
        if (!glisser) {return}
        glisser = null;
        if (operation && operation.length) {historique.push(operation)}
        operation = null;
        maj_modifs();
    }

    cadre.on("mousedown", ".co-case", function (e) {
        if (e.which !== 1) {return}
        finir_glisser();
        e.preventDefault();
        if (document.activeElement && document.activeElement !== this) {document.activeElement.blur()}
        this.focus({preventScroll: true});
        glisser = {etat: !est_ouvert(this.dataset.cle)};
        operation = [];
        if (!appliquer_case(this.dataset.cle, glisser.etat)) {message_verrou()}
    });
    cadre.on("mouseover", ".co-case", function (e) {
        // Bouton relâché en dehors de la fenêtre
        if (glisser && e.buttons === 0) {finir_glisser()}
        if (glisser) {appliquer_case(this.dataset.cle, glisser.etat)}
    });
    $(document).on("mouseup", finir_glisser);
    cadre.on("keydown", ".co-case", function (e) {
        if (e.key !== " " && e.key !== "Enter") {return}
        e.preventDefault();
        const cle = this.dataset.cle;
        operer(function () {if (!appliquer_case(cle, !est_ouvert(cle))) {message_verrou()}});
    });

    // ------------------------- Saisie des capacités -------------------------

    cadre.on("focus", ".co-places input", function () {this.select()});
    cadre.on("input", ".co-places input", function () {this.value = this.value.replace(/\D/g, "")});
    cadre.on("change", ".co-places input", function () {
        const cle = this.parentNode.dataset.cle, valeur = parseInt(this.value, 10) || null;
        if (this.value !== "" && !valeur) {toastr.info("Une capacité de 0 équivaut à un nombre de places illimité. Pour bloquer les réservations, fermez les unités.")}
        operer(function () {poser("remplissage", cle, valeur)});
        maj_date(cle.split("_")[1]);
    });
    cadre.on("keydown", ".co-places input", function (e) {
        // Entrée et flèches : même colonne, date précédente ou suivante
        if (!["Enter", "ArrowDown", "ArrowUp"].includes(e.key)) {return}
        e.preventDefault();
        const suffixe = this.parentNode.dataset.cle.split("_").slice(2).join("_");
        const cases = cadre.find(".co-places input").filter(function () {return this.parentNode.dataset.cle.split("_").slice(2).join("_") === suffixe});
        const suivante = cases.get(cases.index(this) + (e.key === "ArrowUp" ? -1 : 1));
        if (suivante && cases.index(this) + (e.key === "ArrowUp" ? -1 : 1) >= 0) {suivante.focus()} else {this.blur()}
    });

    // ------------------------- Sélection de dates -------------------------

    function maj_selection() {
        const nbre = selection.size;
        $("#co_selection").prop("hidden", !nbre);
        $("#co_selection_texte").text(pluriel(nbre, "date sélectionnée", "dates sélectionnées"));
        const coches = cadre.find(".co-coche");
        $("#co_tout").prop("checked", coches.length > 0 && coches.filter(":checked").length === coches.length);
    }

    function cocher(date, etat) {
        if (etat) {selection.add(date)} else {selection.delete(date)}
        cadre.find(`.co-coche[value="${date}"]`).prop("checked", etat);
    }

    cadre.on("click", ".co-coche", function (e) {
        const dates = cadre.find(".co-coche").map(function () {return this.value}).get(), etat = this.checked;
        // Majuscule : sélection de toutes les dates depuis la dernière cochée
        if (e.shiftKey && dates.includes(derniere_coche)) {
            const bornes = [dates.indexOf(derniere_coche), dates.indexOf(this.value)].sort((a, b) => a - b);
            dates.slice(bornes[0], bornes[1] + 1).forEach((date) => cocher(date, etat));
        } else {
            cocher(this.value, etat);
        }
        derniere_coche = this.value;
        maj_selection();
    });
    cadre.on("click", "#co_tout", function () {
        const etat = this.checked;
        cadre.find(".co-coche").each(function () {cocher(this.value, etat)});
        maj_selection();
    });
    $("#co_deselectionner").on("click", function () {
        selection.clear();
        cadre.find(".co-coche").prop("checked", false);
        maj_selection();
    });

    // ------------------------- Menu d'une date -------------------------

    const menu = $("#co_menu").appendTo("body");

    function fermer_menu() {menu.prop("hidden", true)}

    cadre.on("click", ".co-bouton-menu", function (e) {
        e.stopPropagation();
        const position = this.getBoundingClientRect();
        menu.data({date: this.dataset.date, bouton: this}).prop("hidden", false);
        menu.find("[data-action=coller]").prop("disabled", !copie);
        menu.css({left: position.right + 2, top: Math.min(position.top, window.innerHeight - menu.outerHeight() - 8)});
        menu.find("button").first().trigger("focus");
    });
    $(document).on("click", function (e) {if (!$(e.target).closest("#co_menu").length) {fermer_menu()}});
    cadre.on("scroll", fermer_menu);
    $(window).on("scroll resize", fermer_menu);
    menu.on("keydown", function (e) {
        const boutons = menu.find("button:not(:disabled)"), index = boutons.index(document.activeElement);
        if (e.key === "Escape") {fermer_menu(); $(menu.data("bouton")).trigger("focus")}
        if (e.key === "ArrowDown" || e.key === "ArrowUp") {
            e.preventDefault();
            boutons.eq((index + (e.key === "ArrowDown" ? 1 : -1) + boutons.length) % boutons.length).trigger("focus");
        }
    });

    function coller(date, modele) {
        let refus = 0;
        operer(function () {
            D.groupes.forEach((g) => D.unites.forEach(function (u) {
                if (!set_ouverture(cle_ouverture(date, g.pk, u.pk), modele ? modele.ouvertures[`${g.pk}_${u.pk}`] : false)) {refus++}
            }));
            groupes_total.forEach((g) => D.unites_remplissage.forEach((r) => poser("remplissage", cle_places(date, g.pk, r.pk), modele ? modele.places[`${g.pk}_${r.pk}`] : null)));
        });
        maj_date(date);
        if (refus) {toastr.warning(`${pluriel(refus, "unité n'a pas été fermée", "unités n'ont pas été fermées")} car des consommations ou des événements existent`)}
    }

    menu.on("click", "button", function () {
        const date = menu.data("date"), action = $(this).data("action");
        fermer_menu();
        if (action === "copier") {
            copie = {ouvertures: {}, places: {}};
            D.groupes.forEach((g) => D.unites.forEach((u) => {copie.ouvertures[`${g.pk}_${u.pk}`] = est_ouvert(cle_ouverture(date, g.pk, u.pk))}));
            groupes_total.forEach((g) => D.unites_remplissage.forEach((r) => {copie.places[`${g.pk}_${r.pk}`] = get_places(cle_places(date, g.pk, r.pk))}));
            toastr.success(`La date du ${date_fr(date)} a été copiée`);
        }
        if (action === "coller" && copie) {coller(date, copie)}
        if (action === "effacer") {coller(date, null)}
        if (action === "recopier") {ouvrir_lot("COPIER_DATE", {modele: date})}
    });

    // ------------------------- Commandes -------------------------

    $("#co_defaire").on("click", defaire);

    $("#co_voir_modifs").on("click", function () {
        const dates = {}, nom = (liste, pk) => (liste.find((x) => x.pk === Number(pk)) || {}).nom;
        Object.keys(modifs.ouverture).forEach(function (cle) {
            const [, date, g, u] = cle.split("_");
            (dates[date] = dates[date] || []).push(`${nom(D.groupes, g)} : ${nom(D.unites, u)} ${modifs.ouverture[cle] ? "ouvert" : "fermé"}`);
        });
        Object.keys(modifs.remplissage).forEach(function (cle) {
            const [, date, g, r] = cle.split("_"), valeur = modifs.remplissage[cle];
            (dates[date] = dates[date] || []).push(`${nom(groupes_total, g)} : ${nom(D.unites_remplissage, r)} ${valeur ? pluriel(valeur, "place") : "sans limite de places"}`);
        });
        const liste = Object.keys(dates).sort();
        $("#co_detail_modifs").html("<table class='table table-sm'>" + liste.slice(0, 200).map((date) => `<tr><td style="white-space: nowrap;"><b>${JOURS[(en_date(date).getDay() + 6) % 7]} ${date_fr(date)}</b></td><td>${dates[date].map(esc).join("<br>")}</td></tr>`).join("") + "</table>" +
            (liste.length > 200 ? `<p>Et ${pluriel(liste.length - 200, "autre date", "autres dates")}...</p>` : ""));
        $("#modal_detail_modifs").modal("show");
    });

    $("#co_jours").on("click", "button", function () {
        filtre = $(this).data("valeur");
        ecrire_option("jours", filtre);
        dessiner();
    });
    $("#co_vue").on("click", "button", function () {
        vue = $(this).data("valeur");
        ecrire_option("vue", vue);
        dessiner();
    });

    function plein_ecran(etat) {
        $(".co-carte").toggleClass("co-plein-ecran", etat);
        $("body").toggleClass("co-sans-defilement", etat);
        $("#co_bouton_plein_ecran span").text(etat ? "Réduire" : "Plein écran");
    }
    $("#co_bouton_plein_ecran").on("click", function () {plein_ecran(!$(".co-carte").hasClass("co-plein-ecran"))});
    $(document).on("keydown", function (e) {
        if (e.key === "Escape" && !$(".modal.show").length && $(".co-carte").hasClass("co-plein-ecran")) {plein_ecran(false)}
    });

    $("#form_calendrier_ouvertures").on("submit", function (e) {
        e.preventDefault();
        if (enregistrement) {return}
        enregistrement = true;
        const bouton = $("#co_enregistrer").prop("disabled", true);
        bouton.find("i").attr("class", "fa fa-refresh fa-spin margin-r-5");
        envoyer(D.url_valider, {
            ouvertures_modifications: JSON.stringify(modifs.ouverture),
            remplissages_modifications: JSON.stringify(modifs.remplissage),
        }).done(function () {
            window.location.href = D.url_retour;
        }).fail(function (xhr) {
            enregistrement = false;
            bouton.prop("disabled", false).find("i").attr("class", "fa fa-check margin-r-5");
            erreur(xhr, "L'enregistrement a échoué. Vos modifications sont toujours affichées : réessayez.");
        });
    });
    window.addEventListener("beforeunload", function (e) {
        if (!enregistrement && get_cles_modifs().length) {
            e.preventDefault();
            e.returnValue = "";
        }
    });

    // ------------------------- Saisie par lot -------------------------

    const form_lot = $("#form_lot"), modal_lot = $("#modal_traitement_lot");
    let etape_lot = 1, numero_apercu = 0, minuterie = null, resultat_lot = null, parametres_apercu = null;

    const get_action_lot = () => D.actions_lot.find((action) => action.code === $("#lot_action").val());
    const get_dates_lot = () => $("#lot_dates").val().split(";").filter(Boolean);
    // La deuxième étape est inutile pour une réinitialisation
    const get_etapes_lot = () => get_action_lot().etape ? [1, 2, 3] : [1, 3];

    function set_date_champ(id, date) {
        const champ = $("#" + id).val(date ? date_fr(date) : "");
        if (champ.data("datepicker")) {champ.datepicker("update")}
    }

    // Période saisie : [date de début, date de fin] au format ISO, ou null
    const champ_periode = $("#id_periode");

    function get_periode_lot() {
        const correspondance = /^\s*(\d{2})\/(\d{2})\/(\d{4})\s*-\s*(\d{2})\/(\d{2})\/(\d{4})\s*$/.exec(champ_periode.val());
        return correspondance ? [correspondance.slice(1, 4).reverse().join("-"), correspondance.slice(4, 7).reverse().join("-")] : null;
    }

    function set_periode_lot(debut, fin) {
        const selecteur = champ_periode.data("daterangepicker");
        selecteur.setStartDate(date_fr(debut));
        selecteur.setEndDate(date_fr(fin));
        champ_periode.val(`${date_fr(debut)} - ${date_fr(fin)}`);
    }

    function vider_reglages_lot() {
        form_lot.find("[name=cases]").prop("checked", false);
        form_lot.find("[name^=places_]").val("");
        $("#lot_vider").prop("checked", false);
    }

    function set_action_lot(code) {
        // Les unités à ouvrir ne doivent pas devenir des unités à fermer
        if (code !== $("#lot_action").val()) {vider_reglages_lot()}
        $("#lot_action").val(code);
        const action = get_action_lot();
        $("#lot_actions button").each(function () {
            const actif = $(this).data("action") === code;
            $(this).attr({"aria-checked": actif, tabindex: actif ? 0 : -1});
        });
        form_lot.find("[data-pour]").each(function () {$(this).prop("hidden", !$(this).data("pour").split(" ").includes(code))});
        form_lot.toggleClass("co-fermeture", code === "FERMER");
        $("#lot_tableau").toggleClass("co-places-seules", code === "CAPACITES").find("[data-ligne]").prop("disabled", code === "CAPACITES");
        $("#lot_titre_reglages").text(action.titre);
        $("#lot_label_modele").text(code === "COPIER_SEMAINE" ? "Une date de la semaine à recopier" : "Date à recopier");
        $("#lot_etapes [data-etape=2] span").text(action.etape);
    }

    function set_dates_lot(dates) {
        $("#lot_dates").val(dates.join(";"));
        $("#lot_bloc_dates").prop("hidden", !dates.length);
        $("#lot_bloc_periode").prop("hidden", dates.length > 0);
        $("#lot_titre_dates").text(dates.length ? "Récapitulatif" : "Sur quelles dates ?");
        $("#lot_intro_dates").text(dates.length ? "Vérifiez les dates cochées dans la grille avant d'appliquer." : "Le calendrier montre aussitôt les dates retenues.");
        $("#lot_etapes [data-etape=3] span").text(dates.length ? "Récapitulatif" : "Dates");
        $("#lot_texte_dates").html(`<b>${pluriel(dates.length, "date sélectionnée", "dates sélectionnées")}</b><br>${dates.slice(0, 24).map(date_fr).join(", ")}${dates.length > 24 ? "..." : ""}`);
    }

    function afficher_etape_lot(etape, focus) {
        etape_lot = etape;
        const etapes = get_etapes_lot(), action = get_action_lot();
        form_lot.find(".co-etape").each(function () {$(this).prop("hidden", $(this).data("etape") !== etape)});
        $("#lot_etapes button").each(function () {
            const numero = $(this).data("etape"), position = etapes.indexOf(numero), valide = numero < etape;
            $(this).parent().prop("hidden", position === -1);
            $(this).toggleClass("active", numero === etape).toggleClass("valide", valide).attr("aria-current", numero === etape ? "step" : null);
            $(this).find("b").html(valide ? "<i class='fa fa-check' aria-hidden='true'></i>" : position + 1);
        });
        $("#lot_erreur").prop("hidden", true);
        $("#lot_precedent").prop("hidden", etape === 1);
        $("#lot_suivant").prop("hidden", etape === 3);
        $("#lot_appliquer").prop("hidden", etape !== 3);
        $("#lot_resume").html(etape === 1 ? "" : `<b>${esc(action.label)}</b>`);
        if (focus) {form_lot.find(`.co-etape[data-etape=${etape}] h4`).trigger("focus")}
        if (etape === 3) {demander_apercu(true)}
    }

    // Renvoie le message d'erreur de l'étape des réglages
    function verifier_reglages_lot() {
        const code = $("#lot_action").val();
        if (["OUVRIR", "FERMER"].includes(code) && !form_lot.find("[name=cases]:checked").length) {return "Sélectionnez au moins une unité."}
        if (code === "CAPACITES" && !$("#lot_vider").prop("checked") && !form_lot.find("[name^=places_]").filter(function () {return parseInt(this.value, 10) > 0}).length) {return "Saisissez au moins une capacité."}
        if (["COPIER_DATE", "COPIER_SEMAINE"].includes(code) && !$("#id_date_modele").val()) {return "Sélectionnez la date à recopier."}
        return null;
    }

    function aller_etape_lot(etape) {
        const erreur_reglages = etape === 3 && get_etapes_lot().includes(2) ? verifier_reglages_lot() : null;
        if (erreur_reglages) {
            if (etape_lot !== 2) {afficher_etape_lot(2, true)}
            $("#lot_erreur").text(erreur_reglages).prop("hidden", false);
            return;
        }
        afficher_etape_lot(etape, true);
    }

    function ouvrir_lot(action, options) {
        options = options || {};
        set_action_lot(action);
        set_dates_lot(options.dates || []);
        if (options.modele) {set_date_champ("id_date_modele", options.modele)}
        if (options.debut && options.fin) {set_periode_lot(options.debut, options.fin)}
        // Les étapes déjà connues sont passées
        let etape = 1;
        if (options.modele) {etape = 3} else if (options.dates || options.debut) {etape = get_etapes_lot()[1]}
        afficher_etape_lot(etape);
        modal_lot.modal("show");
    }

    function get_donnees_lot() {
        // Le contenu des champs masqués est ignoré par le serveur selon l'action choisie
        const donnees = form_lot.serializeArray();
        donnees.push({name: "idactivite", value: D.idactivite}, {name: "csrfmiddlewaretoken", value: csrf});
        donnees.push({name: "ouvertures_modifications", value: JSON.stringify(modifs.ouverture)}, {name: "remplissages_modifications", value: JSON.stringify(modifs.remplissage)});
        return donnees;
    }

    function afficher_message_apercu(icone, html) {
        $("#lot_apercu").addClass("co-apercu-vide").html(`<i class="fa ${icone}" aria-hidden="true"></i><div>${html}</div>`);
        $("#lot_appliquer span").text("Appliquer");
        $("#lot_resume").html(`<b>${esc(get_action_lot().label)}</b>`);
    }

    function demander_apercu(forcer) {
        if (etape_lot !== 3) {return}
        // Raccourci correspondant à la période saisie
        const periode = get_periode_lot();
        const raccourcis = form_lot.find("[data-raccourci-fin]").removeClass("active").filter(function () {
            const debut = this.dataset.raccourciDebut;
            return periode && periode[1] === this.dataset.raccourciFin && (!debut || periode[0] === debut);
        });
        raccourcis.last().addClass("active");
        // Ignore les événements sans changement (ex : perte du focus en cliquant sur Appliquer)
        const parametres = form_lot.serialize();
        if (forcer !== true && parametres === parametres_apercu) {return}
        parametres_apercu = parametres;
        // L'aperçu affiché ne correspond plus aux paramètres
        resultat_lot = null;
        $("#lot_appliquer").prop("disabled", true);
        const numero = ++numero_apercu;
        clearTimeout(minuterie);
        if (!get_dates_lot().length && !periode) {
            afficher_message_apercu("fa-calendar", "Choisissez une période.<br>Les dates retenues s'afficheront ici.");
            return;
        }
        minuterie = setTimeout(function () {
            $.ajax({type: "POST", url: D.url_lot, data: get_donnees_lot()}).done(function (data) {
                if (numero !== numero_apercu) {return}
                resultat_lot = data;
                dessiner_apercu(data);
            }).fail(function (xhr) {
                if (numero !== numero_apercu) {return}
                afficher_message_apercu("fa-exclamation-triangle", (xhr.responseJSON && xhr.responseJSON.erreur) || "L'aperçu n'est pas disponible.");
            });
        }, 300);
    }

    function dessiner_apercu(data) {
        const nbre = data.dates.length, modifiees = new Set(data.dates_modifiees), dates = new Set(data.dates), lignes = [];
        const vacances = new Set(data.jours_vacances), feries = new Set(data.jours_feries), inchangees = nbre - modifiees.size;
        if (!nbre) {
            const ignores = data.feries_ignores.length ? `<br>${pluriel(data.feries_ignores.length, "jour férié ignoré", "jours fériés ignorés")}.` : "";
            afficher_message_apercu("fa-calendar-times-o", "Aucune date ne correspond à ces critères." + ignores);
            return;
        }

        let html = `<div class="co-nombre"><b>${nbre}</b> ${nbre > 1 ? "dates retenues" : "date retenue"}</div><div class="co-discret">${data.nbre_vacances} en vacances, ${nbre - data.nbre_vacances} en période scolaire</div>`;
        if (!modifiees.size) {lignes.push(`<i class="fa fa-check"></i> Aucune modification à apporter`)}
        else if (inchangees) {lignes.push(`<i class="fa fa-check"></i> ${pluriel(inchangees, "date déjà à jour", "dates déjà à jour")}`)}
        if (data.feries_ignores.length) {lignes.push(`<i class="fa fa-info-circle"></i> ${pluriel(data.feries_ignores.length, "jour férié ignoré", "jours fériés ignorés")} : ${data.feries_ignores.slice(0, 4).join(", ")}${data.feries_ignores.length > 4 ? "..." : ""}`)}
        if (data.nbre_hors_validite) {lignes.push(`<i class="fa fa-exclamation-triangle"></i> ${pluriel(data.nbre_hors_validite, "date", "dates")} en dehors de la période de validité de l'activité`)}
        if (data.bloquees.length) {
            lignes.push(`<i class="fa fa-lock"></i> Des unités déjà utilisées resteront ouvertes sur ${pluriel(data.bloquees.length, "date")} :<div class="co-bloquees">${data.bloquees.slice(0, 100).map((x) => `<b>${x.date}</b> ${esc(x.cases)}`).join("<br>")}${data.bloquees.length > 100 ? "<br>..." : ""}</div>`);
        }
        if (lignes.length) {html += `<ul>${lignes.map((ligne) => `<li>${ligne}</li>`).join("")}</ul>`}

        // Calendrier des mois concernés
        html += "<div class='co-annee'>";
        Array.from(new Set(data.dates.map((date) => date.slice(0, 7)))).forEach(function (code) {
            const annee = Number(code.slice(0, 4)), mois = Number(code.slice(5)) - 1;
            html += `<div><h3>${MOIS[mois]} ${annee}</h3><div class="co-mois">` + "<span></span>".repeat((new Date(annee, mois, 1).getDay() + 6) % 7);
            for (let jour = 1; jour <= new Date(annee, mois + 1, 0).getDate(); jour++) {
                const date = `${code}-${pad(jour)}`;
                const classes = [feries.has(date) ? "co-ferie" : vacances.has(date) ? "co-vacance" : "", modifiees.has(date) ? "co-fait" : dates.has(date) ? "co-inchange" : ""].join(" ").trim();
                html += `<span class="co-jour ${classes}">${jour}</span>`;
            }
            html += "</div></div>";
        });
        html += `</div><div class="co-legende"><span><i class="co-pastille co-fait"></i>Date modifiée</span>${inchangees ? "<span><i class='co-pastille co-inchange'></i>Sans changement</span>" : ""}<span><i class="co-pastille co-vacance"></i>Vacances</span><span><i class="co-pastille co-ferie"></i>Férié</span></div>`;
        $("#lot_apercu").removeClass("co-apercu-vide").html(html);

        const groupes = new Set(form_lot.find("[name=cases]:checked").map(function () {return this.dataset.groupe}).get());
        const detail = ["OUVRIR", "FERMER"].includes($("#lot_action").val()) ? ` pour ${pluriel(groupes.size, "groupe")},` : "";
        $("#lot_resume").html(`<b>${esc(get_action_lot().label)}</b>${detail} sur ${pluriel(nbre, "date")}`);
        $("#lot_appliquer").prop("disabled", !modifiees.size).find("span").text(modifiees.size ? `Appliquer à ${pluriel(modifiees.size, "date")}` : "Appliquer");
    }

    $("#lot_appliquer").on("click", function () {
        if (!resultat_lot) {return}
        const data = resultat_lot;
        operer(function () {
            Object.keys(data.ouvertures).forEach((cle) => poser("ouverture", cle, data.ouvertures[cle]));
            Object.keys(data.remplissages).forEach((cle) => poser("remplissage", cle, data.remplissages[cle]));
        });
        modal_lot.modal("hide");
        vider_reglages_lot();
        toastr.success(`${pluriel(data.dates_modifiees.length, "date modifiée", "dates modifiées")}. Pensez à enregistrer.`);
        // Affiche le premier mois modifié si le mois en cours n'est pas concerné
        if (data.dates_modifiees.some((date) => date.startsWith(mois_affiche))) {
            dessiner();
        } else {
            aller_au_mois(data.dates_modifiees[0]);
        }
    });

    // Le sélecteur de période se remplit tout seul avec la date du jour : le champ reste vide tant que rien n'est choisi
    let periode_vide = false;
    champ_periode.val("").attr("placeholder", "Sélectionner une période");
    champ_periode.on("show.daterangepicker", function () {periode_vide = !get_periode_lot()});
    champ_periode.on("hide.daterangepicker", function (e, selecteur) {
        if (periode_vide && selecteur.startDate.isSame(selecteur.oldStartDate) && selecteur.endDate.isSame(selecteur.oldEndDate)) {champ_periode.val("").trigger("change")}
    });
    champ_periode.on("apply.daterangepicker", function (e, selecteur) {
        set_periode_lot(selecteur.startDate.format("YYYY-MM-DD"), selecteur.endDate.format("YYYY-MM-DD"));
        demander_apercu();
    });

    // Navigation entre les étapes
    form_lot.on("submit", function (e) {
        e.preventDefault();
        const etapes = get_etapes_lot();
        if (etape_lot !== 3) {aller_etape_lot(etapes[etapes.indexOf(etape_lot) + 1])}
    });
    $("#lot_precedent").on("click", function () {
        const etapes = get_etapes_lot();
        aller_etape_lot(etapes[etapes.indexOf(etape_lot) - 1]);
    });
    $("#lot_etapes").on("click", "button", function () {aller_etape_lot($(this).data("etape"))});

    // Etape 1
    $("#lot_actions").on("click", "button", function () {set_action_lot($(this).data("action")); afficher_etape_lot(1)});
    $("#lot_actions").on("dblclick", "button", function () {aller_etape_lot(get_etapes_lot()[1])});
    $("#lot_actions").on("keydown", "button", function (e) {
        const sens = {ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1}[e.key];
        if (!sens) {return}
        e.preventDefault();
        const boutons = $("#lot_actions button");
        boutons.eq((boutons.index(this) + sens + boutons.length) % boutons.length).trigger("click").trigger("focus");
    });

    // Sélectionne tout, ou désélectionne tout si tout est déjà sélectionné
    function basculer(cases) {
        cases.prop("checked", cases.filter(":checked").length !== cases.length);
        $("#lot_erreur").prop("hidden", true);
        demander_apercu();
    }

    // Etape 2
    $("#lot_tableau").on("click", "[data-colonne]", function () {basculer(form_lot.find(`[name=cases][data-unite=${this.dataset.colonne}]`))});
    $("#lot_tableau").on("click", "[data-ligne]", function () {basculer(form_lot.find(`[name=cases][data-groupe=${this.dataset.ligne}]`))});

    // Etape 3
    form_lot.on("click", "[data-jours]", function () {basculer(form_lot.find(`[name=${this.dataset.jours}]`))});
    form_lot.on("click", "[data-raccourci-fin]", function () {
        // "Fin de validité" conserve la date de début déjà choisie
        const periode = get_periode_lot(), fin = this.dataset.raccourciFin;
        const debut = this.dataset.raccourciDebut || (periode && periode[0] <= fin ? periode[0] : iso(new Date()));
        set_periode_lot(debut, fin);
        demander_apercu();
    });
    $("#lot_choisir_periode").on("click", function () {set_dates_lot([]); afficher_etape_lot(3)});

    form_lot.on("change input", "input, select", function () {$("#lot_erreur").prop("hidden", true); demander_apercu()});
    form_lot.on("changeDate clearDate", "input", function () {$("#lot_erreur").prop("hidden", true); demander_apercu()});
    $("#co_bouton_lot").on("click", function () {ouvrir_lot($("#lot_action").val())});
    $("#co_selection").on("click", "[data-lot]", function () {ouvrir_lot($(this).data("lot"), {dates: Array.from(selection).sort()})});

    // ------------------------- Démarrage -------------------------

    const champ_mois = $("#id_choix_mois");

    function aller_au_mois(date) {
        const d = en_date(date);
        champ_mois.datepicker("setDate", new Date(d.getFullYear(), d.getMonth(), 1));
    }

    champ_mois.on("changeDate", function (e) {
        if (!e.date) {return}
        const code = iso(e.date).slice(0, 7);
        if (cible && !cible.startsWith(code)) {cible = null}
        if (code !== mois_affiche) {charger_mois(code)}
    });

    if (!/^\d{4}-\d{2}-\d{2}$/.test(cible || "")) {cible = null}
    maj_modifs();

    // Le sélecteur de mois s'initialise lui-même sur le mois en cours
    $(document).ready(function () {
        if (cible) {
            aller_au_mois(cible);
        } else if (mois_affiche === null) {
            charger_mois(iso(champ_mois.datepicker("getDate") || new Date()).slice(0, 7));
        }
        const lot = parametres_url.get("lot"), est_date = (nom) => /^\d{4}-\d{2}-\d{2}$/.test(parametres_url.get(nom) || "") ? parametres_url.get(nom) : null;
        if (lot && $(`#lot_actions [data-action="${lot.replace(/\W/g, "")}"]`).length) {
            ouvrir_lot(lot, {modele: est_date("modele"), debut: est_date("debut"), fin: est_date("fin")});
        }
    });
});
