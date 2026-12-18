/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Widget Locations de la page d'accueil */

$(function () {
    "use strict";
    const widget = $("#widget_locations"), modal = $("#modal_accueil_locations"), url = nom => widget.data(nom), contenu = widget.find(".wl-contenu");
    if (!widget.length) return;
    let date = widget.data("date"), requete = null;

    function post(adresse, donnees) {
        return $.ajax({type: "POST", url: adresse, data: Object.assign({csrfmiddlewaretoken: widget.data("csrf")}, donnees), dataType: "json"});
    }
    function erreur(reponse) {
        if (reponse.statusText === "abort") return;
        toastr.error($("<div>").text((reponse.responseJSON && reponse.responseJSON.erreur) || "Une erreur est survenue. Vérifiez votre connexion puis réessayez.").html());
    }
    function charge(parametres) {
        if (requete) requete.abort();
        contenu.attr("aria-busy", "true").css("opacity", 0.5);
        const actuelle = requete = post(url("url"), Object.assign({date: date}, parametres));
        actuelle.done(data => {
            $("#wl_journee").html(data.journee);
            $("#wl_a_traiter").html(data.a_traiter);
            $("#wl_total").text(data.total).prop("hidden", !data.total);
        }).fail(erreur).always(() => {
            if (requete !== actuelle) return;       // une autre date a été demandée entre-temps
            requete = null;
            contenu.attr("aria-busy", "false").css("opacity", 1);
        });
        return actuelle;
    }

    // Calendrier et flèches veille / lendemain
    $("#accueil_locations_date").on("changeDate", ev => {
        const nouvelle = ev.date ? moment(ev.date).format("YYYY-MM-DD") : date;
        if (nouvelle === date) return;
        date = nouvelle;
        widget.find(".wl-lien-date").each(function () {this.href = this.href.replace(/date=[\d-]+/, "date=" + date);});
        widget.find("#wl_onglet_journee").tab("show");
        charge();
    });

    // Clic sur une heure libre : nouvelle location dans le planning
    widget.on("click", ".wl-piste", function (ev) {
        if ($(ev.target).closest(".wl-barre").length) return;
        const frise = $(this).closest(".wl-frise"), min = +frise.data("heure-min"), max = +frise.data("heure-max"), cadre = this.getBoundingClientRect();
        const heure = Math.max(min, Math.min(max - 1, min + Math.floor((ev.clientX - cadre.left) / cadre.width * (max - min))));
        window.location.href = `${url("url-planning")}#date=${date}&produit=${$(this).data("produit")}&heure=${heure}`;
    });
    widget.on("click", ".wl-deplier", function () {
        const ouvert = $(this).closest(".wl-frise").toggleClass("deplie").hasClass("deplie");
        $(this).attr("aria-expanded", ouvert).text($(this).data(ouvert ? "ouvert" : "ferme"));
    });
    widget.on("change", "#wl_signaler", function () {
        const choix = this.checked;
        charge({signaler: choix ? 1 : 0}).fail(() => {this.checked = !choix;});
    });

    // Confirmer ou annuler une option : même fenêtre que dans le planning
    modal.appendTo("body");
    widget.on("click", "[data-action]", function () {
        const bouton = $(this).prop("disabled", true);
        post(url("url-form"), {action: bouton.data("action"), idlocation: bouton.data("location")}).done(data => {
            $("#wl_titre_modal").text(data.titre);
            $("#wl_form").html(data.form_html);
            modal.modal("show");
        }).fail(reponse => {erreur(reponse); charge();}).always(() => bouton.prop("disabled", false));
    });
    modal.on("submit", ev => {
        ev.preventDefault();
        const bouton = modal.find("button[type=submit]").prop("disabled", true);
        $.ajax({type: "POST", url: url("url-valid"), data: modal.find("form").serialize(), dataType: "json"}).done(data => {
            modal.modal("hide");
            toastr.success($("<div>").text(data.message).html());
            charge();
        }).fail(erreur).always(() => bouton.prop("disabled", false));
    }).on("hidden.bs.modal", () => {$("#wl_form").empty();});
});
