/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Listes des inscriptions : exports, barre d'actions et changement de statut.
    A appeler avant l'initialisation de la liste par mydatatableview.js : NwInscriptions.initialiser({...}) */

// Regroupement des lignes (extension RowGroup) : la colonne est retrouvée par son contenu, car sa position change si l'utilisateur déplace les colonnes
function nw_regrouper_inscriptions(ligne) {
    return Object.values(ligne).find(function (valeur) {return typeof valeur === "string" && valeur.indexOf("<div class='ia-regroupement'") === 0}) || "";
}

var NwInscriptions = {
    table: null,
    options: {},
    statut: {ids: [], valeur: null, confirmation: false},

    // Colonnes composées : leur contenu est exporté dans les colonnes détaillées
    DETAILS: {date_naiss: "individu", age: "individu", tel_parents: "responsables", mail_parents: "responsables", activite: "activite_groupe", groupe: "activite_groupe"},
    ACTIONS: {
        ok: {titre: "Valider", icone: "fa-check", texte: "Valider"},
        refus: {titre: "Refuser", icone: "fa-times", texte: "Refuser"},
        attente: {titre: "Mettre en attente", icone: "fa-hourglass-2", texte: "Mettre en attente"}
    },

    initialiser: function (options) {
        var self = this;
        self.options = options;
        $(document).one("init.dt", ".datatable", function () {
            self.table = $(this).DataTable();
            self.preparer_exports();
            self.table.on("select.dt deselect.dt draw.dt", function () {self.maj_selection()});
        });
        $("#ia_decocher").on("click", function () {self.table.rows().deselect()});
        $("#ia_supprimer").on("click", function () {window.location.href = url_supprimer_plusieurs.replace("xxx", self.get_ids().join(";"))});
        $("#ia_ecrire").on("click", function () {self.ecrire($(this))});
        $("#ia_changer_statut").on("click", function () {self.ouvrir_statut(self.get_ids(), null)});
        $(document).on("click", "[data-ia-statut]", function () {
            var id = $(this).data("ia-id");
            self.ouvrir_statut(id ? [id] : self.get_ids(), $(this).attr("data-ia-statut"), $(this).attr("data-ia-nom"));
        });
        $("#ia_statut").on("change", function () {self.reinitialiser_statut($(this).val())});
        $("#ia_statut_valider").on("click", function () {self.valider_statut()});
    },

    get_index: function (code) {
        return $(this.table.columns().header()).toArray().findIndex(function (th) {return th.getAttribute("data-code") === code});
    },
    get_ids: function () {
        return this.table.rows({selected: true}).data().toArray().map(function (ligne) {return parseInt(ligne.DT_RowId)});
    },
    pluriel: function (nbre) {return nbre + " inscription" + (nbre > 1 ? "s sélectionnées" : " sélectionnée")},
    erreur: function (data) {toastr.error((data.responseJSON && data.responseJSON.erreur) || "L'opération n'a pas pu être effectuée")},

    preparer_exports: function () {
        var self = this, composees = Object.values(self.DETAILS);
        function exportee(index, data, th) {
            var code = th.getAttribute("data-code"), composee = self.DETAILS[code];
            if (["responsables", "activite_groupe", "regroupement", "actions"].indexOf(code) !== -1) {return false}
            if (self.table.column(index).visible()) {return true}
            // En attente et refusées : l'activité et le groupe sont affichés dans les titres de regroupement
            if (self.options.regroupement && (code === "activite" || code === "groupe")) {return true}
            return composees.indexOf(composee) !== -1 && self.get_index(composee) !== -1 && self.table.column(self.get_index(composee)).visible();
        }
        (self.table.settings()[0]._buttons || []).forEach(function (groupe) {
            groupe.inst.s.buttons.forEach(function (bouton) {
                if (bouton.conf.exportOptions) {bouton.conf.exportOptions.columns = exportee}
            });
        });
    },

    maj_selection: function () {
        var nbre = this.table.rows({selected: true}).count();
        $("#ia_selection").prop("hidden", !nbre);
        if (nbre) {$("#ia_nbre").text(this.pluriel(nbre))} else {$("#checkbox_all").prop("checked", false)}
    },

    ecrire: function ($bouton) {
        var self = this;
        $bouton.prop("disabled", true);
        $.ajax({type: "POST", url: self.options.url_ecrire, data: {inscriptions: JSON.stringify(self.get_ids())}})
            .done(function (data) {window.location.href = data.url})
            .fail(function (data) {self.erreur(data); $bouton.prop("disabled", false)});
    },

    // Changement de statut : au choix dans la fenêtre (valeur = null) ou imposé par le bouton cliqué
    ouvrir_statut: function (ids, valeur, nom) {
        this.statut.ids = ids;
        this.statut.valeur = valeur;
        $("#titre_statut strong").text(valeur ? this.ACTIONS[valeur].titre + (ids.length > 1 ? " les inscriptions" : " l'inscription") : "Changer le statut");
        $("#ia_statut_nbre").text(nom || this.pluriel(ids.length));
        $("#ia_statut_choix").toggle(!valeur);
        this.reinitialiser_statut(valeur || $("#ia_statut").val());
        $("#modal_statut").modal("show");
    },
    reinitialiser_statut: function (statut) {
        this.statut.confirmation = false;
        $("#ia_statut_alerte").prop("hidden", true);
        $("#ia_statut_valider").prop("disabled", false).find("span").text(this.statut.valeur ? this.ACTIONS[this.statut.valeur].texte : "Valider");
        $("#ia_statut_valider i").attr("class", "fa margin-r-5 " + (this.statut.valeur ? this.ACTIONS[this.statut.valeur].icone : "fa-check"));
        $("#ia_statut_aide").toggle(statut === "ok");
    },
    valider_statut: function () {
        var self = this, $bouton = $("#ia_statut_valider").prop("disabled", true);
        $.ajax({type: "POST", url: self.options.url_statut, data: {
            inscriptions: JSON.stringify(self.statut.ids), statut: self.statut.valeur || $("#ia_statut").val(), confirmation: self.statut.confirmation ? 1 : 0
        }}).done(function (data) {
            if (data.confirmation) {
                self.statut.confirmation = true;
                var $liste = $("<ul class='mb-0'></ul>");
                data.details.forEach(function (texte) {$("<li></li>").text(texte).appendTo($liste)});
                $("#ia_statut_alerte").empty().append($("<b></b>").text(data.confirmation), $liste).prop("hidden", false);
                $bouton.prop("disabled", false).find("span").text("Valider quand même");
            } else {
                window.location.href = window.location.pathname;
            }
        }).fail(function (data) {self.erreur(data); $bouton.prop("disabled", false)});
    }
};
