/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Formulaire d'une adresse d'expédition : champs selon le moteur, messageries courantes, secrets et email de test */

$(function () {
    const form = $("#adresses_mail_form"), messageries = JSON.parse(document.getElementById("am_messageries").textContent);
    const aide_messagerie = $("#am_aide_messagerie").text(), PORTS = {aucune: 25, starttls: 587, ssl: 465};
    const choix = nom => form.find("input[name=" + nom + "]:checked").val();

    // Seuls les champs du moteur choisi sont affichés et envoyés
    function actualiser_moteur() {
        const moteur = choix("moteur");
        form.find(".am-section").each(function () {$(this).prop("hidden", !this.dataset.moteurs.split(" ").includes(moteur))});
        form.find(".am-section").find("input").each(function () {this.disabled = $(this).closest(".am-section[hidden]").length > 0});
        form.find(".am-secret").each(function () {
            // Un secret enregistré reste masqué tant que l'utilisateur ne demande pas à le modifier
            const masque = this.dataset.enregistre === "1" && this.dataset.moteurInitial === moteur && !this.dataset.modifie;
            $(this).find(".am-verrou, .am-secret-modifier").prop("hidden", !masque);
            $(this).find("input, .am-secret-voir").prop("hidden", masque);
            if (masque) {$(this).find("input").prop("disabled", true)}
        });
        actualiser_limite();
    }

    function actualiser_limite() {
        const active = choix("envoi_lot") === "oui";
        $("#am_limite").prop("hidden", !active);
    }

    function actualiser_expediteur() {
        const adresse = $("#id_adresse").val().trim() || "adresse@exemple.fr", nom = $("#id_nom_adresse").val().trim();
        $("#am_expediteur").text(nom ? nom + " <" + adresse + ">" : adresse);
    }

    // Messagerie reconnue d'après le nom du serveur
    function actualiser_messagerie() {
        const hote = $("#id_hote").val().trim().toLowerCase(), messagerie = messageries.find(item => item.hotes.includes(hote));
        form.find(".am-messageries button").each(function () {
            const active = $(this).text() === (messagerie ? messagerie.label : hote ? "Autre" : "");
            $(this).toggleClass("active", active).attr("aria-pressed", active);
        });
        $("#am_aide_messagerie").text(messagerie && messagerie.aide || aide_messagerie);
    }

    form.find(".am-messageries button").on("click", function () {
        const messagerie = messageries.find(item => item.label === $(this).text());
        if (messagerie) {
            // Un serveur déjà reconnu pour cette messagerie est conservé
            if (!messagerie.hotes.includes($("#id_hote").val().trim().toLowerCase())) {
                $("#id_hote").val(messagerie.hotes[0]);
                $("#id_port").val(messagerie.port);
                $("#am_securite_" + messagerie.securite).prop("checked", true);
            }
            if (!$("#id_utilisateur").val()) {$("#id_utilisateur").val($("#id_adresse").val())}
        } else if (!$(this).hasClass("active")) {
            $("#id_hote").val("").trigger("focus");
        }
        actualiser_messagerie();
    });

    form.find("input[name=moteur]").on("change", function () {
        // Microsoft 365 limite l'envoi à 30 messages par minute et par boîte
        if (this.value === "microsoft365" && choix("envoi_lot") === "non") {
            $("#am_envoi_lot_oui").prop("checked", true);
            $("#id_nbre_mails").val(30);
            $("#id_duree_pause").val(60);
        }
        actualiser_moteur();
    });
    form.find("input[name=envoi_lot]").on("change", actualiser_limite);
    form.find("input[name=securite]").on("change", function () {
        // Le port suit la sécurité, sauf s'il a été personnalisé
        const port = $("#id_port").val();
        if (!port || Object.values(PORTS).includes(Number(port))) {$("#id_port").val(PORTS[this.value])}
    });
    $("#id_adresse, #id_nom_adresse").on("input", actualiser_expediteur);
    $("#id_hote").on("input", actualiser_messagerie);

    form.find(".am-secret-modifier").on("click", function () {
        const secret = $(this).closest(".am-secret");
        secret[0].dataset.modifie = "1";
        actualiser_moteur();
        secret.find("input").trigger("focus");
    });
    form.find(".am-secret-voir").on("click", function () {
        const champ = $(this).closest(".am-secret").find("input"), visible = champ.attr("type") === "text";
        champ.attr("type", visible ? "password" : "text");
        $(this).attr("title", visible ? "Afficher la saisie" : "Masquer la saisie").find("i").toggleClass("fa-eye", visible).toggleClass("fa-eye-slash", !visible);
    });

    function afficher_resultat(texte, classe) {
        $("#am_resultat").prop("hidden", false).attr("class", classe || "").text(texte);
    }

    $("#am_envoyer_test").on("click", function () {
        const bouton = $(this).prop("disabled", true);
        afficher_resultat("Envoi en cours...");
        $.ajax({
            type: "POST",
            url: $("#am_verification").data("url"),
            data: {
                form_adresse: JSON.stringify(form.serializeObject()),
                idadresse: $("#am_idadresse").val(),
                adresse_destination: $("#am_destination").val(),
                csrfmiddlewaretoken: form.find("input[name=csrfmiddlewaretoken]").val(),
            },
        })
            .done(data => afficher_resultat(data.message, data.succes ? "am-succes" : "am-echec"))
            .fail(() => afficher_resultat("Le test n'a pas pu être effectué. Réessayez dans quelques instants.", "am-echec"))
            .always(() => bouton.prop("disabled", false));
    });
    $("#am_destination").on("keydown", function (event) {
        if (event.key === "Enter") {event.preventDefault(); $("#am_envoyer_test").trigger("click")}
    });

    actualiser_moteur();
    actualiser_expediteur();
    actualiser_messagerie();
    if (window.location.hash === "#am_verification") {$("#am_destination").trigger("focus")}
});
