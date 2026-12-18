
// Fonction 'icontains' qui rend la fonction contains insensible aux accents et aux majuscules (sert à la recherche)
jQuery.expr[':'].icontains = function(a, i, m) {
    var rExps=[
        {re: /[\xC0-\xC6]/g, ch: "A"},
        {re: /[\xE0-\xE6]/g, ch: "a"},
        {re: /[\xC8-\xCB]/g, ch: "E"},
        {re: /[\xE8-\xEB]/g, ch: "e"},
        {re: /[\xCC-\xCF]/g, ch: "I"},
        {re: /[\xEC-\xEF]/g, ch: "i"},
        {re: /[\xD2-\xD6]/g, ch: "O"},
        {re: /[\xF2-\xF6]/g, ch: "o"},
        {re: /[\xD9-\xDC]/g, ch: "U"},
        {re: /[\xF9-\xFC]/g, ch: "u"},
        {re: /[\xC7-\xE7]/g, ch: "c"},
        {re: /[\xD1]/g, ch: "N"},
        {re: /[\xF1]/g, ch: "n"}
    ];

    var element = $(a).text();
    var search = m[3];
    $.each(rExps, function() {
        element = element.replace(this.re, this.ch);
        search = search.replace(this.re, this.ch);
    });

    return element.toUpperCase()
    .indexOf(search.toUpperCase()) >= 0;
};


// Création d'un UUID
function uuid() {
  return ([1e7]+-1e3+-4e3+-8e3+-1e11).replace(/[018]/g, c =>
    (c ^ crypto.getRandomValues(new Uint8Array(1))[0] & 15 >> c / 4).toString(16)
  );
}


/*
* jQuery.ajaxQueue - A queue for ajax requests
*
* (c) 2011 Corey Frang
* Dual licensed under the MIT and GPL licenses.
*
* Requires jQuery 1.5+
*/
(function($) {

// jQuery on an empty object, we are going to use this as our Queue
var ajaxQueue = $({});

$.ajaxQueue = function( ajaxOpts ) {
    var jqXHR,
        dfd = $.Deferred(),
        promise = dfd.promise();

    // queue our ajax request
    ajaxQueue.queue( doRequest );

    // add the abort method
    promise.abort = function( statusText ) {

        // proxy abort to the jqXHR if it is active
        if ( jqXHR ) {
            return jqXHR.abort( statusText );
        }

        // if there wasn't already a jqXHR we need to remove from queue
        var queue = ajaxQueue.queue(),
            index = $.inArray( doRequest, queue );

        if ( index > -1 ) {
            queue.splice( index, 1 );
        }

        // and then reject the deferred
        dfd.rejectWith( ajaxOpts.context || ajaxOpts,
            [ promise, statusText, "" ] );

        return promise;
    };

    // run the actual query
    function doRequest( next ) {
        ajaxOpts.data.donnees = JSON.stringify(get_donnees_for_facturation(ajaxOpts.data.keys_cases_touchees));
        jqXHR = $.ajax( ajaxOpts )
            .done( dfd.resolve )
            .fail( dfd.reject )
            .then( next, next );
    }

    return promise;
};

})(jQuery);


// Variables globales
var dict_cases = {};
var dict_cases_memos = {};
var dict_conso = {};
var dict_memos = {};
var pressepapiers_unites = {};
var id_unique_multi = 1;
var dict_places_prises = {};
var dict_places_presents = {};
var dict_places_temp = {};
var cases_touchees = [];
var chrono;
var touche_clavier = null;
var aides_visuelles = false;
if (typeof portail_masquer_capacite === "undefined") {var portail_masquer_capacite = false;}


class Case_memo {
    constructor(data) {
        this.key = null;
        this.inscription = null;
        this.date = null;
        this.texte = null;
        this.pk = null;
        this.dirty = false;

        if (data) {
            Object.assign(this, data);
        };
    };

    change() {
        // Envoie les données vers le modal
        if (this.texte) {$('#saisie_memo').val(this.texte)} else {$('#saisie_memo').val("")};
        $('#saisie_memo_key').val(this.key);
        $('#modal_saisir_memo').modal('show');
    }

    importe_memo(texte, pk) {
        this.texte = texte;
        if (pk) {this.pk = pk};
        if (texte === null) {texte = ""};
        $("#" + this.key).text(texte);
    };

    set_memo(texte) {
        if (this.texte !== texte) {this.dirty = true};
        this.texte = texte;
        if ((texte === "") && (this.pk !== null)) {
            dict_suppressions.memos.push(this.pk);
            this.pk = null;
        }
        $("#" + this.key).text(texte);

        // Si mode pointeuse, enregistrement direct
        if (mode === "pointeuse") {
            $.ajax({
                type: "POST",
                url: url_enregistrer_memo,
                data: {
                    texte: texte,
                    inscription: this.inscription,
                    date: this.date,
                },
                datatype: "json",
            });
        };
    };
};


// Annulation tardive (portail) : "confirmer" (clic de l'usager), "ignorer" (traitement groupé), "convertir" (traitement automatique)
var mode_annulation_tardive = "confirmer";
var annulations_tardives_ignorees = [];

class Case_base {
    constructor(data) {
        this.type_case = null;
        this.key_case_parente = null;
        this.key = null;
        this.individu = null;
        this.groupe = null;
        this.famille = null;
        this.date = null;
        this.unite = null;
        this.activite = null;
        this.inscription = null;
        this.evenement = null;
        this.categorie_tarif = null;
        this.dela = null;
        this.dels = null;
        this.delabs = null;
        this.consommations = [];

        // Remplit à partir du dict data fourni
        if (data) {Object.assign(this, data)};
    };

    importe_conso(conso) {
        this.consommations.push(new Conso(conso));
        this.maj_affichage();
    }

    check_compatilites_unites() {
        var self = this, resultat = true;
        var unites_incompatibles = dict_unites[self.unite].incompatibilites;
        $.each(dict_cases, function(key, valeurs) {
            if (valeurs.date === self.date && valeurs.inscription === self.inscription) {
                for (var conso of valeurs.consommations) {
                    if (jQuery.inArray(conso.etat, ["reservation", "present", "attente", "demande", "apayer"]) !== -1 && jQuery.inArray(valeurs.unite, unites_incompatibles) !== -1) {
                        toastr.error("L'unité " + dict_unites[self.unite].nom + " est incompatible avec l'unité " + dict_unites[valeurs.unite].nom);
                        resultat = false;
                        return false;
                    };
                };
                if (resultat === false) {return false};
            };
        });
        return resultat;
    };

    creer_conso(data={}, maj_facturation=true, options=null) {
        // Message si jour complet
        var is_complet = $("#" + this.key).hasClass("complet");

        // Sélection du mode de saisie
        if (mode === "portail") {
            if (activite_validation_type === "MANUELLE") {
                var mode_saisie = "demande";
            } else {
                // Validation à réception du règlement : la réservation reste à payer jusqu'au règlement
                var mode_saisie = (activite_validation_type === "PAIEMENT") ? "apayer" : "reservation";
                if (is_complet) {
                    toastr.warning("Attention, il n'y a plus de place sur cette date ! Une place a été réservée sur la liste d'attente.");
                    var mode_saisie = "attente";
                }
            }
        } else {
            var mode_saisie = $("#mode_saisie").val();
            if (is_complet) {
                toastr.warning("Attention, il n'y a plus de place sur cette date !");
            };
        }

        // Tarif spécial
        if ((options == null) && dict_tarifs_speciaux) {
            if (appliquer_tarif_special(this, data, maj_facturation) === true) {return false}
        }

        // Création de la nouvelle conso
        var conso = new Conso({fields:{
            pk: uuid(),
            etat: mode_saisie,
            individu: this.individu,
            groupe : this.groupe,
            inscription: this.inscription,
            date: this.date,
            unite: this.unite,
            activite: this.activite,
            famille: this.famille,
            categorie_tarif: this.categorie_tarif,
            options: options
        }});
        // Assigne des valeurs si un dict data est donné
        if (data) {
            Object.assign(conso, data);
        };

        // Mémorise dans le pressepapiers
        pressepapiers_unites[this.unite] = {heure_debut: conso.heure_debut, heure_fin: conso.heure_fin, quantite: conso.quantite};

        // Si case parente existe, on lui envoie la conso
        if (this.key_case_parente) {
            if (!(conso in dict_cases[this.key_case_parente].consommations)) {
                dict_cases[this.key_case_parente].consommations.push(conso);
            };
        };

        // Enregistre la conso
        this.consommations.push(conso);
        this.maj_affichage();
        maj_remplissage(this.date);

        // Avertissement si une limitation de la catégorie d'événements est dépassée
        if ((this.type_case === "event") && (conso.evenement)) {
            signaler_limitations_evenements(this);
        };

        // Calcul de la facturation
        if (maj_facturation === true) {
            facturer(this);
        };

    };

    get_date_fr() {
        var datefr = new Date(this.date);
        return datefr.toLocaleDateString('fr-FR', {weekday: 'long', year: 'numeric', month: 'long', day: 'numeric'});
    }

    // Modifier une conso existante
    modifier_conso(data={}, maj_facturation=false) {
        var conso = this.consommations[0];
        Object.assign(conso, data);
        conso.dirty = true;
        this.consommations[0] = conso;
        this.maj_affichage();
        maj_remplissage(this.date);
        if (conso.facture) {
            // Par sécurité, pour éviter un recalcul d'une prestation facturée
            toastr.warning("La prestation de la consommation " + dict_unites[this.unite].nom + " ne sera pas recalculée car elle a déjà été facturée.");
            maj_facturation = false;
        };
        if (maj_facturation === true) {
            facturer(this);
        }
        return true;
    };

    detail(action="modifier") {
        // Envoie les infos de la conso vers le modal
        $('#saisie_detail_heure_debut').val(null);
        $('#saisie_detail_heure_fin').val(null);

        if (this.consommations.length > 0) {
            if (this.consommations[0].heure_debut) {$('#saisie_detail_heure_debut').val(this.consommations[0].heure_debut)};
            if (this.consommations[0].heure_fin) {$('#saisie_detail_heure_fin').val(this.consommations[0].heure_fin)};
            if (this.consommations[0].quantite) {$('#saisie_detail_quantite').val(this.consommations[0].quantite)};
            $('#saisie_detail_groupe').val(this.consommations[0].groupe);
            $("input[name='saisie_etat'][value='" + this.consommations[0].etat + "']").prop("checked",true);
        } else {
            // Envoie les infos par défaut si ajout
            if (dict_unites[this.unite].heure_debut) {$('#saisie_detail_heure_debut').val(dict_unites[this.unite].heure_debut)};
            if (dict_unites[this.unite].heure_fin) {$('#saisie_detail_heure_fin').val(dict_unites[this.unite].heure_fin)};
            $('#saisie_detail_quantite').val(1);
            $('#saisie_detail_groupe').val(this.groupe);
            $("input[name='saisie_etat'][value='" + $("#mode_saisie").val() + "']").prop("checked",true);
        };

        $('#saisie_detail_key').val(this.key);
        $('#saisie_detail_action').val(action);
        $('#modal_saisir_detail').modal('show');
    };

    // Calcule le remplissage
    calc_remplissage() {
        // Annule la maj si il y a déjà une conso affichée dans la case
        if (this.consommations.length > 0) {
            return false
        }
        ;

        var liste_places_initiales = [];
        var liste_places_restantes = [];
        var liste_seuils = [];
        var nbre_places_initiales = null;
        var nbre_places_restantes = null;
        var seuil_alerte = null;

        // Recherche pour chaque unité de remplissage les valeurs
        for (var idunite_remplissage of dict_unites[this.unite].unites_remplissage) {
            for (var idgroupe of [this.groupe, 0]) {
                // Recherche la capacité max sur le groupe
                var key1 = this.date + "_" + idunite_remplissage + "_" + idgroupe;
                if (key1 in dict_capacite) {
                    var capacite_max = dict_capacite[key1]
                } else {
                    var capacite_max = null
                }
                ;

                if (capacite_max) {
                    // Recherche le nbre de places prises
                    var nbre_places_prises = 0;
                    for (var idunite_conso of dict_unites_remplissage[idunite_remplissage]["unites_conso"]) {
                        var key2 = this.date + "_" + idunite_conso + "_" + idgroupe;
                        if (key2 in dict_places_prises) {
                            nbre_places_prises += dict_places_prises[key2]
                        }
                        ;
                    }
                    ;

                    // Calcule le nombre de places disponibles
                    liste_places_initiales.push(capacite_max)
                    liste_places_restantes.push(capacite_max - nbre_places_prises);
                    liste_seuils.push(dict_unites_remplissage[idunite_remplissage]["seuil_alerte"]);
                }
                ;
            }
            ;
        }
        ;

        // Conserve uniquement les valeurs les plus basses
        if (liste_places_initiales.length > 0) {
            nbre_places_initiales = Math.min.apply(null, liste_places_initiales)
        }
        ;
        if (liste_places_restantes.length > 0) {
            nbre_places_restantes = Math.min.apply(null, liste_places_restantes)
        }
        ;
        if (liste_seuils.length > 0) {
            seuil_alerte = Math.min.apply(null, liste_seuils)
        }
        ;

        // Envoie les valeurs à l'affichage de la case
        var texte_etat = "";
        if (mode === "portail" && portail_masquer_capacite) {
            // Option d'activité : masque les couleurs et les mentions de capacité d'accueil sur le portail
            $("#" + this.key).removeClass("disponible dernieresplaces complet");
        } else if (nbre_places_restantes !== null && (!$("#" + this.key).hasClass("fermeture"))) {
            var klass = null;
            if (nbre_places_restantes > seuil_alerte) {
                klass = "disponible"
            }
            ;
            if ((nbre_places_restantes > 0) && (nbre_places_restantes <= seuil_alerte)) {
                klass = "dernieresplaces"
            }
            ;
            if (nbre_places_restantes <= 0) {
                klass = "complet"
            }
            ;

            if (!$("#" + this.key).hasClass(klass)) {
                $("#" + this.key).removeClass("disponible dernieresplaces complet");
                $("#" + this.key).addClass(klass);
                this.maj_aria_label();
            }

            // Ajout : mise à jour du texte accessible
            if (klass === "disponible") {
                texte_etat = "Disponible";
            }
            if (klass === "dernieresplaces") {
                texte_etat = "Dernières places";
            }
            if (klass === "complet") {
                texte_etat = "Complet";
            }
        } else {
            texte_etat = "Disponible";
        }

        // Si hors délai ou fermé
        if ((this.dela === "False") || ($("#" + this.key).hasClass("fermeture"))) {
            texte_etat = "Non modifiable";
        }

        // Affichage de l'état dans le span groupe
        if ((mode === "portail") && (this.type_case !== "evenement")) {
            $("#" + this.key + " .groupe").text(aides_visuelles ? texte_etat : "");
        }

/*        // Met à jour ou crée le span accessible dans .icones
        var $span = $("#" + this.key + " .icones .sr-remplissage");
        if ($span.length) {
            $span.text(texte_etat);
        } else {
            $("#" + this.key + " .icones").append(
                "<span class='visually-hidden sr-remplissage'>" + texte_etat + "</span>"
            );
        }*/

    };

    maj_aria_label() {
        var label = this.get_date_fr() + " — " + dict_unites[this.unite].nom;

        if (this.consommations.length > 0) {
            var conso = this.consommations[0];
            // État de la consommation
            var etats = {
                "reservation": "Réservé",
                "present":     "Présent",
                "attente":     "En attente",
                "refus":       "Refusé",
                "demande":     "Demande",
                "apayer":      "À régler",
                "absenti":     "Absent (injustifié)",
                "absentj":     "Absent (justifié)",
            };
            if (conso.etat in etats) { label += " — " + etats[conso.etat]; }

            // Horaires si case horaire ou multi
            if ((this.type_case === "horaire" || this.type_case === "multi") && mode !== "portail") {
                var hdebut = conso.heure_debut ? conso.heure_debut.substring(0,5).replace(":", "h") : "?";
                var hfin   = conso.heure_fin   ? conso.heure_fin.substring(0,5).replace(":", "h")   : "?";
                label += " — " + hdebut + " à " + hfin;
            }

            // Quantité si case quantité
            if (this.type_case === "quantite" && conso.quantite) {label += " — Quantité : " + conso.quantite;}

            // Verrouillages
            if (conso.forfait === 2) {label += " — Non supprimable (forfait daté)";}
            if (conso.facture) {label += " — Facturé";}
            if (mode === "portail" && conso.dels === "False" && conso.etat !== "demande" && conso.etat !== "apayer") {
                label += " — Suppression impossible : hors délai";
            }
            if ((typeof this.is_annulation_tardive === "function") && this.is_annulation_tardive(conso)) {
                label += " — Annulation tardive : sera comptée en absence injustifiée";
            }

        } else {
            // Case vide : état de remplissage
            var el = $("#" + this.key);
            if (el.hasClass("fermeture")) {label += " — Fermé";
            } else if (el.hasClass("blocked")) {label += " — Non disponible";
            } else if (el.hasClass("complet")) {label += " — Complet";
            } else if (el.hasClass("dernieresplaces")) {label += " — Dernières places";
            } else if (el.hasClass("disponible")) {label += " — Disponible";}

            // Hors délai de modification (portail)
            if (mode === "portail" && this.dela === "False") {label += " — Modification impossible : hors délai";}
        }

        var $case = $("#" + this.key);
        $case.attr("aria-label", label);

        // RGAA 7.1 : la case est un contrôle activable (Entrée / Espace) -> rôle bouton + état
        if ($case.attr("tabindex") === "0") {
            $case.attr("role", "button");
            $case.attr("aria-pressed", this.consommations.length > 0 ? "true" : "false");
        }
    }

};

class Case_standard extends Case_base {
    constructor(data) {
        super(data);
        // Dessine la case
        $("#" + this.key).html("<span class='infos'></span><span class='icones'></span><span class='groupe'></span>");
        this.maj_affichage();
    };

    has_conso() {
        if (this.consommations.length > 0) {return true} else {return false};
    };

    // MAJ de l'affichage du contenu de la case
    maj_affichage() {
        $("#" + this.key).removeClass("reservation attente refus present absentj absenti demande apayer");
        $("#" + this.key + " .infos").html("");
        $("#" + this.key + " .groupe").html("");
        $("#" + this.key + " .icones").html("");

        // Sauvegarde le texte accessible du remplissage avant reset
        var texte_remplissage_accessible = $("#" + this.key + " .sr-remplissage").text();

        // Si c'est une case event
        if (this.type_case === "event") {
            var label_evenement = "<div style='text-transform : uppercase;font-weight: bold;' title='" + this.evenement.nom.replace(/'/g, '&#39;') + "'>" + this.evenement.nom + "</div>";
            if (this.evenement.description) {
                label_evenement += " <div title='" + this.evenement.description.replace(/'/g, '&#39;') + "'><i class='fa fa-info-circle'></i> " + this.evenement.description + "</div>";
            }
            $("#" + this.key + " .infos").html(label_evenement);
        };

        var texte_icones = "";

        // Si la case est sélectionnée
        if (this.has_conso()) {
            var conso = this.consommations[0];

            // Dessine la couleur de fond
            $("#" + this.key).addClass(conso.etat);

            // Dessine les infos
            var infos = "";
            if ((this.type_case === "horaire" || this.type_case === "multi") && (mode !== "portail")) {
                var hdebut, hfin;
                if (conso.heure_debut) {hdebut = conso.heure_debut.substring(0,5).replace(":", "h")} else {hdebut="?"};
                if (conso.heure_fin) {hfin = conso.heure_fin.substring(0,5).replace(":", "h")} else {hfin="?"};
                infos = hdebut + "-" + hfin
                $("#" + this.key + " .infos").html(infos);
            };
            if ((this.type_case === "quantite") && (mode !== "portail")) {
                if (conso.quantite) {infos = conso.quantite} else {infos = 1};
                $("#" + this.key + " .infos").html(infos);
            };

            // Dessine le nom du groupe
            if (Object.keys(dict_groupes).length > 1) {
                $("#" + this.key + " .groupe").html(dict_groupes[conso.groupe].nom);
            };
            if (mode === "portail") {
                var texte = "";
                if (conso.etat === "reservation") {texte= "Réservé"}
                if (conso.etat === "attente") {texte= "Attente"}
                if (conso.etat === "present") {texte= "Présent"}
                if (conso.etat === "refus") {texte= "Refus"}
                if (conso.etat === "demande") {texte= "Demande"}
                if (conso.etat === "apayer") {texte= "À régler"}
                if ((conso.etat === "absenti") || (conso.etat === "absentj")) {texte= "Absent"}
                if (dict_unites[this.unite].imposer_saisie_valeur && this.type_case === "horaire") {
                    texte += " (" + conso.heure_debut.substring(0,5).replace(":", "h") + "-" + conso.heure_fin.substring(0,5).replace(":", "h") + ")";
                }
                if (dict_unites[this.unite].imposer_saisie_valeur && this.type_case === "quantite") {
                    texte += " (" + conso.quantite + ")";
                }
                $("#" + this.key + " .groupe").html(texte);
            }

            // Dessine les icones
            if (conso.prestation && dict_prestations[conso.prestation] && dict_prestations[conso.prestation].forfait_date_debut) {texte_icones += " <i class='fa fa-tag' style='color: " + dict_prestations[conso.prestation].couleur + ";' title='Forfait crédit'></i>"};
            if ((conso.prestation === null) && (mode !== "portail")) {texte_icones += " <i class='fa fa-exclamation-triangle text-orange' title='Aucune prestation'></i>"};
            if (conso.etat === "present") {texte_icones += " <i class='fa fa-check-circle-o text-green' title='Présent'></i>"};
            if (conso.etat === "absenti") {texte_icones += " <i class='fa fa-times-circle-o text-red' title='Absence injustifiée'></i>"};
            if (conso.etat === "absentj") {texte_icones += " <i class='fa fa-times-circle-o text-green' title='Absence justifiée'></i>"};
            if (conso.forfait === 2) {texte_icones += " <i class='fa fa-lock text-red' title='Cette consommation est non supprimable car elle est associée à un forfait daté'></i>"};
            if (conso.facture) {texte_icones += " <i class='fa fa-file-text-o text-black-50' title='La prestation associée apparaît sur une facture' aria-hidden='true'></i>"};
            if (conso.etat === "apayer") {texte_icones += " <i class='fa fa-hourglass-half' title='Réservation à régler" + (conso.expiration ? " avant le " + conso.expiration.substring(8,10) + "/" + conso.expiration.substring(5,7) + "/" + conso.expiration.substring(0,4) + " inclus" : "") + "'></i>"};
            if ((mode === "portail") && (conso.dels === "False") && (!(conso.etat === "demande" || conso.etat === "apayer"))) {texte_icones += " <i class='fa fa-lock text-red' title='Suppression impossible : Hors délai'></i>"};
            if (this.is_annulation_tardive(conso)) {texte_icones += " <i class='fa fa-exclamation-triangle' style='color: #fd7e14;' aria-hidden='true' title='Annulation tardive : sera comptée en absence injustifiée'></i>"};

            // Pour les tests, affiche l'id de la prestation
            // $("#" + this.key + " .groupe").html(conso.prestation);
        } else {
            if ((mode === "portail") && (this.dela === "False")) {
                texte_icones += " <i class='fa fa-lock' style='color: #6c757d33;' aria-hidden='true' title='Modification impossible : Hors délai'></i><span class='visually-hidden'>Modification impossible : Hors délai</span>"
            };
        }

        // À la fin, réinjecte le span si la case est vide et qu'un état existait
        if (!this.has_conso() && texte_remplissage_accessible) {
            texte_icones += "<span class='visually-hidden sr-remplissage'>" + texte_remplissage_accessible + "</span>";
        }

        $("#" + this.key + " .icones").html(texte_icones);
        this.maj_aria_label();
    };

    // Appliquer un forfait crédit
    appliquer_forfait() {
        $('#modal_forfaits').modal('show');
        $("#id_date_debut").datepicker("setDate", moment(this.date).format("DD/MM/YYYY"));
    };

    // Annulation tardive (portail) : réservation enregistrée, encore supprimable, mais hors délai d'annulation sans frais
    is_annulation_tardive(conso) {
        return (mode === "portail") && Boolean(conso) && (conso.etat === "reservation") && (conso.pk !== null) && (!(conso.pk.toString().includes("-")))
            && (conso.dels !== "False") && (conso.delabs === "False");
    };

    // Transforme la réservation en absence injustifiée au lieu de la supprimer (le serveur applique la même règle à l'enregistrement)
    marquer_absence_injustifiee(afficher_message=true) {
        this.modifier_conso({etat: "absenti"}, true);
        if (afficher_message) {
            toastr.warning("La réservation du " + moment(this.date).format("DD/MM/YYYY") + " (" + dict_unites[this.unite].nom + ") sera enregistrée en absence injustifiée.");
        };
    };

    // Gère la suppression d'une réservation en annulation tardive.
    // Retourne null si la suppression est normale, sinon true (transformée) ou false (non supprimée : confirmation demandée ou traitement groupé)
    gerer_annulation_tardive(silencieux=false) {
        if (!(this.has_conso() && this.is_annulation_tardive(this.consommations[0]))) {return null};
        // Traitements groupés (semaine-type, traitement par lot) : pas de transformation sans confirmation individuelle
        if (silencieux || mode_annulation_tardive === "ignorer") {
            annulations_tardives_ignorees.push(this.key);
            return false;
        };
        // Traitements automatiques (unités liées) : transformation directe, cohérente avec l'unité principale
        if (mode_annulation_tardive === "convertir") {
            this.marquer_absence_injustifiee(false);
            return true;
        };
        // Clic de l'usager : demande de confirmation (en fermant d'abord une éventuelle fenêtre de saisie ouverte)
        var case_tableau = this;
        document.querySelectorAll(".modal.show").forEach(function(element) {
            if (element.id !== "modal_annulation_tardive") {bootstrap.Modal.getOrCreateInstance(element).hide()};
        });
        $("#annulation_tardive_date").text(new Date(this.date + "T12:00:00").toLocaleDateString("fr-FR", {weekday: "long", day: "numeric", month: "long", year: "numeric"}));
        $("#annulation_tardive_unite").text(dict_unites[this.unite].nom);
        $("#annulation_tardive_confirmer").off("click").on("click", function() {
            bootstrap.Modal.getOrCreateInstance(document.getElementById("modal_annulation_tardive")).hide();
            case_tableau.marquer_absence_injustifiee();
        });
        bootstrap.Modal.getOrCreateInstance(document.getElementById("modal_annulation_tardive")).show();
        return false;
    };

    // Supprimer une conso (silencieux : pas de message d'erreur, utilisé par le traitement par lot qui affiche un bilan global)
    supprimer(maj_facturation=true, silencieux=false) {
        if (this.is_locked(silencieux)) {return false}
        var annulation_tardive = this.gerer_annulation_tardive(silencieux);
        if (annulation_tardive !== null) {return annulation_tardive};
        // Mémorisation de la suppression de toutes les conso de la case (y compris d'éventuels doublons non affichés)
        for (var conso of this.consommations) {
            if ((conso.pk !== null) && (!(conso.pk.toString().includes("-"))) && (!(dict_suppressions.consommations.includes(conso.pk)))) {
                dict_suppressions.consommations.push(conso.pk);
            };
        };
        this.consommations = [];
        this.maj_affichage();
        maj_remplissage(this.date);

        // Calcul de la facturation
        if (maj_facturation === true) {
            facturer(this);
        };

        return true;
    };

    copier() {
        // Vérifie la compatiblité avec les autres unités
        if (this.check_compatilites_unites() === false) {return false};
        // Si une conso existe dans le pressepapiers, on la reproduit
        if (this.unite in pressepapiers_unites) {
            this.creer_conso(pressepapiers_unites[this.unite]);
            return true;
        };
    }

    // Attribue un état à la conso
    set_etat(etat) {
        if (this.has_conso()) {
            if ((jQuery.inArray(etat, ["present", "absenti", "absentj"]) !== -1) && (jQuery.inArray(this.consommations[0].etat, ["attente", "refus", "demande"]) !== -1)) {
                toastr.error("Vous ne pouvez pas pointer une réservation en attente, en refus ou en demande");
                return false;
            };

            if ((this.consommations[0].facture) && (jQuery.inArray(etat, ["attente", "refus"]) !== -1)) {
                toastr.error("Vous ne pouvez pas sélectionner cet état car la prestation est déjà facturée");
                return false;
            };

            // Vérifie la compatibilité avec les autres unités
            if ((etat === "reservation" || etat === "present" || etat === "demande" || etat === "apayer") && this.check_compatilites_unites() === false) {return false};

            // Modifie l'état de la conso
            this.modifier_conso({etat: etat}, true);
            return true;
        }
    };

    // Attribue un groupe à la conso
    set_groupe(groupe) {
        if (this.has_conso()) {
            this.modifier_conso({groupe: groupe}, true);
            return true;
        };
    };

    // Attribue une prestation à la conso
    set_prestation(idprestation) {
        if (this.has_conso()) {
            // Prestation inchangée (cas des autres conso de la ligne recalculée) : rien à faire,
            // ce qui évite aussi l'avertissement de modifier_conso() sur les conso déjà facturées
            if (this.consommations[0].prestation === idprestation) {return true};
            this.modifier_conso({prestation: idprestation});
            return true;
        };
    };

    // Attribue un idconso à la conso
    set_idconso(idconso) {
        if (this.has_conso()) {
            this.modifier_conso({pk: idconso});
            return true;
        };
    };

    set_dirty(etat) {
        if (this.has_conso()) {
            this.consommations[0].dirty = etat;
        };
    }

    // Vérifie si la conso est verrouillée
    is_locked(silencieux=false) {
        var afficher_erreur = function(message) {if (!silencieux) {toastr.error(message)}};
        // Case vide : rien à verrouiller
        if (this.consommations.length === 0) {return false}
        // Contrôle de toutes les conso de la case (y compris d'éventuels doublons)
        for (var conso of this.consommations) {
            if ((mode === "portail") && (conso.etat === "absenti")) {
                afficher_erreur("Cette réservation est enregistrée en absence injustifiée : elle ne peut plus être modifiée");
                return true;
            }
            if (jQuery.inArray(conso.etat, ["present", "absentj", "absenti"]) !== -1) {
                afficher_erreur("Vous ne pouvez pas modifier ou supprimer une consommation déjà pointée");
                return true;
            }
            if (conso.forfait) {
                afficher_erreur("Vous ne pouvez pas supprimer cette consommation car elle est associée à un forfait daté");
                return true;
            }
            if ((conso.facture) && (!(dict_prestations[conso.prestation] && dict_prestations[conso.prestation].forfait_date_debut))) {
                afficher_erreur("Vous ne pouvez pas modifier ou supprimer une consommation dont la prestation associée apparaît sur une facture");
                return true;
            }
            if ((mode === "portail") && (conso.etat === "refus")) {
                afficher_erreur("Vous ne pouvez pas modifier ou supprimer une consommation refusée");
                return true;
            }
            if ((mode === "portail") && (conso.dels === "False") && (!(conso.etat === "demande" || conso.etat === "apayer"))) {
                afficher_erreur("Vous êtes hors délai pour supprimer cette réservation");
                return true;
            }
        }
        return false;
    };

};

class Case_unitaire extends Case_standard {
    constructor(data) {
        super(data);
        this.type_case = "unitaire";
    };

    ajouter(data={}, maj_facturation=true) {
        if (this.has_conso()) {return false};
        if (this.dela == "False") {return false};

        // Vérifie la compatiblité avec les autres unités
        if (this.check_compatilites_unites() === false) {return false};

        // Saisie des heures par défaut
        if (!("heure_debut" in data) && dict_unites[this.unite].heure_debut) {data["heure_debut"] = dict_unites[this.unite].heure_debut};
        if (!("heure_fin" in data) && dict_unites[this.unite].heure_fin) {data["heure_fin"] = dict_unites[this.unite].heure_fin};

        // Mode pointeuse
        if (mode === 'pointeuse') {this.detail("ajouter"); return false};

        // Créer conso
        this.creer_conso(data, maj_facturation);
        return true;
    };

    // Toggle une conso
    toggle() {
        if (this.has_conso()) {
            if (mode === 'pointeuse') {
                this.detail("modifier");
            } else {
                this.supprimer();
            };
        } else {
            this.ajouter();
        };
    };

};

class Case_horaire extends Case_standard {
    constructor(data) {
        super(data);
        this.type_case = "horaire";
    };

    ajouter(data={}, maj_facturation=true) {
        if (this.has_conso()) {return false};
        if (this.dela == "False") {return false};

        // Vérifie la compatibilité avec les autres unités
        if (this.check_compatilites_unites() === false) {return false};

        // Si saisie en mode portail
        if (((mode === "portail") && (dict_unites[this.unite].imposer_saisie_valeur === false)) || (touche_clavier === 17)) {
            if (!("heure_debut" in data)) {data["heure_debut"] = dict_unites[this.unite].heure_debut};
            if (!("heure_fin" in data)) {data["heure_fin"] = dict_unites[this.unite].heure_fin};
        };

        // Saisie directe si data donnée
        if (Object.keys(data).length > 0) {
            this.creer_conso(data, maj_facturation);
            return true;
        };

        // Mode pointeuse
        if (mode === 'pointeuse') {this.detail("ajouter"); return false};

        // Envoie les heures par défaut de l'unité vers le modal
        if (dict_unites[this.unite].heure_debut) {$('#saisie_heure_debut').val(dict_unites[this.unite].heure_debut)};
        if (dict_unites[this.unite].heure_fin) {$('#saisie_heure_fin').val(dict_unites[this.unite].heure_fin)};

        $('#saisie_heure_key').val(this.key);
        $('#saisie_heure_action').val("ajouter");
        $('#modal_saisir_horaires').modal('show');
    };

    modifier () {
        // Mode pointeuse
        if (mode === 'pointeuse') {this.detail("modifier"); return false};

        // Vérifie si verrouillage
        if (this.is_locked()) {return false};

        // Envoie les heures de la conso vers le modal
        if (this.consommations[0].heure_debut) {$('#saisie_heure_debut').val(this.consommations[0].heure_debut)};
        if (this.consommations[0].heure_fin) {$('#saisie_heure_fin').val(this.consommations[0].heure_fin)};

        $('#saisie_heure_key').val(this.key);
        $('#saisie_heure_action').val("modifier");
        $('#modal_saisir_horaires').modal('show');
    };

    // Toggle une conso
    toggle() {
        if (this.has_conso()) {
            if (((mode === "portail") && (dict_unites[this.unite].imposer_saisie_valeur === false)) || (touche_clavier === 17)) {
                this.supprimer();
            } else {
                this.modifier();
            };
        } else {
            this.ajouter();
        };
    };


};

class Case_quantite extends Case_standard {
    constructor(data) {
        super(data);
        this.type_case = "quantite";
    };

    ajouter(data={}, maj_facturation=true) {
        if (this.has_conso()) {return false};
        if (this.dela == "False") {return false};

        // Vérifie la compatiblité avec les autres unités
        if (this.check_compatilites_unites() === false) {return false};

        // Saisie des heures par défaut
        if (!("heure_debut" in data) && dict_unites[this.unite].heure_debut) {data["heure_debut"] = dict_unites[this.unite].heure_debut};
        if (!("heure_fin" in data) && dict_unites[this.unite].heure_fin) {data["heure_fin"] = dict_unites[this.unite].heure_fin};

        // Si saisie en mode portail
        if (((mode === "portail") && (dict_unites[this.unite].imposer_saisie_valeur === false)) || (touche_clavier === 17)) {
            if (!("quantite" in data)) {data["quantite"] = 1};
        };

        // Saisie directe si data donnée
        if (Object.keys(data).length > 0) {
            this.creer_conso(data, maj_facturation);
            return true;
        };

        // Mode pointeuse
        if (mode === 'pointeuse') {this.detail("ajouter"); return false};

        $('#saisie_quantite_key').val(this.key);
        $('#saisie_quantite_action').val("ajouter");
        $('#modal_saisir_quantite').modal('show');
    };

    modifier () {
        // Mode pointeuse
        if (mode === 'pointeuse') {this.detail("modifier"); return false};

        // Vérifie si verrouillage
        if (this.is_locked()) {return false};

        // Envoie la quantité de la conso vers le modal
        if (this.consommations[0].quantite) {$('#saisie_quantite').val(this.consommations[0].quantite)};

        $('#saisie_quantite_key').val(this.key);
        $('#saisie_quantite_action').val("modifier");
        $('#modal_saisir_quantite').modal('show');
    };

    // Toggle une conso
    toggle() {
        if (this.has_conso()) {
            if (((mode === "portail") && (dict_unites[this.unite].imposer_saisie_valeur === false)) || (touche_clavier === 17)) {
                this.supprimer();
            } else {
                this.modifier();
            };
        } else {
            this.ajouter();
        };
    };

};


class Case_evenement extends Case_base {
    constructor(data) {
        super(data);
        this.type_case = "evenement";
        var self = this;

        // Dessine la case événement
        var key_evenement = this.date + "_" + this.unite;
        if (key_evenement in dict_evenements) {
            var liste_evenements = dict_evenements[key_evenement];

            // Création des cases html
            var html = "<table class='table table_evenements'><tbody><tr>";
            liste_evenements.forEach(function(evenement) {
                if ((self.groupe === evenement.groupe) && (!(mode === "portail") || ((mode === "portail") && (evenement.visible_portail === true)))) {
                    var classe_event = $("#" + self.key).hasClass("fermeture") ? "fermeture" : "ouvert";
                    if ($("#" + self.key).hasClass("blocked")) {classe_event = "blocked"}
                    var classe_image_event = "";
                    if ((evenement.categorie) && (dict_categories_evenements[evenement.categorie].image)) {
                        classe_image_event = "event-img-" + dict_categories_evenements[evenement.categorie].image;
                    }
                    if (evenement.image) {
                        classe_image_event = "event-img-" + evenement.image.split("/").pop().split(".").shift();
                    }
                    html += "<td tabindex='0' aria-label='" + self.get_date_fr() + " — " + dict_unites[self.unite].nom + " - " + evenement.nom + "'";
                    html += " class='case " + classe_event + " " + classe_image_event + "' id='event_" + self.key + "_" + evenement.pk + "'></td>";
                }
            });
            html += "</tr></tbody></table>";
            $("#" + this.key).html(html);

            liste_evenements.forEach(function(evenement) {
                var key_case_event = "event_" + self.key + "_" + evenement.pk;
                data['key'] = key_case_event;
                data['evenement'] = evenement;
                data['key_case_parente'] = self.key;
                var case_event = new Case_event(data);
                dict_cases[key_case_event] = case_event;
            });
        }

    };

    importe_conso(conso) {
        // Une conso sans événement ne peut pas être affichée sur une unité événementielle
        console.warn("Conso ignorée (unité événementielle sans événement associé) :", conso);
    };

    maj_affichage() {};

};


class Case_event extends Case_standard {
    constructor(data) {
        super(data);
        this.type_case = "event";
        this.key_case_parente = data.key_case_parente;
        this.maj_affichage();
    };

    ajouter() {
        if (this.has_conso()) {return false};
        if (this.dela == "False") {return false};
        // Vérifie la compatiblité avec les autres unités
        if (this.check_compatilites_unites() === false) {return false};
        // Portail : refuse la réservation si elle dépasse une limitation de la catégorie d'événements
        if ((mode === "portail") && !(autoriser_ajout_evenement(this))) {return false};
        // Vérifie s'il faut ouvrir la modal questions
        if (this.ouvrir_modal_questionnaire()) {return false}
        // Créer conso
        this.creer_conso({evenement: this.evenement.pk, heure_debut: this.evenement.heure_debut, heure_fin: this.evenement.heure_fin});
        return true;
    };

    // Toggle une conso
    toggle() {
        if (this.has_conso()) {
            if (mode === 'pointeuse') {
                this.detail("modifier");
            } else {
                if (this.ouvrir_modal_questionnaire()) {return false}
                this.supprimer();
            };
        } else {
            this.ajouter();
        };
    };

    // Vérifie s'il faut ouvrir la modal des questions
    ouvrir_modal_questionnaire() {
        if ((this.evenement.categorie) && (dict_categories_evenements[this.evenement.categorie].questions)) {
            ouvre_modal_questionnaire(this.key);
            return true;
        } else {
            return false;
        }
    }

    // Calcule le remplissage
    calc_remplissage() {
        // Annule la maj si il y a déjà une conso affichée dans la case
        if (this.consommations.length > 0) {return false};

        // Récupération de la capacité max
        var capacite_max = this.evenement.capacite_max;

        // Recherche le nbre de places prises
        var nbre_places_prises = 0;
        var key = this.date + "_" + this.unite + "_" + this.groupe + "_" + this.evenement.pk;
        if (key in dict_places_prises) {
            nbre_places_prises = dict_places_prises[key];
        }

        var texte_etat = "Disponible";
        if (mode === "portail" && portail_masquer_capacite) {
            // Option d'activité : masque les couleurs et les mentions de capacité d'accueil sur le portail
            $("#" + this.key).removeClass("disponible dernieresplaces complet");
            texte_etat = "";
        } else if (capacite_max) {
            // Calcule le nombre de places disponibles
            var nbre_places_restantes = capacite_max - nbre_places_prises;

            // Recherche le seuil d'alerte
            var liste_seuils = [];
            var seuil_alerte = null;
            for (var idunite_remplissage of dict_unites[this.unite].unites_remplissage) {
                liste_seuils.push(dict_unites_remplissage[idunite_remplissage]["seuil_alerte"]);
            };
            if (liste_seuils.length > 0) {seuil_alerte = Math.min.apply(null, liste_seuils)};

            // MAJ de l'affichage de la couleur de fond
            var klass = null;
            if (nbre_places_restantes > seuil_alerte) {klass = "disponible"};
            if ((nbre_places_restantes > 0) && (nbre_places_restantes <= seuil_alerte)) {klass = "dernieresplaces"};
            if (nbre_places_restantes <= 0) {klass = "complet"};

            if (!$("#" + this.key).hasClass(klass)) {
                $("#" + this.key).removeClass("disponible dernieresplaces complet");
                $("#" + this.key).addClass(klass);
            };

            // Ajout : mise à jour du texte accessible
            if (klass === "disponible") {texte_etat = "Disponible"}
            if (klass === "dernieresplaces") {texte_etat = "Dernières places"}
            if (klass === "complet") {texte_etat = "Complet"}
        };
        if (mode === "portail") {
            $("#" + this.key + " .groupe").text(aides_visuelles ? texte_etat : "");
        }
    };

};



class Case_multihoraires extends Case_base {
    constructor(data) {
        super(data);
        this.type_case = "multihoraires";
        this.data_case = data;

        // Dessine la case multihoraires
        var html = "<table class='table table_multihoraires'><tbody><tr>";
        html += "<td class='case multi_ajouter' style='border: 0px;'><a tabindex='0' data-key='" + this.key + "' class='bouton_ajouter_multi'"
        html += " aria-label='Ajouter une consommation le " + this.get_date_fr() + " — " + dict_unites[this.unite].nom + "' title='Ajouter une consommation' href='#'>";
        html += "<i class='fa fa-plus-circle' aria-hidden='true'></i></a></td></tr></tbody></table>";
        $("#" + this.key).html(html);

        // Maj de l'affichage
        this.maj_affichage();
    };

    maj_affichage() {
        var key_case = this.key;
        var data_case = this.data_case;
        var self = this;

        // Suppression des cases existantes
        $("#" + this.key + " td[class*='ouvert']").remove();
        for (var key of Object.keys(dict_cases)) {
            if (key.startsWith("multi_" + key_case)) {
                delete dict_cases[key];
            };
        }

        // Tri des conso par heure de début
        function compare(a, b) {
            if (a.heure_debut > b.heure_debut) {return -1};
            return 1;
        };
        this.consommations.sort(compare);

        // Prépare une liste de conso provisoire
        var liste_conso_temp = this.consommations.slice();
        if (liste_conso_temp.length === 0) {
            liste_conso_temp.push(null);
        };

        // Création des cases conso
        liste_conso_temp.forEach(function(conso) {
            // Attribue un key à la case multi
            var key_case_multi = "multi_" + key_case + "_" + id_unique_multi;
            id_unique_multi += 1;

            // Dessine la case
            var html = "<td tabindex='0' class='case ouvert' id='" + key_case_multi + "' style='border: 0px;'"
            html += " aria-label='" + self.get_date_fr() + " — " + dict_unites[self.unite].nom + "'</td>"
            $("#" + key_case + ' tr').prepend(html);

            // Création de la case virtuelle
            var data_temp = data_case;
            data_temp['key'] = key_case_multi;
            if (conso) {
                data_temp['consommations'] = [conso];
            } else {
                data_temp['consommations'] = [];
            }
            data_temp['key_case_parente'] = key_case;
            var case_multi = new Case_multi(data_temp);
            dict_cases[key_case_multi] = case_multi;
        });
    };

    ajouter() {
        if (this.dela == "False") {return false};

        // Vérifie la compatiblité avec les autres unités
        if (this.check_compatilites_unites() === false) {return false};

        // Envoie les heures par défaut de l'unité vers le modal
        if (dict_unites[this.unite].heure_debut) {$('#saisie_heure_debut').val(dict_unites[this.unite].heure_debut)};
        if (dict_unites[this.unite].heure_fin) {$('#saisie_heure_fin').val(dict_unites[this.unite].heure_fin)};

        $('#saisie_heure_key').val(this.key);
        $('#saisie_heure_action').val("ajouter");
        $('#modal_saisir_horaires').modal('show');
    };

    supprimer(conso) {
        this.consommations.splice($.inArray(conso, this.consommations), 1);
        this.maj_affichage();
        maj_remplissage(this.date);
    }
};

class Case_multi extends Case_horaire {
    constructor(data) {
        super(data);
        this.type_case = "multi";
        this.key_case_parente = data.key_case_parente;
        this.maj_affichage();
    };

    // Supprimer une conso
    supprimer() {
        if (this.is_locked()) {return false}
        var annulation_tardive = this.gerer_annulation_tardive();
        if (annulation_tardive !== null) {return annulation_tardive};
        // Mémorisation de la suppression
        if (!(this.consommations[0].pk.toString().includes("-"))) {
            dict_suppressions.consommations.push(this.consommations[0].pk);
        };
        // Supprime également la conso dans la case parente
        dict_cases[this.key_case_parente].supprimer(this.consommations[0]);
        this.consommations = [];
        this.maj_affichage();
        facturer(dict_cases[this.key_case_parente])
        return true;
    };
};




class Conso {
    constructor(conso) {
        this.pk = null;
        this.activite = null;
        this.inscription = null;
        this.groupe = null;
        this.heure_debut = null;
        this.heure_fin = null;
        this.etat = null;
        this.verrouillage = null;
        this.date_saisie = null;
        this.utilisateur = null;
        this.categorie_tarif = null;
        this.famille = null;
        this.prestation = null;
        this.forfait = null;
        this.facture = null;
        this.quantite = 1;
        this.statut = null;
        this.case = null;
        this.etiquettes = [];
        this.evenement = null;
        this.badgeage_debut = null;
        this.badgeage_fin = null;
        this.options = null;
        this.extra = null;
        this.expiration = null;
        this.dirty = false;
        this.dels = null;

        // Importation depuis un array
        if (conso) {
            if ("fields" in conso) {
                Object.assign(this, conso.fields);
                if (conso.fields.pk) {
                    this.pk = conso.fields.pk;
                } else {
                    this.pk = conso.pk;
                }

            } else {
                Object.assign(this, conso);
                this.pk = conso.pk;
            }
        };

        // Importation des données de la prestation associée
        if (this.prestation in dict_prestations) {
            this.facture = dict_prestations[this.prestation].facture
        };

    }
};





$(function () {
    var case_contextmenu = null;

    // Mémorise et applique les aides visuelles
    const STORAGE_KEY = "noethysweb_planning_aides_visuelles";

    function setAidesVisuelles(active) {
        $("#btn_aides_visuelles, #menu_aides_visuelles").attr("aria-checked", String(active));
        $(".badge_aides_visuelles")
            .text(active ? "ON" : "OFF")
            .toggleClass("bg-danger", !active)
            .toggleClass("bg-success", active);
        $("body").toggleClass("aides-visuelles-actives", active);
        aides_visuelles = active;
    }

    // Restauration depuis localStorage
    setAidesVisuelles(localStorage.getItem(STORAGE_KEY) === "true");

    $('#btn_aides_visuelles').on("click", function () {
        const active = $(this).attr("aria-checked") === "true";
        setAidesVisuelles(!active);
        localStorage.setItem(STORAGE_KEY, String(!active));
        $.each(dict_cases, function (key, case_tableau) {case_tableau.calc_remplissage()});
    });

    // Mémorise la touche enfoncée
    $(window).keydown(function(evt) {touche_clavier = evt.which})
    .keyup(function(evt) {touche_clavier = null});

    // Clic sur les cases
    var isMouseDown = false, statut, ancienne_case;
    $(document).on('mousedown', ".table td[class*='ouvert']", function(e) {
        // Si clic gauche de la souris
        if (e.which === 1) {
            isMouseDown = true;
            var case_tableau = dict_cases[$(this).attr('id')];
            statut = case_tableau.has_conso();
            action_sur_clic(case_tableau, statut);
            return false; // prevent text selection
        }
    });
    $(document).on('mouseover', ".table td[class*='ouvert']", function(e) {
        var case_tableau = dict_cases[$(this).attr('id')];
        if (isMouseDown && ancienne_case !== case_tableau) {
            action_sur_clic(case_tableau, statut);
        }
        ancienne_case = case_tableau;
    });
    $(document).mouseup(function () {
        isMouseDown = false;
    });
    $(document).on('keydown', ".table td[class*='ouvert']", function(e) {
        // Si touch Entrée ou Espace
        if (e.key === 'Enter' || e.key === ' ') {
            var case_tableau = dict_cases[$(this).attr('id')];
            action_sur_clic(case_tableau, case_tableau.has_conso());
            return false; // prevent text selection
        }
    });

    function action_sur_clic(case_tableau, statut) {
        if (touche_clavier === 65 && mode !== "portail") {case_tableau.set_etat("reservation")}
        else if (touche_clavier === 80 && mode !== "portail") {case_tableau.set_etat("present")}
        else if (touche_clavier === 74 && mode !== "portail") {case_tableau.set_etat("absentj")}
        else if (touche_clavier === 73 && mode !== "portail") {case_tableau.set_etat("absenti")}
        else if (touche_clavier === 68 && mode !== "portail") {case_tableau.set_etat("demande")}
        else if (touche_clavier === 67) {case_tableau.copier()}
        else if (touche_clavier === 83) {case_tableau.supprimer()}
        else {
            // Pointage one click
            if ($("#switch_pointage_one_click").is(":checked")) {
                case_tableau.set_etat($("#mode_saisie").val());
                return;
            }

            // Toggle sur la case cliquée
            if (case_tableau.has_conso() === statut) {case_tableau.toggle()};

            // Toggle sur case bis sur touche raccourci unité
            if (touche_clavier in dict_touches_raccourcis) {
                var key_case_bis = case_tableau.date + "_" + case_tableau.inscription + "_" + dict_touches_raccourcis[touche_clavier];
                if (key_case_bis in dict_cases && key_case_bis !== case_tableau.key && dict_cases[key_case_bis].has_conso() === statut) {case_supp = dict_cases[key_case_bis].toggle()};
            }
        }
    };

    // Menu contextuel
    function afficher_menu_contextuel(x, y) {
        var menu = $("#contextMenu");
        var liste = menu.children(".ctx_corps");
        var marge = 5;
        // Mesure le menu dans sa taille naturelle, sans l'afficher
        liste.css({"max-height": "", "overflow-y": ""});
        menu.css({display: "block", visibility: "hidden", left: 0, top: 0});
        var largeur = menu.outerWidth(true);
        var hauteur = menu.outerHeight(true);
        var largeur_fenetre = window.innerWidth;
        var hauteur_fenetre = window.innerHeight;

        // Si le menu dépasse en bas, il s'ouvre au-dessus du curseur
        if (y + hauteur > hauteur_fenetre - marge) {
            y = (y - hauteur >= marge) ? y - hauteur : Math.max(marge, hauteur_fenetre - hauteur - marge);
        }
        // Si le menu dépasse à droite, il s'ouvre à gauche du curseur
        if (x + largeur > largeur_fenetre - marge) {
            x = Math.max(marge, x - largeur);
        }
        // Si le menu est plus haut que la fenêtre, il devient défilant
        if (hauteur > hauteur_fenetre - 2 * marge) {
            y = marge;
            liste.css({"max-height": (hauteur_fenetre - 2 * marge - (hauteur - liste.outerHeight())) + "px", "overflow-y": "auto"});
        }
        menu.css({left: x, top: y, visibility: "visible"});
    };

    $(document).on('contextmenu', ".ouvert", function(e) {
        case_contextmenu = dict_cases[$(this).attr('id')];
        if (!$("#contextMenu").is(':visible') && case_contextmenu.has_conso()) {
            var conso = case_contextmenu.consommations[0];

            // En-tête : unité et date
            var date = case_contextmenu.get_date_fr();
            $("#ctx_titre").text(case_contextmenu.unite in dict_unites ? dict_unites[case_contextmenu.unite].nom : "");
            $("#ctx_date").text(date.charAt(0).toUpperCase() + date.slice(1));

            // Groupes de l'activité
            var conteneur = $("#contextMenu .ctx_groupes").empty();
            liste_groupes.forEach(function(groupe) {
                if (groupe.fields.activite === case_contextmenu.activite) {
                    conteneur.append($("<button type='button' role='menuitemradio' class='ctx_action ctx_groupe'>").attr({"data-groupe": groupe.pk, "title": groupe.fields.nom}).text(groupe.fields.nom));
                };
            });
            $("#ctx_bloc_groupes").toggle(conteneur.children().length > 0);

            // Met en évidence l'état et le groupe de la conso
            $("#contextMenu .ctx_action").removeClass("ctx_actif").attr("aria-checked", null);
            $("#contextMenu .ctx_etat[data-etat='" + conso.etat + "'], #contextMenu .ctx_groupe[data-groupe='" + conso.groupe + "']").addClass("ctx_actif").attr("aria-checked", "true");

            // Affiche le menu en le gardant dans la fenêtre
            afficher_menu_contextuel(e.clientX, e.clientY);
        } else {
            $("#contextMenu").css({display: "none"});
        }
        return false;
    });
    $('html').click(function() {
         $("#contextMenu").hide();
    });
    $(document).on('keydown', function(e) {
        if (e.key === "Escape") {$("#contextMenu").hide()};
    });
    $(document).on('contextmenu', "#contextMenu", function() {
        return false;
    });
    $(document).on('click', "#contextMenu .ctx_action", function(e) {
        var action = this.dataset.action;
        $("#contextMenu").hide();
        if (action === "forfait") {case_contextmenu.appliquer_forfait()};
        if (action === "modifier") {case_contextmenu.detail("modifier")};
        if (action === "supprimer") {case_contextmenu.supprimer()};
        if (this.dataset.etat) {case_contextmenu.set_etat(this.dataset.etat)};
        if (this.dataset.groupe) {case_contextmenu.set_groupe(this.dataset.groupe)};
        return false;
    });

    // Clic sur les cases mémo
    $(".table td[class*='memo']").click(function (e) {
        dict_cases_memos[$(this).attr('id')].change();
        return false; // prevent text selection
    });

    // Touche Entrée ou espace sur les cases mémo
    $(".table td[class*='memo']").keydown(function (e) {
        if (e.key === 'Enter' || e.key === ' ') {
            dict_cases_memos[$(this).attr('id')].change();
            return false;
        }
    });

    // Clic sur le bouton Ajouter un multi
    $(".bouton_ajouter_multi").click(function(e){
        e.preventDefault();
        var case_multihoraires = dict_cases[this.dataset.key];
        case_multihoraires.ajouter();
        return false;
    });

    // Barre de recherche
    $('#rechercher').on('input',function(e){
        $(".table-grille tr[class*='masquer']").removeClass("masquer");
        $(".table-grille tbody th:not(:icontains('" + $(this).val() + "')):not('.date_regroupement')").closest("tr").addClass("masquer");
    });

    // Recherche avec l'alphabet
    $(".bouton_alphabet").click(function(e){
        var scrolled = false;
        $(".table-grille tbody th").each(function() {
            if ($(this)[0].innerText.substring(0,1) === e.target.innerText) {
                if (scrolled === false) {
                    var $container = $("#table_grille");
                    var $scrollTo = $(this);
                    $container.scrollTop($scrollTo.offset().top - $container.offset().top + $container.scrollTop() - $scrollTo[0].offsetHeight);
                    scrolled = true;
                }
                $(this).fadeTo(100, 0.3, function() { $(this).fadeTo(500, 1.0); });
            }
        });
    });


});


// Calcul des places prises
function maj_remplissage(date) {
    dict_places_prises = {};
    dict_places_presents = {};
    // Recherche des places prises affichées
    $.each(dict_cases, function (key, case_tableau) {
        if (!(case_tableau.type_case === "evenement") && !(case_tableau.type_case === "multi")) {
            for (var conso of case_tableau.consommations) {
                // Mémorise les places pour chaque conso
                if (conso.etat === "reservation" || conso.etat === "present" || conso.etat === "apayer") {
                    for (var idgroupe of [conso.groupe, 0]) {
                        var key = conso.date + "_" + conso.unite + "_" + idgroupe;
                        if (!(key in dict_places_prises)) {dict_places_prises[key] = 0};
                        if (conso.quantite) {var quantite = conso.quantite} else {quantite = 1};
                        dict_places_prises[key] += quantite;

                        // Mémorise uniquement les présents pour les totaux
                        if (conso.etat === "present") {
                            if (!(key in dict_places_presents)) {dict_places_presents[key] = 0};
                            dict_places_presents[key] += quantite;
                        }

                        // Mémorise également les événements
                        if (conso.evenement) {
                            key += "_" + conso.evenement;
                            if (!(key in dict_places_prises)) {dict_places_prises[key] = 0};
                            dict_places_prises[key] += 1;
                            // Mémorise uniquement les présents pour les totaux
                            if (conso.etat === "present") {
                                if (!(key in dict_places_presents)) {dict_places_presents[key] = 0};
                                dict_places_presents[key] += 1;
                            }
                        };
                    };
                };
            };
        };
    });

    // Ajout des places des individus non affichés (additionnées : une même clé peut exister des deux côtés)
    $.each(dict_places, function (key, nbre) {
        dict_places_prises[key] = (dict_places_prises[key] || 0) + nbre;
    });

    dict_places_temp = dict_places_prises;
    if ($("#id_afficher_presents_totaux").val() === "oui") {
        dict_places_temp = dict_places_presents;
    }

    // Maj de la box totaux : consommations
    $("#table_totaux td[id^='total_']").not("[id^='total_remplissage_']").each(function() {
        var key = periode_json.selections.jour + "_" + this.id.slice(6);
        var nbre = (key in dict_places_temp) ? dict_places_temp[key] : 0;
        $(this).html(nbre).toggleClass("totaux-zero", nbre === 0);
    });

    // Maj de la box totaux : remplissage (places prises, case colorée selon la capacité de l'unité de remplissage)
    var lignes_remplissage = $("#table_totaux .totaux-remplissage").each(function() {
        // Masque les unités de remplissage en dehors de leurs dates d'utilisation
        var jour = periode_json.selections.jour;
        $(this).toggleClass("totaux-hors-dates", (this.dataset.debut && jour < this.dataset.debut) || (this.dataset.fin && jour > this.dataset.fin) ? true : false);
    });
    $("#table_totaux").toggleClass("sans-remplissage", !lignes_remplissage.not(".totaux-hors-dates").length);
    var afficher_presents = (dict_places_temp === dict_places_presents);
    $("#table_totaux td[id^='total_remplissage_']").each(function() {
        var idunite_remplissage = $(this).data("idunite");
        var idgroupe = $(this).data("idgroupe");
        var nbre_affiche = 0;
        var nbre_inscrits = 0;
        if (idunite_remplissage in dict_unites_remplissage) {
            for (var idunite_conso of dict_unites_remplissage[idunite_remplissage]["unites_conso"]) {
                var key = periode_json.selections.jour + "_" + idunite_conso + "_" + idgroupe;
                nbre_affiche += dict_places_temp[key] || 0;
                nbre_inscrits += dict_places_prises[key] || 0;
            };
        };

        // Capacité et seuil d'alerte (même règle de couleur que les cases de la grille)
        var classe = "";
        var titre = $(this).data("libelle") + " : ";
        if (afficher_presents) {titre += nbre_affiche + " présent" + (nbre_affiche > 1 ? "s" : "") + " · "};
        var capacite = dict_capacite[periode_json.selections.jour + "_" + idunite_remplissage + "_" + idgroupe];
        if (capacite) {
            var restantes = capacite - nbre_inscrits;
            var seuil = (idunite_remplissage in dict_unites_remplissage) ? dict_unites_remplissage[idunite_remplissage]["seuil_alerte"] : 0;
            classe = restantes <= 0 ? "totaux-complet" : (restantes <= seuil ? "totaux-dernieresplaces" : "totaux-disponible");
            titre += nbre_inscrits + " / " + capacite + " places · " + (restantes <= 0 ? "complet" : restantes + " restante" + (restantes > 1 ? "s" : ""));
        } else {
            titre += nbre_inscrits + " place" + (nbre_inscrits > 1 ? "s" : "") + " prise" + (nbre_inscrits > 1 ? "s" : "") + " · aucune capacité définie";
        };
        $(this).removeClass("totaux-disponible totaux-dernieresplaces totaux-complet").addClass(classe).attr("title", titre);
        $(this).find("span").text(nbre_affiche);
    });

    // MAJ du remplissage des cases
    $.each(dict_cases, function (key, case_tableau) {
        if ((date === undefined) || (case_tableau.date === date)) {
            case_tableau.calc_remplissage();
        };
    });

};


// Enchaînement de fenêtres modales (ex : Outils > Traitement par lot) : Bootstrap 4 retire la classe "modal-open"
// du body à la fin de la fermeture de la première fenêtre, alors que la seconde est déjà ouverte, ce qui bloque
// son défilement vertical. On rétablit la classe si une fenêtre modale est encore affichée.
$(document).on("hidden.bs.modal", ".modal", function () {
    if ($(".modal.show").length > 0) {
        $("body").addClass("modal-open");
    };
});

// Actions au chargement de la page
$(document).ready(function() {

    // Importe les conso en mémoire
    $.each(dict_conso, function (key, liste_conso) {
        if (key in dict_cases) {
            liste_conso.forEach(function(conso) {
                dict_cases[key].importe_conso(conso);
            });
        };
    });

    // Importe les conso existantes
    for (var conso of liste_conso_existantes) {
        var key = conso.fields.date + "_" + conso.fields.inscription + "_" + conso.fields.unite;
        if (conso.fields.evenement !== null) {key = "event_" + key + "_" + conso.fields.evenement};
        if ((key in dict_cases) && !(key in dict_conso)) {
            conso.fields.dels = dict_cases[key].dels;
            conso.fields.delabs = dict_cases[key].delabs;
            dict_cases[key].importe_conso(conso);
        };
    };

    // Importe les mémos en mémoire
    $.each(dict_memos, function (key, valeurs) {
        if (key in dict_cases_memos) {
            dict_cases_memos[key].importe_memo(valeurs.texte, valeurs.pk);
        };
    });

    // Importe les mémos journaliers
    for (var memo of liste_memos_existants) {
        var key = memo.fields.date + "_" + memo.fields.inscription;
        if ((key in dict_cases_memos) && !(key in dict_memos)) {
            dict_cases_memos[key].importe_memo(memo.fields.texte, memo.pk);
        };
    };

    // MAJ du remplissage
    maj_remplissage();

    // MAJ du box facturation
    maj_box_facturation();

    // Affiche la table
    $(".table").removeClass("masquer");
    $("#in_progress").addClass("masquer");
    $("#in_progress").removeClass("overlay");

    $('[name=bouton_outils]').on('click', function(event) {
        $('#modal_outils').modal('show');
    });

    $('[name=bouton_parametres]').on('click', function(event) {
        $('#modal_parametres').modal('show');
    });

    $('[name=bouton_totaux]').on('click', function(event) {
        $('#modal_totaux').modal('show');
    });

    $('[name=bouton_suggestions]').on('click', function(event) {
        $('#modal_suggestions').modal('show');
    });

    $('.suggestion').on('click', function(event) {
        $('#rechercher').val($(this).data("suggestion")).trigger("input");
        $('#modal_suggestions').modal('hide');
    });

    $('[name=bouton_enregistrer]').on('click', function(event) {
        // Portail : contrôle des limitations des catégories d'événements avant d'afficher la boîte d'attente
        if ((mode === "portail") && (!(valider_limitations_evenements()))) {return false};
        if (afficher_facturation === false) {
            // Si mode portail, on génére la facturation avant le submit
            var box = bootbox.dialog({
                message: "<p class='text-center mb-0'><i class='fa fa-spin fa-cog'></i> Veuillez patienter...</p>",
                closeButton: false
            });
            tout_recalculer();
        } else {
            $('#form-maj').submit();
        }
    });

    $('[name=bouton_annuler]').on('click', function(event) {
        if (mode === "pointeuse") {
            window.location.href = url_annuler;
            return
        };
        var box = bootbox.dialog({
            title: "Fermer le planning",
            message: "Souhaitez-vous vraiment fermer le planning ? <br>Les éventuelles modifications effectuées seront perdues...",
            closeButton: false,
            buttons: {
                ok: {
                    label: "<i class='fa fa-check'></i> Oui, je veux fermer",
                    className: 'btn-primary',
                    callback: function(){
                        window.location.href = url_annuler;
                    }
                },
                cancel: {
                    label: "<i class='fa fa-ban'></i> Non, je veux rester",
                    className: 'btn-danger',
                }
            }
        });
    });

    // Envoi des paramètres au format json vers le form de maj
    $("#form-maj").on('submit', function(event) {

        if ((mode === "portail") && (!(valider_limitations_evenements()))) {
            event.preventDefault();
            // La boîte d'attente peut être en cours d'ouverture (une fermeture pendant l'animation est ignorée par Bootstrap)
            $(".bootbox").one("shown.bs.modal", function () {bootbox.hideAll()});
            bootbox.hideAll();
            setTimeout(function () {bootbox.hideAll()}, 600);
            return false;
        }

        if (((mode !== "portail") || (afficher_facturation === true)) && (mode !== "pointeuse")) {

            // Vérifie qu'il n'y a pas un calcul de facturation en cours
            if (!($("#loader_facturation").hasClass("masquer"))) {
                event.preventDefault();
                toastr.error("Vous devez attendre la fin du calcul de la facturation avant de pouvoir quitter");
                return false;
            };

            // Affiche un loader durant le submit
            var box = bootbox.dialog({
                message: "<p class='text-center mb-0'><i class='fa fa-spin fa-cog margin-r-5'></i> Veuillez patienter...</p>",
                closeButton: false
            });

        };

        // Validation du formulaire
        return validation_form(event);
    });

});

// ---------------------- Limitations des catégories d'événements ----------------------
// Toutes les consommations sont comptées, quel que soit leur état. La semaine va du lundi au dimanche (ISO).

var MOIS_LIMITATIONS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];

function get_periode_limitation(regle, date) {
    // Renvoie {key, label} de la période de la règle contenant la date, ou null si la date n'est pas concernée
    var d = moment(date, "YYYY-MM-DD");
    if (regle.periode === "JOUR") {
        return {key: d.format("YYYY-MM-DD"), label: "par jour (le " + d.format("DD/MM/YYYY") + ")"};
    };
    if (regle.periode === "SEMAINE") {
        var lundi = d.clone().startOf("isoWeek");
        return {key: lundi.format("YYYY-MM-DD"), label: "par semaine (semaine du " + lundi.format("DD/MM/YYYY") + ")"};
    };
    if (regle.periode === "MOIS") {
        return {key: d.format("YYYY-MM"), label: "par mois (" + MOIS_LIMITATIONS[d.month()] + " " + d.year() + ")"};
    };
    if (regle.periode === "ANNEE") {
        return {key: d.format("YYYY"), label: "par année (" + d.year() + ")"};
    };
    if ((regle.periode === "PERIODE") && regle.date_debut && regle.date_fin && (date >= regle.date_debut) && (date <= regle.date_fin)) {
        return {key: "P", label: "entre le " + moment(regle.date_debut).format("DD/MM/YYYY") + " et le " + moment(regle.date_fin).format("DD/MM/YYYY")};
    };
    return null;
};

function get_depassements_limitations(filtre=null, ajout=false) {
    // Renvoie la liste des dépassements : [{individu, categorie, texte_limite, nbre}]
    // filtre (facultatif) : {individu, categorie, date} pour ne contrôler que les périodes contenant cette date
    // ajout : si true, compte en plus une nouvelle réservation à la date du filtre (contrôle avant ajout)
    var donnees = (typeof conso_limitations_evenements !== "undefined") ? conso_limitations_evenements : {};

    // Consommations de la grille sur des événements dont la catégorie a des règles
    var reservations = {};
    var pk_grille = new Set();
    $.each(dict_cases, function (key, case_tableau) {
        if ((case_tableau.type_case !== "event") || !(case_tableau.evenement) || !(case_tableau.evenement.categorie)) {return true};
        var idcategorie = case_tableau.evenement.categorie;
        if (!(dict_categories_evenements[idcategorie]) || !(dict_categories_evenements[idcategorie].limitations.length)) {return true};
        for (var conso of case_tableau.consommations) {
            pk_grille.add(String(conso.pk));
            var key = case_tableau.individu + "_" + idcategorie;
            if (!(key in reservations)) {reservations[key] = {individu: case_tableau.individu, categorie: idcategorie, liste: []}};
            reservations[key].liste.push({date: case_tableau.date, nouvelle: String(conso.pk).indexOf("-") >= 0});
        };
    });

    // Consommations de la base absentes de la grille (hors période affichée, unités masquées...) et non supprimées
    var suppressions = new Set(dict_suppressions.consommations.map(String));
    for (var item of (donnees.conso_existantes || [])) {
        var idconso = String(item[0]), idindividu = item[1], idcategorie = item[2], date = item[3];
        if (pk_grille.has(idconso) || suppressions.has(idconso)) {continue};
        var key = idindividu + "_" + idcategorie;
        if (!(key in reservations)) {reservations[key] = {individu: idindividu, categorie: idcategorie, liste: []}};
        reservations[key].liste.push({date: date, nouvelle: false});
    };

    // Réservation virtuelle (contrôle avant ajout)
    if (filtre && ajout) {
        var key = filtre.individu + "_" + filtre.categorie;
        if (!(key in reservations)) {reservations[key] = {individu: filtre.individu, categorie: filtre.categorie, liste: []}};
        reservations[key].liste.push({date: filtre.date, nouvelle: true});
    };

    // Comptage par période
    var depassements = [];
    $.each(reservations, function (key, groupe) {
        if (filtre && ((groupe.individu != filtre.individu) || (groupe.categorie != filtre.categorie))) {return true};
        var dict_categorie = dict_categories_evenements[groupe.categorie];
        for (var regle of dict_categorie.limitations) {
            var periodes = {};
            for (var reservation of groupe.liste) {
                var periode = get_periode_limitation(regle, reservation.date);
                if (!(periode)) {continue};
                if (filtre && (get_periode_limitation(regle, filtre.date) || {}).key !== periode.key) {continue};
                if (!(periode.key in periodes)) {periodes[periode.key] = {label: periode.label, nbre: 0, nouvelles: 0}};
                periodes[periode.key].nbre += 1;
                if (reservation.nouvelle) {periodes[periode.key].nouvelles += 1};
            };
            $.each(periodes, function (key_periode, periode) {
                // Seules les périodes où des réservations ont été ajoutées sont signalées
                if ((periode.nbre > regle.nbre_max) && (periode.nouvelles > 0)) {
                    depassements.push({
                        individu: groupe.individu, categorie: groupe.categorie,
                        texte_limite: regle.nbre_max + " événement" + (regle.nbre_max > 1 ? "s" : "") + " de type '" + dict_categorie.nom + "' " + periode.label,
                        nbre: periode.nbre,
                    });
                };
            });
        };
    });
    return depassements;
};

function get_message_limitation(depassement) {
    if (mode === "portail") {
        return "Vous ne pouvez pas réserver plus de " + depassement.texte_limite + ".";
    };
    var donnees = (typeof conso_limitations_evenements !== "undefined") ? conso_limitations_evenements : {};
    var nom = (donnees.individus || {})[depassement.individu] || "L'individu";
    return "Attention : " + nom + " dépasse la limite de " + depassement.texte_limite + " (" + depassement.nbre + " événements). L'enregistrement reste possible.";
};

function get_filtre_limitation(case_tableau) {
    return {individu: case_tableau.individu, categorie: case_tableau.evenement.categorie, date: case_tableau.date};
};

function autoriser_ajout_evenement(case_tableau) {
    // Portail : appelée avant l'ajout d'une réservation sur un événement. Renvoie false (avec un message) si une limite serait dépassée
    if (!(case_tableau.evenement) || !(case_tableau.evenement.categorie)) {return true};
    var depassements = get_depassements_limitations(get_filtre_limitation(case_tableau), true);
    if (depassements.length) {
        // preventDuplicates désactivé : le message doit s'afficher à chaque clic refusé
        toastr.error(get_message_limitation(depassements[0]), null, {preventDuplicates: false});
        return false;
    };
    return true;
};

function signaler_limitations_evenements(case_tableau) {
    // Grilles de gestion : appelée après l'ajout d'une consommation sur un événement. Simple avertissement (non bloquant)
    if ((mode === "portail") || (mode === "pointeuse")) {return};
    for (var depassement of get_depassements_limitations(get_filtre_limitation(case_tableau))) {
        toastr.warning(get_message_limitation(depassement));
    };
};

function valider_limitations_evenements() {
    // Contrôle avant enregistrement au portail (le serveur refait le contrôle)
    var depassements = get_depassements_limitations();
    if (depassements.length) {
        toastr.error(get_message_limitation(depassements[0]));
        return false;
    };
    return true;
};

function Get_activite() {
    // return selection_activite;
    return $('#selection_activite').val();
};


function validation_form(event) {

    // Mémorise les conso
    $.each(dict_cases, function (key, case_tableau) {
        if (!(case_tableau.type_case === "evenement") && !(case_tableau.type_case === "multi")) {
            dict_conso[key] = case_tableau.consommations;
        }
        ;
    });

    // Mémorise les mémos
    $.each(dict_cases_memos, function (key, case_memo) {
        dict_memos[key] = {
            "pk": case_memo.pk, "texte": case_memo.texte, "inscription": case_memo.inscription,
            "date": case_memo.date, "dirty": case_memo.dirty
        };
    });

    // Validation des données
    if (Get_periode() === false) {
        event.preventDefault();
        return false;
    };

    // Envoi des données à django
    var donnees = JSON.stringify({
        "individus": Get_individus(),
        "periode": Get_periode(),
        "activite": Get_activite(),
        "ancienne_activite": selection_activite,
        "groupes": Get_groupes(),
        "classes": Get_classes(),
        "mode_parametres": Get_mode_parametres(),
        "consommations": dict_conso,
        "memos": dict_memos,
        "options": Get_options(),
        "suppressions": dict_suppressions,
        "prestations": dict_prestations,
    });
    $('#donnees').val(donnees);
    return true;
};


function afficher_loader_facturation(etat) {
    if (etat) {
        $("#loader_facturation").removeClass("masquer");
        $("#loader_facturation").addClass("overlay");
    } else {
        $("#loader_facturation").removeClass("overlay");
        $("#loader_facturation").addClass("masquer");
    }
};

function search_unites_liees(case_tableau) {
    $.each(dict_cases, function (key, valeurs) {
        if (valeurs.date === case_tableau.date && valeurs.inscription === case_tableau.inscription) {
            for (var conso of valeurs.consommations) {
                // Unités dépendantes
                dependances_unite = dict_unites[conso.unite].dependances;
                if (dependances_unite.length > 0) {
                    // Recherche les états des unités dépendantes
                    var conso_trouvees = [];
                    var dependance_non_affichee = false;
                    for (var idunite_dependance of dependances_unite) {
                        let key_unite_dependance = conso.date + "_" + conso.inscription + "_" + idunite_dependance;
                        if (key_unite_dependance in dict_cases) {
                            var case_dependance = dict_cases[key_unite_dependance]
                            for (var conso_unite_dependance of case_dependance.consommations) {
                                dict_cases[key].modifier_conso({etat: conso_unite_dependance.etat}, false);
                                conso_trouvees.push(conso_unite_dependance);
                            }
                        } else {
                            // Unité non affichée (ex : masquée sur le portail) : son contenu est inconnu ici
                            dependance_non_affichee = true;
                        }
                    }
                    // Si aucune conso dépendante (et toutes les unités dépendantes sont affichées), on supprime la conso
                    if ((conso_trouvees.length === 0) && (dependance_non_affichee === false)) {
                        mode_annulation_tardive = "convertir";
                        try {dict_cases[key].supprimer()} finally {mode_annulation_tardive = "confirmer"};
                    }
                }
                // Unités solidaires
                solidaires_unite = dict_unites[conso.unite].solidaires;
                if (solidaires_unite.length > 0) {
                    // Recherche les états des unités solidaires
                    for (var idunite_solidaire of solidaires_unite) {
                        let key_unite_solidaire = conso.date + "_" + conso.inscription + "_" + idunite_solidaire;
                        // Unité événementielle : on coche l'événement uniquement s'il est seul ce jour-là (sinon choix laissé à l'usager)
                        if (dict_unites[idunite_solidaire].type === "Evenement") {
                            var cases_events = [];
                            $.each(dict_cases, function (key_event, case_event) {
                                if ((case_event.type_case === "event") && (case_event.key_case_parente === key_unite_solidaire) &&
                                    (case_event.evenement.groupe === case_event.groupe) && (case_event.evenement.visible_portail === true)) {
                                    cases_events.push(case_event);
                                }
                            });
                            if ((cases_events.length === 1) && !(cases_events[0].has_conso())) {
                                // ajouter() applique les contrôles : délai, incompatibilités, limitations, questionnaire
                                cases_events[0].ajouter();
                            }
                            continue;
                        }
                        // On ne crée la conso que si la case solidaire est vide (sinon doublon à chaque clic sur la ligne)
                        if ((key_unite_solidaire in dict_cases) && (dict_cases[key_unite_solidaire].consommations.length === 0)) {
                            var case_solidaire = dict_cases[key_unite_solidaire]
                            case_solidaire.creer_conso({etat: conso.etat}, false);
                        }
                    }
                }
            }
        }
    })
}

function facturer(case_tableau) {
    // Si mode portail, on évite le calcul de la facturation
    if (mode === "portail") {
        search_unites_liees(case_tableau);
        if (afficher_facturation === false) {
            return false;
        }
    }
    // Si mode pointeuse, on affiche un loader (les pointeuses classique et compacte affichent leur propre indicateur, qui bloque aussi la saisie)
    var indicateur = get_indicateur_pointeuse();
    if (indicateur) {
        indicateur.debut_enregistrement();
    } else if ((mode === "pointeuse") && (!($(".bootbox").is(":visible")))) {
        box = bootbox.dialog({
            message: "<p class='text-center mb-0'><i class='fa fa-spin fa-cog margin-r-5'></i> Veuillez patienter...</p>",
            closeButton: false, animate: false, centerVertical: true, size: "small",
        });
    }

    afficher_loader_facturation(true);
    cases_touchees.push(case_tableau.key);
    clearTimeout(chrono);
    chrono = setTimeout(function () {
        ajax_facturer(cases_touchees);
        cases_touchees = [];
    }, indicateur ? indicateur.delai_envoi : 1000);
};

// Pointeuse compacte : objet déclaré par pointeuse_compacte.js, absent des autres pages (gestionnaire, pointeuse classique, portail...)
function get_pointeuse_compacte() {
    return ((mode === "pointeuse") && (typeof window.pointeuse_compacte === "object") && window.pointeuse_compacte) ? window.pointeuse_compacte : null;
}

// Pointeuses : indicateur d'enregistrement déclaré par pointeuse_compacte.js ou pointeuse.js (pointeuse classique), absent des autres pages
function get_indicateur_pointeuse() {
    if (mode !== "pointeuse") {return null};
    if (get_pointeuse_compacte()) {return window.pointeuse_compacte};
    if ((typeof window.pointeuse_classique === "object") && window.pointeuse_classique) {return window.pointeuse_classique};
    return null;
};


function get_donnees_for_facturation(keys_cases_touchees) {
    // Mémorise toutes les conso
    var dict_conso_facturation = {};
    $.each(dict_cases, function (key, case_tableau) {
        if (!(case_tableau.type_case === "evenement") && !(case_tableau.type_case === "multihoraires") && case_tableau.consommations.length > 0) {
            var key = case_tableau.date + "_" + case_tableau.inscription;
            if (!(key in dict_conso_facturation)) {
                dict_conso_facturation[key] = []
            };
            for (var conso of case_tableau.consommations) {
                conso["key_case"] = case_tableau.key;
                if (conso.evenement) {
                    conso["nom_evenement"] = dict_cases[case_tableau.key].evenement.nom;
                    conso["description_evenement"] = dict_cases[case_tableau.key].evenement.description;
                }
                dict_conso_facturation[key].push(conso);
            };
        };
    });
    var dict_cases_touchees_temp = {};
    var liste_keys_pour_prestations = [];
    for (var key of keys_cases_touchees) {
        dict_cases_touchees_temp[key] = dict_cases[key];
        if (key in dict_cases) {liste_keys_pour_prestations.push(dict_cases[key].date + "_" + dict_cases[key].famille + "_" + dict_cases[key].individu+ "_" + dict_cases[key].activite)}
    };
    var dict_prestations_temp = {};
    var aides_temp = [];
    $.each(dict_prestations, function (idprestation, dict_prestation) {
        // Mémorisation des prestations de la ligne uniquement
        var key = dict_prestation.date + "_" + dict_prestation.famille + "_" + dict_prestation.individu + "_" + dict_prestation.activite;
        if (liste_keys_pour_prestations.includes(key) || dict_prestation.forfait_date_debut) {
            dict_prestations_temp[idprestation] = dict_prestation;
        }
        // Mémorisation de toutes les aides
        for (var dict_aide of dict_prestation.aides) {
            aides_temp.push({"idprestation": parseInt(idprestation), "famille": dict_prestation["famille"], "individu": dict_prestation["individu"],
                            "date": dict_prestation["date"], "montant": dict_aide["montant"], "aide": dict_aide["aide"]});
        };
    });
    return {
        consommations: dict_conso_facturation,
        prestations: dict_prestations_temp,
        dict_aides: aides_temp,
        cases_touchees: dict_cases_touchees_temp,
        liste_vacances: liste_vacances,
        dict_suppressions: dict_suppressions,
        mode: mode,
        activite: Get_activite(),
        // dict_conso: dict_conso,
    };
};

// Facturation
function ajax_facturer(cases_touchees_temp) {
    // Appel ajax
    var indicateur = get_indicateur_pointeuse();
    $.ajaxQueue({
        type: "POST",
        url: url_facturer,
        timeout: indicateur ? indicateur.delai_max_reponse : 0,
        data: {
            keys_cases_touchees : cases_touchees_temp,
            csrfmiddlewaretoken: csrf_token
            },
        datatype: "json",
        success: function(data){
            // Envoie les nouvelles prestations au dict_prestations
            $.each(data.nouvelles_prestations, function (idprestation, dict_prestation) {
                dict_prestations[idprestation] = dict_prestation;
            });

            for (var idprestation of data.anciennes_prestations) {
                if (!(idprestation.toString().includes("-"))) {
                    dict_suppressions.prestations.push(parseInt(idprestation));
                }
                delete dict_prestations[idprestation];
            }

            // Met à jour les conso
            $.each(data.modifications_idprestation, function (key, idprestation) {
                dict_cases[key].set_prestation(idprestation);
            });

            if (data.modifications_idconso) {
                $.each(data.modifications_idconso, function (ancien_idconso, nouvel_idconso) {
                    $.each(dict_cases, function(key_case, valeurs) {
                        for (var conso of valeurs.consommations) {
                            if (conso.pk === ancien_idconso) {
                                dict_cases[key_case].set_idconso(nouvel_idconso);
                            };
                        };
                    });
                });
            };

            // Messages
            if (data.messages) {
                for (var message of data.messages) {
                    if (message[0] === "info") {toastr.info(message[1])}
                    if (message[0] === "erreur") {toastr.error(message[1])}
                }
            }

            // Si mode pointeuse, on désactive le dirty de toutes les consommations
            if (mode === 'pointeuse') {
                $.each(dict_cases, function (key, case_tableau) {
                    try {dict_cases[key].set_dirty(false)} catch {};
                })
                dict_suppressions = {"consommations": [], "prestations": [], "memos": []};
            }

            // MAJ du box facturation
            maj_box_facturation();

            if (data.tout_recalculer) {
                tout_recalculer();
                maj_box_forfaits();
            }

            // Masque loader du box facturation
            afficher_loader_facturation(false);

            if (indicateur) {
                indicateur.fin_enregistrement();
            } else if (mode === "pointeuse") {
                box.modal("hide");
            };

            // Si mode portail, on déclenche le submit
            if ((mode === "portail") && (afficher_facturation === false))  {
                $('#form-maj').submit();
            };

        },
        error: function(data) {
            console.log("Erreur de facturation !");
            // Pointeuses : la saisie reste bloquée et l'utilisateur est invité à recharger la page
            if (indicateur) {
                afficher_loader_facturation(false);
                indicateur.echec_enregistrement(data);
                return;
            };
            if (mode === "portail" || mode === "pointeuse") {
                box.modal("hide");
            };
            // Grille obsolète (prestation supprimée entre-temps par une autre session) : rechargement de la page
            if (data.status === 409 && data.responseJSON && data.responseJSON.grille_obsolete) {
                afficher_loader_facturation(false);
                toastr.error(data.responseJSON.message);
                setTimeout(function() {window.location.reload()}, 3000);
            };
        }
    });
};

function maj_box_facturation() {
    // Préparation des données
    var dict_prestations_temp = {};
    $.each(dict_prestations, function (idprestation, prestation) {
        if (prestation.activite === selection_activite) {
            var key = prestation.individu + "_" + prestation.famille;
            if (!(key in dict_prestations_temp)) {dict_prestations_temp[key] = {}};
            if (!(prestation.date in dict_prestations_temp[key])) {dict_prestations_temp[key][prestation.date] = []};
            dict_prestations_temp[key][prestation.date].push(idprestation);
        };
    });

    var afficher_quantites = dict_options.afficher_quantites;

    // Dessine la table facturation
    var total_individus = {'montant': 0, 'quantite': 0};
    for (var key_individu of liste_key_individus) {
        var total_individu = {'montant': 0, 'quantite': 0};
        var html = "";
        var key = key_individu[0] + '_' + key_individu[1]
        if (key in dict_prestations_temp) {
            var dict_dates = dict_prestations_temp[key];
            for (var date of Object.keys(dict_dates).sort()) {
                // Vérifie que la date est comprise dans la période affichée
                var valide = false;
                for (var periode of periode_json.periodes) {
                    var date_min = periode.split(";")[0];
                    var date_max = periode.split(";")[1];
                    if ((date >= date_min) && (date <= date_max)) {valide = true};
                }
                // Affiche la date et la prestation
                if (valide === true) {
                    if ((mode == "individu") || (mode == "portail")) {
                        // Date courte : l'année n'est affichée que si elle diffère de l'année en cours
                        var options_date = {weekday: 'long', month: 'long', day: 'numeric'};
                        if (date.slice(0, 4) != new Date().getFullYear()) {options_date.year = 'numeric'};
                        var datefr = new Date(date).toLocaleDateString('fr-FR', options_date);
                        html += "<tr class='date_prestation'><td colspan='2'>" + datefr + "</td></tr>";
                    };
                    for (var idprestation of dict_dates[date].sort()) {
                        var dict_prestation = dict_prestations[idprestation];
                        var label = dict_prestation.label;
                        var titre = $("<div>").html(label).text();
                        if (dict_prestation.aides.length > 0) {
                            label += " <span class='aide_prestation' title='Une aide a été déduite'>Aide</span>";
                            titre += " (aide déduite)";
                        };
                        html += "<tr class='ligne_prestation'><td class='label_prestation' title=\"" + titre.replace(/"/g, "&quot;") + "\">" + label + "</td><td class='montant_prestation'>" + dict_prestation.montant.toFixed(2) + " " + SYMBOLE_MONNAIE;
                        if (afficher_quantites) {html += " <span class='quantite_prestation'>(" + dict_prestation.quantite + ")</span>"}
                        html += "</td></tr>";
                        total_individu['montant'] += dict_prestation.montant;
                        total_individu['quantite'] += dict_prestation.quantite;
                    };
                };
            };
        };
        // Individu sans prestation : mention explicite sur la fiche famille et le portail (dans le gestionnaire, le montant à 0 suffit)
        if ((html === "") && ((mode == "individu") || (mode == "portail"))) {html = "<tr class='ligne_vide'><td colspan='2'>Aucune prestation</td></tr>"};
        $('#detail_facturation_individu_' + key_individu[0] + '_' + key_individu[1]).html(html);
        var texte = total_individu['montant'].toFixed(2) + " " + SYMBOLE_MONNAIE;
        if (afficher_quantites) {texte += " <span class='quantite_prestation'>(" + total_individu['quantite'] + ")</span>"}
        $('#total_facturation_individu_' + key_individu[0] + '_' + key_individu[1]).html(texte).closest(".ligne_total").toggleClass("sans_prestation", total_individu['montant'] === 0 && total_individu['quantite'] === 0);
        total_individus['montant'] += total_individu['montant'];
        total_individus['quantite'] += total_individu['quantite'];
    };
    var texte = total_individus['montant'].toFixed(2) + " " + SYMBOLE_MONNAIE;
    if (afficher_quantites) {texte += " <span class='quantite_prestation'>(" + total_individus['quantite'] + ")</span>"}
    $('#total_facturation_individus').html(texte);
};

function tout_recalculer() {
    afficher_loader_facturation(true);
    var liste_temp = [];
    $.each(dict_cases, function (key, case_tableau) {
        var key_temp = case_tableau.date + "_" + case_tableau.inscription;
        if (!(liste_temp.includes(key_temp))) {
            cases_touchees.push(key);
            liste_temp.push(key_temp);
        };
    });
    ajax_facturer(cases_touchees);
};

// Impression du PDF des réservations
function impression_pdf(email=false) {
    var liste_conso_impression = [];
    var dict_prestations_impression = {}
    $("td[class*='ouvert']").each(function() {
        var case_tableau = dict_cases[$(this).attr('id')];
        for (var conso of case_tableau.consommations) {
            liste_conso_impression.push(conso);
            if (conso.prestation in dict_prestations) {
                dict_prestations_impression[conso.prestation] = dict_prestations[conso.prestation]
            };
        };
    });
    $.ajax({
        type: "POST",
        url: url_impression_pdf,
        data: {
            consommations: JSON.stringify(liste_conso_impression),
            prestations: JSON.stringify(dict_prestations_impression),
            idfamille: idfamille,
            csrfmiddlewaretoken: csrf_token,
        },
        datatype: "json",
        success: function(data){
            if (email) {
                envoyer_email(data);
            } else {
                charge_pdf(data);
            }
        },
        error: function(data) {
            toastr.error(data.responseJSON.erreur);
        }
    })
};


// Impression du PDF des réservations affichées dans le planning du portail famille
function imprimer_reservations_portail() {
    var liste_conso_impression = [];
    var dict_prestations_impression = {}
    $("td[class*='ouvert']").each(function() {
        var case_tableau = dict_cases[$(this).attr('id')];
        for (var conso of case_tableau.consommations) {
            liste_conso_impression.push(conso);
            if (conso.prestation in dict_prestations) {
                dict_prestations_impression[conso.prestation] = dict_prestations[conso.prestation]
            };
        };
    });
    if (liste_conso_impression.length === 0) {
        toastr.warning("Aucune réservation à imprimer.");
        return;
    }
    $.ajax({
        type: "POST",
        url: url_impression_pdf_portail,
        data: {
            consommations: JSON.stringify(liste_conso_impression),
            prestations: JSON.stringify(dict_prestations_impression),
            csrfmiddlewaretoken: csrf_token,
        },
        datatype: "json",
        success: function(data){
            window.location = MEDIA_URL_JS + data.nom_fichier;
        },
        error: function(data) {
            toastr.error(data.responseJSON.erreur);
        }
    })
};


function appliquer_tarif_special(case_tableau, data, maj_facturation) {
    var liste_choix_tarifs = [];
    $.each(dict_tarifs_speciaux, function (idtarif, dict_tarif) {
        if ((dict_tarif.unites.indexOf(case_tableau.unite) !== -1) && (dict_tarif.categories_tarifs.indexOf(case_tableau.categorie_tarif) !== -1)) {
            for (var ligne of dict_tarif.lignes) {
                liste_choix_tarifs.push({
                    "text": ligne.montant.toFixed(2) + (ligne.label ? " " + SYMBOLE_MONNAIE + " : " + ligne.label: ""),
                    "value": "choix_tarif=" + ligne.idligne
                })
            }
        }
    })
    if (liste_choix_tarifs.length) {
        var dlg = bootbox.prompt({
            title: "Montant au choix",
            message: "<b>Quel montant souhaitez-vous appliquer ?<br><br>",
            inputType: "radio",
            locale: "custom",
            inputOptions: liste_choix_tarifs,
            buttons: {
                cancel: {
                    label: "<i class='fa fa-times'></i> Annuler",
                    className: "btn-danger"
                },
                confirm: {
                    label: "<i class='fa fa-check'></i> Valider"
                }
            },
            callback: function (choix_tarif) {
                if (choix_tarif) {
                    case_tableau.creer_conso(data, maj_facturation, choix_tarif)
                }
            }
        })
        return true
    }
    return false
}


// Affichage du détail d'une information (badges de la pointeuse) au clic ou au tap, pour les pointeuses tactiles
$(document).on('click', '.badge_information', function (event) {
    event.stopPropagation();
    var popover = $('#popover_badge_information');
    // Toujours rattacher la bulle directement à <body> : évite qu'un ancêtre avec un CSS "transform"
    // (ex. le menu latéral d'AdminLTE) ne change le référentiel du "position: fixed" et ne l'affiche
    // à un endroit inattendu (ex. tout en bas de la page).
    if (!popover.parent().is('body')) {
        popover.appendTo('body');
    }
    var deja_ouvert_ici = (popover.data('cible') === this) && popover.is(':visible');
    popover.hide().data('cible', null);
    if (deja_ouvert_ici) {
        return;
    }
    popover.text($(this).attr('data-texte'));
    var position = this.getBoundingClientRect();
    popover.css({
        top: position.bottom + 6,
        left: Math.max(4, Math.min(position.left, window.innerWidth - 270))
    });
    popover.data('cible', this).show();
});
$(document).on('click', function (event) {
    if (!$(event.target).closest('.badge_information, #popover_badge_information').length) {
        $('#popover_badge_information').hide();
    }
});


// Panneau de commandes collant : garde les entêtes de colonnes visibles sous le panneau
// quand la page défile et que le haut de la grille passe sous celui-ci.
(function () {
    var en_attente = false;
    // Animations liées au défilement disponibles : l'entête suit le défilement sans décalage d'image (pas de sursaut)
    var SUIVI_CSS = !!(window.CSS && CSS.supports && CSS.supports("animation-timeline: view()"));
    // Plus proche ancêtre qui défile verticalement (null = la fenêtre)
    function conteneur_defilement(element) {
        var parent = element.parentElement;
        while (parent && parent !== document.body && parent !== document.documentElement) {
            var overflow_y = window.getComputedStyle(parent).overflowY;
            if (overflow_y === "auto" || overflow_y === "scroll" || overflow_y === "hidden") {return parent;}
            parent = parent.parentElement;
        }
        return null;
    }
    function maj_decalage_entete() {
        en_attente = false;
        var panneau = document.getElementById("panneau_commandes");
        var grille = document.getElementById("table_grille");
        if (!panneau || !grille) {return;}
        // Entête fixe de la page (portail : .app-header collant) : le panneau se colle juste en dessous.
        // Calculé par rapport au conteneur qui défile réellement ; ignoré en carte agrandie (qui recouvre l'entête).
        var decalage_haut = 0;
        var entete_page = document.querySelector(".fixed-header .app-header");
        if (entete_page && !panneau.closest(".maximized-card")) {
            var conteneur = conteneur_defilement(panneau);
            var haut_conteneur = conteneur ? conteneur.getBoundingClientRect().top : 0;
            decalage_haut = Math.max(0, Math.round(entete_page.getBoundingClientRect().bottom - haut_conteneur));
        }
        if (panneau.dataset.top !== String(decalage_haut)) {
            panneau.style.top = decalage_haut + "px";
            panneau.dataset.top = String(decalage_haut);
        }
        var rect_panneau = panneau.getBoundingClientRect();
        var rect_grille = grille.getBoundingClientRect();
        var entete = grille.querySelector("thead");
        var hauteur_entete = entete ? entete.offsetHeight : 0;
        // -2 px : compense la bordure de la grille pour que l'entête glisse légèrement sous le panneau (aucun interstice)
        var decalage = Math.floor(rect_panneau.bottom - rect_grille.top) - 2;
        // Bornes : pas de décalage si la grille n'est pas recouverte, et jamais au-delà de sa hauteur visible
        decalage = Math.max(0, Math.min(decalage, grille.clientHeight - hauteur_entete));
        if (SUIVI_CSS) {
            // Le navigateur déplace lui-même l'entête pendant le défilement (grille.css, animation-timeline) :
            // on ne fournit que les dimensions, qui ne changent qu'au redimensionnement.
            definir(grille, "--zone-masquee", (decalage_haut + panneau.offsetHeight - 2) + "px");
            definir(grille, "--course-entete", Math.max(0, grille.offsetHeight - hauteur_entete) + "px");
        } else {
            definir(grille, "--decalage-entete", decalage + "px");
        }
        panneau.classList.toggle("panneau_colle", decalage > 0);
    }
    function definir(element, propriete, valeur) {
        if (element.style.getPropertyValue(propriete) !== valeur) {element.style.setProperty(propriete, valeur);}
    }
    function planifier() {
        if (!en_attente) {
            en_attente = true;
            window.requestAnimationFrame(maj_decalage_entete);
        }
    }
    // capture = true : capte aussi le défilement d'un conteneur (ex. carte agrandie)
    document.addEventListener("scroll", planifier, true);
    window.addEventListener("resize", planifier);
    document.addEventListener("DOMContentLoaded", function () {
        planifier();
        // La hauteur du panneau change (boutons sur plusieurs lignes, mode compact) : recalcul sans attendre un défilement
        var panneau = document.getElementById("panneau_commandes");
        if (panneau && window.ResizeObserver) {new ResizeObserver(planifier).observe(panneau);}
    });
})();


// Barre de commandes du portail : passe en mode compact (menu « Plus ») quand les boutons
// ne tiennent pas sur une ligne dans la largeur réellement disponible.
(function () {
    function initialiser() {
        var barre = document.querySelector(".commandes_grille");
        if (!barre || !barre.querySelector(".commande_plus")) {return;}
        var derniere_largeur = null;
        function maj_mode_compact() {
            var largeur = barre.clientWidth;
            if (largeur === derniere_largeur) {return;}
            derniere_largeur = largeur;
            // Mesure en mode complet sur une seule ligne (aucun rendu intermédiaire : tout est synchrone)
            barre.classList.remove("commandes_compactes");
            barre.classList.add("commandes_mesure");
            var deborde = barre.scrollWidth > barre.clientWidth + 1;
            barre.classList.remove("commandes_mesure");
            barre.classList.toggle("commandes_compactes", deborde);
        }
        maj_mode_compact();
        if (window.ResizeObserver) {
            new ResizeObserver(maj_mode_compact).observe(barre);
        } else {
            window.addEventListener("resize", maj_mode_compact);
        }
        // Les polices web chargées après coup modifient la largeur des libellés : nouvelle mesure
        function remesurer() {derniere_largeur = null; maj_mode_compact();}
        window.addEventListener("load", remesurer);
        if (document.fonts && document.fonts.ready) {document.fonts.ready.then(remesurer);}
    }
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initialiser);
    } else {
        initialiser();
    }
})();


// Colonne « Date » : bascule sur le libellé court dès que les dates longues ne laissent plus assez de place
// aux colonnes des unités, selon la largeur réellement disponible (et non selon la largeur de la fenêtre).
(function () {
    // Largeur minimale confortable d'une colonne d'unité avec les dates longues (à ajuster si besoin)
    var LARGEUR_MIN_UNITE = 90;
    function initialiser() {
        var grille = document.getElementById("table_grille");
        if (!grille || !grille.querySelector(".texte_entete_ligne_large")) {return;}
        var derniere_largeur = null;
        // Les dates les plus longues suffisent pour le test (évite de mesurer toutes les lignes)
        var echantillon = Array.prototype.slice.call(grille.querySelectorAll(".texte_entete_ligne_large"))
            .sort(function (a, b) {return b.textContent.length - a.textContent.length;})
            .slice(0, 5);
        function maj_dates_courtes() {
            var largeur = grille.clientWidth;
            if (largeur === 0 || largeur === derniere_largeur) {return;}
            derniere_largeur = largeur;
            grille.classList.remove("dates_courtes");
            grille.classList.add("dates_mesure");
            var table = grille.querySelector("table");
            var colonnes = grille.querySelectorAll("thead th:not(:first-child)");
            var plus_etroite = Infinity;
            for (var i = 0; i < colonnes.length; i++) {plus_etroite = Math.min(plus_etroite, colonnes[i].getBoundingClientRect().width);}
            var trop_long = plus_etroite < LARGEUR_MIN_UNITE                                      // unités trop serrées
                || (table && table.scrollWidth > grille.clientWidth + 1)                         // défilement horizontal
                || echantillon.some(function (span) {return span.getClientRects().length > 1;}); // date sur 2 lignes
            grille.classList.remove("dates_mesure");
            grille.classList.toggle("dates_courtes", trop_long);
        }
        if (window.ResizeObserver) {
            // Se déclenche aussi quand la grille devient visible (classe « masquer » retirée)
            new ResizeObserver(maj_dates_courtes).observe(grille);
        } else {
            window.addEventListener("resize", maj_dates_courtes);
            maj_dates_courtes();
        }
        function remesurer() {derniere_largeur = null; maj_dates_courtes();}
        window.addEventListener("load", remesurer);
        if (document.fonts && document.fonts.ready) {document.fonts.ready.then(remesurer);}
    }
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initialiser);
    } else {
        initialiser();
    }
})();
