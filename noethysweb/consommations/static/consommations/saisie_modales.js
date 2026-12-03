// Fenêtres de saisie de la grille des consommations (Détail, Horaires, Quantité) :
// en-tête de contexte, champ d'heure segmenté HH:MM et champ de quantité avec boutons - / +.
// Les événements sont délégués au document : ils valent pour toutes les fenêtres qui utilisent ces classes.

var SAISIE_ETATS = "reservation attente refus present absentj absenti demande apayer";
var SAISIE_JOURS = ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"];
var SAISIE_MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];


// ----- En-tête de contexte -----

// Remplit le titre, le sous-titre et le liseré d'une fenêtre (éléments #<prefixe>_titre, _sous_titre, _lisere).
// Titre : individu (gestionnaire, pointeuse) ou unité (fiche famille, portail) ; sous-titre : l'autre information et la date.
function saisie_modale_entete(case_tableau, prefixe, titre_defaut) {
    var parts = case_tableau.date.split("-");
    var date = new Date(parseInt(parts[0]), parseInt(parts[1]) - 1, parseInt(parts[2]));
    var texte_date = SAISIE_JOURS[date.getDay()] + " " + date.getDate() + " " + SAISIE_MOIS[date.getMonth()] + " " + date.getFullYear();
    var nom_unite = dict_unites[case_tableau.unite] ? dict_unites[case_tableau.unite].nom : "";
    if (case_tableau.evenement && case_tableau.evenement.nom) {nom_unite += " · " + case_tableau.evenement.nom};

    // Ligne de la grille (pour les cases imbriquées, ligne de la case parente)
    var key_ligne = case_tableau.key_case_parente || case_tableau.key;
    var entete_ligne = $("#" + key_ligne).closest("tr").children("th").first();
    var nom_ligne = $.trim(entete_ligne.children("div").first().text());

    var titre, sous_titre;
    if (((mode === "date") || (mode === "pointeuse")) && nom_ligne) {
        titre = nom_ligne;
        sous_titre = nom_unite + " · " + texte_date;
    } else {
        titre = nom_unite || titre_defaut;
        sous_titre = (nom_ligne ? nom_ligne + " · " : "") + texte_date;
    };
    $("#" + prefixe + "_titre").text(titre);
    $("#" + prefixe + "_sous_titre").text(sous_titre);
    saisie_modale_lisere(prefixe, saisie_etat_case(case_tableau));
};

// Couleur du liseré : celle d'un état de consommation
function saisie_modale_lisere(prefixe, etat) {
    $("#" + prefixe + "_lisere").removeClass(SAISIE_ETATS).addClass(etat || "reservation");
};

// État de la consommation de la case, ou état qui sera donné à une nouvelle consommation
function saisie_etat_case(case_tableau) {
    if (case_tableau.consommations && case_tableau.consommations.length > 0) {return case_tableau.consommations[0].etat};
    if (mode === "portail") {
        if (activite_validation_type === "MANUELLE") {return "demande"};
        if (activite_validation_type === "PAIEMENT") {return "apayer"};
        return "reservation";
    };
    return $("#mode_saisie").val() || "reservation";
};


// ----- Champ d'heure segmenté (HH:MM) -----

// Complète une saisie partielle : « 8 » -> 08:00, « 830 » -> 08:30, « 8h3 » -> 08:30, « 08:30:00 » -> 08:30
function saisie_heure_normaliser(texte) {
    texte = $.trim(texte || "");
    if (texte === "") {return ""};
    var heures, minutes;
    var morceaux = texte.split(/[:hH.\s]+/);
    if (morceaux.length > 1) {
        heures = morceaux[0].replace(/\D/g, "");
        minutes = morceaux[1].replace(/\D/g, "");
        if (minutes.length === 1) {minutes = minutes + "0"};
    } else {
        var chiffres = texte.replace(/\D/g, "");
        if (chiffres.length <= 2) {heures = chiffres; minutes = "00"}
        else if (chiffres.length === 3) {heures = chiffres.slice(0, 1); minutes = chiffres.slice(1)}
        else {heures = chiffres.slice(0, 2); minutes = chiffres.slice(2, 4)};
    };
    if (heures === "") {return texte};
    if (minutes === "") {minutes = "00"};
    return ("0" + heures).slice(-2) + ":" + ("0" + minutes).slice(-2);
};

// Met au format HH:MM tous les champs d'heure d'une fenêtre (les heures enregistrées peuvent contenir les secondes)
function saisie_heure_normaliser_champs(conteneur) {
    $(conteneur).find(".sd-heure-saisie").each(function() {
        this.value = saisie_heure_normaliser(this.value);
        $(this).data("saisie_en_cours", false);
    });
};

// Mise en forme pendant la frappe : ajoute les deux-points après l'heure
function saisie_heure_formater(texte) {
    if (/[:hH.\s]/.test(texte)) {
        var morceaux = texte.split(/[:hH.\s]+/);
        var heures = morceaux[0].replace(/\D/g, "").slice(-2);
        if (heures.length === 1) {heures = "0" + heures};
        return heures + ":" + (morceaux[1] || "").replace(/\D/g, "").slice(0, 2);
    };
    var chiffres = texte.replace(/\D/g, "").slice(0, 4);
    if (chiffres.length < 2) {return chiffres};
    if (chiffres.length === 2) {return (parseInt(chiffres) > 23) ? "0" + chiffres[0] + ":" + chiffres[1] : chiffres};
    if (chiffres.length === 3) {
        return (parseInt(chiffres.slice(0, 2)) > 23) ? "0" + chiffres[0] + ":" + chiffres.slice(1) : chiffres.slice(0, 2) + ":" + chiffres[2];
    };
    return chiffres.slice(0, 2) + ":" + chiffres.slice(2);
};

// Sélectionne la partie heures ("h") ou minutes ("m") du champ
function saisie_heure_selectionner(champ, partie) {
    if (!/^\d{2}:\d{2}$/.test(champ.value)) {return};
    if (partie === "h") {champ.setSelectionRange(0, 2)} else {champ.setSelectionRange(3, 5)};
};

// Donne le focus au champ et sélectionne les heures
function saisie_heure_focus(champ) {
    $(champ).focus();
    saisie_heure_selectionner(champ, "h");
};

// Décale l'heure d'un nombre de minutes (de 00:00 à 23:59, sans passer au jour suivant)
function saisie_heure_decaler(champ, minutes) {
    var valeur = saisie_heure_normaliser(champ.value);
    if (!/^\d{2}:\d{2}$/.test(valeur)) {valeur = moment().format("HH:mm")};
    var total = parseInt(valeur.slice(0, 2)) * 60 + parseInt(valeur.slice(3, 5)) + minutes;
    total = Math.min(Math.max(total, 0), 23 * 60 + 59);
    champ.value = ("0" + Math.floor(total / 60)).slice(-2) + ":" + ("0" + (total % 60)).slice(-2);
    $(champ).data("saisie_en_cours", false);
};

// Saisie directe : le premier caractère tapé commence une nouvelle heure (« 0832 » donne 08:32),
// ou de nouvelles minutes si ce sont les minutes qui sont sélectionnées. Les caractères suivants s'ajoutent à la suite.
// Géré sur « beforeinput » pour fonctionner aussi avec les claviers virtuels (tablettes, smartphones).
$(document).on("focusin", ".sd-heure-saisie", function() {
    $(this).data("saisie_en_cours", false);
});

$(document).on("beforeinput", ".sd-heure-saisie", function(e) {
    var evt = e.originalEvent;
    if (!evt || (evt.inputType !== "insertText") || !evt.data) {
        // Effacement, collage... : la frappe suivante complète la saisie au lieu de la remplacer
        $(this).data("saisie_en_cours", true);
        return;
    };
    if (!/^[\d:hH.]+$/.test(evt.data)) {evt.preventDefault(); return};
    if ($(this).data("saisie_en_cours")) {return};

    // Début d'une nouvelle saisie
    evt.preventDefault();
    var base = "";
    if (/^\d{2}:\d{2}$/.test(this.value) && (this.selectionStart >= 3) && (this.selectionEnd === 5)) {
        base = this.value.slice(0, 3);
    };
    this.value = saisie_heure_formater(base + evt.data);
    this.setSelectionRange(this.value.length, this.value.length);
    $(this).data("saisie_en_cours", true);
});

$(document).on("input", ".sd-heure-saisie", function(e) {
    if (e.originalEvent && e.originalEvent.inputType && e.originalEvent.inputType.indexOf("delete") === 0) {return};
    var texte = saisie_heure_formater(this.value);
    if (texte !== this.value) {this.value = texte};
});

$(document).on("focusout", ".sd-heure-saisie", function() {
    this.value = saisie_heure_normaliser(this.value);
});

// Clic : sélectionne la partie cliquée (heures ou minutes) ; la frappe suivante la remplace
$(document).on("mouseup", ".sd-heure-saisie", function() {
    if (this.selectionStart !== this.selectionEnd) {return};
    $(this).data("saisie_en_cours", false);
    saisie_heure_selectionner(this, (this.selectionStart <= 2) ? "h" : "m");
});

// Flèches : une heure ou une minute selon la partie sélectionnée, un quart d'heure avec Maj
$(document).on("keydown", ".sd-heure-saisie", function(e) {
    if ((e.key !== "ArrowUp") && (e.key !== "ArrowDown")) {return};
    e.preventDefault();
    var partie = (this.selectionEnd <= 2 && !e.shiftKey) ? "h" : "m";
    this.value = saisie_heure_normaliser(this.value);
    var sens = (e.key === "ArrowUp") ? 1 : -1;
    var pas = e.shiftKey ? 15 : ((partie === "h") ? 60 : 1);
    saisie_heure_decaler(this, sens * pas);
    saisie_heure_selectionner(this, partie);
});

// Boutons ▲ ▼ : plus ou moins 5 minutes
$(document).on("click", ".sd-pas-bouton", function() {
    var champ = document.getElementById($(this).data("cible"));
    if (!champ || champ.disabled) {return};
    saisie_heure_decaler(champ, parseInt($(this).data("minutes")));
});

// Bouton Maintenant : heure actuelle
$(document).on("click", ".sd-maintenant[data-cible]", function() {
    var champ = document.getElementById($(this).data("cible"));
    if (!champ || champ.disabled) {return};
    champ.value = moment().format("HH:mm");
    $(champ).data("saisie_en_cours", false);
});

// Champs d'heure fixés par l'unité : champ grisé, sans boutons
function saisie_heure_fixer(champ, fixe) {
    var $champ = $(champ);
    $champ.prop("disabled", !!fixe);
    $champ.closest(".sd-champ").find(".sd-maintenant, .sd-pas-bouton").prop("disabled", !!fixe);
};


// ----- Champ de quantité avec boutons - / + -----

$(document).on("click", ".sd-quantite-pas", function() {
    var champ = document.getElementById($(this).data("cible"));
    if (!champ || champ.disabled) {return};
    var valeur = parseInt(champ.value);
    if (isNaN(valeur)) {valeur = 1};
    champ.value = Math.max(1, valeur + parseInt($(this).data("pas")));
});

// Quantité saisie : nombre entier supérieur ou égal à 1, sinon null
function saisie_quantite_lire(champ) {
    var texte = $.trim($(champ).val());
    if (!/^\d+$/.test(texte)) {return null};
    var valeur = parseInt(texte);
    return (valeur >= 1) ? valeur : null;
};
