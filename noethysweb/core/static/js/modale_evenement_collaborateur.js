//  Copyright (c) 2019-2026 Ivan LUCAS.
//  Noethysweb, application de gestion multi-activités.
//  Distribué sous licence GNU GPL.

// Fonctions communes à la fenêtre de saisie d'un évènement collaborateur
// (planning général et planning individuel : template collaborateurs/modale_evenement.html)

window.Modale_evt_collab = (function() {
    "use strict";

    function Echapper(texte) {
        return String(texte === null || texte === undefined ? "" : texte).replace(/[&<>"']/g, function(c) {
            return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c];
        });
    }
    function Pad(n) { return (n < 10 ? "0" : "") + n; }
    function Heure(m) { m = ((m % 1440) + 1440) % 1440; return Pad(Math.floor(m / 60)) + ":" + Pad(m % 60); }

    function Duree(minutes) {
        // 210 -> "3 h 30", 60 -> "1 h", 45 -> "45 min"
        var signe = minutes < 0 ? "-" : "";
        minutes = Math.round(Math.abs(minutes));
        var h = Math.floor(minutes / 60), m = minutes % 60;
        if (!h) { return signe + m + " min"; }
        return signe + h + " h" + (m ? " " + Pad(m) : "");
    }

    function Lire_date(id) {
        // Date saisie dans un sélecteur de date Noethysweb (JJ/MM/AAAA), renvoyée au format AAAA-MM-JJ ("" si invalide)
        var valeur = $.trim($("#" + id).val() || "");
        var m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(valeur);
        if (!m) { return /^\d{4}-\d{2}-\d{2}$/.test(valeur) ? valeur : ""; }
        var j = +m[1], mois = +m[2], a = +m[3], d = new Date(Date.UTC(a, mois - 1, j));
        if (d.getUTCFullYear() !== a || d.getUTCMonth() !== mois - 1 || d.getUTCDate() !== j) { return ""; }
        return a + "-" + Pad(mois) + "-" + Pad(j);
    }

    function Ecrire_date(id, iso) {
        // Écrit une date AAAA-MM-JJ dans un sélecteur de date Noethysweb
        var texte = iso ? iso.substr(8, 2) + "/" + iso.substr(5, 2) + "/" + iso.substr(0, 4) : "";
        var $champ = $("#" + id).val(texte);
        if ($champ.data("datepicker")) { $champ.datepicker("update", texte); }
    }

    function Html_initiales(prenom, nom, couleur, petit) {
        // Pastille aux initiales du collaborateur (même rendu que dans les lignes du planning)
        var initiales = ((prenom || "").charAt(0) + (nom || "").charAt(0)).toUpperCase();
        return "<span class='pl-avatar" + (petit ? " petit" : "") + "' style='background:" + Echapper(couleur || "#1d6fb8") + "' aria-hidden='true'>" + Echapper(initiales) + "</span>";
    }

    function Entete(p, options) {
        // options : {titre, sous_titre}
        $("#" + p + "_modal_evt_titre").text(options.titre || "Évènement");
        $("#" + p + "_evt_soustitre").text(options.sous_titre || "");
    }

    function Maj_duree(p, minutes) {
        var $duree = $("#" + p + "_evt_duree");
        if (minutes === null || minutes === undefined || minutes <= 0) { $duree.prop("hidden", true).text(""); return; }
        $duree.prop("hidden", false).text(Duree(minutes));
    }

    function Maj_realise(p, prevu, realise) {
        // Badge d'écart entre le réalisé et le prévu, affiché dans l'en-tête de la section repliable
        var $ecart = $("#" + p + "_evt_ecart");
        if (realise === null || realise === undefined || prevu === null || prevu === undefined) {
            $ecart.attr("class", "pl-evt-ecart neutre").text("non saisies");
            return;
        }
        var ecart = realise - prevu;
        $ecart.attr("class", "pl-evt-ecart" + (ecart ? " ecart" : " ok")).text(ecart ? "Écart " + (ecart > 0 ? "+" : "") + Duree(ecart) : "Conforme au prévu");
    }

    function Ouvrir_realise(p, ouvrir) {
        $("#" + p + "_evt_realise_bouton").attr("aria-expanded", String(!!ouvrir));
        $("#" + p + "_evt_realise_corps").prop("hidden", !ouvrir);
    }

    function Afficher_date_fin(p, afficher) {
        $("#" + p + "_evt_multi").prop("checked", !!afficher);
        $("#" + p + "_evt_date_fin_groupe").prop("hidden", !afficher);
    }

    function Frise(p, options) {
        // Frise de la journée du collaborateur
        // options : {jour, titre, resume, courant: {s, e, couleur} ou null, autres: [{s, e, couleur, libelle, conflit}]}
        var $frise = $("#" + p + "_evt_frise");
        var jour = options.jour;
        if (jour === null || jour === undefined || isNaN(jour)) { $frise.prop("hidden", true).empty(); return; }
        var debut_jour = jour * 1440, fin_jour = debut_jour + 1440;
        var tous = (options.autres || []).concat(options.courant ? [options.courant] : []);

        // Plage affichée : 7h-19h par défaut, élargie aux évènements de la journée
        var mini = 7 * 60, maxi = 19 * 60;
        tous.forEach(function(evt) {
            mini = Math.min(mini, Math.max(0, evt.s - debut_jour));
            maxi = Math.max(maxi, Math.min(1440, evt.e - debut_jour));
        });
        mini = Math.floor(mini / 60) * 60;
        maxi = Math.ceil(maxi / 60) * 60;
        var etendue = maxi - mini;
        var pas = etendue > 16 * 60 ? 240 : (etendue > 12 * 60 ? 180 : 120);

        function Position(evt) {
            var s = Math.max(evt.s, debut_jour) - debut_jour, e = Math.min(evt.e, fin_jour) - debut_jour;
            return "left:" + ((s - mini) / etendue * 100).toFixed(2) + "%;width:" + Math.max(0.6, (e - s) / etendue * 100).toFixed(2) + "%;";
        }

        var description = [];
        var html = "<div class='pl-evt-frise-entete'><strong>" + Echapper(options.titre || "") + "</strong><span>" + Echapper(options.resume || "") + "</span></div>";
        html += "<div class='pl-evt-frise-piste'>";
        (options.autres || []).forEach(function(evt) {
            if (evt.e <= debut_jour || evt.s >= fin_jour) { return; }
            var texte = (evt.libelle ? evt.libelle + " " : "") + Heure(evt.s) + "–" + Heure(evt.e);
            description.push(texte + (evt.conflit ? " (chevauchement)" : ""));
            html += "<div class='pl-evt-frise-barre autre" + (evt.conflit ? " conflit" : "") + "' style='" + Position(evt) + "' title='" + Echapper(texte) + "'><span>" + Echapper(texte) + "</span></div>";
        });
        if (options.courant && options.courant.e > debut_jour && options.courant.s < fin_jour) {
            description.push("cet évènement " + Heure(options.courant.s) + "–" + Heure(options.courant.e));
            html += "<div class='pl-evt-frise-barre courant' style='" + Position(options.courant) + "background:" + Echapper(options.courant.couleur || "#3c8dbc") + ";'><span>Cet évènement</span></div>";
        }
        html += "</div><div class='pl-evt-frise-axe'>";
        for (var m = mini; m <= maxi; m += pas) {
            html += "<span style='left:" + ((m - mini) / etendue * 100).toFixed(2) + "%'>" + (m === 1440 ? "24" : Math.floor(m / 60)) + "h</span>";
        }
        html += "</div>";
        $frise.prop("hidden", false).attr("aria-label", (options.titre || "") + " : " + (description.length ? description.join(", ") : "aucun évènement")).html(html);
    }

    function Libelles_select2($modal) {
        // Clic sur le libellé d'une liste select2 : ouvre la liste select2 au lieu de la liste native masquée
        $modal.on("click", "label[for]", function(e) {
            var $select = $("#" + this.getAttribute("for"));
            if (!$select.is("select") || !$select.data("select2")) { return; }
            e.preventDefault();
            if (!$select.prop("disabled")) { $select.select2("open"); }
        });
    }

    function Brancher(p, rappel) {
        // Comportements communs : case "Se termine un autre jour", section repliable du réalisé
        Libelles_select2($("#" + p + "_modal_evt"));
        $("#" + p + "_evt_multi").on("change", function() {
            $("#" + p + "_evt_date_fin_groupe").prop("hidden", !this.checked);
            if (this.checked && !Lire_date(p + "_evt_date_fin")) { Ecrire_date(p + "_evt_date_fin", Lire_date(p + "_evt_date")); }
            if (rappel) { rappel(); }
        });
        $("#" + p + "_evt_realise_bouton").on("click", function() {
            Ouvrir_realise(p, this.getAttribute("aria-expanded") !== "true");
        });
        $("#" + p + "_evt_realise_copier").on("click", function() {
            $("#" + p + "_evt_rdebut").val($("#" + p + "_evt_debut").val());
            $("#" + p + "_evt_rfin").val($("#" + p + "_evt_fin").val());
            if (rappel) { rappel(); }
        });
    }

    return {Echapper: Echapper, Duree: Duree, Html_initiales: Html_initiales, Lire_date: Lire_date, Ecrire_date: Ecrire_date, Entete: Entete, Maj_duree: Maj_duree, Maj_realise: Maj_realise,
            Ouvrir_realise: Ouvrir_realise, Afficher_date_fin: Afficher_date_fin, Frise: Frise, Brancher: Brancher, Libelles_select2: Libelles_select2};
})();
