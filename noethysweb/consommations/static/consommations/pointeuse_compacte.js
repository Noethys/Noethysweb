// Pointeuse compacte : affichage en liste pour smartphones et tablettes.
// Le moteur reste celui de grille.js en mode "pointeuse" : les cases (dict_cases) sont créées dans la grille masquée,
// et cette vue ne fait que les afficher et appeler leurs méthodes (contrôles, facturation et enregistrement inchangés).

(function () {
    "use strict";

    var LIBELLES_ETATS = {
        reservation: "Réservé",
        apayer: "À régler",
        present: "Présent",
        absentj: "Abs. justifiée",
        absenti: "Abs. injustifiée",
        attente: "En attente",
        refus: "Refusé",
        demande: "Demande",
    };

    // États proposés dans la fiche (les autres états restent accessibles par le bouton "Détail")
    var ETATS_FICHE = [["present", "Présent"], ["reservation", "Réservation"], ["absentj", "Abs. justifiée"], ["absenti", "Abs. injustifiée"]];

    // vocal : inscriptions trouvées par la recherche vocale (null = pas de filtre vocal)
    var vue = {unite: null, filtre: "tous", recherche: "", vocal: null, fiche: null, reouvrir_fiche: false, pret: false};

    // Pointage par lot : individus décochés (les attendus visibles sont cochés par défaut),
    // dernier lot enregistré (pour le bouton "Annuler") et message à afficher à la fin de l'enregistrement
    var lot = {actif: false, decoches: new Set(), annulation: null, message: null, minuteur_annulation: null};
    var DUREE_ANNULATION_LOT = 10000;

    // Enregistrement : "repos", "encours" ou "echec". Pendant un enregistrement et après un échec, la saisie est bloquée
    // (comme avec la fenêtre "Veuillez patienter" de la pointeuse classique) pour ne perdre aucun pointage.
    var enregistrement = {etat: "repos", minuteur_message: null, focus: null, quitter_autorise: false};
    var rendu_planifie = false;
    var CLE_STOCKAGE_UNITE = "noethysweb_pointeuse_compacte_unite_" + pc_activite;


    // ------------------------------------ Outils ------------------------------------

    function maintenant() {return moment().format("HH:mm")}
    function hhmm(heure) {return heure ? String(heure).substring(0, 5) : ""}
    function normaliser(texte) {return (texte || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()}
    function echapper(texte) {return $("<div>").text(texte === null || texte === undefined ? "" : String(texte)).html()}
    function nom_unite(idunite) {return dict_unites[idunite] ? dict_unites[idunite].nom : ""}

    function get_case(inscription, idunite) {
        return dict_cases[pc_date + "_" + inscription + "_" + idunite] || null;
    }

    // Cases qui portent réellement les consommations : la case elle-même, ou ses cases filles (événements, multihoraires)
    function get_cases_filles(case_tableau) {
        if (!case_tableau) {return []}
        var prefixe = null;
        if (case_tableau.type_case === "evenement") {prefixe = "event_" + case_tableau.key + "_"}
        if (case_tableau.type_case === "multihoraires") {prefixe = "multi_" + case_tableau.key + "_"}
        if (prefixe === null) {return [case_tableau]}
        return Object.keys(dict_cases).filter(function (key) {return key.indexOf(prefixe) === 0}).map(function (key) {return dict_cases[key]});
    }

    function get_consommations(case_tableau) {
        if (!case_tableau) {return []}
        if (case_tableau.type_case === "multihoraires") {return case_tableau.consommations.slice()}
        var liste = [];
        get_cases_filles(case_tableau).forEach(function (case_fille) {liste = liste.concat(case_fille.consommations)});
        return liste;
    }

    // Statut synthétique d'une unité pour un individu : ferme, vide, attendu, present, absentj, absenti, autre
    function get_statut(case_tableau) {
        if (!case_tableau) {return {code: "ferme", conso: null}}
        var consommations = get_consommations(case_tableau);
        var priorites = [["present", "present"], ["reservation", "attendu"], ["apayer", "attendu"], ["absenti", "absenti"], ["absentj", "absentj"],
                         ["attente", "autre"], ["demande", "autre"], ["refus", "autre"]];
        for (var i = 0; i < priorites.length; i++) {
            for (var conso of consommations) {
                if (conso.etat === priorites[i][0]) {return {code: priorites[i][1], conso: conso}}
            }
        }
        return {code: "vide", conso: null};
    }

    function texte_horaires(case_tableau, conso) {
        if (!conso) {return ""}
        if ((case_tableau.type_case === "horaire" || case_tableau.type_case === "multi") && (conso.heure_debut || conso.heure_fin)) {
            return (hhmm(conso.heure_debut) || "?") + "–" + (hhmm(conso.heure_fin) || "?");
        }
        if (case_tableau.type_case === "quantite" && conso.quantite) {return "Qté " + conso.quantite}
        return "";
    }

    // Heure à afficher sur le bouton d'un présent (unité horaire) : l'heure qui n'est pas fixe dans le paramétrage de l'unité.
    // Début fixe (ex : accueil du soir à partir de 17h) : on affiche l'heure de fin. Les deux heures fixes : aucune heure.
    function get_heure_utile(case_tableau, conso) {
        var unite = dict_unites[case_tableau.unite];
        if (!unite.heure_debut_fixe && conso.heure_debut) {
            return {libelle: hhmm(conso.heure_debut), aria: "arrivée à " + hhmm(conso.heure_debut)};
        }
        if (!unite.heure_fin_fixe && conso.heure_fin) {
            return {libelle: "Fin " + hhmm(conso.heure_fin), aria: "fin à " + hhmm(conso.heure_fin)};
        }
        return null;
    }

    // Unité horaire à début fixe et fin libre (ex : accueil du soir) : c'est l'heure de départ qui compte
    function est_unite_depart(case_tableau) {
        if (!case_tableau || case_tableau.type_case !== "horaire") {return false}
        var unite = dict_unites[case_tableau.unite];
        return !!(unite.heure_debut_fixe && !unite.heure_fin_fixe);
    }

    // Unité horaire à fin fixe et début libre (ex : garderie du matin) : c'est l'heure d'arrivée qui compte
    function est_unite_arrivee(case_tableau) {
        if (!case_tableau || case_tableau.type_case !== "horaire") {return false}
        var unite = dict_unites[case_tableau.unite];
        return !!(unite.heure_fin_fixe && !unite.heure_debut_fixe);
    }

    // Pointage d'une arrivée sur une réservation : passage à Présent avec l'heure actuelle (ou l'heure donnée) comme heure de début
    function pointer_arrivee(case_tableau, heure) {
        if (case_tableau.check_compatilites_unites() === false) {return false}
        var unite = dict_unites[case_tableau.unite];
        heure = heure || maintenant();
        if (!verifier_horaires(unite, heure, hhmm(case_tableau.consommations[0].heure_fin), false)) {return false}
        return case_tableau.modifier_conso({etat: "present", heure_debut: heure}, true);
    }

    // Départ à pointer : présent sur une unité à début fixe, et heure de fin prévue pas encore passée
    function depart_a_pointer(case_tableau, statut) {
        return statut.code === "present" && est_unite_depart(case_tableau) && hhmm(statut.conso.heure_fin) > maintenant();
    }

    // Pointage "au départ uniquement" : passage à Présent avec l'heure actuelle comme heure de fin
    function pointer_depart(case_tableau) {
        if (case_tableau.check_compatilites_unites() === false) {return false}
        var unite = dict_unites[case_tableau.unite];
        var heure = maintenant();
        if (!verifier_horaires(unite, hhmm(case_tableau.consommations[0].heure_debut), heure, false)) {return false}
        return case_tableau.modifier_conso({etat: "present", heure_fin: heure}, true);
    }

    function get_memo(inscription) {
        return dict_cases_memos[pc_date + "_" + inscription] || null;
    }

    function verifier_horaires(unite, heure_debut, heure_fin, silencieux) {
        var erreur = null;
        if (!heure_debut || !heure_fin) {erreur = "Les horaires de cette consommation sont incomplets"}
        else if (heure_debut >= heure_fin) {erreur = "L'heure de fin doit être supérieure à l'heure de début"}
        else if (hhmm(unite.heure_debut_min) && heure_debut < hhmm(unite.heure_debut_min)) {erreur = "L'heure de début doit être supérieure ou égale à " + hhmm(unite.heure_debut_min)}
        else if (hhmm(unite.heure_debut_max) && heure_debut > hhmm(unite.heure_debut_max)) {erreur = "L'heure de début doit être inférieure ou égale à " + hhmm(unite.heure_debut_max)}
        else if (hhmm(unite.heure_fin_min) && heure_fin < hhmm(unite.heure_fin_min)) {erreur = "L'heure de fin doit être supérieure ou égale à " + hhmm(unite.heure_fin_min)}
        else if (hhmm(unite.heure_fin_max) && heure_fin > hhmm(unite.heure_fin_max)) {erreur = "L'heure de fin doit être inférieure ou égale à " + hhmm(unite.heure_fin_max)}
        if (erreur && !silencieux) {toastr.error(erreur)}
        return erreur === null;
    }


    // ------------------------------------ Actions ------------------------------------

    // Création d'une consommation dans l'état demandé (mêmes contrôles que Case_xxx.ajouter())
    function creer_consommation(case_tableau, etat) {
        if (case_tableau.dela == "False") {toastr.error("Cette date n'est plus modifiable pour cette unité"); return false}
        if (case_tableau.check_compatilites_unites() === false) {return false}

        var unite = dict_unites[case_tableau.unite];
        var donnees = {etat: etat};

        if (case_tableau.type_case === "event") {
            if (case_tableau.ouvrir_modal_questionnaire()) {return false}
            donnees.evenement = case_tableau.evenement.pk;
            donnees.heure_debut = case_tableau.evenement.heure_debut;
            donnees.heure_fin = case_tableau.evenement.heure_fin;
        } else if (case_tableau.type_case === "horaire" || case_tableau.type_case === "multi") {
            // Pointage d'une arrivée : l'heure de début est l'heure actuelle (sauf si elle est fixe).
            // Pointage "au départ uniquement" d'une unité à début fixe : l'heure de fin est l'heure actuelle.
            var heure_debut = (etat === "present" && !unite.heure_debut_fixe) ? maintenant() : hhmm(unite.heure_debut);
            var heure_fin = (etat === "present" && pc_pointage_horaires === "depart" && est_unite_depart(case_tableau)) ? maintenant() : hhmm(unite.heure_fin);
            if (!verifier_horaires(unite, heure_debut, heure_fin, true)) {
                ouvrir_detail(case_tableau, "ajouter");
                return false;
            }
            donnees.heure_debut = heure_debut;
            donnees.heure_fin = heure_fin;
        } else {
            if (unite.heure_debut) {donnees.heure_debut = unite.heure_debut}
            if (unite.heure_fin) {donnees.heure_fin = unite.heure_fin}
            if (case_tableau.type_case === "quantite") {donnees.quantite = 1}
        }
        case_tableau.creer_conso(donnees);
        return true;
    }

    function appliquer_etat(case_tableau, etat) {
        if (!case_tableau) {return false}
        if (case_tableau.has_conso()) {
            if (case_tableau.consommations[0].etat === etat) {return true}
            return case_tableau.set_etat(etat);
        }
        return creer_consommation(case_tableau, etat);
    }

    function saisir_heure(case_tableau, champ) {
        if (!case_tableau || !case_tableau.has_conso()) {return false}
        var unite = dict_unites[case_tableau.unite];
        if (champ === "heure_debut" && unite.heure_debut_fixe) {toastr.error("L'heure de début est fixe pour cette unité"); return false}
        if (champ === "heure_fin" && unite.heure_fin_fixe) {toastr.error("L'heure de fin est fixe pour cette unité"); return false}
        var conso = case_tableau.consommations[0];
        var heure = maintenant();
        var heure_debut = champ === "heure_debut" ? heure : hhmm(conso.heure_debut);
        var heure_fin = champ === "heure_fin" ? heure : hhmm(conso.heure_fin);
        if (!verifier_horaires(unite, heure_debut, heure_fin, false)) {return false}
        var donnees = {};
        donnees[champ] = heure;
        return case_tableau.modifier_conso(donnees, true);
    }

    // Ouvre une fenêtre de saisie de la grille (détail, horaires) puis revient sur la fiche à sa fermeture
    function ouvrir_detail(case_tableau, action) {
        var lancer = function () {
            if (case_tableau.type_case === "multihoraires") {case_tableau.ajouter()} else {case_tableau.detail(action)}
        };
        if ($("#modal_pc_fiche").hasClass("show")) {
            vue.reouvrir_fiche = true;
            $("#modal_pc_fiche").one("hidden.bs.modal", lancer).modal("hide");
        } else {
            lancer();
        }
    }

    // Bouton principal d'une carte
    function action_carte(inscription) {
        if (saisie_bloquee()) {return}
        var case_tableau = get_case(inscription, vue.unite);
        var statut = get_statut(case_tableau);
        var case_simple = case_tableau && ["unitaire", "horaire", "quantite"].indexOf(case_tableau.type_case) !== -1;
        if (statut.code === "attendu" && case_simple) {
            if (pc_pointage_horaires === "depart" && est_unite_depart(case_tableau)) {
                pointer_depart(case_tableau);
            } else if (est_unite_arrivee(case_tableau)) {
                pointer_arrivee(case_tableau);
            } else {
                case_tableau.set_etat("present");
            }
        } else if (depart_a_pointer(case_tableau, statut)) {
            saisir_heure(case_tableau, "heure_fin");
        } else if (statut.code !== "ferme") {
            ouvrir_fiche(inscription);
        }
    }


    // ------------------------------------ Affichage des cartes ------------------------------------

    function rendre_carte($carte) {
        var inscription = $carte.data("inscription");
        var case_tableau = get_case(inscription, vue.unite);
        var statut = get_statut(case_tableau);
        var nom = $.trim($carte.find(".pc-nom").text());
        var $bouton = $carte.find(".pc-action");
        var libelle, aria, icone = "";

        if (statut.code === "ferme") {
            libelle = "Fermé";
            aria = nom + " : " + nom_unite(vue.unite) + " non disponible";
        } else if (statut.code === "vide") {
            libelle = "+ Ajouter";
            aria = "Ajouter une consommation " + nom_unite(vue.unite) + " pour " + nom;
        } else if (statut.code === "attendu") {
            libelle = "Pointer";
            var au_depart = pc_pointage_horaires === "depart" && est_unite_depart(case_tableau);
            aria = "Pointer " + (au_depart ? "le départ" : "l'arrivée") + " de " + nom + " (" + nom_unite(vue.unite) + ")";
        } else if (depart_a_pointer(case_tableau, statut)) {
            libelle = "Départ";
            icone = "<i class='fa fa-sign-out' aria-hidden='true'></i> ";
            aria = "Pointer le départ de " + nom + ", présent (" + nom_unite(vue.unite) + ")";
        } else {
            var heure = (statut.code === "present" && case_tableau.type_case === "horaire") ? get_heure_utile(case_tableau, statut.conso) : null;
            libelle = heure ? heure.libelle : LIBELLES_ETATS[statut.conso.etat];
            if (statut.code === "present") {icone = "<i class='fa fa-check' aria-hidden='true'></i> "}
            aria = nom + " : " + LIBELLES_ETATS[statut.conso.etat] + (heure ? ", " + heure.aria : "") + " (" + nom_unite(vue.unite) + "). Ouvrir la fiche";
        }

        $bouton.removeClass(function (index, classes) {return (classes.match(/pc-statut-\S+/g) || []).join(" ")})
            .addClass("pc-statut-" + (depart_a_pointer(case_tableau, statut) ? "depart" : statut.code))
            .prop("disabled", statut.code === "ferme")
            .attr("aria-label", aria)
            .html(icone + echapper(libelle));
        $carte.attr("data-statut", statut.code);
        var eligible = est_eligible_lot(case_tableau, statut);
        $carte.attr("data-lot", eligible ? "oui" : "non");
        var coche = lot.actif && eligible && !lot.decoches.has(String(inscription));
        $carte.toggleClass("pc-lot-coche", coche).find(".pc-lot-case input").prop("checked", coche).prop("disabled", !eligible);
        // Parti : présent sur une unité du soir dont l'heure de fin (départ pointé) est passée
        $carte.attr("data-parti", (statut.code === "present" && est_unite_depart(case_tableau) && !depart_a_pointer(case_tableau, statut)) ? "oui" : "non");

        // Étiquettes des autres unités du jour et du mémo
        var etiquettes = "";
        pc_unites_visibles.forEach(function (idunite) {
            if (idunite === vue.unite) {return}
            var statut_autre = get_statut(get_case(inscription, idunite));
            if (["ferme", "vide"].indexOf(statut_autre.code) !== -1) {return}
            var libelle_unite = dict_unites[idunite].abrege || dict_unites[idunite].nom;
            var texte_etat = LIBELLES_ETATS[statut_autre.conso.etat];
            etiquettes += "<span class='pc-etiquette" + (statut_autre.code === "present" ? " pc-etiquette-present" : "") + "' title='" + echapper(nom_unite(idunite) + " : " + texte_etat) + "'>"
            etiquettes += echapper(libelle_unite) + "<span class='visually-hidden'> : " + echapper(texte_etat) + "</span></span>";
        });
        var memo = get_memo(inscription);
        if (memo && memo.texte) {
            etiquettes += "<span class='pc-etiquette pc-etiquette-memo' title='" + echapper(memo.texte) + "'>Mémo<span class='visually-hidden'> : " + echapper(memo.texte) + "</span></span>";
        }
        $carte.find(".pc-autres").html(etiquettes);
    }

    // L'unité affichée est-elle une unité du soir (horaire, début fixe, fin libre) ?
    function unite_affichee_soir() {
        var unite = dict_unites[vue.unite];
        return !!(unite && unite.type === "Horaire" && unite.heure_debut_fixe && !unite.heure_fin_fixe);
    }

    function rendre_compteurs() {
        var nbre = {attendu: 0, present: 0, absent: 0, partis: 0};
        $(".pc-carte").each(function () {
            var code = this.getAttribute("data-statut");
            if (code === "attendu") {nbre.attendu += 1}
            if (code === "present") {nbre.present += 1}
            if (code === "present" && this.getAttribute("data-parti") === "oui") {nbre.partis += 1}
            if (code === "absentj" || code === "absenti") {nbre.absent += 1}
        });
        var total = nbre.attendu + nbre.present + nbre.absent;
        var soir = unite_affichee_soir();
        if (!soir) {nbre.partis = 0}
        var sur_place = nbre.present - nbre.partis;
        var taux = total ? Math.round(nbre.present / total * 100) : 0;
        var taux_partis = total ? Math.round(nbre.partis / total * 100) : 0;
        $("#pc_nb_presents").text(nbre.present);
        $("#pc_nb_total").text(total);
        $("#pc_nb_attendus").text(nbre.attendu + (nbre.attendu > 1 ? " attendus" : " attendu"));
        $("#pc_nb_absents").text(nbre.absent + (nbre.absent > 1 ? " absents" : " absent"));
        $("#pc_progression").attr("aria-valuenow", taux).attr("aria-valuetext", taux + " % de présents" + (soir ? ", dont " + nbre.partis + " partis" : ""));
        $("#pc_progression_barre").css("width", (taux - taux_partis) + "%");
        $("#pc_progression_partis").css("width", taux_partis + "%");

        // Le soir : présents encore sur place et présents partis
        $("#pc_compteurs_soir").prop("hidden", !soir);
        $("#pc_nb_surplace").text(sur_place);
        $("#pc_nb_partis").text(nbre.partis);
        $("#pc_libelle_partis").text(nbre.partis > 1 ? "partis" : "parti");
    }

    function appliquer_filtres() {
        var recherche = normaliser(vue.recherche);
        var nbre_visibles = 0;
        var lettres = {};
        $(".pc-carte").each(function () {
            var code = this.getAttribute("data-statut");
            var visible = true;
            if (recherche && normaliser(this.getAttribute("data-recherche")).indexOf(recherche) === -1) {visible = false}
            if (vue.vocal && !vue.vocal.has(String(this.getAttribute("data-inscription")))) {visible = false}
            if (vue.filtre === "attendus" && code !== "attendu") {visible = false}
            if (vue.filtre === "presents" && code !== "present") {visible = false}
            if (vue.filtre === "absents" && code !== "absentj" && code !== "absenti") {visible = false}
            if (vue.filtre === "surplace" && !(code === "present" && this.getAttribute("data-parti") !== "oui")) {visible = false}
            if (vue.filtre === "partis" && !(code === "present" && this.getAttribute("data-parti") === "oui")) {visible = false}
            this.hidden = !visible;
            if (visible) {
                nbre_visibles += 1;
                lettres[normaliser(this.getAttribute("data-lettre")).toUpperCase()] = true;
            }
        });
        $("#pc_vide").prop("hidden", nbre_visibles > 0 || $(".pc-carte").length === 0);
        if ($(".pc-carte").length === 0) {$("#pc_vide").prop("hidden", false)}
        $(".pc-index-lettre").each(function () {
            this.disabled = !(this.getAttribute("data-lettre") in lettres);
        });
        rendre_lot();
    }

    function rendre_tout() {
        $(".pc-carte").each(function () {rendre_carte($(this))});
        rendre_compteurs();
        appliquer_filtres();
        if (vue.fiche !== null && $("#modal_pc_fiche").hasClass("show")) {rendre_fiche()}
    }

    function planifier_rendu() {
        if (!vue.pret || rendu_planifie) {return}
        rendu_planifie = true;
        window.requestAnimationFrame(function () {
            rendu_planifie = false;
            rendre_tout();
        });
    }

    function choisir_filtre(filtre) {
        vue.filtre = filtre;
        $(".pc-filtre").each(function () {
            this.setAttribute("aria-pressed", this.getAttribute("data-filtre") === filtre ? "true" : "false");
        });
    }

    function selectionner_unite(idunite, choix_utilisateur) {
        vue.unite = idunite;
        lot.decoches.clear();
        // Filtres "Sur place" et "Partis" : uniquement pour les unités du soir
        var soir = unite_affichee_soir();
        $(".pc-filtre-soir").prop("hidden", !soir);
        if (!soir && (vue.filtre === "surplace" || vue.filtre === "partis")) {choisir_filtre("tous")}
        $(".pc-onglet").each(function () {
            this.setAttribute("aria-pressed", parseInt(this.getAttribute("data-unite")) === idunite ? "true" : "false");
        });
        if (choix_utilisateur) {
            try {localStorage.setItem(CLE_STOCKAGE_UNITE, JSON.stringify({unite: idunite, date: pc_date, horodatage: Date.now()}))} catch (e) {}
        }
        rendre_tout();
    }

    // Un choix d'unité fait à la main reste prioritaire pendant 30 minutes (rechargement après les paramètres, bouton Recharger...)
    var DUREE_MEMORISATION_UNITE = 30 * 60 * 1000;

    function minutes(heure) {
        var morceaux = hhmm(heure).split(":");
        return morceaux.length === 2 ? parseInt(morceaux[0]) * 60 + parseInt(morceaux[1]) : null;
    }

    // L'unité est-elle ouverte ce jour pour au moins un individu affiché ?
    function unite_ouverte(idunite) {
        return $(".pc-carte").toArray().some(function (carte) {return get_case(carte.getAttribute("data-inscription"), idunite) !== null});
    }

    // Unité la plus pertinente selon l'heure actuelle et les heures par défaut des unités :
    // 1. une unité en cours (la plus courte si plusieurs se chevauchent, ex : Repas plutôt que Journée),
    // 2. sinon l'unité la plus proche dans le temps : celle qui va commencer ou celle qui vient de se terminer.
    // Les unités sans heures par défaut ou fermées ce jour sont ignorées.
    function get_unite_selon_heure() {
        var maintenant_min = minutes(maintenant());
        var candidates = pc_unites_visibles.filter(function (idunite) {
            var unite = dict_unites[idunite];
            return unite && minutes(unite.heure_debut) !== null && minutes(unite.heure_fin) !== null && unite_ouverte(idunite);
        });
        var meilleure = null, meilleur_score = null;
        candidates.forEach(function (idunite) {
            var debut = minutes(dict_unites[idunite].heure_debut);
            var fin = minutes(dict_unites[idunite].heure_fin);
            var score;
            if (debut <= maintenant_min && maintenant_min <= fin) {
                score = fin - debut - 100000;                   // En cours : toujours prioritaire, la plus courte d'abord
            } else if (maintenant_min < debut) {
                score = debut - maintenant_min;                 // À venir : écart avant le début
            } else {
                score = maintenant_min - fin;                   // Terminée : écart depuis la fin
            }
            if (meilleur_score === null || score < meilleur_score) {
                meilleure = idunite;
                meilleur_score = score;
            }
        });
        return meilleure;
    }

    // Unité sélectionnée à l'ouverture : choix récent de l'utilisateur, sinon selon l'heure, sinon la première unité ouverte
    function get_unite_defaut() {
        try {
            var memoire = JSON.parse(localStorage.getItem(CLE_STOCKAGE_UNITE));
            if (memoire && memoire.date === pc_date && Date.now() - memoire.horodatage < DUREE_MEMORISATION_UNITE && pc_unites_visibles.indexOf(memoire.unite) !== -1) {
                return memoire.unite;
            }
        } catch (e) {}
        var selon_heure = get_unite_selon_heure();
        if (selon_heure !== null) {return selon_heure}
        var ouvertes = pc_unites_visibles.filter(unite_ouverte);
        if (ouvertes.length) {return ouvertes[0]}
        return pc_unites_visibles.length ? pc_unites_visibles[0] : null;
    }


    // ------------------------------------ Fiche d'un individu ------------------------------------

    function html_ligne(case_tableau, titre) {
        var conso = case_tableau.has_conso() ? case_tableau.consommations[0] : null;
        var etat_texte = conso ? LIBELLES_ETATS[conso.etat] : "Aucune consommation";
        var horaires = texte_horaires(case_tableau, conso);
        if (horaires) {etat_texte += " · " + horaires}

        var html = "<div class='pc-ligne'>";
        html += "<div class='pc-ligne-entete'>" + (titre ? "<span class='pc-ligne-titre'>" + echapper(titre) + "</span>" : "") + "<span class='pc-ligne-etat'>" + echapper(etat_texte) + "</span></div>";
        html += "<div class='pc-etats' role='group' aria-label='" + echapper("État : " + (titre || nom_unite(case_tableau.unite))) + "'>";
        ETATS_FICHE.forEach(function (etat) {
            var actif = conso && conso.etat === etat[0];
            html += "<button type='button' class='pc-etat' data-key='" + echapper(case_tableau.key) + "' data-etat='" + etat[0] + "' aria-pressed='" + (actif ? "true" : "false") + "'>" + etat[1] + "</button>";
        });
        html += "</div><div class='pc-ligne-actions'>";
        if (conso && (case_tableau.type_case === "horaire" || case_tableau.type_case === "multi")) {
            // Les boutons ne sont proposés que pour les heures modifiables
            var unite = dict_unites[case_tableau.unite];
            if (!unite.heure_debut_fixe) {
                html += "<button type='button' data-key='" + echapper(case_tableau.key) + "' data-action='arrivee'><i class='fa fa-sign-in' aria-hidden='true'></i> Arrivée maintenant</button>";
            }
            if (!unite.heure_fin_fixe) {
                html += "<button type='button' data-key='" + echapper(case_tableau.key) + "' data-action='depart'><i class='fa fa-sign-out' aria-hidden='true'></i> Départ maintenant</button>";
            }
        }
        html += "<button type='button' data-key='" + echapper(case_tableau.key) + "' data-action='detail'><i class='fa fa-pencil' aria-hidden='true'></i> Détail…</button>";
        html += "</div></div>";
        return html;
    }

    function rendre_fiche() {
        var inscription = vue.fiche;
        var $carte = $(".pc-carte[data-inscription='" + inscription + "']");
        $("#pc_fiche_titre").text($.trim($carte.find(".pc-nom").text()));
        $("#pc_fiche_infos").text($.trim($carte.find(".pc-infos").text()));
        $("#pc_fiche_avatar").attr("class", $carte.find(".pc-avatar").attr("class")).html($carte.find(".pc-avatar").html());
        $("#pc_fiche_badges").empty().append($carte.find(".badges_informations").clone());

        var html = "";
        pc_unites_visibles.forEach(function (idunite) {
            var case_tableau = get_case(inscription, idunite);
            html += "<section class='pc-fiche-unite'><h3>" + echapper(nom_unite(idunite)) + "</h3>";
            if (!case_tableau) {
                html += "<p class='pc-ferme'>Non disponible ce jour pour cet individu.</p>";
            } else if (case_tableau.type_case === "evenement") {
                var evenements = get_cases_filles(case_tableau);
                if (!evenements.length) {html += "<p class='pc-ferme'>Aucun événement ce jour.</p>"}
                evenements.forEach(function (case_event) {html += html_ligne(case_event, case_event.evenement.nom)});
            } else if (case_tableau.type_case === "multihoraires") {
                var plages = get_cases_filles(case_tableau);
                var nbre_conso = 0;
                plages.forEach(function (case_multi) {
                    if (case_multi.has_conso() || plages.length === 1) {
                        html += html_ligne(case_multi, case_multi.has_conso() ? "Plage horaire" : "Nouvelle plage");
                        if (case_multi.has_conso()) {nbre_conso += 1}
                    }
                });
                if (nbre_conso > 0) {
                    html += "<button type='button' class='pc-ajouter-plage' data-key='" + echapper(case_tableau.key) + "' data-action='ajouter_plage'><i class='fa fa-plus' aria-hidden='true'></i> Ajouter une plage</button>";
                }
            } else {
                html += html_ligne(case_tableau, null);
            }
            html += "</section>";
        });
        if (!pc_unites_visibles.length) {html = "<p class='pc-ferme'>Aucune unité n'est ouverte à cette date.</p>"}

        // Conserve le focus du bouton actif après le rafraîchissement
        var focus = document.activeElement && $.contains(document.getElementById("pc_fiche_corps"), document.activeElement) ? document.activeElement : null;
        var focus_etat = focus ? focus.getAttribute("data-etat") || focus.getAttribute("data-action") : null;
        var focus_index = focus ? $("#pc_fiche_corps button").index(focus) : -1;
        $("#pc_fiche_corps").html(html);
        if (focus_index !== -1) {
            var $nouveau = $("#pc_fiche_corps button").eq(focus_index);
            if ($nouveau.length && ($nouveau.attr("data-etat") || $nouveau.attr("data-action")) === focus_etat) {$nouveau.trigger("focus")}
        }

        var memo = get_memo(inscription);
        var $memo = $("#pc_fiche_memo");
        if (!$memo.is(":focus")) {$memo.val(memo && memo.texte ? memo.texte : "")}
        $memo.prop("disabled", !memo);
    }

    function ouvrir_fiche(inscription) {
        vue.fiche = inscription;
        rendre_fiche();
        $("#modal_pc_fiche").modal("show");
    }


    // ------------------------------------ Indicateur d'enregistrement ------------------------------------

    function saisie_bloquee() {return enregistrement.etat !== "repos"}

    function bloquer_saisie(bloquer) {
        if (bloquer && !document.getElementById("pc_voile").hidden) {return}
        if (bloquer) {
            enregistrement.focus = document.activeElement;
        }
        $("#pc_voile, #pc_barre_attente").prop("hidden", !bloquer);
        $(".pc-app, #modal_pc_fiche").each(function () {
            this.inert = bloquer;
            this.setAttribute("aria-busy", bloquer ? "true" : "false");
        });
        if (!bloquer && enregistrement.focus && document.body.contains(enregistrement.focus)) {
            try {enregistrement.focus.focus({preventScroll: true})} catch (e) {}
            enregistrement.focus = null;
        }
    }

    function afficher_message(type, texte) {
        clearTimeout(enregistrement.minuteur_message);
        var icones = {encours: "fa-circle-o-notch fa-spin", ok: "fa-check", lot: "fa-check", echec: "fa-exclamation-triangle"};
        $("#pc_pastille").attr("class", "pc-pastille pc-pastille-" + (type === "lot" ? "ok" : type)).prop("hidden", false);
        $("#pc_pastille_icone").attr("class", "fa " + icones[type]);
        $("#pc_pastille_texte").text(texte);
        $("#pc_bouton_recharger").prop("hidden", type !== "echec");
        $("#pc_bouton_annuler_lot").prop("hidden", type !== "lot");
        if (type === "ok") {
            enregistrement.minuteur_message = setTimeout(function () {$("#pc_pastille").prop("hidden", true)}, 1500);
        }
        if (type === "lot") {
            // Le bouton "Annuler" reste proposé quelques secondes après un pointage par lot
            enregistrement.minuteur_message = setTimeout(function () {
                $("#pc_pastille").prop("hidden", true);
                lot.annulation = null;
            }, DUREE_ANNULATION_LOT);
        }
    }

    // Interface appelée par grille.js (fonctions facturer() et ajax_facturer())
    window.pointeuse_compacte = {
        delai_envoi: 300,              // Attente avant l'envoi (1000 ms dans les autres pages)
        delai_max_reponse: 20000,      // Au-delà, l'enregistrement est considéré comme échoué

        debut_enregistrement: function () {
            if (enregistrement.etat === "echec") {return}
            lot.annulation = null;      // Le bouton "Annuler" d'un pointage par lot n'est plus proposé après une autre saisie
            enregistrement.etat = "encours";
            bloquer_saisie(true);
            afficher_message("encours", "Enregistrement…");
        },

        fin_enregistrement: function () {
            // D'autres modifications attendent encore leur envoi, ou un envoi précédent a échoué : on reste bloqué
            if (enregistrement.etat === "echec" || cases_touchees.length > 0) {return}
            enregistrement.etat = "repos";
            bloquer_saisie(false);
            if (lot.message) {
                afficher_message(lot.annulation ? "lot" : "ok", lot.message);
                lot.message = null;
            } else {
                afficher_message("ok", "Enregistré");
            }
        },

        echec_enregistrement: function (reponse) {
            enregistrement.etat = "echec";
            lot.annulation = null;
            lot.message = null;
            bloquer_saisie(true);
            $("#pc_barre_attente").prop("hidden", true);
            var cause = "L'enregistrement a échoué.";
            if (reponse && reponse.statusText === "timeout") {cause = "Le serveur ne répond pas."}
            if (reponse && reponse.status === 0 && reponse.statusText !== "timeout") {cause = "Connexion perdue."}
            if (reponse && reponse.status === 409 && reponse.responseJSON && reponse.responseJSON.grille_obsolete) {cause = "Les données ont été modifiées par ailleurs."}
            afficher_message("echec", cause + " Rechargez la page pour vérifier les derniers pointages.");
            $("#pc_bouton_recharger").trigger("focus");
        },
    };


    // ------------------------------------ Pointage par lot ------------------------------------

    // Un individu peut être pointé par lot s'il est attendu (réservation) sur une unité simple (unitaire, horaire, quantité)
    function est_eligible_lot(case_tableau, statut) {
        return statut.code === "attendu" && ["unitaire", "horaire", "quantite"].indexOf(case_tableau.type_case) !== -1;
    }

    // L'unité affichée est-elle une unité horaire à fin fixe et début libre (ex : garderie du matin) ?
    function unite_affichee_arrivee() {
        var unite = dict_unites[vue.unite];
        return !!(unite && unite.type === "Horaire" && unite.heure_fin_fixe && !unite.heure_debut_fixe);
    }

    function get_nom_carte(carte) {return $.trim($(carte).find(".pc-nom").text())}

    // Cartes concernées : attendus visibles (la recherche et les filtres servent de sélection)
    function get_cartes_lot() {
        return $(".pc-carte[data-lot='oui']").filter(function () {return !this.hidden}).toArray();
    }

    function get_cartes_cochees() {
        return get_cartes_lot().filter(function (carte) {return !lot.decoches.has(String(carte.getAttribute("data-inscription")))});
    }

    function texte_pointer(nbre) {
        return "Pointer " + nbre + (nbre > 1 ? " présents" : " présent");
    }

    function rendre_lot() {
        if (!lot.actif) {return}
        var nbre_lot = get_cartes_lot().length;
        var nbre_coches = get_cartes_cochees().length;
        $("#pc_lot_unite").text(nom_unite(vue.unite));
        $("#pc_lot_compteur").text(nbre_lot ? nbre_coches + " sur " + nbre_lot + (nbre_lot > 1 ? " attendus cochés" : " attendu coché") : "Aucun individu attendu à pointer");
        $("#pc_lot_valider").prop("disabled", nbre_coches === 0);
        $("#pc_lot_valider_texte").text(texte_pointer(nbre_coches));
    }

    function activer_mode_lot(activer) {
        if (activer && saisie_bloquee()) {return}
        if (activer && !get_cartes_lot().length) {
            toastr.info("Aucun individu attendu n'est à pointer sur l'unité " + nom_unite(vue.unite) + ".");
            return;
        }
        lot.actif = activer;
        lot.decoches.clear();
        $("body").toggleClass("pc-mode-lot", activer);
        rendre_tout();
        if (activer) {
            $("#pc_lot_titre").trigger("focus");
        } else {
            $("#pc_bouton_lot").trigger("focus");
        }
    }

    function cocher_carte(carte, cocher) {
        var inscription = String(carte.getAttribute("data-inscription"));
        if (cocher) {lot.decoches.delete(inscription)} else {lot.decoches.add(inscription)}
        $(carte).toggleClass("pc-lot-coche", cocher).find(".pc-lot-case input").prop("checked", cocher);
        rendre_lot();
    }

    // Exécute une fonction de grille.js en récupérant ses messages au lieu de les afficher un par un
    function capturer_messages(fonction) {
        var messages = {erreurs: [], avertissements: []};
        var erreur = toastr.error, avertissement = toastr.warning;
        toastr.error = function (texte) {messages.erreurs.push(texte)};
        toastr.warning = function (texte) {messages.avertissements.push(texte)};
        var resultat;
        try {resultat = fonction()} finally {
            toastr.error = erreur;
            toastr.warning = avertissement;
        }
        return {resultat: resultat, messages: messages};
    }

    function liste_noms(cartes, maximum) {
        var noms = cartes.slice(0, maximum).map(get_nom_carte);
        if (cartes.length > maximum) {noms.push("et " + (cartes.length - maximum) + " autre" + (cartes.length - maximum > 1 ? "s" : ""))}
        return noms.join(", ");
    }

    function ouvrir_confirmation_lot() {
        if (saisie_bloquee()) {return}
        var cochees = get_cartes_cochees();
        if (!cochees.length) {return}
        var unite = dict_unites[vue.unite];
        var nbre = cochees.length;
        var html = "<p class='pc-lot-resume'><strong>" + nbre + (nbre > 1 ? " individus</strong> vont être pointés présents" : " individu</strong> va être pointé présent");
        html += " sur l'unité <strong>" + echapper(nom_unite(vue.unite)) + "</strong>.</p>";

        if (unite_affichee_arrivee()) {
            // Arrivée libre : choix de l'heure d'arrivée
            html += "<fieldset class='pc-lot-heure'><legend>Heure d'arrivée</legend>";
            html += "<label class='pc-lot-choix'><input type='radio' name='pc_lot_heure' value='maintenant' checked> Maintenant <span>" + maintenant() + "</span></label>";
            if (hhmm(unite.heure_debut)) {
                html += "<label class='pc-lot-choix'><input type='radio' name='pc_lot_heure' value='defaut'> Heure par défaut de l'unité <span>" + hhmm(unite.heure_debut) + "</span></label>";
            }
            html += "</fieldset>";
        } else if (unite_affichee_soir()) {
            html += "<p class='pc-lot-note'><i class='fa fa-clock-o' aria-hidden='true'></i>";
            html += hhmm(unite.heure_debut) ? "Arrivée à " + hhmm(unite.heure_debut) + " (heure fixe de l'unité). " : "";
            html += "Les départs se pointeront ensuite un par un avec le bouton « Départ ».</p>";
        }

        var decochees = get_cartes_lot().filter(function (carte) {return cochees.indexOf(carte) === -1});
        if (decochees.length) {
            html += "<p class='pc-lot-exclus'><strong>Non cochés, restent attendus :</strong> " + echapper(liste_noms(decochees, 8)) + "</p>";
        }
        var masques = $(".pc-carte[data-lot='oui']").filter(function () {return this.hidden}).length;
        if (masques) {
            html += "<p class='pc-lot-exclus'>" + masques + (masques > 1 ? " autres attendus sont masqués" : " autre attendu est masqué") + " par la recherche ou les filtres et ne seront pas pointés.</p>";
        }
        $("#pc_lot_confirmation_corps").html(html);
        $("#pc_lot_confirmer_texte").text(texte_pointer(nbre));
        $("#modal_pc_lot").modal("show");
    }

    function photo_conso(case_tableau) {
        var conso = case_tableau.consommations[0];
        return {etat: conso.etat, heure_debut: conso.heure_debut, heure_fin: conso.heure_fin};
    }

    // Pointe une carte : mêmes règles que le bouton "Pointer" de la carte (sauf le pointage au départ, non proposé par lot)
    function pointer_case_lot(case_tableau, choix_heure) {
        if (est_unite_arrivee(case_tableau)) {
            var heure = choix_heure === "defaut" ? hhmm(dict_unites[case_tableau.unite].heure_debut) : maintenant();
            return pointer_arrivee(case_tableau, heure);
        }
        return case_tableau.set_etat("present");
    }

    function executer_lot() {
        if (saisie_bloquee() || !lot.actif) {return}
        var choix_heure = $("input[name='pc_lot_heure']:checked").val() || "maintenant";
        var cochees = get_cartes_cochees();
        var annulation = [], refus = [], avertissements = [];

        cochees.forEach(function (carte) {
            var case_tableau = get_case(carte.getAttribute("data-inscription"), vue.unite);
            if (!case_tableau || !case_tableau.has_conso()) {return}
            var avant = photo_conso(case_tableau);
            var retour = capturer_messages(function () {return pointer_case_lot(case_tableau, choix_heure)});
            retour.messages.avertissements.forEach(function (texte) {if (avertissements.indexOf(texte) === -1) {avertissements.push(texte)}});
            if (retour.resultat) {
                annulation.push({key: case_tableau.key, avant: avant, apres: photo_conso(case_tableau)});
            } else {
                refus.push({nom: get_nom_carte(carte), raison: retour.messages.erreurs[0] || "Pointage impossible"});
            }
        });

        $("#modal_pc_lot").modal("hide");
        lot.actif = false;
        lot.decoches.clear();
        $("body").removeClass("pc-mode-lot");

        if (annulation.length) {
            lot.annulation = annulation;
            lot.message = annulation.length + (annulation.length > 1 ? " individus pointés présents" : " individu pointé présent");
            if (saisie_bloquee()) {
                // Le focus revient sur le bouton "Par lot" à la fin de l'enregistrement
                enregistrement.focus = document.getElementById("pc_bouton_lot");
            } else {
                afficher_message("lot", lot.message);
                lot.message = null;
            }
        }
        avertissements.forEach(function (texte) {toastr.warning(texte)});
        rendre_tout();

        if (refus.length) {
            var html = "<p class='pc-lot-resume'>" + (annulation.length ? "<strong>" + annulation.length + "</strong> pointé" + (annulation.length > 1 ? "s" : "") + ", " : "");
            html += "<strong>" + refus.length + "</strong> non pointé" + (refus.length > 1 ? "s" : "") + " :</p><ul class='pc-lot-refus'>";
            refus.forEach(function (item) {html += "<li><strong>" + echapper(item.nom) + "</strong> : " + echapper(item.raison) + "</li>"});
            html += "</ul>";
            $("#pc_lot_compte_rendu_corps").html(html);
            $("#modal_pc_lot_compte_rendu").modal("show");
        }
    }

    // Annulation du dernier lot : retour à l'état d'origine des consommations qui n'ont pas été modifiées depuis
    function annuler_lot() {
        if (saisie_bloquee() || !lot.annulation) {return}
        var nbre = 0;
        lot.annulation.forEach(function (item) {
            var case_tableau = dict_cases[item.key];
            if (!case_tableau || !case_tableau.has_conso()) {return}
            var actuel = photo_conso(case_tableau);
            if (actuel.etat !== item.apres.etat || actuel.heure_debut !== item.apres.heure_debut || actuel.heure_fin !== item.apres.heure_fin) {return}
            capturer_messages(function () {return case_tableau.modifier_conso(item.avant, true)});
            nbre += 1;
        });
        lot.annulation = null;
        if (nbre && saisie_bloquee()) {
            lot.message = "Pointage par lot annulé";
        } else {
            clearTimeout(enregistrement.minuteur_message);
            $("#pc_pastille").prop("hidden", true);
        }
    }


    // ------------------------------------ Branchement sur grille.js ------------------------------------

    // Rafraîchit la vue à chaque mise à jour d'une case ou d'un mémo de la grille masquée
    [Case_standard, Case_multihoraires].forEach(function (classe) {
        var maj_affichage = classe.prototype.maj_affichage;
        classe.prototype.maj_affichage = function () {
            var resultat = maj_affichage.apply(this, arguments);
            planifier_rendu();
            return resultat;
        };
    });
    ["set_memo", "importe_memo"].forEach(function (methode) {
        var fonction = Case_memo.prototype[methode];
        Case_memo.prototype[methode] = function () {
            var resultat = fonction.apply(this, arguments);
            planifier_rendu();
            return resultat;
        };
    });

    // ------------------------------------ Recherche vocale ------------------------------------

    function get_individus_vocal() {
        return $(".pc-carte").toArray().map(function (carte) {
            return {id: String(carte.getAttribute("data-inscription")), prenom: carte.getAttribute("data-prenom") || ""};
        });
    }

    function maj_bouton_effacer() {
        $("#pc_recherche_effacer").prop("hidden", !$("#pc_recherche").val());
    }

    function afficher_retour_vocal(texte, erreur) {
        $("#pc_micro_retour").text(texte || "").toggleClass("pc-micro-retour-erreur", !!erreur);
    }

    function resultat_vocal(individus, texte) {
        if (!individus.length) {
            afficher_retour_vocal(texte ? "« " + texte + " » : aucun prénom correspondant." : "Aucun prénom reconnu. Parlez après l'appui, puis relâchez.", true);
            return;
        }
        // Filtre sur les inscriptions trouvées, la recherche texte affiche les prénoms entendus
        var prenoms = [];
        individus.forEach(function (individu) {if (prenoms.indexOf(individu.prenom) === -1) {prenoms.push(individu.prenom)}});
        vue.vocal = new Set(individus.map(function (individu) {return individu.id}));
        vue.recherche = "";
        $("#pc_recherche").val(prenoms.join(", "));
        maj_bouton_effacer();
        appliquer_filtres();

        var $visibles = $(".pc-carte").filter(function () {return !this.hidden});
        afficher_retour_vocal($visibles.length + ($visibles.length > 1 ? " individus trouvés" : " individu trouvé") + " : " + prenoms.join(", "));
        if ($visibles.length === 0) {
            afficher_retour_vocal(prenoms.join(", ") + " : masqué par le filtre « " + $(".pc-filtre[aria-pressed='true']").text() + " ».", true);
        }
        // Un seul individu : mise en évidence et focus sur son bouton d'action
        if ($visibles.length === 1) {
            var $carte = $visibles.first();
            $carte[0].scrollIntoView({block: "center", behavior: "smooth"});
            $carte.addClass("pc-surbrillance");
            setTimeout(function () {$carte.removeClass("pc-surbrillance")}, 1500);
            var cible = $carte.find(".pc-action:enabled, .pc-plus")[0];
            if (cible) {cible.focus({preventScroll: true})}
        }
    }

    var CLE_VOCAL_UTILISEE = "pc_recherche_vocale_utilisee";

    function memoriser_vocal_utilise() {
        try {localStorage.setItem(CLE_VOCAL_UTILISEE, "oui")} catch (erreur) {}
    }

    function vocal_deja_utilise() {
        try {return localStorage.getItem(CLE_VOCAL_UTILISEE) === "oui"} catch (erreur) {return false}
    }

    function initialiser_recherche_vocale() {
        var config = pc_recherche_vocale;
        var bouton = document.getElementById("pc_micro");
        if (!bouton) {return}

        // Modèle absent : le bouton ouvre la proposition d'installation
        if (!config.installe) {
            bouton.setAttribute("aria-haspopup", "dialog");
            bouton.setAttribute("aria-label", "Recherche vocale : installer le modèle de reconnaissance vocale");
            bouton.title = "Recherche vocale : modèle à installer";
            bouton.addEventListener("click", ouvrir_modal_modele_vocal);
            return;
        }

        if (!window.isSecureContext || !navigator.mediaDevices || !window.WebAssembly) {
            bouton.title = "Recherche vocale indisponible : connexion HTTPS et navigateur récent nécessaires";
            bouton.addEventListener("click", function () {
                afficher_retour_vocal("La recherche vocale nécessite une connexion sécurisée (HTTPS) et un navigateur récent.", true);
            });
            return;
        }

        var nbre_individus = $(".pc-carte").length;
        var vocal = new PointeuseVocale({
            url_vosk: config.url_vosk,
            url_modele: config.url_modele,
            url_vocabulaire: config.url_vocabulaire,
            individus: get_individus_vocal(),
            on_resultat: resultat_vocal,
            on_partiel: function (texte) {afficher_retour_vocal("J'entends : " + texte + "...")},
            on_etat: function (etat) {
                bouton.setAttribute("aria-busy", etat === "chargement" ? "true" : "false");
                bouton.setAttribute("aria-pressed", etat === "ecoute" ? "true" : "false");
                bouton.classList.toggle("pc-micro-chargement", etat === "chargement");
                bouton.classList.toggle("pc-micro-ecoute", etat === "ecoute");
                bouton.classList.toggle("pc-micro-erreur", etat === "erreur");
                $(bouton).find("i").attr("class", "fa " + ({chargement: "fa-circle-o-notch fa-spin", erreur: "fa-microphone-slash"}[etat] || "fa-microphone"));
                bouton.title = {
                    chargement: "Recherche vocale : chargement du modèle...",
                    erreur: "Recherche vocale indisponible : cliquer pour réessayer",
                }[etat] || "Maintenir appuyé et dire un prénom";
                if (etat === "ecoute") {afficher_retour_vocal("J'écoute...")}
                if (etat === "erreur") {afficher_retour_vocal("Recherche vocale indisponible : micro refusé ou modèle non chargé.", true)}
            },
        });

        // Premier appui (ou appui après une erreur) : chargement du moteur et du modèle, sans écoute
        bouton.addEventListener("pointerdown", function (e) {
            if (vocal.etat === "inactif" || vocal.etat === "erreur") {
                e.stopImmediatePropagation();
                charger_vocal(vocal);
                return;
            }
            // Liste des individus mise à jour si des cartes ont été ajoutées
            if ($(".pc-carte").length !== nbre_individus) {
                nbre_individus = $(".pc-carte").length;
                vocal.set_individus(get_individus_vocal());
            }
        }, true);
        bouton.addEventListener("keydown", function (e) {
            if ((e.key === " " || e.key === "Enter") && (vocal.etat === "inactif" || vocal.etat === "erreur")) {
                e.preventDefault();
                e.stopImmediatePropagation();
                if (!e.repeat) {charger_vocal(vocal)}
            }
        }, true);
        vocal.brancher_bouton(bouton);
        window.pointeuse_vocale = vocal;

        // Déjà utilisée sur cet appareil : préchargement (le modèle est dans le cache du navigateur)
        if (vocal_deja_utilise()) {vocal.charger().catch(function () {})}
    }

    function charger_vocal(vocal) {
        afficher_retour_vocal(vocal_deja_utilise() ? "Chargement du modèle vocal..." : "Première utilisation : chargement du modèle vocal (environ 45 Mo)...");
        vocal.charger().then(function () {
            memoriser_vocal_utilise();
            afficher_retour_vocal("Recherche vocale prête : maintenez le bouton appuyé et dites un prénom.");
        }).catch(function () {});
    }

    // ------------------------------- Installation du modèle vocal -------------------------------

    var suivi_installation = null;

    function afficher_avancement_installation(etat) {
        var pourcentage = Math.max(0, Math.min(100, etat.progression || 0));
        $("#pc_modele_vocal_avancement").prop("hidden", false);
        $("#pc_modele_vocal_barre").attr("aria-valuenow", pourcentage).find(".progress-bar").css("width", pourcentage + "%")
            .toggleClass("bg-danger", etat.etat === "erreur").toggleClass("bg-success", etat.etat === "installe");
        $("#pc_modele_vocal_message").text(etat.message || "").toggleClass("pc-micro-retour-erreur", etat.etat === "erreur");
    }

    function traiter_etat_installation(etat) {
        if (etat.etat === "installation") {
            $("#pc_modele_vocal_proposition").prop("hidden", true);
            $("#pc_modele_vocal_installer").prop("disabled", true).html('<i class="fa fa-circle-o-notch fa-spin margin-r-5" aria-hidden="true"></i>Installation...');
            // Fermer la fenêtre n'interrompt pas l'installation, qui se poursuit sur le serveur
            $("#pc_modele_vocal_annuler").html('<i class="fa fa-close margin-r-5" aria-hidden="true"></i>Fermer').attr("title", "L'installation se poursuit en arrière-plan");
            afficher_avancement_installation(etat);
            clearTimeout(suivi_installation);
            suivi_installation = setTimeout(suivre_installation, 1000);
        } else if (etat.etat === "installe") {
            clearTimeout(suivi_installation);
            afficher_avancement_installation({etat: "installe", progression: 100, message: "Modèle installé. Rechargement de la page..."});
            $("#pc_modele_vocal_installer, #pc_modele_vocal_annuler, #pc_modele_vocal_fermer_x").prop("disabled", true);
            // Rechargement : la page doit être servie avec les autorisations nécessaires au moteur vocal
            setTimeout(function () {window.location.reload()}, 1500);
        } else if (etat.etat === "inconnu" || (etat.etat === "absent" && $("#pc_modele_vocal_installer").prop("disabled"))) {
            // État momentanément illisible pendant l'installation : nouvelle demande
            clearTimeout(suivi_installation);
            suivi_installation = setTimeout(suivre_installation, 1000);
        } else if (etat.etat === "erreur") {
            clearTimeout(suivi_installation);
            afficher_avancement_installation(etat);
            $("#pc_modele_vocal_proposition").prop("hidden", false);
            $("#pc_modele_vocal_installer").prop("disabled", false).html('<i class="fa fa-refresh margin-r-5" aria-hidden="true"></i>Réessayer');
        }
    }

    function suivre_installation() {
        $.ajax({type: "GET", url: pc_recherche_vocale.url_etat, dataType: "json", success: traiter_etat_installation,
            error: function () {suivi_installation = setTimeout(suivre_installation, 3000)}});
    }

    function ouvrir_modal_modele_vocal() {
        $("#modal_pc_modele_vocal").modal("show");
        // Une installation lancée par un autre utilisateur est peut-être en cours ou terminée
        suivre_installation();
    }

    function installer_modele_vocal() {
        $("#pc_modele_vocal_installer").prop("disabled", true);
        afficher_avancement_installation({etat: "installation", progression: 0, message: "Démarrage de l'installation..."});
        $.ajax({
            type: "POST", url: pc_recherche_vocale.url_installer, dataType: "json",
            data: {csrfmiddlewaretoken: pc_recherche_vocale.csrf},
            success: traiter_etat_installation,
            error: function (xhr) {
                traiter_etat_installation({etat: "erreur", progression: 0, message: xhr.status === 403 ?
                    "Seul un administrateur peut installer le modèle." : "Le serveur n'a pas pu lancer l'installation."});
            },
        });
    }

    // Photo introuvable ou illisible côté navigateur : remplacement par les initiales
    function avatar_initiales(img) {
        var $avatar = $(img).closest(".pc-avatar-photo");
        if (!$avatar.length) {return}
        var idindividu = parseInt($avatar.closest(".pc-carte").attr("data-individu")) || 0;
        $avatar.removeClass("pc-avatar-photo").addClass("pc-av-" + (idindividu % 4)).text($avatar.attr("data-initiales") || "?");
    }
    // L'événement "error" ne remonte pas : écoute en phase de capture, dès le chargement du script
    document.addEventListener("error", function (event) {
        if (event.target && event.target.tagName === "IMG") {avatar_initiales(event.target)}
    }, true);

    $(function () {
        // Images déjà en erreur avant le chargement du script
        $(".pc-avatar-photo img").each(function () {
            if (this.complete && this.naturalWidth === 0) {avatar_initiales(this)}
        });

        // Couleur des avatars
        $(".pc-carte").each(function () {
            $(this).find(".pc-avatar:not(.pc-avatar-photo)").addClass("pc-av-" + (parseInt(this.getAttribute("data-individu")) % 4));
        });

        // Un ajout dans les fenêtres de la grille se fait par défaut à l'état "Présent"
        $("#mode_saisie").val("present");

        // Onglets des unités
        $(".pc-onglet").on("click", function () {selectionner_unite(parseInt(this.getAttribute("data-unite")), true)});

        // Filtres et recherche
        $(".pc-filtre").on("click", function () {
            choisir_filtre(this.getAttribute("data-filtre"));
            appliquer_filtres();
        });
        $("#pc_recherche").on("input", function () {
            vue.recherche = this.value;
            vue.vocal = null;
            maj_bouton_effacer();
            appliquer_filtres();
        });

        // Croix d'effacement de la recherche (texte saisi ou prénoms de la recherche vocale)
        $("#pc_recherche_effacer").on("click", function () {
            $("#pc_recherche").val("");
            vue.recherche = "";
            vue.vocal = null;
            afficher_retour_vocal("");
            maj_bouton_effacer();
            appliquer_filtres();
            $("#pc_recherche").trigger("focus");
        });

        // Le champ n'est plus dans un label : un appui sur la zone (loupe, marges) donne le focus au champ
        $(".pc-recherche").on("click", function (event) {
            if (!$(event.target).closest("input, button").length) {
                $("#pc_recherche").trigger("focus");
            }
        });


        // Index alphabétique
        $(".pc-index-lettre").on("click", function () {
            var lettre = this.getAttribute("data-lettre");
            var $carte = $(".pc-carte").filter(function () {
                return !this.hidden && normaliser(this.getAttribute("data-lettre")).toUpperCase() === lettre;
            }).first();
            if ($carte.length) {
                $carte[0].scrollIntoView({block: "start", behavior: "smooth"});
                $carte.addClass("pc-surbrillance");
                setTimeout(function () {$carte.removeClass("pc-surbrillance")}, 900);
                var cible = $carte.find(".pc-action:enabled, .pc-plus")[0];
                if (cible) {cible.focus({preventScroll: true})}
            }
        });

        // Cartes
        $("#pc_liste").on("click", ".pc-action", function () {
            action_carte($(this).closest(".pc-carte").data("inscription"));
        });
        $("#pc_liste").on("click", ".pc-plus", function () {
            ouvrir_fiche($(this).closest(".pc-carte").data("inscription"));
        });

        // Appui long sur une carte : ouverture de la fiche
        var minuteur_appui = null;
        $("#pc_liste").on("touchstart", ".pc-carte", function () {
            if (lot.actif) {return}
            var inscription = $(this).data("inscription");
            minuteur_appui = setTimeout(function () {
                minuteur_appui = "declenche";
                ouvrir_fiche(inscription);
            }, 550);
        });
        $("#pc_liste").on("touchend touchmove touchcancel", ".pc-carte", function (e) {
            if (minuteur_appui === "declenche" && e.type === "touchend") {e.preventDefault()}
            if (minuteur_appui !== "declenche") {clearTimeout(minuteur_appui)}
            minuteur_appui = null;
        });

        // Pointage par lot
        $("#pc_bouton_lot").on("click", function () {activer_mode_lot(true)});
        $("#pc_lot_quitter").on("click", function () {activer_mode_lot(false)});
        $("#pc_lot_valider").on("click", ouvrir_confirmation_lot);
        $("#pc_lot_confirmer").on("click", executer_lot);
        $("#pc_bouton_annuler_lot").on("click", annuler_lot);
        $("#pc_lot_tout_cocher, #pc_lot_tout_decocher").on("click", function () {
            var cocher = this.id === "pc_lot_tout_cocher";
            get_cartes_lot().forEach(function (carte) {cocher_carte(carte, cocher)});
        });
        $("#pc_liste").on("change", ".pc-lot-case input", function () {
            cocher_carte($(this).closest(".pc-carte")[0], this.checked);
        });
        // En mode lot, un appui n'importe où sur la carte coche ou décoche l'individu
        $("#pc_liste").on("click", ".pc-carte", function (e) {
            if (!lot.actif || this.getAttribute("data-lot") !== "oui" || $(e.target).closest(".pc-lot-case").length) {return}
            cocher_carte(this, !$(this).find(".pc-lot-case input").prop("checked"));
        });
        $("#modal_pc_lot_compte_rendu").on("hidden.bs.modal", function () {$("#pc_bouton_lot").trigger("focus")});

        // Actions de la fiche
        $("#pc_fiche_corps").on("click", "button[data-key]", function () {
            if (saisie_bloquee()) {return}
            var case_tableau = dict_cases[this.getAttribute("data-key")];
            if (!case_tableau) {return}
            var etat = this.getAttribute("data-etat");
            var action = this.getAttribute("data-action");
            if (etat) {appliquer_etat(case_tableau, etat)}
            if (action === "arrivee") {saisir_heure(case_tableau, "heure_debut")}
            if (action === "depart") {saisir_heure(case_tableau, "heure_fin")}
            if (action === "detail") {ouvrir_detail(case_tableau, case_tableau.has_conso() ? "modifier" : "ajouter")}
            if (action === "ajouter_plage") {ouvrir_detail(case_tableau, "ajouter")}
        });

        // Mémo de la fiche (enregistré immédiatement par grille.js en mode pointeuse)
        $("#pc_fiche_memo").on("change", function () {
            var memo = get_memo(vue.fiche);
            if (memo && (memo.texte || "") !== this.value) {memo.set_memo(this.value)}
        });

        // Retour sur la fiche après une saisie dans une fenêtre de la grille
        $("#modal_saisir_detail, #modal_saisir_horaires").on("hidden.bs.modal", function () {
            if (vue.reouvrir_fiche) {
                vue.reouvrir_fiche = false;
                rendre_fiche();
                $("#modal_pc_fiche").modal("show");
            }
        });
        $("#modal_pc_fiche").on("hidden.bs.modal", function () {
            if (!vue.reouvrir_fiche) {
                $(".pc-carte[data-inscription='" + vue.fiche + "'] .pc-plus").trigger("focus");
                vue.fiche = null;
            }
        });

        // Rechargement après un échec : retour à l'état réel enregistré avec la même sélection
        // (date, activité, groupes, classes, options). Les paramètres sont renvoyés en POST, sans les
        // consommations, mémos et prestations gardés en mémoire : un simple GET perdrait les filtres.
        $("#pc_bouton_recharger").on("click", function () {
            enregistrement.quitter_autorise = true;
            var formulaire = document.getElementById("form-maj");
            if (!formulaire) {
                window.location.href = pc_url_recharger;
                return;
            }
            $("#donnees").val(JSON.stringify({
                "individus": Get_individus(),
                "periode": Get_periode(),
                "activite": Get_activite(),
                "ancienne_activite": selection_activite,
                "groupes": Get_groupes(),
                "classes": Get_classes(),
                "mode_parametres": Get_mode_parametres(),
                "consommations": {},
                "memos": {},
                "options": Get_options(),
                "suppressions": {"consommations": [], "prestations": [], "memos": []},
                "prestations": {},
            }));
            $("<input type='hidden' name='type_submit' value='MAJ'>").appendTo(formulaire);
            // Envoi direct, sans le traitement habituel du formulaire (qui y remettrait les saisies en mémoire)
            HTMLFormElement.prototype.submit.call(formulaire);
        });

        // Avertissement si l'on quitte la page avant la fin d'un enregistrement ou après un échec
        $(window).on("beforeunload", function (event) {
            if (saisie_bloquee() && !enregistrement.quitter_autorise) {
                event.preventDefault();
                event.originalEvent.returnValue = "";
                return "";
            }
        });

        // Rafraîchissement chaque minute (les boutons "Départ" dépendent de l'heure actuelle)
        setInterval(planifier_rendu, 60000);

        // Recherche vocale (option "Recherche vocale des prénoms") : une erreur ne doit pas bloquer la pointeuse
        if (typeof pc_recherche_vocale !== "undefined") {
            try {
                if (!window.PointeuseVocale) {throw new Error("pointeuse_vocale.js non chargé")}
                initialiser_recherche_vocale();
                $("#pc_modele_vocal_installer").on("click", installer_modele_vocal);
                $("#modal_pc_modele_vocal").on("hidden.bs.modal", function () {clearTimeout(suivi_installation)});
            } catch (erreur) {
                console.error("Recherche vocale indisponible :", erreur);
                $("#pc_micro").prop("disabled", true).attr("title", "Recherche vocale indisponible").find("i").attr("class", "fa fa-microphone-slash");
            }
        }

        // Premier affichage
        vue.pret = true;
        var unite_defaut = get_unite_defaut();
        if (unite_defaut !== null) {selectionner_unite(unite_defaut)} else {rendre_tout()}
    });

})();
