/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Saisie d'une location : utilisé par la fiche famille et par le planning des locations */

var Location_saisie = (function () {
    "use strict";
    const CFG = window.LOCATION_SAISIE_CONFIG;
    const H = s => String(s === null || s === undefined ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
    const $id = id => document.getElementById(id);
    const deux = n => String(n).padStart(2, "0");
    const euros = n => n.toLocaleString("fr-FR", {minimumFractionDigits: 2, maximumFractionDigits: 2}) + " " + $id("lf_prestations").dataset.monnaie;

    let form, etat;         // formulaire affiché et son état (recréés à chaque ouverture)

    /* ------------------------------ Dates ------------------------------ */
    const lireDate = id => {const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(($id(id) || {}).value || ""); return m ? new Date(+m[3], m[2] - 1, +m[1]) : null;};
    const ecrireDate = (id, d) => {const champ = $($id(id)); if (champ.data("datepicker")) champ.datepicker("setDate", d); else champ.val(`${deux(d.getDate())}/${deux(d.getMonth() + 1)}/${d.getFullYear()}`);};
    const lireDateHeure = nom => {const d = lireDate(`id_${nom}_0`), h = /^(\d{2}):(\d{2})/.exec($id(`id_${nom}_1`).value); return d && h ? new Date(d.getFullYear(), d.getMonth(), d.getDate(), +h[1], +h[2]) : null;};
    const jours = (a, b) => Math.round((Date.UTC(b.getFullYear(), b.getMonth(), b.getDate()) - Date.UTC(a.getFullYear(), a.getMonth(), a.getDate())) / 864e5);
    const ajoute = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
    const mode = () => $id("id_selection_periode").value || "UNIQUE";

    function afficheDuree() {
        const a = lireDateHeure("date_debut"), b = lireDateHeure("date_fin"), zone = $id("lf_duree");
        zone.textContent = "";
        if (mode() !== "UNIQUE" || !a || !b || b <= a) return;
        const n = jours(a, b) * 1440 + b.getHours() * 60 + b.getMinutes() - a.getHours() * 60 - a.getMinutes(), j = Math.floor(n / 1440), h = Math.floor(n % 1440 / 60), m = n % 60;
        zone.textContent = "Durée : " + [j && `${j} j`, (h || m) && `${h} h${m ? " " + deux(m) : ""}`].filter(Boolean).join(" ");
    }

    /* ------------------------------ Etat ------------------------------ */
    const option = () => ($id("id_etat") || {}).value === "OPTION";
    function afficheEtat() {
        if ($id("id_etat")) {
            form.querySelectorAll("[data-lf-etat]").forEach(x => {x.classList.toggle("active", x.dataset.lfEtat === $id("id_etat").value); x.setAttribute("aria-pressed", x.dataset.lfEtat === $id("id_etat").value);});
            $id("lf_bloc_limite").hidden = !option();
        }
        // La prestation d'une option est créée lors de sa confirmation
        $id("lf_prestations").hidden = option();
        $id("lf_prestation_option").hidden = !option();
        $id("lf_prestation_retiree").hidden = !$id("lf_table").querySelector("tr[data-existante='1']");
    }

    /* ------------------------------ Type de période ------------------------------ */
    const portee = () => ($id("id_portee") || {}).value || "OCCURENCE";
    function affichePortee() {
        if (!$id("id_portee")) return;
        form.querySelectorAll("[data-lf-portee]").forEach(x => {x.classList.toggle("active", x.dataset.lfPortee === portee()); x.setAttribute("aria-pressed", x.dataset.lfPortee === portee());});
        form.querySelectorAll("[data-lf-aide]").forEach(x => {x.hidden = !x.dataset.lfAide.split(" ").includes(portee());});
    }
    function afficheMode() {
        const m = mode();
        form.querySelectorAll("[data-lf-mode]").forEach(x => {x.classList.toggle("active", x.dataset.lfMode === m); x.setAttribute("aria-pressed", x.dataset.lfMode === m);});
        form.querySelectorAll("[data-lf-bloc]").forEach(x => {x.hidden = !x.dataset.lfBloc.split(" ").includes(m);});
        $id("lf_label_debut").textContent = m === "ILLIMITEE" ? "À partir du" : "Du";
        if ($id("lf_jours_vacances")) $id("lf_jours_vacances").hidden = !$id("id_recurrence_vacances").checked;
        afficheDuree();
    }
    function coche(nom, valeurs) {form.querySelectorAll(`input[name=${nom}]`).forEach(x => {x.checked = valeurs.includes(+x.value);});}
    const coches = nom => [...form.querySelectorAll(`input[name=${nom}]:checked`)].map(x => +x.value);
    function choisitMode(m) {
        // La récurrence reprend la date et les horaires déjà saisis
        if (m === "RECURRENCE" && !$id("id_recurrence_date_debut").value) {
            const d = lireDate("id_date_debut_0");
            if (d) ecrireDate("id_recurrence_date_debut", d);
            $id("id_recurrence_heure_debut").value = $id("id_date_debut_1").value;
            $id("id_recurrence_heure_fin").value = $id("id_date_fin_1").value;
            if (d && !coches("recurrence_jours_scolaires").length) coche("recurrence_jours_scolaires", [(d.getDay() + 6) % 7]);
        }
        $id("id_selection_periode").value = m;
        afficheMode();
        apercu();
    }

    /* ------------------------------ Disponibilité ------------------------------ */
    let minuterie = null;
    function apercu() {
        if (!$id("lf_etat")) return;            // location facturée
        clearTimeout(minuterie);
        etat.numero++;
        $id("lf_etat").classList.add("charge");
        minuterie = setTimeout(() => {
            const numero = ++etat.numero, courant = etat;
            $.ajax({type: "POST", url: CFG.url_apercu, data: $(form).serialize(), dataType: "json", headers: {"X-CSRFToken": CFG.csrf}}).done(data => {
                if (courant === etat && numero === etat.numero && document.contains(form)) affiche(data);
            }).fail(() => {
                if (courant === etat && numero === etat.numero && document.contains(form)) affiche({etat: "attente", message: "La disponibilité n'a pas pu être vérifiée. Elle sera contrôlée à l'enregistrement.", tarifs: etat.tarifs, stock: etat.stock});
            });
        }, 300);
    }
    function segment(s, classe, texte) {return `<i class="${classe || ""}" style="left:${s.x0}%;width:${Math.max(0, s.x1 - s.x0)}%" title="${H(texte)}">${s.x1 - s.x0 > 4 ? H(texte) : ""}</i>`;}
    function frise(f) {
        const axe = `<div class="lf-axe" aria-hidden="true">${f.axe.map(x => `<span style="left:${x.x}%">${H(x.texte)}</span>`).join("")}</div>`, cette = segment(f.location, "lf-cette", "Cette location");
        if (f.restes) return `<div class="lf-frise">${cette}</div><div class="lf-frise" title="Quantité restante">${f.restes.map(s => segment(s, "lf-reste" + (s.ko ? " ko" : ""), `${s.reste} libre${s.reste > 1 ? "s" : ""}`)).join("")}</div>${axe}`;
        return `<div class="lf-frise">${cette}${f.autres.map(s => segment(s, "", s.texte)).join("")}${f.conflits.map(s => segment(s, "lf-conflit", "Conflit")).join("")}</div>${axe}`;
    }
    function affiche(data) {
        const zone = $id("lf_etat"), serie = !!data.serie, recurrence = data.dates !== undefined;
        zone.hidden = false;
        zone.className = "lf-etat " + (data.etat === "attente" ? "" : data.etat);
        const s = x => x > 1 ? "s" : "";
        if (serie) {
            const n = data.nbre, k = data.nbre_ignorees, f = data.nbre_facturees;
            if (!data.champs.length) {zone.className = "lf-etat"; zone.textContent = `Aucun champ modifié pour l'instant. Vos modifications seront appliquées à ${n} location${s(n)}.`;}
            else zone.innerHTML = `<strong>${n} location${s(n)}</strong> ${n > 1 ? "seront modifiées" : "sera modifiée"} (${H(data.champs.join(", "))}).${k ? ` ${k} date${s(k)} indisponible${s(k)}.` : ""}${f ? ` ${f} déjà facturée${s(f)}, inchangée${s(f)}.` : ""}${data.bloquant ? `<br>${H(data.bloquant)}.` : ""}
                <div class="lf-puces">${data.dates.map(d => `<span class="${d.libre ? "" : d.facturee ? "lf-facturee" : "lf-indispo"}">${d.facturee ? '<i class="fa fa-lock margin-r-5" title="Facturée"></i>' : ""}${H(d.texte)}</span>`).join("")}${data.autres ? `<span class="lf-autres">+ ${data.autres} autre${s(data.autres)}</span>` : ""}</div>`;
        } else if (recurrence) {
            const n = data.nbre, k = data.nbre_ignorees;
            zone.innerHTML = (n || k ? `<strong>${n} location${s(n)}</strong> ${n > 1 ? "seront créées" : n ? "sera créée" : "à créer"}.${k ? ` ${k} date${s(k)} ${k > 1 ? "sont indisponibles" : "est indisponible"}.` : ""}` : "Aucune date ne correspond à cette récurrence.")
                + `<div class="lf-puces">${data.dates.map(d => `<span class="${d.libre ? "" : "lf-indispo"}">${H(d.texte)}</span>`).join("")}${data.autres ? `<span class="lf-autres">+ ${data.autres} autre${s(data.autres)}</span>` : ""}</div>`;
        } else if (data.etat === "attente") zone.textContent = data.message;
        else zone.innerHTML = `<i class="fa ${data.etat === "ok" ? "fa-check" : "fa-ban"} margin-r-5" aria-hidden="true"></i><strong>${H(data.titre)}</strong> ${H(data.message)}${data.frise ? frise(data.frise) : ""}`;
        if ($id("lf_bloc_ignorer")) {
            $id("lf_bloc_ignorer").hidden = !(recurrence && data.nbre_ignorees && data.nbre && !data.bloquant);
            if (recurrence && data.nbre && data.nbre_ignorees && !data.bloquant && $id("id_recurrence_ignorer").checked) zone.classList.replace("ko", "ok");
        }
        etat.nbre = recurrence ? data.nbre : 1;
        etat.recurrence = recurrence;
        etat.serie = serie;
        etat.bloquant = !!data.bloquant || (serie && !data.champs.length);
        etat.ignorees = recurrence ? data.nbre_ignorees : 0;

        // Quantité : affichée si le produit existe en plusieurs exemplaires
        if (data.stock !== undefined) {
            etat.stock = data.stock;
            etat.nom = data.nom || etat.nom;
            const plusieurs = data.stock > 1, quantite = $id("id_quantite");
            if (!plusieurs && quantite.value !== "1") {quantite.value = 1; apercu();}
            $id("lf_bloc_quantite").hidden = !plusieurs;
            $id("lf_stock").textContent = `sur ${data.stock} en stock`;
        }
        afficheTarifs(data.tarifs || []);
        afficheBouton();
        total();
    }
    function afficheBouton() {
        const bouton = form.querySelector("button[name=submit], button[name=enregistrer]");
        if (bouton && etat.titreBouton === undefined) etat.titreBouton = bouton.innerHTML;
        if (bouton) bouton.innerHTML = etat.recurrence && etat.nbre && !etat.bloquant && (!etat.ignorees || $id("id_recurrence_ignorer").checked) ? `<i class="fa fa-check margin-r-5"></i>${etat.serie ? "Modifier" : "Créer"} ${etat.nbre} ${!etat.serie && option() ? "option" : "location"}${etat.nbre > 1 ? "s" : ""}` : etat.titreBouton;
    }

    /* ------------------------------ Prestations ------------------------------ */
    const lignes = () => [...$id("lf_table").querySelectorAll("tbody tr")].filter(x => !x.hidden);
    const champ = (ligne, nom) => ligne.querySelector(`[name$="-${nom}"]`);
    function afficheTarifs(tarifs) {
        const select = $id("lf_tarif"), idproduit = $id("id_produit").value, change = idproduit !== etat.produit;
        etat.tarifs = tarifs;
        const premier = etat.nouvelle ? '<option value="">Sans prestation</option>' : `<option value="">${tarifs.length ? "Conserver la prestation actuelle" : "Aucun tarif prédéfini"}</option>`;
        const ancien = select.value;
        select.innerHTML = premier + tarifs.map((t, i) => `<option value="${i}">${H(t.texte)}</option>`).join("") + (etat.nouvelle ? '<option value="libre">Montant libre</option>' : "");
        if (change) {
            etat.produit = idproduit;
            // Nouvelle location : le tarif est présélectionné lorsqu'il n'y en a qu'un
            if (etat.nouvelle && !etat.manuel) {select.value = tarifs.length === 1 ? "0" : ""; appliqueTarif();}
        } else if (select.querySelector(`option[value="${ancien}"]`)) {
            select.value = ancien;
            if (ancien !== "" && ancien !== "libre" && !etat.manuel) appliqueTarif();       // la quantité ou la date a changé
        } else if (!etat.manuel) appliqueTarif();
        // Une ligne saisie à la main n'est plus liée à un tarif
        if (etat.manuel && etat.nouvelle) select.value = lignes().length ? "libre" : "";
    }
    function appliqueTarif() {
        const valeur = $id("lf_tarif").value, tarif = etat.tarifs[valeur];
        if (tarif) {
            // Le tarif remplit la première ligne
            const ligne = lignes()[0] || ajouteLigne();
            champ(ligne, "label").value = tarif.label;
            champ(ligne, "montant").value = tarif.montant;
            champ(ligne, "tva").value = tarif.tva;
        } else if (valeur === "libre") {if (!lignes().length) champ(ajouteLigne(), "label").value = etat.nom || "";}
        else if (etat.nouvelle) lignes().forEach(supprimeLigne);
        total();
    }
    function ajouteLigne() {
        const corps = $id("lf_table").querySelector("tbody");
        corps.append($id("lf_modele_ligne").content.cloneNode(true));
        numerote();
        champ(corps.lastElementChild, "montant").value = "";
        champ(corps.lastElementChild, "tva").value = "0.00";
        return corps.lastElementChild;
    }
    function supprimeLigne(ligne) {
        if (ligne.dataset.existante) {champ(ligne, "DELETE").checked = true; ligne.hidden = true;} else ligne.remove();
        numerote();
        total();
    }
    function numerote() {           // les numéros de lignes doivent se suivre
        const prefixe = $id("lf_prestations").dataset.prefixe, toutes = [...$id("lf_table").querySelectorAll("tbody tr")];
        toutes.forEach((ligne, index) => ligne.querySelectorAll("[name]").forEach(x => {
            x.name = x.name.replace(new RegExp(`^${prefixe}-(\\d+|__prefix__)-`), `${prefixe}-${index}-`);
            x.id = "id_" + x.name;
        }));
        $id(`id_${prefixe}-TOTAL_FORMS`).value = toutes.length;
    }
    function total() {
        const L = lignes(), table = $id("lf_table"), dateDebut = ($id("id_date_debut_0") || {}).value, recurrence = mode() === "RECURRENCE";
        table.hidden = !L.length;
        if (!etat.facturee) L.forEach(x => {x.querySelector(".lf-date-prestation").textContent = recurrence ? "Jour loué" : dateDebut;});
        const somme = L.reduce((s, x) => s + (parseFloat((champ(x, "montant") || {}).value || (x.querySelector(".lf-montant") || {dataset: {}}).dataset.montant) || 0), 0);
        $id("lf_total").innerHTML = !L.length ? '<span class="lf-discret">Aucune prestation : cette location ne sera pas facturée.</span>'
            : recurrence && etat.nbre ? `${etat.nbre} × ${euros(somme)} = <strong>${euros(somme * etat.nbre)}</strong>` : `Total <strong>${euros(somme)}</strong>`;
    }

    /* ------------------------------ Initialisation ------------------------------ */
    function init() {
        form = $id("famille_locations_form");
        if (!form) return;
        const bloc = $id("lf_prestations"), facturee = !$id("lf_etat");
        etat = {numero: 0, nbre: 1, tarifs: [], produit: null, nouvelle: !$(form).find("input[name=idlocation]").val().match(/^\d+$/) || $id("lf_bloc_etat") && $id("lf_bloc_etat").dataset.initial === "OPTION", manuel: bloc.dataset.nouvelle === "0", facturee: facturee};
        affichePortee();
        afficheEtat();
        afficheMode();
        total();
        if (facturee) return;
        let dateDebut = lireDate("id_date_debut_0");

        $(form).on("click", "button", function () {
            const s = this.dataset;
            if (s.lfMode) choisitMode(s.lfMode);
            else if (s.lfEtat) {$id("id_etat").value = s.lfEtat; afficheEtat(); apercu();}
            else if (s.lfPortee) {$id("id_portee").value = s.lfPortee; affichePortee(); apercu();}
            else if (s.lfQuantite) {const x = $id("id_quantite"); x.value = Math.max(1, (parseInt(x.value) || 1) + +s.lfQuantite); apercu();}
            else if (s.lfRaccourci) {
                let d = lireDate("id_date_debut_0") || new Date(), f = d, h = s.lfRaccourci.split(" ");
                if (s.lfRaccourci === "weekend") {d = ajoute(d, d.getDay() === 0 ? -1 : 6 - d.getDay()); f = ajoute(d, 1); h = ["09:00", "18:00"];}
                $id("id_date_debut_1").value = h[0];
                $id("id_date_fin_1").value = h[1];
                dateDebut = null;
                ecrireDate("id_date_debut_0", d);
                ecrireDate("id_date_fin_0", f);
                dateDebut = d;
                afficheDuree();
                apercu();
            }
            else if (this.id === "lf_ajouter_ligne") {etat.manuel = true; champ(ajouteLigne(), "label").focus(); if (etat.nouvelle) $id("lf_tarif").value = "libre"; total();}
            else if (this.classList.contains("lf-supprimer")) {supprimeLigne(this.closest("tr")); etat.manuel = !!lignes().length; if (!lignes().length) $id("lf_tarif").value = ""; if (portee() !== "OCCURENCE") apercu();}
        });
        $(form).on("change changeDate input", "input, select, textarea", function (ev) {
            const nom = this.name || "";
            if (this.id === "lf_tarif") {if (ev.type === "change") {etat.manuel = false; appliqueTarif(); if (portee() !== "OCCURENCE") apercu();} return;}
            if (nom.startsWith(bloc.dataset.prefixe + "-")) {etat.manuel = true; if (etat.nouvelle) $id("lf_tarif").value = "libre"; total(); if (portee() !== "OCCURENCE") apercu(); return;}
            if (nom === "date_debut_0") {
                // La date de fin suit la date de début, la durée est conservée
                const d = lireDate("id_date_debut_0"), f = lireDate("id_date_fin_0");
                if (d && dateDebut && f && +d !== +dateDebut) {const n = jours(dateDebut, d); dateDebut = d; ecrireDate("id_date_fin_0", ajoute(f, n));}
                if (d) dateDebut = d;
                total();
            }
            if (nom === "produit" && etat.nouvelle && ev.type === "change") $id("id_quantite").value = 1;
            if (nom === "recurrence_vacances") {
                if (this.checked && !coches("recurrence_jours_vacances").length) coche("recurrence_jours_vacances", coches("recurrence_jours_scolaires"));
                afficheMode();
            }
            if (nom === "recurrence_ignorer") {const zone = $id("lf_etat"); if (this.checked) zone.classList.replace("ko", "ok"); else zone.classList.replace("ok", "ko"); afficheBouton(); return;}
            if (nom === "observations" && portee() !== "OCCURENCE") apercu();
            if (/^(produit|quantite|date_|recurrence_|option_)/.test(nom)) {afficheDuree(); apercu();}
        });
        apercu();
    }
    return {init: init};
})();
