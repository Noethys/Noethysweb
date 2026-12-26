// Pointeuse classique : indicateur d'enregistrement (même fonctionnement que la pointeuse compacte).
// Pendant un enregistrement, un voile bloque la saisie et une pastille indique l'état ; après un échec,
// la saisie reste bloquée et l'utilisateur est invité à recharger la pointeuse.

(function () {

    // "repos", "encours" ou "echec"
    var enregistrement = {etat: "repos", minuteur_message: null, focus: null, quitter_autorise: false};

    function saisie_bloquee() {return enregistrement.etat !== "repos"}

    function bloquer_saisie(bloquer) {
        if (bloquer && !document.getElementById("pt_voile").hidden) {return}
        if (bloquer) {
            enregistrement.focus = document.activeElement;
        }
        $("#pt_voile, #pt_barre_attente").prop("hidden", !bloquer);
        $(".app-wrapper").each(function () {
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
        var icones = {encours: "fa-circle-o-notch fa-spin", ok: "fa-check", echec: "fa-exclamation-triangle"};
        $("#pt_pastille").attr("class", "pt-pastille pt-pastille-" + type).prop("hidden", false);
        $("#pt_pastille_icone").attr("class", "fa " + icones[type]);
        $("#pt_pastille_texte").text(texte);
        $("#pt_bouton_recharger").prop("hidden", type !== "echec");
        if (type === "ok") {
            enregistrement.minuteur_message = setTimeout(function () {$("#pt_pastille").prop("hidden", true)}, 1500);
        }
    }

    // Recharge la pointeuse avec la même sélection (date, activité, groupes, options) et l'état réellement enregistré :
    // les paramètres sont renvoyés sans les consommations, mémos et prestations gardés en mémoire.
    function recharger() {
        enregistrement.quitter_autorise = true;
        var donnees = JSON.stringify({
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
        });
        var formulaire = document.getElementById("form-maj");
        $("#donnees").val(donnees);
        $("<input type='hidden' name='type_submit' value='MAJ'>").appendTo(formulaire);
        // Envoi direct, sans le traitement habituel du formulaire (qui y remettrait les saisies en mémoire)
        HTMLFormElement.prototype.submit.call(formulaire);
    }

    // Interface appelée par grille.js (fonctions facturer() et ajax_facturer())
    window.pointeuse_classique = {
        delai_envoi: 300,              // Attente avant l'envoi (1000 ms dans les pages sans pointage)
        delai_max_reponse: 20000,      // Au-delà, l'enregistrement est considéré comme échoué

        debut_enregistrement: function () {
            if (enregistrement.etat === "echec") {return}
            enregistrement.etat = "encours";
            bloquer_saisie(true);
            afficher_message("encours", "Enregistrement…");
        },

        fin_enregistrement: function () {
            // D'autres modifications attendent encore leur envoi, ou un envoi précédent a échoué : on reste bloqué
            if (enregistrement.etat === "echec" || cases_touchees.length > 0) {return}
            enregistrement.etat = "repos";
            bloquer_saisie(false);
            afficher_message("ok", "Enregistré");
        },

        echec_enregistrement: function (reponse) {
            enregistrement.etat = "echec";
            bloquer_saisie(true);
            $("#pt_barre_attente").prop("hidden", true);
            var cause = "L'enregistrement a échoué.";
            if (reponse && reponse.statusText === "timeout") {cause = "Le serveur ne répond pas."}
            if (reponse && reponse.status === 0 && reponse.statusText !== "timeout") {cause = "Connexion perdue."}
            if (reponse && reponse.status === 409 && reponse.responseJSON && reponse.responseJSON.grille_obsolete) {cause = "Les données ont été modifiées par ailleurs."}
            afficher_message("echec", cause + " Rechargez la pointeuse pour vérifier les derniers pointages.");
            $("#pt_bouton_recharger").trigger("focus");
        },
    };

    $(function () {
        $("#pt_bouton_recharger").on("click", recharger);

        // Avertissement si l'on quitte la page avant la fin d'un enregistrement ou après un échec
        $(window).on("beforeunload", function (event) {
            if (saisie_bloquee() && !enregistrement.quitter_autorise) {
                event.preventDefault();
                event.originalEvent.returnValue = "";
                return "";
            }
        });
    });

})();
