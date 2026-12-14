//  Copyright (c) 2019-2026 Ivan LUCAS.
//  Noethysweb, application de gestion multi-activités.
//  Distribué sous licence GNU GPL.

// Page Individus > Inscriptions scolaires et page « Ajouter plusieurs inscriptions scolaires ».
// La configuration (URLs, classe, niveaux...) est fournie par la vue dans la variable ins_config.

var ins_compte_rendu = null;
var ins_recharger_apres_compte_rendu = false;
var COULEURS_AVATARS = ["#5b8db8", "#c2785b", "#6aa27a", "#9a73b5", "#c79a3c", "#4f9e9b", "#b56576", "#7d8597"];


// ---------------------------------------- Outils ----------------------------------------

function ins_echapper(texte) {
    return $("<div>").text(texte === null || texte === undefined ? "" : String(texte)).html();
}

function ins_ajax(nom, parametres, succes, apres) {
    return $.ajax({
        type: "POST",
        url: ins_config.urls[nom],
        data: {parametres: JSON.stringify(parametres || {}), csrfmiddlewaretoken: $("[name=csrfmiddlewaretoken]").first().val()},
        dataType: "json",
        success: function (data) {succes(data)},
        error: function (xhr) {
            var message = (xhr.responseJSON && xhr.responseJSON.erreur) ? xhr.responseJSON.erreur : "Une erreur est survenue. Veuillez réessayer.";
            toastr.error(message);
        },
        complete: function () {if (apres) {apres()}},
    });
}

function ins_bouton_attente(bouton, actif) {
    // Indicateur de chargement sur le bouton qui lance l'action (évite aussi les doubles clics)
    var $bouton = $(bouton);
    if (!$bouton.length) {return}
    if (actif) {
        $bouton.data("html", $bouton.html()).prop("disabled", true).html("<i class='fa fa-spinner fa-spin margin-r-5'></i> Veuillez patienter...");
    } else if ($bouton.data("html")) {
        $bouton.prop("disabled", false).html($bouton.data("html"));
    }
}

function ins_date_iso(selecteur) {
    // Champs de date Noethysweb (datepicker) : format JJ/MM/AAAA
    var morceaux = ($(selecteur).val() || "").trim().match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/);
    if (!morceaux) {return ""}
    return morceaux[3] + "-" + ("0" + morceaux[2]).slice(-2) + "-" + ("0" + morceaux[1]).slice(-2);
}

function ins_fr_vers_iso(date_fr) {
    var morceaux = (date_fr || "").match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
    return morceaux ? morceaux[3] + "-" + morceaux[2] + "-" + morceaux[1] : "";
}

function ins_definir_date(selecteur, date_fr) {
    var $champ = $(selecteur);
    if ($champ.data("datepicker")) {$champ.datepicker("update", date_fr)} else {$champ.val(date_fr)}
}

function ins_options_niveaux(niveaux, selection) {
    return $.map(niveaux, function (niveau) {
        return "<option value='" + niveau.id + "'" + (niveau.id === selection ? " selected" : "") + ">" + ins_echapper(niveau.label) + "</option>";
    }).join("");
}

function ins_niveaux_classe() {
    return (ins_config.niveaux && ins_config.niveaux.length) ? ins_config.niveaux : (ins_config.tous_niveaux || []);
}

function ins_telecharger(url) {
    var lien = document.createElement("a");
    lien.href = url;
    lien.setAttribute("download", "");
    document.body.appendChild(lien);
    lien.click();
    lien.remove();
}

function ins_afficher_pdf(nom_fichier) {
    $(".ins-modal.show").modal("hide");
    charge_pdf({nom_fichier: nom_fichier});
}


// ---------------------------------------- Compte rendu ----------------------------------------

function ins_afficher_compte_rendu(compte_rendu, recharger) {
    ins_compte_rendu = compte_rendu;
    ins_recharger_apres_compte_rendu = recharger !== false;
    var s = compte_rendu.synthese;
    var effectif = s.effectif + (s.effectif_max ? " / " + s.effectif_max : "");
    var html = "<div class='row text-center mb-3'>";
    html += "<div class='col'><div class='ins-mini'>" + ins_echapper(compte_rendu.titre_valides) + "</div><div class='ins-chiffre text-success'>" + compte_rendu.valides.length + "</div></div>";
    html += "<div class='col'><div class='ins-mini'>Ignorés</div><div class='ins-chiffre " + (compte_rendu.ignores.length ? "text-warning" : "text-muted") + "'>" + compte_rendu.ignores.length + "</div></div>";
    html += "<div class='col'><div class='ins-mini'>Effectif de " + ins_echapper(compte_rendu.classe) + "</div><div class='ins-chiffre " + (compte_rendu.depassement ? "text-danger" : "") + "'>" + ins_echapper(effectif) + "</div></div>";
    html += "</div>";
    if (compte_rendu.valides.length || compte_rendu.ignores.length) {
        html += "<div class='ins-scroll'><table class='table table-sm ins-tbl'><thead><tr><th>Elève</th><th>Résultat</th></tr></thead><tbody>";
        $.each(compte_rendu.valides, function (index, ligne) {
            html += "<tr><td><b>" + ins_echapper(ligne.nom) + "</b></td><td><i class='fa fa-check text-success'></i> " + ins_echapper(compte_rendu.titre_valides.replace(/s$/, "")) + (ligne.niveau ? " en " + ins_echapper(ligne.niveau) : "") + "</td></tr>";
        });
        $.each(compte_rendu.ignores, function (index, ligne) {
            html += "<tr class='table-warning'><td><b>" + ins_echapper(ligne.nom) + "</b></td><td><i class='fa fa-ban'></i> " + ins_echapper(ligne.motif) + "</td></tr>";
        });
        html += "</tbody></table></div>";
    }
    if (compte_rendu.depassement) {
        html += "<div class='alert alert-danger py-2 mb-0'><i class='fa fa-exclamation-triangle'></i> La capacité de la classe " + ins_echapper(compte_rendu.classe) + " (" + s.effectif_max + " places) est dépassée de " + compte_rendu.depassement + " place" + (compte_rendu.depassement > 1 ? "s" : "") + ". L'enregistrement n'a pas été bloqué.</div>";
    }
    $("#cr_contenu").html(html);
    $(".ins-modal.show").not("#modal_compte_rendu").modal("hide");
    $("#modal_compte_rendu").modal("show");
}

function ins_exporter_compte_rendu() {
    if (!ins_compte_rendu) {return}
    ins_ajax("exporter_compte_rendu", {compte_rendu: ins_compte_rendu}, function (data) {ins_telecharger(data.url)});
}

$(function () {
    $("#modal_compte_rendu").on("hidden.bs.modal", function () {
        if (!ins_recharger_apres_compte_rendu) {return}
        if (ins_config.url_retour) {window.location = ins_config.url_retour} else {window.location.reload()}
    });
});


// ---------------------------------------- Paramètres : école, période, classes ----------------------------------------

function ins_charger_periodes(periode_voulue, apres) {
    var idecole = $("#ins_ecole").val();
    if (!idecole) {$("#ins_classes").html("<div class='ins-mini'>Aucune école</div>"); return}
    ins_ajax("get_periodes", {idecole: idecole}, function (data) {
        var $periode = $("#ins_periode").empty();
        $.each(data.periodes, function (index, periode) {
            $periode.append($("<option>").val(periode.cle).text(periode.label));
        });
        var cles = $.map(data.periodes, function (p) {return p.cle});
        $periode.val(cles.indexOf(periode_voulue) !== -1 ? periode_voulue : data.defaut);
        $("#ins_bloc_periode").toggle(data.periodes.length > 0);
        if (apres) {apres(data)} else {ins_charger_classes()}
    });
}

function ins_charger_classes() {
    var $conteneur = $("#ins_classes");
    if (!$("#ins_periode").val()) {
        $conteneur.html("<div class='ins-mini'>Aucune classe n'a été créée pour cette école. Les classes se créent dans Paramétrage > Classes ou avec l'assistant de rentrée scolaire.</div>");
        return;
    }
    ins_ajax("get_classes", {idecole: $("#ins_ecole").val(), periode: $("#ins_periode").val()}, function (data) {
        if (!data.classes.length) {$conteneur.html("<div class='ins-mini'>Aucune classe sur cette période</div>"); return}
        var html = "";
        $.each(data.classes, function (index, classe) {
            var actif = classe.id === ins_config.idclasse;
            var texte_effectif = classe.effectif_max ? classe.effectif + " / " + classe.effectif_max : classe.effectif + " élève" + (classe.effectif > 1 ? "s" : "");
            var couleur = "bg-success", classe_texte = "";
            if (classe.effectif_max && classe.effectif > classe.effectif_max) {couleur = "bg-danger"; classe_texte = "text-danger font-weight-bold"}
            else if (classe.effectif_max && classe.effectif === classe.effectif_max) {couleur = "bg-warning"; classe_texte = "text-warning font-weight-bold"}
            html += "<a class='ins-classe" + (actif ? " active" : "") + "' href='" + ins_config.url_liste + "/" + classe.id + "'" + (actif ? " aria-current='page'" : "") + ">";
            html += "<span class='eff " + classe_texte + "'>" + texte_effectif + "</span><span class='nom'>" + ins_echapper(classe.nom) + "</span>";
            if (classe.effectif_max) {
                html += "<div class='progress' aria-hidden='true'><div class='progress-bar " + couleur + "' style='width:" + Math.min(100, Math.round(100 * classe.effectif / classe.effectif_max)) + "%'></div></div>";
            }
            html += "</a>";
        });
        $conteneur.html(html);
    });
}

$(function () {
    if (!$("#ins_ecole").length) {return}
    if (ins_config.idecole) {$("#ins_ecole").val(String(ins_config.idecole))}
    $("#ins_ecole").on("change", function () {ins_charger_periodes(null)});
    $("#ins_periode").on("change", ins_charger_classes);
    ins_charger_periodes(ins_config.periode);
});


// ---------------------------------------- Ajout rapide ----------------------------------------

var ins_minuteur_recherche = null;
var ins_requete_recherche = null;

function ins_rechercher() {
    var texte = $("#ins_recherche").val().trim();
    if (texte.length < 2) {$("#ins_suggest").hide().empty(); return}
    if (ins_requete_recherche) {ins_requete_recherche.abort()}
    ins_requete_recherche = ins_ajax("rechercher", {idclasse: ins_config.idclasse, texte: texte}, function (data) {
        var html = "";
        var niveaux = ins_niveaux_classe();
        $.each(data.resultats, function (index, r) {
            html += "<div class='it'><div class='av' style='background:" + COULEURS_AVATARS[r.id % COULEURS_AVATARS.length] + "' aria-hidden='true'>" + ins_echapper(r.initiales) + "</div>";
            html += "<div><div><b>" + ins_echapper(r.nom) + "</b> " + ins_echapper(r.prenom) + "</div><div class='ins-mini'>" + ins_echapper(r.details) + "</div></div>";
            if (r.etat === "libre") {
                html += "<div class='etat'><span class='ins-pill vert'>Sans classe</span>";
                if (niveaux.length > 1) {
                    html += " <select class='form-control form-control-sm d-inline-block ins-niveau-rapide' style='width: 90px' aria-label='Niveau'>" + ins_options_niveaux(niveaux, r.niveau) + "</select>";
                }
                html += " <button type='button' class='btn btn-sm btn-success' onclick='ins_ajouter_rapide(this, " + r.id + ", " + (r.niveau || "null") + ")'><i class='fa fa-plus'></i> " + (niveaux.length > 1 ? "Ajouter" : ins_echapper(r.niveau_label || "Ajouter")) + "</button></div>";
            } else if (r.etat === "autre") {
                html += "<div class='etat'><span class='ins-pill orange'><i class='fa fa-exchange'></i> " + ins_echapper(r.texte_etat) + "</span>";
                if (r.idclasse_source) {
                    html += " <button type='button' class='btn btn-sm btn-default' onclick='ins_transferer_rapide(this, " + r.idscolarite + ", " + r.idclasse_source + ", " + JSON.stringify(r.nom + " " + r.prenom).replace(/'/g, "&#39;") + ")'><i class='fa fa-exchange'></i> Transférer</button>";
                }
                html += "</div>";
            } else {
                html += "<div class='etat'><span class='ins-pill'>" + ins_echapper(r.texte_etat) + "</span></div>";
            }
            html += "</div>";
        });
        if (!data.resultats.length) {html = "<div class='pied'>Aucun individu trouvé</div>"}
        else {html += "<div class='pied'><i class='fa fa-info-circle'></i> Le niveau proposé dépend de la scolarité précédente ou de l'âge. Il reste modifiable après l'ajout.</div>"}
        $("#ins_suggest").html(html).show();
    });
}

function ins_ajouter_rapide(bouton, idindividu, idniveau) {
    var $select = $(bouton).closest(".it").find(".ins-niveau-rapide");
    var niveau = $select.length ? parseInt($select.val()) : idniveau;
    ins_bouton_attente(bouton, true);
    ins_ajax("ajouter_eleves", {idclasse: ins_config.idclasse, lignes: [{individu: idindividu, niveau: niveau}]}, function (data) {
        if (data.ignores.length || data.depassement) {
            ins_afficher_compte_rendu(data);
        } else {
            toastr.success(data.valides[0].nom + " a été ajouté à la classe");
            window.location.reload();
        }
    }, function () {ins_bouton_attente(bouton, false)});
}

function ins_transferer_rapide(bouton, idscolarite, idclasse_source, nom) {
    var date = ins_config.date_reference;
    if (!confirm("Transférer " + nom + " dans la classe " + ins_config.classe_nom + " à partir du " + date + " ?\n\nSa scolarité dans sa classe actuelle se terminera la veille.")) {return}
    ins_bouton_attente(bouton, true);
    ins_ajax("changer_classe", {idclasse: idclasse_source, ids: [idscolarite], destination: ins_config.idclasse, date: ins_fr_vers_iso(date), conserver_niveau: true}, function (data) {
        ins_afficher_compte_rendu(data);
    }, function () {ins_bouton_attente(bouton, false)});
}

$(function () {
    var $champ = $("#ins_recherche");
    if (!$champ.length) {return}
    $champ.on("input", function () {
        clearTimeout(ins_minuteur_recherche);
        ins_minuteur_recherche = setTimeout(ins_rechercher, 250);
    });
    $champ.on("keydown", function (event) {if (event.key === "Escape") {$("#ins_suggest").hide()}});
    $champ.on("focus", function () {if ($("#ins_suggest").children().length && $champ.val().trim().length > 1) {$("#ins_suggest").show()}});
    $(document).on("click", function (event) {
        if (!$(event.target).closest(".ins-ajout-rapide").length) {$("#ins_suggest").hide()}
    });
});


// ---------------------------------------- Enfants sans classe ----------------------------------------

var ins_sans_classe_init = false;

function ins_ouvrir_sans_classe() {
    if (!ins_sans_classe_init) {
        $.each(ins_config.activites, function (index, activite) {
            $("#sc_activite").append($("<option>").val(activite.id).text(activite.nom + (activite.active ? "" : " (terminée)")));
        });
    }
    $("#modal_sans_classe").modal("show");
    ins_charger_sans_classe(!ins_sans_classe_init);
    ins_sans_classe_init = true;
}

function ins_charger_sans_classe(premiere_fois) {
    var filtres = {ville: $("#sc_ville").val(), activite: $("#sc_activite").val()};
    // Première ouverture : années de naissance proposées d'après les niveaux de la classe
    if (!premiere_fois) {
        filtres.annees = $.map(($("#sc_annees").val() || "").split(/[\s,;]+/), function (annee) {return /^\d{4}$/.test(annee) ? parseInt(annee) : null});
    }
    $("#sc_resultats").html("<div class='text-center p-4'><i class='fa fa-spinner fa-spin'></i> Recherche en cours...</div>");
    ins_ajax("sans_classe", {idclasse: ins_config.idclasse, filtres: filtres}, function (data) {
        if (premiere_fois) {$("#sc_annees").val(data.annees.join(", "))}
        var ville = $("#sc_ville").val();
        $("#sc_ville").html("<option value=''>Toutes</option>" + $.map(data.villes, function (v) {return "<option>" + ins_echapper(v) + "</option>"}).join("")).val(ville);
        if (!data.lignes.length) {
            $("#sc_resultats").html("<div class='alert alert-light border'>Aucun enfant sans classe ne correspond à ces critères.</div>");
            return;
        }
        var html = "<div class='ins-scroll'><table class='table table-sm table-striped ins-tbl mb-1'><thead><tr>";
        html += "<th style='width:30px'><input type='checkbox' id='sc_tout' aria-label='Tout cocher'></th><th>Individu</th><th>Naissance</th><th>Ville</th><th>Scolarité précédente</th><th>Niveau</th></tr></thead><tbody>";
        $.each(data.lignes, function (index, ligne) {
            html += "<tr data-individu='" + ligne.individu + "'><td><input type='checkbox' class='sc-coche' aria-label='Cocher " + ins_echapper(ligne.nom + " " + ligne.prenom) + "'></td>";
            html += "<td><b>" + ins_echapper(ligne.nom) + "</b> " + ins_echapper(ligne.prenom) + "</td><td>" + ins_echapper(ligne.date_naiss) + "</td><td>" + ins_echapper(ligne.ville) + "</td>";
            html += "<td class='ins-mini'>" + ins_echapper(ligne.precedente || "Aucune") + "</td>";
            html += "<td><select class='form-control form-control-sm sc-niveau' style='width: 90px' aria-label='Niveau'>" + ins_options_niveaux(data.niveaux, ligne.niveau) + "</select></td></tr>";
        });
        html += "</tbody></table></div><div class='ins-mini' id='sc_resume'></div><div id='sc_alerte'></div>";
        $("#sc_resultats").html(html);
        $("#sc_tout").on("change", function () {$(".sc-coche").prop("checked", this.checked); ins_maj_resume_sans_classe(data.lignes.length)});
        $(".sc-coche").on("change", function () {ins_maj_resume_sans_classe(data.lignes.length)});
        ins_maj_resume_sans_classe(data.lignes.length);
    });
}

function ins_maj_resume_sans_classe(total) {
    var nbre = $(".sc-coche:checked").length;
    $("#sc_resume").html("<i class='fa fa-info-circle'></i> " + total + " enfant" + (total > 1 ? "s" : "") + " trouvé" + (total > 1 ? "s" : "") + " · " + nbre + " coché" + (nbre > 1 ? "s" : "") + " · le niveau est proposé d'après la scolarité précédente ou l'âge");
    var s = ins_config.synthese_classe;
    var alerte = "";
    if (s && s.effectif_max && nbre && s.effectif + nbre > s.effectif_max) {
        alerte = "<div class='alert alert-warning mt-2 mb-0 py-2'><i class='fa fa-exclamation-triangle'></i> Avec " + nbre + " élève" + (nbre > 1 ? "s" : "") + " de plus, l'effectif passera à <b>" + (s.effectif + nbre) + " / " + s.effectif_max + "</b>.</div>";
    }
    $("#sc_alerte").html(alerte);
    $("#sc_valider").html("<i class='fa fa-check margin-r-5'></i> Inscrire " + (nbre ? (nbre > 1 ? "les " + nbre + " enfants" : "l'enfant") : "les enfants cochés"));
}

function ins_inscrire_sans_classe() {
    var lignes = [];
    $(".sc-coche:checked").each(function () {
        var $tr = $(this).closest("tr");
        lignes.push({individu: parseInt($tr.data("individu")), niveau: parseInt($tr.find(".sc-niveau").val())});
    });
    if (!lignes.length) {toastr.warning("Cochez au moins un enfant"); return}
    ins_bouton_attente("#sc_valider", true);
    ins_ajax("ajouter_eleves", {idclasse: ins_config.idclasse, lignes: lignes}, function (data) {ins_afficher_compte_rendu(data)},
             function () {ins_bouton_attente("#sc_valider", false)});
}


// ---------------------------------------- Actions sur les lignes cochées ----------------------------------------

function ins_get_selection() {
    var table = new $.fn.dataTable.Api(".datatable");
    var selection = {ids: [], noms: []};
    $.each(table.rows({selected: true}).data().toArray(), function (index, valeurs) {
        selection.ids.push(parseInt(valeurs[1]));
        selection.noms.push($("<div>").html(valeurs[2]).text() + " " + $("<div>").html(valeurs[3]).text());
    });
    return selection;
}

function ins_ouvrir_action(type) {
    var selection = ins_get_selection();
    if (!selection.ids.length) {toastr.warning("Cochez au moins un élève dans la liste"); return}
    var texte = "<b>" + selection.ids.length + " élève" + (selection.ids.length > 1 ? "s" : "") + "</b> sélectionné" + (selection.ids.length > 1 ? "s" : "") + " : <span class='ins-mini'>" + ins_echapper(selection.noms.slice(0, 12).join(" · ")) + (selection.noms.length > 12 ? "..." : "") + "</span>";
    $(".ins-selection").html(texte);
    if (type === "classe") {
        var $destination = $("#ac_destination");
        if (!$destination.children().length) {
            var html = "", ecole = null;
            $.each(ins_config.destinations, function (index, classe) {
                if (classe.ecole !== ecole) {
                    if (ecole !== null) {html += "</optgroup>"}
                    html += "<optgroup label='" + ins_echapper(classe.ecole) + "'>";
                    ecole = classe.ecole;
                }
                html += "<option value='" + classe.id + "'>" + ins_echapper(classe.nom) + " — " + classe.effectif + (classe.effectif_max ? " / " + classe.effectif_max : " élève" + (classe.effectif > 1 ? "s" : "")) + "</option>";
            });
            if (ecole !== null) {html += "</optgroup>"}
            $destination.html(html || "<option value=''>Aucune autre classe sur la période</option>");
            $destination.on("change", function () {ins_alerte_destination()});
        }
        ins_definir_date("#id_date_changement", ins_config.date_reference);
        ins_alerte_destination();
        $("#modal_action_classe").modal("show");
    }
    if (type === "niveau") {
        $("#an_niveau").html(ins_options_niveaux(ins_niveaux_classe(), null));
        $("#modal_action_niveau").modal("show");
    }
    if (type === "cloture") {
        ins_definir_date("#id_date_cloture", ins_config.date_reference);
        $("#modal_action_cloture").modal("show");
    }
}

function ins_alerte_destination() {
    var id = parseInt($("#ac_destination").val());
    var nbre = ins_get_selection().ids.length;
    var html = "";
    $.each(ins_config.destinations, function (index, classe) {
        if (classe.id === id && classe.effectif_max && classe.effectif + nbre > classe.effectif_max) {
            html = "<div class='alert alert-warning py-2 mb-0'><i class='fa fa-exclamation-triangle'></i> La classe " + ins_echapper(classe.nom) + " passera à <b>" + (classe.effectif + nbre) + " / " + classe.effectif_max + "</b> élèves.</div>";
        }
    });
    $("#ac_alerte").html(html);
}

function ins_valider_action(type) {
    var parametres = {idclasse: ins_config.idclasse, ids: ins_get_selection().ids};
    var nom = "";
    if (type === "classe") {
        nom = "changer_classe";
        parametres.destination = $("#ac_destination").val();
        parametres.date = ins_date_iso("#id_date_changement");
        parametres.conserver_niveau = $("#ac_conserver").prop("checked");
    }
    if (type === "niveau") {
        nom = "changer_niveau";
        parametres.idniveau = $("#an_niveau").val();
    }
    if (type === "cloture") {
        nom = "cloturer";
        parametres.date = ins_date_iso("#id_date_cloture");
        parametres.motif = $("#acl_motif").val();
    }
    var bouton = $("#modal_action_" + type + " .modal-footer .btn-primary");
    ins_bouton_attente(bouton, true);
    ins_ajax(nom, parametres, function (data) {ins_afficher_compte_rendu(data)}, function () {ins_bouton_attente(bouton, false)});
}


// ---------------------------------------- Liste de classe ----------------------------------------

function ins_ouvrir_liste_classe() {
    var memo = ins_config.liste_classe || {};
    var cochees = (memo.colonnes && memo.colonnes.length) ? memo.colonnes : ins_config.colonnes_defaut;
    var html = "";
    $.each(ins_config.colonnes, function (index, colonne) {
        html += "<div class='col-md-4'><div class='custom-control custom-checkbox'><input type='checkbox' class='custom-control-input lc-colonne' id='lc_col_" + colonne.code + "' value='" + colonne.code + "'" + (cochees.indexOf(colonne.code) !== -1 ? " checked" : "") + ">";
        html += "<label class='custom-control-label' for='lc_col_" + colonne.code + "'>" + ins_echapper(colonne.label) + "</label></div></div>";
    });
    $("#lc_colonnes").html(html);
    if (memo.format) {$("#lc_format").val(memo.format)}
    if (memo.tri) {$("#lc_tri").val(memo.tri)}
    $("#lc_par_niveau").prop("checked", !!memo.par_niveau);
    $("#lc_toutes").prop("checked", !!memo.toutes_classes);
    $("#modal_liste_classe").modal("show");
}

function ins_generer_liste_classe() {
    // Les colonnes sont gardées dans l'ordre de la liste proposée
    var colonnes = $(".lc-colonne:checked").map(function () {return this.value}).get();
    if (!colonnes.length) {toastr.warning("Cochez au moins une colonne"); return}
    var parametres = {idclasse: ins_config.idclasse, colonnes: colonnes, format: $("#lc_format").val(), tri: $("#lc_tri").val(),
                      par_niveau: $("#lc_par_niveau").prop("checked"), toutes_classes: $("#lc_toutes").prop("checked")};
    ins_config.liste_classe = parametres;
    var bouton = $("#modal_liste_classe .modal-footer .btn-primary");
    ins_bouton_attente(bouton, true);
    ins_ajax("liste_classe", parametres, function (data) {
        if (data.url) {ins_telecharger(data.url); $("#modal_liste_classe").modal("hide")}
        else {ins_afficher_pdf(data.nom_fichier)}
    }, function () {ins_bouton_attente(bouton, false)});
}


// ---------------------------------------- Liste croisée avec les activités ----------------------------------------

var ins_croisee_init = false;

function ins_ouvrir_croisee() {
    if (!ins_croisee_init) {
        var memo = ins_config.liste_croisee || {};
        var cochees = memo.activites || [];
        var html = "";
        $.each(ins_config.activites, function (index, activite) {
            if (!activite.active && cochees.indexOf(activite.id) === -1) {return}
            html += "<div class='custom-control custom-checkbox'><input type='checkbox' class='custom-control-input cr-activite' id='cr_act_" + activite.id + "' value='" + activite.id + "'" + (cochees.indexOf(activite.id) !== -1 ? " checked" : "") + ">";
            html += "<label class='custom-control-label' for='cr_act_" + activite.id + "'>" + ins_echapper(activite.nom) + "</label></div>";
        });
        $("#cr_activites").html(html || "<span class='ins-mini'>Aucune activité en cours</span>");
        if (memo.mode) {$("#cr_mode").val(memo.mode)}
        ins_definir_date("#id_date_croisee", ins_config.date_reference);
        ins_croisee_init = true;
    }
    $("#modal_croisee").modal("show");
    if ($(".cr-activite:checked").length) {ins_charger_croisee()}
    else {$("#cr_resultats").html("<div class='alert alert-light border'>Cochez une ou plusieurs activités puis cliquez sur Actualiser.</div>")}
}

function ins_charger_croisee(sortie) {
    var activites = $(".cr-activite:checked").map(function () {return parseInt(this.value)}).get();
    if (!activites.length) {toastr.warning("Cochez au moins une activité"); return}
    var parametres = {idclasse: ins_config.idclasse, date: ins_date_iso("#id_date_croisee"), activites: activites, mode: $("#cr_mode").val(), sortie: sortie || "json"};
    ins_config.liste_croisee = {activites: activites, mode: parametres.mode};
    if (sortie === "pdf") {
        var bouton = $("#modal_croisee .modal-footer .btn-primary");
        ins_bouton_attente(bouton, true);
        ins_ajax("liste_croisee", parametres, function (data) {ins_afficher_pdf(data.nom_fichier)}, function () {ins_bouton_attente(bouton, false)});
        return;
    }
    $("#cr_resultats").html("<div class='text-center p-4'><i class='fa fa-spinner fa-spin'></i> Chargement...</div>");
    ins_ajax("liste_croisee", parametres, function (data) {
        if (!data.lignes.length) {$("#cr_resultats").html("<div class='alert alert-light border'>Aucun élève dans la classe à cette date.</div>"); return}
        var html = "<div class='ins-scroll'><table class='table table-sm table-bordered ins-tbl mb-1'><thead><tr><th>Elève</th><th>Niveau</th>";
        $.each(data.colonnes, function (index, colonne) {html += "<th class='text-center'>" + ins_echapper(colonne.label) + "</th>"});
        html += "<th>Régimes</th>" + (data.infos_autorisees ? "<th>Informations</th>" : "") + "</tr></thead><tbody>";
        $.each(data.lignes, function (index, ligne) {
            html += "<tr><td><b>" + ins_echapper(ligne.nom) + "</b> " + ins_echapper(ligne.prenom) + "</td><td>" + ins_echapper(ligne.niveau) + "</td>";
            $.each(ligne.valeurs, function (i, valeur) {
                html += "<td class='text-center'>" + (valeur ? "<i class='fa fa-check-circle ins-ok' aria-label='Oui'></i>" : "<i class='fa fa-minus ins-ko' aria-label='Non'></i>") + "</td>";
            });
            html += "<td>" + (ligne.regimes ? "<span class='ins-pill orange' style='font-size:11px'>" + ins_echapper(ligne.regimes) + "</span>" : "") + "</td>";
            if (data.infos_autorisees) {html += "<td class='ins-mini'>" + ins_echapper(ligne.infos) + "</td>"}
            html += "</tr>";
        });
        html += "<tr class='font-weight-bold'><td>Total</td><td></td>";
        $.each(data.totaux, function (index, total) {html += "<td class='text-center'>" + total + "</td>"});
        html += "<td></td>" + (data.infos_autorisees ? "<td></td>" : "") + "</tr></tbody></table></div>";
        if (!data.colonnes.length) {
            html += "<div class='ins-mini'><i class='fa fa-info-circle'></i> " + (data.mode === "consommations" ? "Aucune consommation réservée ou pointée pour ces élèves à cette date." : "") + "</div>";
        }
        html += "<div class='ins-mini'>" + data.lignes.length + " élève" + (data.lignes.length > 1 ? "s" : "") + " le " + ins_echapper(data.date) + "</div>";
        $("#cr_resultats").html(html);
    });
}


// ---------------------------------------- Trombinoscope ----------------------------------------

function ins_ouvrir_trombinoscope() {
    if (ins_config.url_seance_photo) {$("#tr_seance").attr("href", ins_config.url_seance_photo).show()}
    $("#modal_trombinoscope").modal("show");
    ins_charger_trombinoscope();
}

function ins_charger_trombinoscope(sortie) {
    var parametres = {idclasse: ins_config.idclasse, par_niveau: $("#tr_par_niveau").prop("checked"), sortie: sortie || "json"};
    if (sortie === "pdf") {
        var bouton = $("#modal_trombinoscope .modal-footer .btn-primary");
        ins_bouton_attente(bouton, true);
        ins_ajax("trombinoscope", parametres, function (data) {ins_afficher_pdf(data.nom_fichier)}, function () {ins_bouton_attente(bouton, false)});
        return;
    }
    $("#tr_resultats").html("<div class='text-center p-4' style='grid-column: 1 / -1'><i class='fa fa-spinner fa-spin'></i> Chargement...</div>");
    ins_ajax("trombinoscope", parametres, function (data) {
        var resume = "<span class='ins-pill'>" + data.eleves.length + " élève" + (data.eleves.length > 1 ? "s" : "") + "</span>";
        if (data.nbre_sans_photo) {resume += "<span class='ins-pill orange'><i class='fa fa-camera'></i> " + data.nbre_sans_photo + " sans photo</span>"}
        $("#tr_resume").html(resume);
        var html = "", niveau = null;
        $.each(data.eleves, function (index, eleve) {
            if (parametres.par_niveau && eleve.niveau !== niveau) {
                niveau = eleve.niveau;
                html += "<div class='titre-niveau'>" + ins_echapper(niveau || "Sans niveau") + "</div>";
            }
            var photo = eleve.photo ? "<div class='ph'><img src='" + ins_echapper(eleve.photo) + "' alt='Photo de " + ins_echapper(eleve.prenom + " " + eleve.nom) + "'></div>"
                                    : "<div class='ph vide' title='Pas de photo'><i class='fa fa-camera' aria-hidden='true'></i></div>";
            html += "<div class='c'>" + photo + "<div class='n'>" + ins_echapper(eleve.prenom) + "<br>" + ins_echapper(eleve.nom) + "</div><div class='ins-mini'>" + ins_echapper(eleve.niveau) + "</div></div>";
        });
        $("#tr_resultats").html(html || "<div class='ins-mini' style='grid-column: 1 / -1'>Aucun élève dans la classe.</div>");
    });
}


// ---------------------------------------- Page « Ajouter plusieurs » ----------------------------------------

function ap_charger_periodes() {
    ins_ajax("get_periodes", {idecole: $("#ap_ecole").val()}, function (data) {
        var $periode = $("#ap_periode").empty();
        $.each(data.periodes, function (index, periode) {$periode.append($("<option>").val(periode.cle).text(periode.label))});
        var cles = $.map(data.periodes, function (p) {return p.cle});
        $periode.val(cles.indexOf(ins_config.periode) !== -1 ? ins_config.periode : data.defaut);
        ap_charger_classes();
    });
}

function ap_charger_classes() {
    if (!$("#ap_periode").val()) {$("#ap_classes").html("<span class='ins-mini'>Aucune classe</span>"); return}
    ins_ajax("get_classes", {idecole: $("#ap_ecole").val(), periode: $("#ap_periode").val()}, function (data) {
        var html = "";
        $.each(data.classes, function (index, classe) {
            if (classe.id === ins_config.idclasse) {return}
            html += "<div class='custom-control custom-checkbox'><input type='checkbox' class='custom-control-input ap-classe' id='ap_cl_" + classe.id + "' value='" + classe.id + "'>";
            html += "<label class='custom-control-label' for='ap_cl_" + classe.id + "'>" + ins_echapper(classe.nom) + " <span class='ins-mini'>(" + classe.effectif + ")</span></label></div>";
        });
        $("#ap_classes").html(html || "<span class='ins-mini'>Aucune autre classe sur cette période</span>");
        $(".ap-classe").on("change", ap_charger_eleves);
        ap_charger_eleves();
    });
}

function ap_charger_eleves() {
    var classes = $(".ap-classe:checked").map(function () {return parseInt(this.value)}).get();
    if (!classes.length) {
        $("#ap_resultats").html("<div class='alert alert-light border'>Cochez une ou plusieurs classes d'origine dans le cadre de gauche.</div>");
        ap_maj_resume();
        return;
    }
    var mode = $("input[name=ap_mode]:checked").val();
    $("#ap_niveau_unique").toggle(mode === "unique");
    $("#ap_resultats").html("<div class='text-center p-4'><i class='fa fa-spinner fa-spin'></i> Chargement...</div>");
    ins_ajax("eleves_classes", {idclasse: ins_config.idclasse, classes: classes, mode: mode, idniveau: $("#ap_niveau_unique").val()}, function (data) {
        if (!data.lignes.length) {$("#ap_resultats").html("<div class='alert alert-light border'>Aucun élève dans ces classes.</div>"); ap_maj_resume(); return}
        var html = "<table class='table table-sm table-striped ins-tbl'><thead><tr><th style='width:30px'><input type='checkbox' id='ap_tout' checked aria-label='Tout cocher'></th>";
        html += "<th>Individu</th><th>Classe d'origine</th><th>Niveau d'origine</th><th></th><th>Nouveau niveau</th><th>Contrôle</th></tr></thead><tbody>";
        $.each(data.lignes, function (index, ligne) {
            var ok = !ligne.deja;
            html += "<tr data-individu='" + ligne.individu + "'" + (ok ? "" : " class='text-muted'") + "><td><input type='checkbox' class='ap-coche'" + (ok ? " checked" : " disabled") + " aria-label='Cocher " + ins_echapper(ligne.nom + " " + ligne.prenom) + "'></td>";
            html += "<td><b>" + ins_echapper(ligne.nom) + "</b> " + ins_echapper(ligne.prenom) + "</td><td>" + ins_echapper(ligne.classe_origine) + "</td><td>" + ins_echapper(ligne.niveau_origine) + "</td>";
            html += "<td><i class='fa fa-arrow-right text-muted' aria-hidden='true'></i></td>";
            html += "<td><select class='form-control form-control-sm ap-niveau' style='width: 90px'" + (ok ? "" : " disabled") + " aria-label='Nouveau niveau'>" + ins_options_niveaux(ins_config.niveaux, ligne.niveau) + "</select></td>";
            html += "<td>" + (ok ? "<span class='ins-pill vert'>OK</span>" : "<span class='ins-pill rouge'><i class='fa fa-ban'></i> " + ins_echapper(ligne.deja) + "</span>") + "</td></tr>";
        });
        html += "</tbody></table>";
        $("#ap_resultats").html(html);
        $("#ap_tout").on("change", function () {$(".ap-coche:not(:disabled)").prop("checked", this.checked); ap_maj_resume()});
        $(".ap-coche").on("change", ap_maj_resume);
        ap_maj_resume();
    });
}

function ap_maj_resume() {
    var nbre = $(".ap-coche:checked").length, ignores = $(".ap-coche:disabled").length;
    var s = ins_config.synthese;
    var html = nbre ? "<div class='ins-mini mb-2'>" + nbre + " élève" + (nbre > 1 ? "s" : "") + " coché" + (nbre > 1 ? "s" : "") + (ignores ? " · " + ignores + " déjà inscrit" + (ignores > 1 ? "s" : "") + " sur la période" : "") + "</div>" : "";
    if (s.effectif_max && nbre && s.effectif + nbre > s.effectif_max) {
        html += "<div class='alert alert-warning py-2'><i class='fa fa-exclamation-triangle'></i> L'effectif passera à <b>" + (s.effectif + nbre) + " / " + s.effectif_max + "</b> : la capacité de la classe sera dépassée de " + (s.effectif + nbre - s.effectif_max) + " place" + (s.effectif + nbre - s.effectif_max > 1 ? "s" : "") + ".</div>";
    }
    $("#ap_resume").html(html);
}

function ap_enregistrer() {
    var lignes = [];
    $(".ap-coche:checked").each(function () {
        var $tr = $(this).closest("tr");
        lignes.push({individu: parseInt($tr.data("individu")), niveau: parseInt($tr.find(".ap-niveau").val())});
    });
    if (!lignes.length) {toastr.warning("Cochez au moins un élève"); return}
    ins_bouton_attente("#ap_enregistrer", true);
    ins_ajax("ajouter_eleves", {idclasse: ins_config.idclasse, lignes: lignes}, function (data) {
        ins_config.url_retour = ins_config.url_liste;
        ins_afficher_compte_rendu(data);
    }, function () {ins_bouton_attente("#ap_enregistrer", false)});
}

$(function () {
    if (!$("#ap_ecole").length) {return}
    $("#ap_ecole").val(String(ins_config.idecole)).on("change", function () {ins_config.periode = null; ap_charger_periodes()});
    $("#ap_periode").on("change", ap_charger_classes);
    $("input[name=ap_mode], #ap_niveau_unique").on("change", ap_charger_eleves);
    $("#ap_niveau_unique").html(ins_options_niveaux(ins_config.niveaux, null));
    ap_charger_periodes();
});
