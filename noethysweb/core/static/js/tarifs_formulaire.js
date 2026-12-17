/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Formulaire d'un tarif : résumé, choix du type et de la méthode, conditions, contrôle des tranches et onglets en erreur.
    Les champs d'origine du formulaire restent la seule source des données : ce script ne fait que les présenter. */

$(function () {
    const form = $("#activites_tarifs_form"), methodes = JSON.parse($("#ta_methodes").text()), champs_erreurs = JSON.parse($("#ta_erreurs").text());
    const select_type = $("#id_type"), select_methode = $("#id_methode");
    const echappe = texte => $("<i>").text(texte).html();
    const gras = texte => "<b>" + echappe(texte) + "</b>";
    const choisis = champ => $(champ).find("option:selected").map((i, option) => option.text.trim()).get();

    // Nombre saisi avec une virgule ou un point (null si vide ou incorrect)
    function nombre(valeur) {
        const texte = String(valeur === null || valeur === undefined ? "" : valeur).replace(/\s/g, "").replace(",", ".");
        return texte !== "" && !isNaN(texte) ? Number(texte) : null;
    }
    const formate = (valeur, decimales) => {
        const texte = valeur.toFixed(decimales);
        return (Number(texte) === valeur ? texte : String(Math.round(valeur * 1e6) / 1e6)).replace(".", ",");
    };

    // Contenu du tableau des montants de la méthode sélectionnée
    function get_lignes() {
        const bloc = document.getElementById("spreadsheet_" + select_methode.val() + "_parametres_tarif");
        return bloc && bloc.jexcel ? bloc.jexcel.getData(false) : [];
    }

    /* ---------------- Type de tarif ---------------- */

    const TYPES = {
        JOURN: ["fa-calendar-check-o", "Selon les unités cochées dans la grille des consommations. Le plus courant."],
        FORFAIT: ["fa-ticket", "Montant forfaitaire, par exemple à l'inscription : séjour, yoga à l'année..."],
        CREDIT: ["fa-database", "Forfait sur une période, auquel des consommations sont associées."],
    };
    const type_initial = select_type.val(), methode_initiale = select_methode.val();
    let cartes = $();
    if (!select_type.prop("disabled")) {
        const groupe = $('<div class="co-app ta-types" role="group" aria-label="Type de tarif"></div>');
        select_type.find("option").each(function () {
            // Les types sans carte (barème de contrat) ne sont proposés que s'ils sont déjà utilisés
            const infos = TYPES[this.value] || (this.value === type_initial && this.value ? ["fa-euro", ""] : null);
            if (infos) {
                $('<button type="button"></button>').attr("data-valeur", this.value).html('<b><i class="fa ' + infos[0] + '" aria-hidden="true"></i>' + echappe(this.text) + "</b><span>" + echappe(infos[1]) + "</span>").appendTo(groupe);
            }
        });
        select_type.attr("hidden", true).after(groupe);
        $("#div_id_type .form-text").hide();
        cartes = groupe.children();
        cartes.on("click", function () {select_type.val(this.dataset.valeur).trigger("change")});
    }
    function maj_types() {
        cartes.each(function () {
            const active = this.dataset.valeur === select_type.val();
            $(this).toggleClass("active", active).attr("aria-pressed", active);
        });
    }

    /* ---------------- Méthode de calcul ---------------- */

    const GROUPES = [
        ["Les plus utilisées", code => ["montant_unique", "qf", "choix", "montant_evenement"].includes(code)],
        ["Selon la date", code => ["montant_unique_date", "qf_date"].includes(code)],
        ["Selon l'horaire ou la durée", code => /^(horaire|duree)_/.test(code) && !/taux|nbre_ind/.test(code)],
        ["Selon le nombre d'individus de la famille", code => /nbre_ind/.test(code)],
        ["Par taux d'effort", code => /taux/.test(code)],
        ["Autres", () => true],
    ];
    function maj_methodes() {
        const actuelle = select_methode.val(), type = select_type.val(), restantes = new Set(methodes.map(methode => methode.code));
        select_methode.empty();
        GROUPES.forEach(([label, filtre]) => {
            const groupe = $("<optgroup>").attr("label", label);
            methodes.forEach(methode => {
                // La méthode enregistrée reste toujours proposée, même si elle n'est pas prévue pour ce type de tarif
                const compatible = type === "EVENEMENT" || methode.tarifs_compatibles.includes(type) || (type === type_initial && methode.code === methode_initiale);
                if (restantes.has(methode.code) && filtre(methode.code)) {
                    restantes.delete(methode.code);
                    if (compatible) {groupe.append($("<option>").val(methode.code).text(methode.label))}
                }
            });
            if (groupe.children().length) {select_methode.append(groupe)}
        });
        select_methode.val(actuelle);
        if (!select_methode.val()) {select_methode.val("montant_unique")}
        select_methode.trigger("change");
    }

    /* ---------------- Conditions ---------------- */

    $(".ta-choix select").each(function () {
        const select = $(this), choix = $('<div class="co-segment" role="group"></div>').attr("aria-labelledby", "label_" + this.name);
        $('<button type="button" data-valeur="TOUS">Sans limite</button><button type="button" data-valeur="SELECTION">Limiter</button>').appendTo(choix);
        const maj = () => choix.children().each(function () {
            const active = this.dataset.valeur === select.val();
            $(this).toggleClass("active", active).attr("aria-pressed", active);
        });
        choix.children().on("click", function () {select.val(this.dataset.valeur).trigger("change")});
        select.attr("hidden", true).after(choix).on("change", maj);
        maj();
    });

    /* ---------------- Contrôle des tranches de QF ---------------- */

    const controle = $('<div class="ta-controle" role="status" hidden></div>');
    $("#div_qf_parametres_tarif").children().first().after(controle);
    function controler() {
        const problemes = [], qf = valeur => formate(valeur, 0);
        const lignes = select_methode.val() === "qf" ? get_lignes().map(ligne => ligne.map(nombre)) : [];
        if (lignes.length === 1 && lignes[0].every(valeur => valeur === null)) {lignes.length = 0}
        lignes.forEach((ligne, index) => {
            const [mini, maxi, montant] = ligne;
            if (mini === null || maxi === null || montant === null) {
                problemes.push("Ligne " + (index + 1) + " : une valeur est manquante ou incorrecte.");
            } else if (mini > maxi) {
                problemes.push("Ligne " + (index + 1) + " : le QF max est inférieur au QF min.");
            }
        });
        if (!problemes.length) {
            const triees = lignes.slice().sort((a, b) => a[0] - b[0]);
            triees.slice(1).forEach((ligne, index) => {
                const fin = triees[index][1];
                // Un écart de 1 est normal (0-400 puis 401-650) : les QF à décimales sont rattachés à la tranche inférieure
                if (ligne[0] - fin > 1) {
                    problemes.push("Aucun montant n'est prévu pour les QF compris entre " + qf(fin) + " et " + qf(ligne[0]) + ".");
                } else if (ligne[0] < fin) {
                    problemes.push("Les tranches " + qf(triees[index][0]) + "-" + qf(fin) + " et " + qf(ligne[0]) + "-" + qf(ligne[1]) + " se chevauchent.");
                }
            });
        }
        controle.prop("hidden", !lignes.length).toggleClass("ta-probleme", problemes.length > 0);
        if (problemes.length) {
            controle.html('<i class="fa fa-exclamation-triangle margin-r-5" aria-hidden="true"></i> ' + problemes.map(echappe).join("<br>"));
        } else {
            controle.html('<i class="fa fa-check margin-r-5" aria-hidden="true"></i> ' + (lignes.length > 1 ? "Les " + lignes.length + " tranches se suivent sans trou ni chevauchement." : "La tranche est correctement renseignée."));
        }
    }

    /* ---------------- Résumé ---------------- */

    function get_resume_montant() {
        const lignes = get_lignes(), methode = select_methode.val();
        if (methode === "montant_unique" && lignes.length) {
            const montant = nombre(lignes[0][0]);
            return Number(lignes[0][1]) ? "montant selon le questionnaire" : (montant !== null ? formate(montant, 2) + " €" : "montant à renseigner");
        }
        if (methode === "qf") {
            const montants = lignes.map(ligne => nombre(ligne[2])).filter(montant => montant !== null);
            if (!montants.length) {return "montants à renseigner"}
            const mini = formate(Math.min(...montants), 2) + " €", maxi = formate(Math.max(...montants), 2) + " €";
            return mini === maxi ? mini : "de " + mini + " à " + maxi + " selon le QF";
        }
        const label = select_methode.find("option:selected").text();
        return label.charAt(0).toLowerCase() + label.slice(1);
    }
    function resumer() {
        const parties = [], debut = $("#id_date_debut").val(), fin = $("#id_date_fin").val(), categories = choisis("#id_categories_tarifs");
        if (select_type.val() !== "EVENEMENT") {
            parties.push(!debut ? "Date de début à renseigner" : (fin ? "Du " + gras(debut) + " au " + gras(fin) : "À partir du " + gras(debut)));
        }
        parties.push((parties.length ? "pour " : "Pour ") + (categories.length ? gras(categories.join(", ")) : "une catégorie à renseigner"));
        if (select_type.val() === "JOURN") {
            const combis = $(".formset_row-journ").filter(function () {return $(this).find('input[name$="-DELETE"]').val() !== "on"}).map((i, ligne) => choisis($(ligne).find('select[name$="-unites"]')).join(" + ")).get().filter(Boolean);
            parties.push(combis.length ? "si " + combis.map(gras).join(" ou ") : "unités à renseigner");
        } else if (select_type.val() !== "EVENEMENT") {
            parties.push(echappe(choisis(select_type).join("").toLowerCase()));
        }
        const nbre = $(".ta-choix select").filter(function () {return this.value === "SELECTION"}).length;
        $("#ta_resume").prop("hidden", false).html("<p>" + parties.join(", ") + " : " + gras(get_resume_montant()) + (nbre ? ' <span class="pr-option">' + nbre + (nbre > 1 ? " conditions" : " condition") + "</span>" : "") + "</p>");
        const onglet = get_onglet($(".ta-condition").first());
        onglet.find(".ta-compteur").remove();
        if (nbre) {onglet.append(' <span class="ta-compteur">' + nbre + "</span>")}
    }

    /* ---------------- Onglets ---------------- */

    const get_onglet = element => form.find('.nav-tabs a[href="#' + element.closest(".tab-pane").attr("id") + '"]');
    const onglets_erreurs = champs_erreurs.map(champ => $("#div_id_" + champ)).concat(form.find(".theformset .alert-danger").get().map(element => $(element)))
        .filter(element => element.closest(".tab-pane").length).map(element => get_onglet(element));
    onglets_erreurs.forEach(onglet => onglet.addClass("ta-onglet-erreur").attr("title", "Cet onglet contient une erreur"));
    if (onglets_erreurs.length) {form.find(".nav-tabs .ta-onglet-erreur").first().tab("show")}

    // Champ obligatoire vide dans un onglet masqué : l'onglet est affiché, sinon le navigateur bloque l'enregistrement sans message
    let invalide = false;
    form.get(0).addEventListener("invalid", function (event) {
        if (invalide) {return}
        invalide = true;
        setTimeout(function () {invalide = false}, 0);
        const pane = $(event.target).closest(".tab-pane");
        if (pane.length && !pane.hasClass("active")) {get_onglet(pane.children().first()).tab("show")}
    }, true);

    /* ---------------- Actualisation ---------------- */

    function actualiser() {
        $(".formset_row-journ").removeClass("ta-ou").filter(function () {return $(this).find('input[name$="-DELETE"]').val() !== "on"}).slice(1).addClass("ta-ou");
        controler();
        resumer();
    }
    select_type.on("change", function () {maj_types(); maj_methodes()});
    maj_types();
    maj_methodes();
    form.on("change input changeDate", ":input", actualiser).on("click", ".add-row-journ, .delete-row-journ", function () {setTimeout(actualiser, 0)});
    actualiser();

    // Le tableau des montants ne signale pas toutes ses modifications (collage, tri, annulation...)
    let dernier_etat = JSON.stringify(get_lignes());
    setInterval(function () {
        const etat = JSON.stringify(get_lignes());
        if (etat !== dernier_etat) {
            dernier_etat = etat;
            actualiser();
        }
    }, 500);
});
