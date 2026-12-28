//  Copyright (c) 2019-2021 Ivan LUCAS.
//  Noethysweb, application de gestion multi-activités.
//  Distribué sous licence GNU GPL.

// Frise de correspondance entre les semaines d'une période et les semaines du cycle des modèles de planning,
// avec choix de la semaine de départ. Utilisée par le planning général, le planning individuel et les pages "Appliquer un modèle".
//
// var frise = FriseModelesPlanning({conteneur: "#id", url: "...", csrf: "...", parametres: function() { return {modeles: [1, 2], dates: ["2026-11-16", ...]}; }});
// Options facultatives : titre (false pour masquer le titre "Correspondance des semaines"), change(), affichage(visible).
// frise.maj(); frise.departs(); frise.reinitialiser();

(function() {
    var STYLE = "" +
        ".fmp {margin-top: 6px;}" +
        ".fmp-titre {font-weight: 600; font-size: 13px; margin: 8px 0 5px;}" +
        ".fmp-modele {border: 1px solid #e2e6ec; border-radius: 10px; overflow: hidden; margin-bottom: 8px;}" +
        ".fmp-entete {display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; padding: 8px 12px; background: #f6f8fb; font-size: 13px;}" +
        ".fmp-badge {font-size: 11px; font-weight: 700; background: #eeedfe; color: #3c3489; border-radius: 10px; padding: 2px 8px;}" +
        ".fmp-depart {display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-left: auto; color: #5b6472;}" +
        ".fmp-segment {display: inline-flex; padding: 2px; gap: 2px; border-radius: 8px; background: #e8edf2;}" +
        ".fmp-segment button {border: 0; border-radius: 6px; padding: 3px 12px; background: none; color: #1f2937; font-size: 12px; cursor: pointer;}" +
        ".fmp-segment button.active {background: #fff; font-weight: 700; box-shadow: 0 1px 2px rgba(0, 0, 0, 0.15);}" +
        ".fmp-segment button:focus-visible {outline: 2px solid #3c8dbc; outline-offset: 1px;}" +
        ".fmp-semaines {display: flex; gap: 6px; padding: 10px 12px; overflow-x: auto; margin: 0; list-style: none;}" +
        ".fmp-sem {flex: 1 0 96px; min-width: 96px; border-radius: 8px; padding: 6px 4px; text-align: center; line-height: 1.25;}" +
        ".fmp-date {display: block; font-size: 11px; opacity: 0.9;}" +
        ".fmp-nom {display: block; font-size: 14px; font-weight: 700;}" +
        ".fmp-s1 {background: #3c8dbc; color: #fff;} .fmp-s2 {background: #bcd9ec; color: #1d4f6d;} .fmp-s3 {background: #7fb6d6; color: #0f3a55;} .fmp-s4 {background: #e3eff7; color: #1d4f6d;}" +
        ".fmp-vac {background: repeating-linear-gradient(45deg, #faeeda, #faeeda 4px, #fac775 4px, #fac775 6px); color: #633806;}" +
        ".fmp-sem {cursor: default;}" +
        ".fmp-sem:hover, .fmp-sem:focus, .fmp-sem.fmp-actif {outline: none; box-shadow: 0 0 0 3px #1d4f6d;}" +
        ".fmp-infobulle {position: fixed; z-index: 2000; width: 400px; max-width: calc(100vw - 16px); background: #fff; color: #1f2937; border: 1px solid #e2e6ec; border-radius: 12px; box-shadow: 0 14px 34px rgba(15, 23, 42, 0.28); font-size: 13px; pointer-events: none;}" +
        ".fmp-infobulle[hidden] {display: none;}" +
        ".fmp-ib-tete {display: flex; align-items: center; gap: 8px; padding: 10px 14px; border-bottom: 1px solid #eef0f3;}" +
        ".fmp-ib-semaine {font-size: 11px; font-weight: 700; border-radius: 10px; padding: 2px 8px;}" +
        ".fmp-ib-total {margin-left: auto; font-weight: 700; color: #1d4f6d;}" +
        ".fmp-ib-corps {padding: 8px 14px 10px;}" +
        ".fmp-ib-ligne {display: grid; grid-template-columns: 62px minmax(0, 1fr) 48px; gap: 8px; align-items: center; padding: 3px 0;}" +
        ".fmp-ib-axe {position: relative; height: 14px; font-size: 10px; color: #5b6472;}" +
        ".fmp-ib-axe span {position: absolute; transform: translateX(-50%);} .fmp-ib-axe span:first-child {transform: none;} .fmp-ib-axe span:last-child {transform: translateX(-100%);}" +
        ".fmp-ib-piste {position: relative; height: 16px; background: #f6f8fb; border-radius: 4px; overflow: hidden;}" +
        ".fmp-ib-barre {position: absolute; top: 2px; bottom: 2px; border-radius: 3px;}" +
        ".fmp-ib-jour {font-weight: 700; white-space: nowrap;} .fmp-ib-jour small {display: block; font-weight: 400; font-size: 10px; color: #b45309;}" +
        ".fmp-ib-duree {text-align: right; font-weight: 600; color: #1d4f6d;}" +
        ".fmp-ib-vide .fmp-ib-jour, .fmp-ib-vide .fmp-ib-duree {color: #9aa4b2;}" +
        ".fmp-ib-legende {display: flex; flex-wrap: wrap; gap: 4px 12px; margin-top: 6px; font-size: 11px; color: #5b6472;}" +
        ".fmp-ib-legende i {display: inline-block; width: 8px; height: 8px; border-radius: 2px; margin-right: 4px;}" +
        ".fmp-alerte {display: flex; gap: 8px; align-items: flex-start; background: #fff7ed; color: #7c2d12; border-radius: 8px; padding: 8px 12px; margin-top: 6px; font-size: 13px;}";

    function Injecter_style() {
        if (document.getElementById("fmp_style")) { return; }
        var style = document.createElement("style");
        style.id = "fmp_style";
        style.textContent = STYLE;
        document.head.appendChild(style);
    }

    function Echapper(texte) {
        return $("<div>").text(texte === null || texte === undefined ? "" : String(texte)).html();
    }

    var JOURS = ["Lun.", "Mar.", "Mer.", "Jeu.", "Ven.", "Sam.", "Dim."];
    var MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
    function Date_iso(iso) { var m = iso.split("-"); return new Date(Date.UTC(+m[0], +m[1] - 1, +m[2])); }
    function Minutes(heure) { var m = heure.split(":"); return +m[0] * 60 + +m[1]; }
    function Duree(minutes) { var h = Math.floor(minutes / 60), m = minutes % 60; return h + " h" + (m ? " " + ("0" + m).slice(-2) : ""); }

    function Date_courte(iso) {
        var morceaux = iso.split("-");
        return morceaux[2] + "/" + morceaux[1];
    }

    window.FriseModelesPlanning = function(options) {
        Injecter_style();
        var $conteneur = $(options.conteneur);
        var departs = $.extend({}, options.departs || {});
        var minuteur = null, requete = null, numero = 0;

        function Afficher_conteneur(visible) {
            $conteneur.prop("hidden", !visible);
            if (options.affichage) { options.affichage(visible); }
        }

        function Nom_semaine(modele, valeur) {
            if (modele.reperage === "PARITE" && modele.nb_semaines === 2) { return valeur === 1 ? "Impaire" : "Paire"; }
            return modele.noms_semaines[valeur] || ("Semaine " + valeur);
        }

        // Infobulle détaillant les évènements qui seront créés chaque jour de la semaine survolée
        var $infobulle = $("<div class='fmp-infobulle' role='tooltip' hidden></div>").attr("id", "fmp_ib_" + Math.random().toString(36).slice(2)).appendTo("body");
        var donnees = null;

        function Html_infobulle(modele, index) {
            var detail = modele.details && modele.details[index], semaine = donnees.semaines[index];
            if (!detail) { return ""; }
            var debut = Date_iso(detail.jours[0].date), fin = Date_iso(detail.jours[6].date);
            var periode = "Semaine du " + debut.getUTCDate() + (debut.getUTCMonth() !== fin.getUTCMonth() ? " " + MOIS[debut.getUTCMonth()] : "") + " au " + fin.getUTCDate() + " " + MOIS[fin.getUTCMonth()];
            var mini = 7 * 60, maxi = 19 * 60, total = 0, categories = {};
            detail.jours.forEach(function(jour) {
                (jour.lignes || []).forEach(function(ligne) {
                    var d = Minutes(ligne.debut), f = Minutes(ligne.fin);
                    if (f <= d) { f += 1440; }
                    mini = Math.min(mini, d); maxi = Math.max(maxi, Math.min(f, 1440));
                    total += f - d;
                    if (ligne.categorie) { categories[ligne.categorie] = ligne.couleur; }
                });
            });
            mini = Math.floor(mini / 60) * 60; maxi = Math.ceil(maxi / 60) * 60;
            var etendue = maxi - mini, pas = etendue > 12 * 60 ? 240 : 180;
            var classe = semaine.vacances || !detail.semaine ? "fmp-vac" : "fmp-s" + (((detail.semaine - 1) % 4) + 1);
            var nom = detail.semaine ? (modele.noms_semaines[detail.semaine] || ("Semaine " + detail.semaine)) : "Vacances";
            var html = "<div class='fmp-ib-tete'><strong>" + Echapper(periode) + "</strong><span class='fmp-ib-semaine " + classe + "'>" + Echapper(nom) + "</span><span class='fmp-ib-total'>" + Duree(total) + "</span></div>";
            html += "<div class='fmp-ib-corps'><div class='fmp-ib-ligne'><span></span><div class='fmp-ib-axe'>";
            for (var m = mini; m <= maxi; m += pas) { html += "<span style='left:" + ((m - mini) / etendue * 100).toFixed(1) + "%'>" + Math.floor(m / 60) + "h</span>"; }
            html += "</div><span></span></div>";
            detail.jours.forEach(function(jour, numero) {
                var date = Date_iso(jour.date), libelle = JOURS[numero] + " " + date.getUTCDate(), duree = 0, barres = "";
                (jour.lignes || []).forEach(function(ligne) {
                    var d = Minutes(ligne.debut), f = Minutes(ligne.fin);
                    if (f <= d) { f += 1440; }
                    duree += f - d;
                    barres += "<div class='fmp-ib-barre' style='left:" + ((d - mini) / etendue * 100).toFixed(1) + "%;width:" + ((Math.min(f, maxi) - d) / etendue * 100).toFixed(1) + "%;background:" + Echapper(ligne.couleur) + "'></div>";
                });
                var vide = jour.hors || !duree;
                html += "<div class='fmp-ib-ligne" + (vide ? " fmp-ib-vide" : "") + "'><span class='fmp-ib-jour'>" + libelle + (jour.hors ? "<small style='color:var(--si-discret, #9aa4b2)'>hors sélection</small>" : (jour.ferie ? "<small>férié</small>" : "")) + "</span>" +
                    "<div class='fmp-ib-piste'>" + barres + "</div><span class='fmp-ib-duree'>" + (duree ? Duree(duree) : "—") + "</span></div>";
            });
            var noms = Object.keys(categories);
            if (noms.length) { html += "<div class='fmp-ib-legende'>" + noms.map(function(nom) { return "<span><i style='background:" + Echapper(categories[nom]) + "'></i>" + Echapper(nom) + "</span>"; }).join("") + "</div>"; }
            return html + "</div>";
        }

        function Montrer_infobulle(element) {
            if (!donnees) { return; }
            var modele = donnees.modeles[+element.getAttribute("data-modele-index")];
            var html = modele ? Html_infobulle(modele, +element.getAttribute("data-semaine-index")) : "";
            if (!html) { return; }
            $conteneur.find(".fmp-actif").removeClass("fmp-actif").removeAttr("aria-describedby");
            $(element).addClass("fmp-actif").attr("aria-describedby", $infobulle.attr("id"));
            $infobulle.html(html).prop("hidden", false);
            var r = element.getBoundingClientRect(), largeur = $infobulle.outerWidth(), hauteur = $infobulle.outerHeight();
            var gauche = Math.max(8, Math.min(r.left + r.width / 2 - largeur / 2, window.innerWidth - largeur - 8));
            var haut = r.top - hauteur - 10;
            if (haut < 8) { haut = r.bottom + 10; }
            $infobulle.css({left: gauche + "px", top: haut + "px"});
        }
        function Cacher_infobulle() {
            $infobulle.prop("hidden", true);
            $conteneur.find(".fmp-actif").removeClass("fmp-actif").removeAttr("aria-describedby");
        }
        $conteneur.on("mouseenter focusin", ".fmp-sem", function() { Montrer_infobulle(this); });
        $conteneur.on("mouseleave focusout", ".fmp-sem", Cacher_infobulle);
        $conteneur.on("keydown", ".fmp-sem", function(e) { if (e.key === "Escape" && !$infobulle.prop("hidden")) { e.stopPropagation(); Cacher_infobulle(); } });
        window.addEventListener("scroll", Cacher_infobulle, true);

        function Afficher(data) {
            donnees = data;
            Cacher_infobulle();
            var cycliques = data.modeles.filter(function(modele) { return modele.nb_semaines > 1; });
            if (!cycliques.length && !data.alertes.length) { $conteneur.empty(); Afficher_conteneur(false); return; }
            var html = "<div class='fmp'>";

            if (cycliques.length && options.titre !== false) { html += "<div class='fmp-titre'>Correspondance des semaines</div>"; }

            cycliques.forEach(function(modele) {
                html += "<div class='fmp-modele'><div class='fmp-entete'><strong>" + Echapper(modele.nom) + "</strong><span class='fmp-badge'>" + Echapper(modele.libelle_cycle) + "</span>";
                // Choix de la semaine de départ
                if (modele.depart_modifiable && data.semaines.length) {
                    var index = modele.valeurs.findIndex(function(valeur) { return valeur; });
                    var semaine_ref = data.semaines[index >= 0 ? index : 0];
                    var libelle = index > 0 ? "La première semaine hors vacances (du " + Date_courte(semaine_ref.lundi) + ") est la" : "La semaine du " + Date_courte(semaine_ref.lundi) + " est la";
                    html += "<span class='fmp-depart'><span id='fmp_lbl_" + modele.id + "'>" + libelle + "</span><span class='fmp-segment' role='group' aria-labelledby='fmp_lbl_" + modele.id + "'>";
                    for (var num = 1; num <= modele.nb_semaines; num++) {
                        var actif = num === modele.depart;
                        html += "<button type='button' class='" + (actif ? "active" : "") + "' aria-pressed='" + actif + "' data-modele='" + modele.id + "' data-semaine='" + num + "'>"
                            + Echapper(modele.noms_semaines[num] || ("Semaine " + num)) + "</button>";
                    }
                    html += "</span>";
                    html += "</span>";
                }
                html += "</div>";

                // Une carte par semaine de la période
                html += "<ul class='fmp-semaines' aria-label='Semaine du cycle appliquée pour chaque semaine de la période (" + Echapper(modele.nom) + ")'>";
                var index_modele = data.modeles.indexOf(modele);
                modele.valeurs.forEach(function(valeur, index) {
                    var semaine = data.semaines[index], vacances = semaine.vacances;
                    var classe = vacances || !valeur ? "fmp-vac" : "fmp-s" + (((valeur - 1) % 4) + 1);
                    var nom = valeur ? Nom_semaine(modele, valeur) : "Vacances";
                    var titre = valeur ? (modele.noms_semaines[valeur] || nom) + (vacances ? " (vacances)" : "") : "Vacances : seuls les évènements communs à toutes les semaines s'appliquent";
                    html += "<li class='fmp-sem " + classe + "' tabindex='0' data-modele-index='" + index_modele + "' data-semaine-index='" + index + "' aria-label='" + Echapper(titre) + "'><span class='fmp-date'>Sem. du " + Date_courte(semaine.lundi)
                        + (semaine.jours_vacances && !vacances ? " <i class='fa fa-sun-o' title='Semaine partiellement en vacances' aria-label='partiellement en vacances'></i>" : "") + "</span>"
                        + "<span class='fmp-nom'>" + Echapper(nom) + (vacances && valeur ? " · vac." : "") + "</span></li>";
                });
                html += "</ul></div>";
            });

            data.alertes.forEach(function(alerte) {
                html += "<div class='fmp-alerte' role='status'><i class='fa fa-exclamation-triangle' aria-hidden='true' style='margin-top: 3px;'></i><span>" + Echapper(alerte) + "</span></div>";
            });
            html += "</div>";
            $conteneur.html(html);
            Afficher_conteneur(true);
        }

        function Charger() {
            var parametres = options.parametres();
            if (!parametres || !parametres.modeles || !parametres.modeles.length || !parametres.dates || !parametres.dates.length) {
                $conteneur.empty();
                Afficher_conteneur(false);
                return;
            }
            if (requete) { requete.abort(); }
            var mon_numero = ++numero;
            requete = $.ajax({url: options.url, type: "POST", dataType: "json", data: {
                csrfmiddlewaretoken: options.csrf, modeles: JSON.stringify(parametres.modeles),
                dates: JSON.stringify(parametres.dates), departs: JSON.stringify(departs)
            }}).done(function(data) {
                if (mon_numero === numero) { Afficher(data); }
            }).fail(function(xhr) {
                if (xhr.statusText === "abort") { return; }
                $conteneur.html("<div class='fmp-alerte'>" + Echapper((xhr.responseJSON && xhr.responseJSON.erreur) || "Impossible de calculer la correspondance des semaines") + "</div>");
                Afficher_conteneur(true);
            });
        }

        $conteneur.on("click", ".fmp-segment button", function() {
            departs[$(this).data("modele")] = parseInt($(this).data("semaine"));
            Charger();
            if (options.change) { options.change(); }
        });

        return {
            maj: function() { clearTimeout(minuteur); minuteur = setTimeout(Charger, 250); },
            departs: function() { return $.extend({}, departs); },
            reinitialiser: function() { departs = {}; donnees = null; Cacher_infobulle(); $conteneur.empty(); Afficher_conteneur(false); }
        };
    };
})();
