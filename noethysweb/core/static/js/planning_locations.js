/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Planning des locations */

(function () {
"use strict";

const CFG = window.LOCATIONS_CONFIG, D = JSON.parse(document.getElementById("lo_donnees").textContent);
const $id = id => document.getElementById(id), $$ = s => [...document.querySelectorAll(s)];
const app = $id("lo_app"), zone = $id("lo_zone");
const H = s => String(s === null || s === undefined ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const pluriel = (n, mot) => `${n} ${mot}${n > 1 ? "s" : ""}`;

/* ------------------------------ Dates (toujours en heure locale, sans calcul en millisecondes) ------------------------------ */
const JOUR_MS = 864e5, INFINI = new Date(2999, 0, 1);
const jour = d => new Date(d.getFullYear(), d.getMonth(), d.getDate());
const plus = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n, d.getHours(), d.getMinutes());
const plusMinutes = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate(), d.getHours(), d.getMinutes() + n);
const ecart = (a, b) => Math.round((Date.UTC(b.getFullYear(), b.getMonth(), b.getDate()) - Date.UTC(a.getFullYear(), a.getMonth(), a.getDate())) / JOUR_MS);
const minutes = (a, d) => ecart(a, d) * 1440 + d.getHours() * 60 + d.getMinutes();      // minutes écoulées depuis le début du jour a
const lundi = d => plus(jour(d), -((d.getDay() + 6) % 7));
const deux = n => String(n).padStart(2, "0");
const iso = d => d.getFullYear() + "-" + deux(d.getMonth() + 1) + "-" + deux(d.getDate());
const isoHeure = d => iso(d) + "T" + deux(d.getHours()) + ":" + deux(d.getMinutes());
const cleMois = d => iso(d).slice(0, 7);
const F = (d, options) => d.toLocaleDateString("fr-FR", options);
const hm = d => d.getHours() + "h" + (d.getMinutes() ? deux(d.getMinutes()) : "");
const maintenant = () => new Date();

/* ------------------------------ Données et état ------------------------------ */
const TEINTES = ["#2563eb", "#0d9488", "#c026d3", "#ea580c", "#65a30d", "#e11d48", "#7c3aed", "#0891b2", "#ca8a04", "#be185d", "#4f46e5", "#15803d"];
const P = {}, categories = [];
D.produits.forEach(p => {
    p.stock = Math.max(1, p.q);
    if (!/^#[0-9a-f]{3,8}$/i.test(p.c || "")) p.c = "#3c8dbc";
    P[p.id] = p;
    if (!categories.some(c => c.id === p.idcat)) categories.push({id: p.idcat, nom: p.cat});
});
const E = {
    vue: D.parametres.vue, mode: D.parametres.presentation, couleur: D.parametres.couleur, stock: D.parametres.stock, scolaire: D.parametres.scolaire,
    date: jour(maintenant()), calMois: jour(maintenant()), calAn: maintenant().getFullYear() - 2, caches: new Set(), plies: new Set(), panneau: "dates",
    famille: 0, nomFamille: "", etats: new Set(["CONFIRMEE", "OPTION", "INDISPONIBLE"]), options: [], aOuvrir: 0, aCreer: null, locations: [], parProduit: {}, reperes: {}
};
let H0 = D.parametres.heure_min, H1 = D.parametres.heure_max;

const ferie = d => D.feries.find(f => f[1] === d.getDate() && f[2] === d.getMonth() + 1 && (!f[3] || f[3] === d.getFullYear()));
const vacance = d => {const s = iso(d); return D.vacances.find(v => v[1] <= s && s <= v[2]);};
const classes = d => [(d.getDay() % 6 === 0) && "we", vacance(d) && "vac", ferie(d) && "fer", iso(d) === iso(maintenant()) && "auj"].filter(Boolean).join(" ");
const couleur = l => l.ind ? "#7b8794" : E.couleur === "produit" ? P[l.p].c : E.couleur === "famille" ? TEINTES[l.idf % TEINTES.length] : TEINTES[categories.findIndex(c => c.id === P[l.p].idcat) % TEINTES.length];
const visibles = () => D.produits.filter(p => !E.caches.has(p.id));
const evts = (a, b, idproduit) => (idproduit ? E.parProduit[idproduit] || [] : E.locations).filter(l => l.d < b && (l.e > a || l.d >= a) && (idproduit || !E.caches.has(l.p)) && E.etats.has(l.et) && (!E.famille || l.idf === E.famille));
const occupe = l => l.bl && !l.ind;             // seules les locations et les options en cours comptent dans le taux d'occupation
const dernierJour = l => l.e <= l.d ? l.d : plusMinutes(l.e, -1);       // une location terminée à minuit n'occupe pas le jour suivant

function reste(idproduit, a, b, sauf) {          // quantité encore disponible sur toute la période
    const L = (E.parProduit[idproduit] || []).filter(l => l.bl && l !== sauf && l.d < b && l.e > a);
    let maximum = 0;
    [a, ...L.map(l => l.d).filter(d => d > a)].forEach(t => {maximum = Math.max(maximum, L.reduce((s, l) => s + (l.d <= t && l.e > t ? l.q : 0), 0));});
    return P[idproduit].q - maximum;
}
function debutAn(d) {                    // année civile, ou scolaire de septembre à août
    const m = E.scolaire ? 8 : 0, y = d.getFullYear() - (E.scolaire && d.getMonth() < 8 ? 1 : 0);
    return [new Date(y, m, 1), new Date(y + 1, m, 1)];
}
const nomAn = y => E.scolaire ? `${y}-${y + 1}` : String(y);
function periode() {
    const d = E.date;
    if (E.vue === "jour") return [d, plus(d, 1)];
    if (E.vue === "semaine") return [lundi(d), plus(lundi(d), 7)];
    if (E.vue === "mois") return [new Date(d.getFullYear(), d.getMonth(), 1), new Date(d.getFullYear(), d.getMonth() + 1, 1)];
    return debutAn(d);
}
function titre(a, b) {
    if (E.vue === "jour") return F(a, {weekday: "long", day: "numeric", month: "long", year: "numeric"});
    if (E.vue === "mois") return F(a, {month: "long", year: "numeric"});
    if (E.vue === "annee") return (E.scolaire ? "Année scolaire " : "Année ") + nomAn(a.getFullYear());
    const f = plus(b, -1), an = a.getFullYear() !== f.getFullYear();
    return "Du " + (a.getMonth() === f.getMonth() ? a.getDate() : F(a, an ? {day: "numeric", month: "long", year: "numeric"} : {day: "numeric", month: "long"})) + " au " + F(f, {day: "numeric", month: "long", year: "numeric"});
}

/* ------------------------------ Échanges avec le serveur ------------------------------ */
function post(url, donnees) {
    return $.ajax({type: "POST", url: url, data: Object.assign({csrfmiddlewaretoken: CFG.csrf}, donnees), dataType: "json"});
}
function erreur(reponse) {
    if (reponse.statusText === "abort") return;
    toastr.error(H((reponse.responseJSON && reponse.responseJSON.erreur) || "Une erreur est survenue. Vérifiez votre connexion puis réessayez."));
}
const filtres = () => ({produits_masques: JSON.stringify([...E.caches]), idfamille: E.famille || "", etats: [...E.etats].filter(x => x !== "INDISPONIBLE").join(), indisponibilites: E.etats.has("INDISPONIBLE") && !E.famille});

let requete = null;
function charge() {
    // Le calendrier mensuel affiche aussi les jours des mois voisins
    const [a, b] = periode(), debut = E.vue === "mois" ? lundi(a) : a, fin = E.vue === "mois" ? plus(lundi(plus(b, -1)), 7) : b;
    ferme();
    if (requete) requete.abort();
    $id("lo_chargement").hidden = false;
    zone.classList.add("charge");
    entete();
    const actuelle = requete = post(CFG.urls.donnees, {date_debut: isoHeure(debut), date_fin: isoHeure(fin)});
    actuelle.done(data => {
        E.locations = data.locations.filter(l => P[l.p]);
        E.options = data.options;
        E.parProduit = {};
        E.locations.forEach(l => {
            l.d = new Date(l.d);
            l.infini = !l.e;
            l.e = l.e ? new Date(l.e) : INFINI;
            (E.parProduit[l.p] = E.parProduit[l.p] || []).push(l);
        });
        E.locations.sort((x, y) => x.d - y.d);          // les indisponibilités sont placées parmi les locations
        dessine();
        if (E.aCreer) {
            // Créneau choisi dans le widget de la page d'accueil
            const c = E.aCreer, piste = zone.querySelector(`.lo-ligne[data-p="${c.p}"] .lo-piste`), r = (piste || $id("lo_titre")).getBoundingClientRect();
            E.aCreer = null;
            creation(c.p, c.d, c.e, piste ? r.left + Math.max(0, minutes(E.date, c.d) / 60 - H0) / (H1 - H0) * r.width : r.left, r.bottom + 6);
        }
        if (E.aOuvrir) {
            // Option choisie dans la liste des options à confirmer
            const id = String(E.aOuvrir), el = $$("[data-l]").find(x => x.dataset.l === id);
            E.aOuvrir = 0;
            if (el) el.scrollIntoView({block: "nearest"});
            if (E.locations.some(l => String(l.id) === id)) detail(id, (el || $id("lo_relance")).getBoundingClientRect());
        }
    }).fail(erreur).always(() => {
        if (requete !== actuelle) return;       // une période plus récente a été demandée entre-temps
        requete = null;
        $id("lo_chargement").hidden = true;
        zone.classList.remove("charge");
    });
    try {sessionStorage.setItem("planning_locations", JSON.stringify({vue: E.vue, mode: E.mode, date: iso(E.date)}));} catch (e) { /* stockage indisponible */ }
}
function actualise() {          // après une saisie : tout ce qui dépend des locations est rechargé
    E.reperes = {};
    charge();
    if (E.panneau === "dispo") chercheDispo();
}

/* ------------------------------ Barres ------------------------------ */
function couloirs(items) {               // range les barres qui se chevauchent
    const fins = [];
    items.sort((x, y) => x.x0 - y.x0 || y.x1 - x.x1).forEach(i => {let k = fins.findIndex(f => f <= i.x0 + 1e-6); if (k < 0) k = fins.length; fins[k] = i.x1; i.c = k;});
    return fins.length;
}
function horaires(l) {
    if (l.infini) return hm(l.d) + " → sans fin";
    if (iso(l.d) === iso(l.e)) return hm(l.d) + "–" + hm(l.e);
    return hm(l.d) + " → " + (ecart(l.d, l.e) < 7 ? F(l.e, {weekday: "short"}).replace(".", "") : F(l.e, {day: "numeric", month: "numeric"})) + " " + hm(l.e);
}
const observations = l => D.parametres.observations && l.o ? l.o : "";
const qte = l => P[l.p].q > 1 ? `<em>${l.q}</em>` : "";
const ICONES = {INDISPONIBLE: ["fa-wrench", "Indisponible"], OPTION: ["fa-clock-o", "Option"], ANNULEE: ["fa-ban", "Annulée"]};
const verrou = l => ICONES[l.et] ? `<i class="fa ${ICONES[l.et][0]}" aria-label="${ICONES[l.et][1]}"></i>` : l.fact ? '<i class="fa fa-lock" aria-hidden="true"></i>' : "";
const dateLimite = l => F(new Date(l.lim + "T00:00"), {day: "numeric", month: "long"});
const texteOption = l => l.exp ? `Option expirée, à confirmer avant le ${dateLimite(l)}` : `Option à confirmer${l.lim ? " avant le " + dateLimite(l) : ""}`;
const bulle = l => `${l.f}\n${P[l.p].nom}${P[l.p].q > 1 ? " × " + l.q : ""}\n${horaires(l)}${l.o ? "\n" + l.o : ""}${l.fact ? "\nLocation facturée" : ""}${l.et === "OPTION" ? "\n" + texteOption(l) : l.et === "ANNULEE" ? "\nLocation annulée" : ""}`;
const classeEtat = l => l.ind ? "indispo" : l.et === "ANNULEE" ? "annulee" : l.et === "OPTION" ? "option" + (l.exp ? " expiree" : "") : "";
const barre = (l, style, dedans, cls) => `<button type="button" class="lo-b ${cls || ""} ${classeEtat(l)} ${l.fact || l.ind || l.et === "ANNULEE" ? "verrou" : ""}" data-l="${l.id}" style="--c:${couleur(l)};${style}" title="${H(bulle(l))}">${dedans}</button>`;
// Position d'une location en jours entiers dans la période affichée
const enJours = (l, a, n) => ({l, x0: Math.max(0, ecart(a, l.d)), x1: Math.min(n, ecart(a, dernierJour(l)) + 1)});

/* ------------------------------ Présentation par produit ------------------------------ */
const ligneEntete = (cols, total) => `<div class="lo-ligne lo-entete"><div>Produits</div><div class="lo-cols">${cols}</div><div>${total}</div></div>`;
function parCategorie(fn) {
    if (!D.produits.length) return `<p class="pl-vide">Aucun produit n'est enregistré. Créez vos produits dans Paramétrage > Produits.</p>`;
    if (!visibles().length) return `<p class="pl-vide">Tous les produits sont masqués. Cochez-les dans le cadre Produits.</p>`;
    return categories.map(c => {
        const L = visibles().filter(p => p.idcat === c.id);
        if (!L.length) return "";
        const plie = E.plies.has(c.id);
        return `<button type="button" class="lo-cat" data-cat="${c.id}" aria-expanded="${!plie}"><i class="fa fa-chevron-${plie ? "right" : "down"}" aria-hidden="true"></i>${H(c.nom)} <span>${pluriel(L.length, "produit")}</span></button>` + (plie ? "" : L.map(fn).join(""));
    }).join("");
}
const libelle = p => `<div class="lo-lib"><i style="background:${p.c}"></i><span class="lo-nom" title="${H(p.nom)}">${H(p.nom)}</span>${p.q > 1 ? `<span class="lo-stock" title="Stock total">${p.q}</span>` : ""}</div>`;

function vueProduits(a, b) {
    if (E.vue === "annee") return vueAnnee(a, b);
    const J1 = E.vue === "jour", n = J1 ? H1 - H0 : ecart(a, b), largeur = (H1 - H0) * 60, position = d => Math.max(0, Math.min(1, (minutes(a, d) - H0 * 60) / largeur));
    const cols = [...Array(n)].map((_, i) => {
        if (J1) return `<div class="lo-col heure">${H0 + i}h</div>`;
        const d = plus(a, i), f = ferie(d);
        return `<button type="button" class="lo-col ${classes(d)}" data-jour="${iso(d)}" title="${H(F(d, {weekday: "long", day: "numeric", month: "long"}) + (f ? " - " + f[0] : ""))}"><small>${F(d, {weekday: E.vue === "mois" ? "narrow" : "long"})}</small><b>${d.getDate()}</b></button>`;
    }).join("");
    // Fond des colonnes : week-ends et vacances
    const fond = J1 ? [] : [...Array(n)].map((_, i) => {const c = classes(plus(a, i)), k = c.includes("vac") ? "color-mix(in srgb, var(--pl-vacances-fond) 40%, transparent)" : c.includes("we") ? "var(--pl-fond-doux)" : "transparent"; return `${k} ${i / n * 100}% ${(i + 1) / n * 100}%`;});
    const style = `--lo-fond: repeating-linear-gradient(to right, var(--pl-grille) 0 1px, transparent 1px ${100 / n}%)${fond.length ? `, linear-gradient(to right, ${fond.join(",")})` : ""}`;
    return `<div class="lo-corps" style="${style}">` + ligneEntete(cols, J1 ? "Reste" : "Occupé") + parCategorie(p => {
        const items = evts(a, b, p.id).map(l => {
            if (J1) return {l, x0: position(l.d), x1: position(l.e)};
            const i = enJours(l, a, n);
            return {l, x0: i.x0 / n, x1: i.x1 / n};
        }).filter(i => i.x1 > i.x0);
        const nc = Math.max(1, couloirs(items)), stock = E.stock && p.q > 1 && (E.parProduit[p.id] || []).some(l => l.bl && l.d < b && l.e > a);
        const deuxLignes = E.vue === "semaine" && items.some(i => (i.x1 - i.x0) * n < 1.5), pas = deuxLignes ? 43 : 28;
        const bars = items.map(i => {
            const l = i.l, jours = Math.round((i.x1 - i.x0) * n), mini = E.vue === "mois" && jours < 3;
            const avant = l.d < a, heures = avant && !J1 && !l.infini ? "→ " + (l.e < b ? F(l.e, {weekday: "short"}).replace(".", "") : F(l.e, {day: "numeric", month: "numeric"})) + " " + hm(l.e) : horaires(l);
            const texte = mini ? `<span>${l.ind ? verrou(l) : p.q > 1 ? l.q : l.d.getHours()}</span>` : `${E.vue === "mois" || (l.ind && !J1 && hm(l.d) === "0h") ? "" : `<b>${heures}</b>`}<span>${verrou(l)} ${H(l.f)}${observations(l) && E.vue !== "mois" ? " · " + H(observations(l)) : ""}</span>${qte(l)}`;
            return barre(l, `left:calc(${i.x0 * 100}% + 2px);width:calc(${(i.x1 - i.x0) * 100}% - 3px);top:${4 + i.c * pas}px`, texte, [deuxLignes && "deux", mini && "mini", avant && "av", l.e > b && "ap"].filter(Boolean).join(" "));
        }).join("");
        const m = maintenant(), trait = J1 && iso(a) === iso(m) && position(m) > 0 && position(m) < 1 ? `<div class="lo-now" style="left:${position(m) * 100}%"></div>` : "";
        const restes = !stock ? "" : `<div class="lo-rest">${[...Array(n)].map((_, i) => {
            const t0 = J1 ? plusMinutes(a, (H0 + i) * 60) : plus(a, i), t1 = J1 ? plusMinutes(a, (H0 + i + 1) * 60) : plus(a, i + 1), r = reste(p.id, t0, t1);
            return `<span class="${r <= 0 ? "zero" : r <= p.q / 2 ? "moyen" : ""}" ${r < 0 ? 'title="Surréservation"' : ""}>${r < p.q ? r : ""}</span>`;}).join("")}</div>`;
        let total;
        if (J1) {
            const r = reste(p.id, a, b), L = (E.parProduit[p.id] || []).filter(l => l.bl && l.d < b && l.e > a), nb = items.filter(i => occupe(i.l)).length;
            total = p.q > 1 ? `${r}<small>sur ${p.q}</small>` : L.length ? `<small>${nb ? pluriel(nb, "location") : L.some(occupe) ? "Réservé" : "Indisponible"}</small>` : `<span class="lo-ok">Libre</span>`;
        } else {
            const s = new Set();
            items.filter(i => occupe(i.l)).forEach(i => {for (let k = Math.round(i.x0 * n); k < Math.round(i.x1 * n); k++) s.add(k);});
            total = tauxOccupation([...Array(n)].map((_, k) => s.has(k)), joursIndisponibles(p, a, n));
        }
        return `<div class="lo-ligne" data-p="${p.id}" style="height:${nc * pas + 8 + (stock ? 18 : 0)}px">${libelle(p)}<div class="lo-piste">${bars}${restes}${trait}</div><div class="lo-total">${total}</div></div>`;
    }) + "</div>";
}
function joursIndisponibles(p, a, n) {       // quantité indisponible chaque jour (un jour compte s'il est indisponible au moins 12 heures)
    const J = new Array(n).fill(0);
    (E.parProduit[p.id] || []).filter(l => l.ind).forEach(l => {
        const i = enJours(l, a, n);
        for (let k = i.x0; k < i.x1; k++) {const d = plus(a, k), debut = Math.max(0, minutes(d, l.d)), fin = Math.min(1440, minutes(d, l.e)); if (fin - debut >= 720) J[k] += l.q;}
        J.forEach((q, k) => {J[k] = Math.min(q, p.stock);});
    });
    J.stock = p.stock;
    return J;
}
// Les jours où tout le stock est indisponible ne comptent pas dans le taux d'occupation
function tauxOccupation(occupes, indisponibles) {
    const jours = occupes.filter(Boolean).length, ouverts = occupes.filter((x, k) => x || indisponibles[k] < indisponibles.stock).length;
    return ouverts ? `${Math.round(jours / ouverts * 100)} %<small>${jours} j</small>` : "<small>Indisponible</small>";
}
function vueAnnee(a, b) {
    const nj = ecart(a, b), M = [...Array(12)].map((_, i) => new Date(a.getFullYear(), a.getMonth() + i, 1));
    const infosJours = [...Array(nj)].map((_, k) => !!vacance(plus(a, k)));
    const cols = M.map(d => `<button type="button" class="lo-col" data-mois="${cleMois(d)}">${F(d, {month: "short"})}${E.scolaire ? `<small>${d.getFullYear()}</small>` : ""}</button>`).join("");
    return `<div class="lo-corps">` + ligneEntete(cols, "Occupé") + parCategorie(p => {
        const charge = new Array(nj).fill(0);
        evts(a, b, p.id).filter(occupe).forEach(l => {const i = enJours(l, a, nj); for (let k = i.x0; k < i.x1; k++) charge[k] += l.q / p.stock;});
        const indispo = joursIndisponibles(p, a, nj), montre = E.etats.has("INDISPONIBLE") && !E.famille;
        const mois = M.map(d1 => {
            const o = ecart(a, d1), nb = new Date(d1.getFullYear(), d1.getMonth() + 1, 0).getDate();
            let occupes = 0, ouverts = 0, rects = "", vac = "";
            for (let k = 0; k < nb; k++) {
                const t = Math.min(1, charge[o + k]);
                if (infosJours[o + k]) vac += `<rect x="${k}" y="0" width="1.02" height="10" fill="var(--pl-vacances)" opacity=".28"/>`;
                if (t > 0 || indispo[o + k] < p.stock) ouverts++;
                if (montre && indispo[o + k]) {const h = Math.max(1.6, indispo[o + k] / p.stock * 10); rects += `<rect x="${k}" y="0" width="1.02" height="${h}" class="lo-hachures"/>`;}
                if (t > 0) {const h = Math.max(1.6, t * 10); occupes++; rects += `<rect x="${k + .08}" y="${10 - h}" width=".84" height="${h}" fill="${p.c}"/>`;}
            }
            return `<button type="button" class="lo-mois" data-mois="${cleMois(d1)}" title="${H(`${p.nom}, ${F(d1, {month: "long", year: "numeric"})} : ${occupes} jour${occupes > 1 ? "s" : ""} occupé${occupes > 1 ? "s" : ""} sur ${ouverts}${ouverts < nb ? `, ${pluriel(nb - ouverts, "jour")} d'indisponibilité` : ""}`)}"><svg viewBox="0 0 ${nb} 10" preserveAspectRatio="none" aria-hidden="true">${vac}${rects}</svg><span>${occupes ? Math.round(occupes / ouverts * 100) + " %" : ouverts ? "–" : "indisp."}</span></button>`;
        }).join("");
        return `<div class="lo-ligne">${libelle(p)}<div class="lo-an">${mois}</div><div class="lo-total">${tauxOccupation(charge.map(x => x > 0), indispo)}</div></div>`;
    }) + "</div>";
}

/* ------------------------------ Présentation calendrier ------------------------------ */
// Une barre commencée avant la ligne affichée indique sa fin plutôt que son heure de début
const texteCalendrier = (l, debut) => l.ind ? `<span>${verrou(l)} ${H(P[l.p].nom)} · ${H(l.f)}</span>${qte(l)}` : `<b>${l.d >= debut ? hm(l.d) : l.infini ? "→" : "→ " + hm(l.e)}</b><span>${verrou(l)} ${H(P[l.p].nom)} · ${H(l.f)}</span>${qte(l)}`;
function calMois(a, b) {
    let h = `<div class="lo-corps"><div class="lo-cal-t">${["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"].map(x => `<div>${x}</div>`).join("")}</div>`;
    for (let s = lundi(a); s < b; s = plus(s, 7)) {
        const MAXIMUM = 5, items = evts(s, plus(s, 7)).map(l => enJours(l, s, 7)), nc = couloirs(items), limite = nc > MAXIMUM ? MAXIMUM - 1 : MAXIMUM, autres = Array(7).fill(0);
        items.filter(i => i.c >= limite).forEach(i => {for (let k = i.x0; k < i.x1; k++) autres[k]++;});
        h += `<div class="lo-sem" style="height:${Math.max(112, 32 + Math.min(nc, MAXIMUM) * 23)}px">` + [...Array(7)].map((_, k) => {
            const d = plus(s, k), f = ferie(d);
            return `<button type="button" class="lo-jour ${classes(d)} ${d < a || d >= b ? "hors" : ""}" data-jour="${iso(d)}" aria-label="Ouvrir le ${F(d, {day: "numeric", month: "long"})}"><b>${d.getDate()}</b>${f ? `<small>${H(f[0])}</small>` : ""}</button>`;
        }).join("")
            + items.filter(i => i.c < limite).map(i => barre(i.l, `left:calc(${i.x0 / 7 * 100}% + 4px);width:calc(${(i.x1 - i.x0) / 7 * 100}% - 8px);top:${28 + i.c * 23}px`, texteCalendrier(i.l, s))).join("")
            + autres.map((n, k) => n ? `<button type="button" class="lo-plus" data-jour="${iso(plus(s, k))}" style="left:${k / 7 * 100}%;width:${100 / 7}%;top:${28 + limite * 23}px">+ ${pluriel(n, "autre")}</button>` : "").join("") + "</div>";
    }
    return h + "</div>";
}
const PX_HEURE = 44;
function agenda(a, b) {
    const J1 = E.vue === "jour", L = evts(a, b), hauteur = H1 - H0;
    // En vue Jour : une colonne par produit unique (salle...) et par produit loué ce jour-là
    const cols = J1 ? visibles().filter(p => p.q === 1 || L.some(l => l.p === p.id)).map(p => ({p})) : [...Array(7)].map((_, i) => ({d: plus(a, i)}));
    if (!cols.length) return `<p class="pl-vide">Aucun produit à afficher.</p>`;
    const grille = `grid-template-columns:52px repeat(${cols.length}, minmax(${J1 ? 110 : 0}px,1fr));min-width:${Math.max(720, J1 ? 52 + cols.length * 110 : 0)}px`;
    let h = `<div class="lo-ag lo-ag-h" style="${grille}"><div></div>` + cols.map(c => c.p ? `<div class="lo-col" style="box-shadow:inset 0 3px 0 ${c.p.c}" title="${H(c.p.nom)}">${H(c.p.nom)}</div>` : `<button type="button" class="lo-col ${classes(c.d)}" data-jour="${iso(c.d)}"><small>${F(c.d, {weekday: "long"})}</small><b>${c.d.getDate()}</b></button>`).join("") + "</div>";
    const unSeulJour = l => iso(l.d) === iso(dernierJour(l));
    const longues = J1 ? [] : L.filter(l => !unSeulJour(l)).map(l => enJours(l, a, 7));
    if (longues.length) {
        const nc = couloirs(longues);
        h += `<div class="lo-ag lo-ag-multi" style="grid-template-columns:52px minmax(0,1fr);height:${nc * 28 + 8}px"><div></div><div style="position:relative">${longues.map(i => barre(i.l, `left:calc(${i.x0 / 7 * 100}% + 3px);width:calc(${(i.x1 - i.x0) / 7 * 100}% - 6px);top:${4 + i.c * 28}px`, texteCalendrier(i.l, a))).join("")}</div></div>`;
    }
    const borne = (d, x) => Math.max(0, Math.min(hauteur, minutes(d, x) / 60 - H0));
    return h + `<div class="lo-ag" style="${grille};height:${hauteur * PX_HEURE}px"><div class="lo-ag-heures">${[...Array(hauteur)].map((_, i) => i ? `<span style="top:${i * PX_HEURE}px">${H0 + i}h</span>` : "").join("")}</div>` + cols.map(c => {
        const d0 = c.p ? a : c.d, m = maintenant();
        const items = L.filter(l => c.p ? l.p === c.p.id : unSeulJour(l) && iso(l.d) === iso(c.d)).map(l => ({l, x0: borne(d0, l.d), x1: borne(d0, l.e)})).filter(i => i.x1 > i.x0);
        const nc = couloirs(items) || 1;
        return `<div class="lo-ag-col ${!c.p && vacance(c.d) ? "vac" : ""}" data-d="${iso(d0)}" ${c.p ? `data-p="${c.p.id}"` : ""}>${items.map(i => barre(i.l, `top:${i.x0 * PX_HEURE + 1}px;height:${Math.max(18, (i.x1 - i.x0) * PX_HEURE - 2)}px;left:calc(${i.c / nc * 100}% + 2px);width:calc(${100 / nc}% - 4px)`, `<b>${horaires(i.l)}</b><span>${verrou(i.l)} ${c.p ? "" : H(P[i.l.p].nom) + "<br>"}${H(i.l.f)}${P[i.l.p].q > 1 ? " × " + i.l.q : ""}</span>${c.p && observations(i.l) ? `<span>${H(observations(i.l))}</span>` : ""}`)).join("")}${iso(d0) === iso(m) && borne(d0, m) > 0 && borne(d0, m) < hauteur ? `<div class="lo-now" style="left:0;right:0;width:auto;bottom:auto;height:2px;top:${borne(d0, m) * PX_HEURE}px"></div>` : ""}</div>`;
    }).join("") + "</div>";
}
function calAnnee(a, b) {
    const nj = ecart(a, b), L = evts(a, b).filter(l => !l.ind), nombre = new Array(nj).fill(0);
    L.forEach(l => {const i = enJours(l, a, nj); for (let k = i.x0; k < i.x1; k++) nombre[k]++;});
    return `<div class="lo-12">` + [...Array(12)].map((_, i) => {
        const d1 = new Date(a.getFullYear(), a.getMonth() + i, 1), d2 = new Date(a.getFullYear(), a.getMonth() + i + 1, 1), o = ecart(a, d1), n = L.filter(l => l.d < d2 && (l.e > d1 || l.d >= d1)).length;
        return `<section><h3><button type="button" data-mois="${cleMois(d1)}">${F(d1, E.scolaire ? {month: "long", year: "numeric"} : {month: "long"}).replace(/^./, c => c.toUpperCase())}<small>${pluriel(n, "location")}</small></button></h3><div class="lo-mini">${"LMMJVSD".split("").map(x => `<i>${x}</i>`).join("")}${"<span></span>".repeat((d1.getDay() + 6) % 7)}${[...Array(ecart(d1, d2))].map((_, k) => {
            const d = plus(d1, k), c = nombre[o + k];
            return `<button type="button" data-jour="${iso(d)}" class="${classes(d)} ${c ? "n" + (c > 4 ? 3 : c > 2 ? 2 : 1) : ""}" title="${F(d, {weekday: "long", day: "numeric", month: "long"})} : ${pluriel(c, "location")}">${k + 1}</button>`;
        }).join("")}</div></section>`;
    }).join("") + "</div>";
}
const MAX_LISTE = 500;
function liste(a, b) {
    const L = evts(a, b);
    let h = "", cle = "";
    L.slice(0, MAX_LISTE).forEach(l => {
        const d = l.d < a ? a : l.d, k = iso(d);
        if (k !== cle) {cle = k; h += `<tr><th colspan="4">${F(d, {weekday: "long", day: "numeric", month: "long", year: "numeric"})}</th></tr>`;}
        h += `<tr data-l="${l.id}" tabindex="0" class="${classeEtat(l)}"><td>${l.d < a ? "depuis le " + F(l.d, {day: "numeric", month: "numeric"}) + ", " : ""}${horaires(l)}</td><td><span class="pl-pastille" style="background:${P[l.p].c}"></span> ${H(P[l.p].nom)}${P[l.p].q > 1 ? ` <b>× ${l.q}</b>` : ""}</td><td><b>${verrou(l)} ${H(l.f)}</b></td><td class="pl-muted">${l.et === "OPTION" ? `<b>${texteOption(l)}</b> ` : l.et === "ANNULEE" ? `<b>Annulée</b>${l.motif ? " (" + H(l.motif) + ")" : ""} ` : l.ind ? "<b>Indisponible</b> " : ""}${H(observations(l))}</td></tr>`;
    });
    if (!L.length) return `<p class="pl-vide">Aucune location sur cette période.</p>`;
    return `<table class="lo-liste">${h}</table>` + (L.length > MAX_LISTE ? `<p class="pl-vide">Les ${MAX_LISTE} premières locations sont affichées sur ${L.length}. Réduisez la période ou exportez la liste vers Excel.</p>` : "");
}

/* ------------------------------ Cadre Dates : choisit toujours une période du type affiché ------------------------------ */
function reperes(bornes) {           // nombre de locations de chaque période, demandé une seule fois au serveur
    const cle = JSON.stringify([bornes.map(iso), filtres()]);
    if (E.reperes[cle]) return E.reperes[cle];
    E.reperes[cle] = [];
    const cache = E.reperes;
    post(CFG.urls.reperes, Object.assign({bornes: JSON.stringify(bornes.map(isoHeure))}, filtres())).done(data => {cache[cle] = data.nombres; if (cache === E.reperes) cadreDates();}).fail(() => {delete cache[cle];});
    return [];
}
const nav = (p, t, avant, apres) => `<div class="pl-cal-nav"><button type="button" class="pl-btn pl-btn-sm pl-btn-icone" ${p}="-1" aria-label="${avant}"><i class="fa fa-chevron-left" aria-hidden="true"></i></button><span class="pl-cal-mois">${t}</span><button type="button" class="pl-btn pl-btn-sm pl-btn-icone" ${p}="1" aria-label="${apres}"><i class="fa fa-chevron-right" aria-hidden="true"></i></button></div>`;
const nbLoc = n => n === undefined ? "&nbsp;" : n ? `${n} loc.` : "–";
function cadreDates() {
    const [a, b] = periode(), m = E.calMois, y = m.getFullYear(), cadre = $id("lo_acc_dates"), actif = cadre.contains(document.activeElement) ? document.activeElement : null;
    let h;
    if (E.vue === "annee") {
        const ans = [...Array(7)].map((_, i) => new Date(E.calAn + i, E.scolaire ? 8 : 0, 1)), R = reperes(ans);
        h = `<div class="pl-seg pl-seg-plein" role="group" aria-label="Type d'année"><button type="button" class="pl-seg-btn" data-scol="0" aria-pressed="${!E.scolaire}">Civile</button><button type="button" class="pl-seg-btn" data-scol="1" aria-pressed="${E.scolaire}">Scolaire</button></div>`
            + nav("data-calan", `${E.calAn} – ${E.calAn + 5 + (E.scolaire ? 1 : 0)}`, "Années précédentes", "Années suivantes")
            + `<div class="lo-choix ans">${ans.slice(0, 6).map((x, i) => `<button type="button" data-can="${x.getFullYear()}" aria-pressed="${+x === +a}" class="${maintenant() >= x && maintenant() < ans[i + 1] ? "auj" : ""}">${nomAn(x.getFullYear())}<small>${nbLoc(R[i])}</small></button>`).join("")}</div>`;
    } else if (E.vue === "mois") {
        const mois = [...Array(13)].map((_, i) => new Date(y, i, 1)), R = reperes(mois);
        h = nav("data-calmois", y, "Année précédente", "Année suivante") + `<div class="lo-choix">${mois.slice(0, 12).map((x, i) => `<button type="button" data-cmois="${cleMois(x)}" aria-pressed="${+x === +a}" aria-label="${F(x, {month: "long", year: "numeric"})}" class="${cleMois(x) === cleMois(maintenant()) ? "auj" : ""}">${F(x, {month: "short"})}<small>${nbLoc(R[i])}</small></button>`).join("")}</div>`;
    } else {
        const sem = E.vue === "semaine", d0 = lundi(new Date(y, m.getMonth(), 1)), R = reperes([...Array(43)].map((_, i) => plus(d0, i)));
        const numero = d => {const p = new Date(plus(d, 3).getFullYear(), 0, 4); return 1 + Math.round(ecart(lundi(p), d) / 7);};
        h = nav("data-cal", F(m, {month: "long", year: "numeric"}), "Mois précédent", "Mois suivant") + `<div class="pl-cal lo-calj ${sem ? "sem" : ""}">${sem ? '<span class="pl-cal-entete" title="Numéro de semaine">S.</span>' : ""}${"LMMJVSD".split("").map(x => `<span class="pl-cal-entete">${x}</span>`).join("")}${[...Array(6)].map((_, w) => {
            const l = plus(d0, 7 * w), choisie = sem && +l === +a;
            return `<div class="lo-semc ${choisie ? "choisie" : ""}">${sem ? `<span class="lo-nsem">${numero(l)}</span>` : ""}${[...Array(7)].map((_, i) => {
                const d = plus(l, i), c = classes(d), se = !sem && +d === +a, f = ferie(d);
                return `<button type="button" data-cjour="${iso(d)}" ${sem && i ? 'tabindex="-1"' : ""} aria-pressed="${sem ? choisie : se}" ${f ? `title="${H(f[0])}"` : ""} aria-label="${sem ? "Semaine du " + F(l, {day: "numeric", month: "long"}) : F(d, {weekday: "long", day: "numeric", month: "long"})}" class="pl-cal-jour ${c.includes("we") ? "we" : ""} ${c.includes("vac") ? "vacances" : ""} ${c.includes("fer") ? "ferie" : ""} ${c.includes("auj") ? "aujourdhui" : ""} ${d.getMonth() !== m.getMonth() ? "autre-mois" : ""} ${se ? "sel debut fin" : ""} ${R[w * 7 + i] ? "loue" : ""}">${d.getDate()}</button>`;
            }).join("")}</div>`;
        }).join("")}</div><p class="lo-legende"><span><i class="pt"></i>Location</span><span><i class="va"></i>Vacances</span><span><i class="fe"></i>Férié</span></p>`;
    }
    // Conserve le focus clavier lorsque le cadre est redessiné
    const attribut = actif && [...actif.attributes].find(x => x.name.startsWith("data-"));
    cadre.innerHTML = h;
    if (attribut) {const cible = cadre.querySelector(`[${attribut.name}="${attribut.value}"]`); if (cible) cible.focus({preventScroll: true});}
}
function cadreProduits() {
    $id("lo_acc_produits").innerHTML = `<div class="pl-acc-actions" style="gap:12px"><button type="button" class="pl-lien" data-tout="1">Tout afficher</button><button type="button" class="pl-lien" data-tout="0">Tout masquer</button></div>` + categories.map(c => {
        const L = D.produits.filter(p => p.idcat === c.id);
        return `<label class="lo-prod cat"><input type="checkbox" data-pc="${c.id}" ${L.every(p => !E.caches.has(p.id)) ? "checked" : ""}>${H(c.nom)}</label>` + L.map(p => `<label class="lo-prod"><input type="checkbox" data-pp="${p.id}" ${E.caches.has(p.id) ? "" : "checked"}><i style="background:${p.c}"></i>${H(p.nom)}</label>`).join("");
    }).join("");
    categories.forEach(c => {const L = D.produits.filter(p => p.idcat === c.id), n = L.filter(p => !E.caches.has(p.id)).length; document.querySelector(`[data-pc="${c.id}"]`).indeterminate = n > 0 && n < L.length;});
}

/* ------------------------------ Affichage ------------------------------ */
function entete() {
    const [a, b] = periode(), nv = visibles().length;
    $id("lo_titre").textContent = $id("lo_resume_dates").textContent = titre(a, b);
    $$("[data-vue]").forEach(x => x.setAttribute("aria-pressed", x.dataset.vue === E.vue));
    $$("[data-mode]").forEach(x => x.setAttribute("aria-pressed", x.dataset.mode === E.mode));
    $id("lo_bloc_couleur").hidden = E.vue === "annee" || E.mode === "liste";
    $id("lo_bloc_stock").hidden = E.mode !== "produits" || E.vue === "annee";
    $id("lo_couleur").value = E.couleur;
    $id("lo_stock").checked = E.stock;
    $id("lo_resume_produits").textContent = nv === D.produits.length ? "Tous les produits" : `${nv} sur ${D.produits.length}`;
    $id("lo_resume_filtres").textContent = [E.nomFamille, etatsModifies() && "États"].filter(Boolean).join(", ") || "Aucun filtre";
    cadreDates();
}
const etatsModifies = () => E.etats.has("ANNULEE") || E.etats.size !== 3;
function plageHoraire(a, b) {            // élargit la plage horaire pour ne masquer aucune location
    H0 = D.parametres.heure_min;
    H1 = D.parametres.heure_max;
    if (E.vue !== "jour" && E.vue !== "semaine") return;
    evts(a, b).filter(l => !l.ind).forEach(l => {
        if (E.vue === "semaine" && iso(l.d) !== iso(dernierJour(l))) return;
        if (l.d >= a) {H0 = Math.min(H0, l.d.getHours()); H1 = Math.max(H1, l.d.getHours() + 1);}
        if (l.e <= b) {const m = minutes(jour(dernierJour(l)), l.e); H0 = Math.min(H0, Math.max(0, Math.ceil(m / 60) - 1)); H1 = Math.max(H1, Math.min(24, Math.ceil(m / 60)));}
    });
}
function dessine() {
    ferme();
    entete();
    const [a, b] = periode(), L = evts(a, b), haut = zone.scrollTop;
    plageHoraire(a, b);
    zone.innerHTML = E.mode === "liste" ? liste(a, b) : E.mode === "produits" ? vueProduits(a, b) : E.vue === "mois" ? calMois(a, b) : E.vue === "annee" ? calAnnee(a, b) : agenda(a, b);
    zone.scrollTop = haut;
    $id("lo_statut").textContent = `${pluriel(L.filter(l => !l.ind).length, "location")} sur la période${E.famille || E.caches.size || etatsModifies() ? " (filtres actifs)" : ""}`;
    const options = E.options.filter(o => P[o.p]).length;
    $id("lo_relance").hidden = !options;
    $id("lo_relance_texte").textContent = `${pluriel(options, "option")} à confirmer`;
    $id("lo_legende_etats").hidden = E.vue === "annee";
    $id("lo_aide").textContent = E.mode === "liste" ? "Clic sur une location : détail"
        : E.vue === "annee" ? (E.mode === "produits" ? "Clic sur un mois : ouvrir le mois" : "Clic sur un mois ou un jour : ouvrir")
        : E.mode === "produits" ? (E.vue === "mois" ? "Chiffre : heure de début ou quantité · " : "") + "Clic ou glisser sur une ligne : créer · Glisser une barre : déplacer · Glisser un bord : changer la durée"
        : E.vue === "mois" ? "Clic sur une location : détail · Clic sur un jour : ouvrir la journée" : "Clic sur une location : détail · Clic sur une heure libre : créer";
    $id("lo_aide").title = $id("lo_aide").textContent;
}

/* ------------------------------ Fiche au clic et saisie rapide ------------------------------ */
let fiche = null;
const MENUS = [["lo_imprimer", "lo_menu_imprimer"], ["lo_ajouter_plus", "lo_menu_ajouter"]];
function ferme() {
    if (fiche) {$(fiche).find("select.select2-hidden-accessible").select2("destroy"); fiche.remove(); fiche = null;}
    $$(".lo-fant").forEach(x => x.remove());
    for (const [bouton, menu] of MENUS) {$id(menu).hidden = true; $id(bouton).setAttribute("aria-expanded", "false");}
}
function place(x, y) {
    const r = fiche.getBoundingClientRect();
    fiche.style.left = Math.max(8, Math.min(x, innerWidth - r.width - 8)) + "px";
    fiche.style.top = Math.max(8, Math.min(y, innerHeight - r.height - 8)) + "px";
}
function pose(html, x, y, c, nom) {
    if (fiche) {$(fiche).find("select.select2-hidden-accessible").select2("destroy"); fiche.remove();}
    fiche = document.createElement("div");
    fiche.className = "lo-fiche";
    fiche.setAttribute("role", "dialog");
    fiche.setAttribute("aria-label", nom);
    fiche.style.setProperty("--c", c);
    fiche.innerHTML = html;
    app.append(fiche);
    place(x, y);
}
const FORMAT_FICHE = {weekday: "short", day: "numeric", month: "long", year: "numeric"};
const enteteFiche = (t, s) => `<header><div><h3>${t}</h3><p>${s}</p></div><button type="button" data-ferme aria-label="Fermer"><i class="fa fa-times" aria-hidden="true"></i></button></header>`;
function detail(id, r) {
    const l = E.locations.find(x => String(x.id) === String(id)), p = P[l.p];
    if (l.ind) {ouvreAction(CFG.urls.form_indisponibilite, {idindisponibilite: l.ind}); return;}
    const montant = l.m === null ? (l.et === "OPTION" ? "Créée à la confirmation" : "Aucune") : `${l.m.toLocaleString("fr-FR", {minimumFractionDigits: 2, maximumFractionDigits: 2})} ${H(D.monnaie)} · ${l.fact ? '<i class="fa fa-lock" aria-hidden="true"></i> facturée' : "non facturée"}`;
    const action = (nom, icone, t, cls) => `<button type="button" class="pl-btn pl-btn-sm ${cls}" data-action="${nom}" data-id="${l.id}"><i class="fa ${icone}" aria-hidden="true"></i> ${t}</button>`;
    const bandeau = l.et === "OPTION" ? `<div class="lo-bandeau ${l.exp ? "expiree" : ""}"><p><i class="fa fa-clock-o" aria-hidden="true"></i> ${l.exp ? `<b>${texteOption(l)}</b> : le produit est de nouveau libre.` : `<b>Option</b>${l.lim ? " à confirmer avant le " + dateLimite(l) : " sans date limite"}`}</p>${action("confirmer", "fa-check", "Confirmer", "pl-btn-primaire")}${action("annuler", "fa-ban", "Annuler l'option", "pl-btn-danger")}</div>`
        : l.et === "ANNULEE" ? `<div class="lo-bandeau annulee"><p><i class="fa fa-ban" aria-hidden="true"></i> <b>Location annulée</b>${l.motif ? " : " + H(l.motif) : ""}</p>${action("retablir", "fa-undo", "Rétablir", "")}</div>` : "";
    const lien = (url, icone, t) => `<a class="pl-btn pl-btn-sm pl-btn-icone" href="${H(url.replace("111111", l.idf).replace("222222", l.id))}" title="${t}" aria-label="${t}"><i class="fa ${icone}" aria-hidden="true"></i></a>`;
    pose(enteteFiche(H(l.f), H(p.nom) + (p.q > 1 ? " × " + l.q : "")) + bandeau + `<dl><dt>Début</dt><dd>${F(l.d, FORMAT_FICHE)} à ${hm(l.d)}</dd><dt>Fin</dt><dd>${l.infini ? "Sans fin" : `${F(l.e, FORMAT_FICHE)} à ${hm(l.e)}`}</dd><dt>Prestation</dt><dd>${montant}</dd>${l.o ? `<dt>Observations</dt><dd>${H(l.o)}</dd>` : ""}${l.s ? "<dt>Série</dt><dd>Location récurrente</dd>" : ""}</dl>
        <footer><button type="button" class="pl-btn pl-btn-primaire pl-btn-sm" data-modifier="${l.id}"><i class="fa fa-pencil" aria-hidden="true"></i> Modifier</button>
        <button type="button" class="pl-btn pl-btn-sm pl-btn-icone" title="Dupliquer" aria-label="Dupliquer" data-dupliquer="${l.id}"><i class="fa fa-copy" aria-hidden="true"></i></button>
        ${lien(CFG.urls.voir, "fa-print", "Imprimer ou envoyer par email")}${lien(CFG.urls.famille, "fa-user", "Fiche famille")}<span class="pl-espace"></span>
        ${l.et === "CONFIRMEE" ? `<button type="button" class="pl-btn pl-btn-sm pl-btn-icone" title="Annuler la location" aria-label="Annuler la location" data-action="annuler" data-id="${l.id}"><i class="fa fa-ban" aria-hidden="true"></i></button>` : ""}
        <button type="button" class="pl-btn pl-btn-sm pl-btn-icone pl-btn-danger" title="${l.fact ? "Suppression impossible : location facturée" : "Supprimer"}" aria-label="Supprimer" data-supprimer="${l.id}" ${l.fact && !l.s ? "disabled" : ""}><i class="fa fa-trash" aria-hidden="true"></i></button></footer>`, r.left, r.bottom + 6, couleur(l), "Détail de la location");
}
function creation(idproduit, d, e, x, y) {
    const p = P[idproduit];
    pose(enteteFiche("Nouvelle location", H(p.nom)) + `<div class="corps"><div><b>${F(d, FORMAT_FICHE)} ${hm(d)}</b> → <b>${F(e, FORMAT_FICHE)} ${hm(e)}</b><br><span id="lo_c_dispo" aria-live="polite">&nbsp;</span></div>
        <div><label for="lo_c_famille">Famille</label><select id="lo_c_famille"><option></option></select></div>
        ${p.q > 1 ? `<div><label for="lo_c_quantite">Quantité</label><input class="form-control" id="lo_c_quantite" type="number" min="1" max="${p.q}" value="1"></div>` : ""}
        <div><label for="lo_c_tarif">Prestation</label><select class="form-control" id="lo_c_tarif"><option value="">Sans prestation</option></select></div></div>
        <footer><button type="button" class="pl-btn pl-btn-primaire pl-btn-sm" id="lo_c_valider" disabled><i class="fa fa-check" aria-hidden="true"></i> Enregistrer</button><button type="button" class="pl-btn pl-btn-sm" id="lo_c_options" title="Option, récurrence, observations, questionnaire...">Formulaire complet</button></footer>`, x, y, p.c, "Nouvelle location");
    const actuelle = fiche, valeurs = () => ({produit: idproduit, date_debut: isoHeure(d), date_fin: isoHeure(e), quantite: $("#lo_c_quantite").val() || 1});
    selectFamille($("#lo_c_famille"), $(fiche), false);
    let premiere = true, minuterie = null;
    const infos = () => {
        const demande = valeurs();
        post(CFG.urls.infos_creation, demande).done(data => {
            if (fiche !== actuelle || +demande.quantite !== +valeurs().quantite) return;
            const ok = data.reste >= demande.quantite && demande.quantite >= 1, tarif = $("#lo_c_tarif").val();
            $id("lo_c_dispo").className = ok ? "lo-ok" : "lo-ko";
            $id("lo_c_dispo").innerHTML = `<i class="fa ${ok ? "fa-check" : "fa-ban"}" aria-hidden="true"></i> ${p.q > 1 ? `${Math.max(0, data.reste)} disponible${data.reste > 1 ? "s" : ""} sur ${p.q}` : ok ? "Disponible" : data.indisponible ? "Indisponible : " + H(data.indisponible) : "Déjà réservé sur cette période"}`;
            $id("lo_c_tarif").innerHTML = '<option value="">Sans prestation</option>' + data.tarifs.map((t, i) => `<option value="${i}">${H(t)}</option>`).join("");
            // Le tarif est présélectionné lorsqu'il n'y en a qu'un
            $("#lo_c_tarif").val(premiere ? (data.tarifs.length === 1 ? "0" : "") : tarif);
            premiere = false;
            $id("lo_c_valider").disabled = !ok;
            place(x, y);
        }).fail(erreur);
    };
    infos();
    $("#lo_c_quantite").on("input", () => {$id("lo_c_valider").disabled = true; clearTimeout(minuterie); minuterie = setTimeout(infos, 250);});
    $("#lo_c_valider").on("click", function () {
        if (!$("#lo_c_famille").val()) {toastr.error("Vous devez sélectionner une famille"); return;}
        this.disabled = true;
        post(CFG.urls.creer, Object.assign(valeurs(), {famille: $("#lo_c_famille").val(), tarif: $("#lo_c_tarif").val()})).done(() => {toastr.success("Location enregistrée"); actualise();}).fail(r => {this.disabled = false; erreur(r);});
    });
    $("#lo_c_options").on("click", () => {const donnees = Object.assign(valeurs(), {famille: $("#lo_c_famille").val() || ""}); ferme(); ouvreFormulaire(donnees);});
}
function selectFamille(select, parent, avecLocations) {
    select.select2({
        language: "fr", placeholder: avecLocations ? "Toutes les familles" : "Rechercher une famille", allowClear: avecLocations, width: "100%", dropdownParent: parent,
        ajax: {url: CFG.urls.familles, type: "POST", delay: 250, dataType: "json", data: params => ({recherche: params.term || "", avec_locations: avecLocations, csrfmiddlewaretoken: CFG.csrf})}
    });
}

/* ------------------------------ Formulaire complet, suppression et paramètres ------------------------------ */
function ouvreFormulaire(donnees) {
    ferme();
    post(CFG.urls.form_detail, donnees).done(data => {
        $id("lo_titre_detail").textContent = data.titre;
        $("#id_div_form_detail_location").html(data.form_html);
        $("#modal_detail_location").modal("show");
    }).fail(erreur);
}
$("#modal_detail_location").on("submit", event => {
    event.preventDefault();
    const bouton = $("#famille_locations_form button[name=enregistrer]").prop("disabled", true);
    $.ajax({type: "POST", url: CFG.urls.valid_detail, data: $("#famille_locations_form").serialize(), dataType: "json"})
        .done(data => {$("#modal_detail_location").modal("hide"); toastr.success(H(data.message)); actualise();}).fail(erreur).always(() => bouton.prop("disabled", false));
});
// Fenêtre commune : confirmer, annuler ou rétablir une location, et saisie des indisponibilités
let valideAction = null;
function ouvreAction(url, donnees) {
    ferme();
    post(url, donnees).done(data => {
        valideAction = url === CFG.urls.form_etat ? CFG.urls.valid_etat : CFG.urls.valid_indisponibilite;
        $id("lo_titre_action").textContent = data.titre;
        $("#id_div_form_action").html(data.form_html);
        $("#modal_action").modal("show");
        if (url === CFG.urls.form_indisponibilite) initIndisponibilite();
    }).fail(erreur);
}
$("#modal_action").on("submit", event => {
    event.preventDefault();
    const bouton = $("#lo_form_action button[type=submit]").prop("disabled", true);
    $.ajax({type: "POST", url: valideAction, data: $("#lo_form_action").serialize(), dataType: "json"})
        .done(data => {$("#modal_action").modal("hide"); toastr.success(H(data.message || "Indisponibilité enregistrée")); actualise();}).fail(erreur).always(() => bouton.prop("disabled", false));
}).on("hidden.bs.modal", () => {$("#id_div_form_action").empty();});
function initIndisponibilite() {
    const form = $("#lo_form_action"), produits = $("#id_liste_produits"), actif = (attribut, valeur) => form.find(`[${attribut}]`).each(function () {const ok = this.getAttribute(attribut) === valeur; $(this).toggleClass("active", ok).attr("aria-pressed", ok);});
    let minuterie = null, numero = 0, stock = 1;
    const affiche = () => {
        const partie = $id("id_type_quantite").value === "PARTIE", sansFin = $id("id_type_periode").value === "ILLIMITEE";
        actif("data-li-quantite", partie ? "PARTIE" : "TOUT");
        actif("data-li-periode", sansFin ? "ILLIMITEE" : "UNIQUE");
        $id("li_bloc_quantite").hidden = stock < 2;
        $id("li_partie").hidden = !partie;
        $id("li_stock").textContent = `sur ${stock} en stock`;
        $id("li_fin").hidden = sansFin;
        $id("li_label_debut").textContent = sansFin ? "À partir du" : "Du";
    };
    const apercu = () => {
        affiche();
        clearTimeout(minuterie);
        minuterie = setTimeout(() => {
            const demande = ++numero;
            $.ajax({type: "POST", url: CFG.urls.apercu_indisponibilite, data: form.serialize(), dataType: "json"}).done(data => {
                if (demande !== numero || !document.contains(form[0])) return;
                stock = data.stock;
                affiche();
                const zoneEtat = $id("li_etat");
                zoneEtat.hidden = false;
                zoneEtat.className = "lf-etat " + (data.etat === "attente" ? "" : data.etat);
                zoneEtat.innerHTML = (data.etat === "attente" ? "" : `<i class="fa ${data.etat === "ok" ? "fa-check" : "fa-exclamation-triangle"} margin-r-5" aria-hidden="true"></i><strong>${H(data.titre)}</strong> `) + H(data.message) + (data.liste ? `<ul>${data.liste.map(x => `<li>${H(x)}</li>`).join("")}</ul>` : "");
            });
        }, 300);
    };
    produits.select2({language: "fr", width: "100%", placeholder: produits.data("placeholder"), dropdownParent: $("#modal_action .modal-content")});
    form.on("click", "button", function () {
        const a = nom => this.getAttribute(nom);
        if (a("data-li-motif")) $("#id_motif").val(a("data-li-motif"));
        else if (a("data-li-quantite")) {$id("id_type_quantite").value = a("data-li-quantite"); const x = $id("id_indispo_quantite"); if (!x.value) x.value = 1; apercu();}
        else if (a("data-li-periode")) {$id("id_type_periode").value = a("data-li-periode"); apercu();}
        else if (a("data-li-pas")) {const x = $id("id_indispo_quantite"); x.value = Math.max(1, Math.min(stock, (parseInt(x.value) || 1) + +a("data-li-pas"))); apercu();}
        else if (this.id === "lf_supprimer_indispo") supprimeIndisponibilite(this.dataset.id);
    });
    const lire = id => {const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec($id(id).value); return m ? new Date(+m[3], m[2] - 1, +m[1]) : null;};
    form.on("change changeDate input", "input, select", function () {
        // La date de fin ne peut pas précéder la date de début
        if (this.name === "indispo_debut_0") {const d = lire("id_indispo_debut_0"), f = lire("id_indispo_fin_0"); if (d && f && f < d) $("#id_indispo_fin_0").datepicker("setDate", d);}
        if (this.name !== "motif") apercu();
    });
    apercu();
}
function supprimeIndisponibilite(id) {
    bootbox.confirm({
        title: "Supprimer", message: "Souhaitez-vous vraiment supprimer cette indisponibilité ? Les produits concernés seront de nouveau disponibles.",
        buttons: {confirm: {label: "<i class='fa fa-trash margin-r-5'></i>Supprimer", className: "btn-warning"}, cancel: {label: "<i class='fa fa-ban margin-r-5'></i>Annuler", className: "btn-danger"}},
        container: document.fullscreenElement ? app : undefined, callback: ok => {if (ok) post(CFG.urls.supprimer_indisponibilite, {idindisponibilite: id}).done(() => {$("#modal_action").modal("hide"); toastr.success("Indisponibilité supprimée"); actualise();}).fail(erreur);}
    });
}
function listeOptions(r) {          // options à confirmer, toutes périodes confondues
    pose(enteteFiche("Options à confirmer", "Cliquez sur une option pour l'ouvrir") + `<div class="lo-options">${E.options.filter(o => P[o.p]).map(o => `<button type="button" data-option="${o.id}" data-date="${o.d.slice(0, 10)}"><span><b>${H(o.f)}</b><br>${H(o.nom)}, ${F(new Date(o.d), {weekday: "short", day: "numeric", month: "short", year: "numeric"})}</span><em class="${o.exp ? "expiree" : ""}">${o.exp ? "Expirée" : o.lim ? "avant le " + F(new Date(o.lim + "T00:00"), {day: "numeric", month: "short"}) : "Sans limite"}</em></button>`).join("")}</div>`, r.left, r.bottom + 6, "#d99a1c", "Options à confirmer");
}
// Ces deux fonctions sont appelées par les boutons des formulaires générés par le serveur
window.supprimer_location = function (idlocation) {
    const l = E.locations.find(x => x.id === idlocation), supprime = () => post(CFG.urls.supprimer, {idlocation: idlocation}).done(data => {
        if (data.succes) {
            $("#modal_detail_location").modal("hide");
            toastr.success("Location supprimée");
            actualise();
        } else {
            $("#id_div_form_supprimer_occurences").html(data.form_html);
            $("#modal_supprimer_occurences").modal("show");
        }
    }).fail(erreur);
    ferme();
    if (l && l.s) {supprime(); return;}         // la fenêtre des séries demande déjà quoi supprimer
    bootbox.confirm({
        title: "Supprimer", message: l ? `Souhaitez-vous vraiment supprimer la location de <b>${H(l.f)}</b> (${H(P[l.p].nom)}, ${F(l.d, FORMAT_FICHE)}) ?${l.m !== null ? "<br>Sa prestation sera également supprimée." : ""}` : "Souhaitez-vous vraiment supprimer cette location ?",
        buttons: {confirm: {label: "<i class='fa fa-trash margin-r-5'></i>Supprimer", className: "btn-warning"}, cancel: {label: "<i class='fa fa-ban margin-r-5'></i>Annuler", className: "btn-danger"}},
        container: document.fullscreenElement ? app : undefined, callback: ok => {if (ok) supprime();}
    });
};
window.supprimer_occurences = function () {
    $.ajax({type: "POST", url: CFG.urls.supprimer_occurences, data: $("#form_parametres_supprimer_occurences").serialize(), dataType: "json"}).done(() => {
        $("#modal_supprimer_occurences, #modal_detail_location").modal("hide");
        toastr.success("Suppression effectuée");
        actualise();
    }).fail(erreur);
};
function ouvreParametres() {
    ferme();
    post(CFG.urls.form_parametres, {}).done(data => {$("#id_div_form_parametres").html(data.form_html); $("#modal_parametres").modal("show");}).fail(erreur);
}
$("#modal_parametres").on("submit", event => {
    event.preventDefault();
    $.ajax({type: "POST", url: CFG.urls.valid_parametres, data: $("#form_planning_locations_parametres").serialize(), dataType: "json"}).done(() => {
        try {sessionStorage.removeItem("planning_locations");} catch (e) { /* stockage indisponible */ }
        location.reload();
    }).fail(erreur);
});

/* ------------------------------ Disponibilités ------------------------------ */
function periodeDispo() {
    const lire = (idDate, idHeure) => {const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec($id(idDate).value), h = /^(\d{2}):(\d{2})/.exec($id(idHeure).value); return m && h ? new Date(+m[3], m[2] - 1, +m[1], +h[1], +h[2]) : null;};
    return [lire("id_dispo_date_debut", "id_dispo_heure_debut"), lire("id_dispo_date_fin", "id_dispo_heure_fin")];
}
let demandeDispo = 0;
function chercheDispo() {
    const [a, b] = periodeDispo(), zoneDispo = $id("lo_dispo_resultats"), numero = ++demandeDispo;
    if (!a || !b || b <= a) {zoneDispo.innerHTML = `<p class="lo-ko">${!a || !b ? "Saisissez les dates et les heures." : "La fin doit être après le début."}</p>`; return;}
    post(CFG.urls.disponibilites, {date_debut: isoHeure(a), date_fin: isoHeure(b)}).done(data => {
        if (numero !== demandeDispo) return;
        zoneDispo.innerHTML = D.produits.map(p => {const r = data.restes[p.id]; return `<button type="button" class="lo-dispo ${r > 0 ? "" : "non"}" data-dispo="${p.id}" ${r > 0 ? 'title="Créer une location"' : "disabled"}><span>${H(p.nom)}</span><b>${p.q > 1 ? Math.max(0, r) + " / " + p.q : r > 0 ? "Libre" : "Occupé"}</b></button>`;}).join("");
    }).fail(erreur);
}
$("#id_dispo_date_debut, #id_dispo_date_fin, #id_dispo_heure_debut, #id_dispo_heure_fin").on("change changeDate", function () {
    // La date de fin suit la date de début
    if (this.id === "id_dispo_date_debut") {const [a, b] = periodeDispo(); if (a && b && jour(b) < jour(a)) $("#id_dispo_date_fin").datepicker("setDate", jour(a));}
    chercheDispo();
});

/* ------------------------------ Navigation et clics ------------------------------ */
function cale() {
    E.calMois = E.date;
    const y = debutAn(E.date)[0].getFullYear();
    if (y < E.calAn || y > E.calAn + 5) E.calAn = y - 2;
}
function va(d, vue) {
    if (vue) E.vue = vue;
    E.date = jour(d);
    // Évite de retomber au 1er janvier ou au 1er du mois en repassant en vue Jour
    if (E.vue === "mois" || E.vue === "annee") {const [a, b] = periode(); if (maintenant() >= a && maintenant() < b) E.date = jour(maintenant());}
    cale();
    charge();
}
function memorise(nom, valeur) {post(CFG.urls.memoriser, {[nom]: valeur});}
function change() {cadreProduits(); dessine();}           // filtres : aucune donnée à recharger

let glisse = null, bloque = false;
document.addEventListener("click", ev => {
    if (bloque) {bloque = false; return;}
    if (ev.target.closest(".modal, .select2-container, .select2-selection__choice__remove, .datepicker, #toast-container") || !document.contains(ev.target)) return;
    const t = ev.target.closest("button, tr[data-l]"), s = t ? t.dataset : {};
    if (!t || !app.contains(t)) {
        const ouverte = !!fiche;
        if (!ev.target.closest(".lo-fiche")) ferme();
        if (!ouverte && !ev.target.closest(".lo-fiche")) clicLibre(ev);
        return;
    }
    if ("ferme" in s) ferme();
    else if (s.vue) {E.vue = s.vue; cale(); charge();}
    else if (s.mode) {E.mode = s.mode; charge();}
    else if (s.nav) {
        const n = +s.nav, d = E.date;
        va(!n ? maintenant() : E.vue === "jour" ? plus(d, n) : E.vue === "semaine" ? plus(d, 7 * n) : E.vue === "mois" ? new Date(d.getFullYear(), d.getMonth() + n, 1) : new Date(d.getFullYear() + n, d.getMonth(), 1));
    }
    else if (s.jour) va(new Date(s.jour + "T00:00"), "jour");
    else if (s.mois) va(new Date(s.mois + "-01T00:00"), "mois");
    else if (s.cjour) va(new Date(s.cjour + "T00:00"));
    else if (s.cmois) va(new Date(s.cmois + "-01T00:00"));
    else if (s.can) va(new Date(+s.can, E.scolaire ? 8 : 0, 1));
    else if (s.cal) {E.calMois = new Date(E.calMois.getFullYear(), E.calMois.getMonth() + +s.cal, 1); cadreDates();}
    else if (s.calmois) {E.calMois = new Date(E.calMois.getFullYear() + +s.calmois, 0, 1); cadreDates();}
    else if (s.calan) {E.calAn += 6 * +s.calan; cadreDates();}
    else if (s.scol) {E.scolaire = s.scol === "1"; memorise("scolaire", E.scolaire); va(E.date);}
    else if (s.acc) accordeon(s.acc);
    else if (s.cat) {const c = +s.cat; if (!E.plies.delete(c)) E.plies.add(c); dessine();}
    else if (s.tout) {E.caches = new Set(s.tout === "1" ? [] : D.produits.map(p => p.id)); change();}
    else if (s.dispo) {const [a, b] = periodeDispo(), r = t.getBoundingClientRect(); creation(+s.dispo, a, b, r.right + 10, r.top - 60);}
    else if (s.modifier) ouvreFormulaire({idlocation: s.modifier});
    else if (s.dupliquer) ouvreFormulaire({dupliquer: s.dupliquer});
    else if (s.supprimer) window.supprimer_location(+s.supprimer);
    else if (s.action) ouvreAction(CFG.urls.form_etat, {action: s.action, idlocation: s.id});
    else if (s.option) {E.aOuvrir = +s.option; E.etats.add("OPTION"); $$("[data-etat=OPTION]").forEach(x => {x.checked = true;}); va(new Date(s.date + "T00:00"), E.vue === "annee" ? "mois" : "");}
    else if (s.ajouter) ajoute(s.ajouter);
    else if (t.id === "lo_relance") listeOptions(t.getBoundingClientRect());
    else if (s.imprimer) {ferme(); const [a, b] = periode(); post(CFG.urls.imprimer, Object.assign({type: s.imprimer, vue: E.vue, date_debut: isoHeure(a), date_fin: isoHeure(b)}, filtres())).done(data => charge_pdf(data)).fail(erreur);}
    else if (s.l) detail(s.l, t.getBoundingClientRect());
    else if (MENUS.some(x => x[0] === t.id)) {const menu = $id(MENUS.find(x => x[0] === t.id)[1]), ouvre = menu.hidden; ferme(); menu.hidden = !ouvre; t.setAttribute("aria-expanded", ouvre);}
    else if (t.id === "lo_excel") {const [a, b] = periode(); post(CFG.urls.excel, Object.assign({date_debut: isoHeure(a), date_fin: isoHeure(b)}, filtres())).done(data => {window.location = data.url;}).fail(erreur);}
    else if (t.id === "lo_plein_ecran") {if (document.fullscreenElement) document.exitFullscreen(); else if (app.requestFullscreen) app.requestFullscreen();}
    else if (t.id === "lo_parametres") ouvreParametres();
});
function ajoute(type) {
    const d = plusMinutes(E.date, 9 * 60);
    if (type === "indisponibilite") ouvreAction(CFG.urls.form_indisponibilite, {date_debut: isoHeure(plusMinutes(E.date, 8 * 60)), date_fin: isoHeure(plusMinutes(E.date, 18 * 60))});
    else ouvreFormulaire({date_debut: isoHeure(d), date_fin: isoHeure(plusMinutes(d, 120)), etat: type});
}
function accordeon(nom) {
    E.panneau = E.panneau === nom ? "" : nom;
    $$("[data-acc]").forEach(x => {const ouvert = x.dataset.acc === E.panneau; x.setAttribute("aria-expanded", ouvert); $id("lo_acc_" + x.dataset.acc).hidden = !ouvert;});
    if (E.panneau === "dispo") chercheDispo();
}
function clicLibre(ev) {          // clic sur un emplacement vide : nouvelle location
    const [a, b] = periode(), piste = ev.target.closest(".lo-piste"), col = ev.target.closest(".lo-ag-col");
    if (piste) {
        const r = piste.getBoundingClientRect(), n = E.vue === "jour" ? H1 - H0 : ecart(a, b), i = Math.max(0, Math.min(n - 1, Math.floor((ev.clientX - r.left) / r.width * n)));
        const d = E.vue === "jour" ? plusMinutes(a, (H0 + i) * 60) : plusMinutes(plus(a, i), 9 * 60);
        creation(+piste.parentNode.dataset.p, d, plusMinutes(d, (E.vue === "jour" ? 1 : 9) * 60), ev.clientX + 8, ev.clientY + 12);
    } else if (col) {
        const heure = H0 + Math.max(0, Math.min(H1 - H0 - 1, Math.floor((ev.clientY - col.getBoundingClientRect().top) / PX_HEURE))), d = plusMinutes(new Date(col.dataset.d + "T00:00"), heure * 60), e = plusMinutes(d, 60);
        if (col.dataset.p) creation(+col.dataset.p, d, e, ev.clientX + 8, ev.clientY + 12);
        else ouvreFormulaire({date_debut: isoHeure(d), date_fin: isoHeure(e)});
    }
}
app.addEventListener("change", ev => {
    const t = ev.target, s = t.dataset;
    if (s.pp) {const id = +s.pp; if (t.checked) E.caches.delete(id); else E.caches.add(id); change();}
    else if (s.pc) {D.produits.filter(p => p.idcat === +s.pc).forEach(p => t.checked ? E.caches.delete(p.id) : E.caches.add(p.id)); change();}
    else if (s.etat) {if (t.checked) E.etats.add(s.etat); else E.etats.delete(s.etat); dessine();}
    else if (t.id === "lo_couleur") {E.couleur = t.value; memorise("couleur", E.couleur); dessine();}
    else if (t.id === "lo_stock") {E.stock = t.checked; memorise("stock", E.stock); dessine();}
});
document.addEventListener("keydown", ev => {
    if (ev.key === "Escape" && !document.querySelector(".modal.show")) {if (glisse) annuleGlisser(); ferme();}
    if (ev.key === "Enter" && ev.target.matches && ev.target.matches("tr[data-l]")) detail(ev.target.dataset.l, ev.target.getBoundingClientRect());
});

/* ------------------------------ Souris : créer, déplacer, changer la durée (présentation par produit) ------------------------------ */
const PAS_MINUTES = 30;
function bord(ev, el) {           // bord saisi : "g" (début), "d" (fin) ou rien
    const r = el.getBoundingClientRect(), marge = r.width > 34 ? 7 : 4;
    if (ev.clientX > r.right - marge && !el.classList.contains("ap")) return "d";
    if (ev.clientX < r.left + marge && !el.classList.contains("av")) return "g";
    return "";
}
zone.addEventListener("mousemove", ev => {
    const el = ev.target.closest(".lo-piste .lo-b");
    if (!el || glisse || el.classList.contains("verrou")) return;
    const c = bord(ev, el);
    el.classList.toggle("redim-d", c === "d");
    el.classList.toggle("redim-g", c === "g");
});
zone.addEventListener("pointerdown", ev => {
    const piste = ev.target.closest(".lo-piste");
    if (!piste || ev.button || ev.pointerType === "touch" || requete) return;
    const r = piste.getBoundingClientRect(), [a, b] = periode(), J1 = E.vue === "jour", n = J1 ? (H1 - H0) * 60 / PAS_MINUTES : ecart(a, b), el = ev.target.closest(".lo-b");
    glisse = {piste, r, a, J1, n, x: ev.clientX, y: ev.clientY, el, l: el && E.locations.find(l => String(l.id) === el.dataset.l), p: +piste.parentNode.dataset.p, i0: Math.floor((ev.clientX - r.left) / r.width * n)};
    if (glisse.l) glisse.bord = bord(ev, el);
});
const instant = (g, i) => g.J1 ? plusMinutes(g.a, H0 * 60 + i * PAS_MINUTES) : plus(g.a, i);
const decale = (g, d, n) => g.J1 ? plusMinutes(d, n * PAS_MINUTES) : plus(d, n);
function annuleGlisser() {
    if (glisse.copie) glisse.copie.remove();
    if (glisse.el) glisse.el.classList.remove("att");
    $$(".lo-ligne.cible").forEach(x => x.classList.remove("cible"));
    glisse = null;
}
document.addEventListener("pointermove", ev => {
    const g = glisse;
    if (!g || (!g.actif && Math.hypot(ev.clientX - g.x, ev.clientY - g.y) < 5)) return;
    if (!g.actif) {
        if (g.l && (g.l.ind || g.l.et === "ANNULEE")) {glisse = null; bloque = true; return;}
        if (g.l && g.l.fact) {glisse = null; bloque = true; toastr.warning("Cette location est déjà facturée : elle ne peut plus être déplacée"); return;}
        ferme();
        g.actif = true;
        if (g.l) {g.copie = g.el.cloneNode(true); g.copie.classList.add("glisse"); g.el.classList.add("att");}
        else {g.copie = document.createElement("div"); g.copie.className = "lo-fant"; g.piste.append(g.copie);}
    }
    if (g.l) {
        const dn = Math.round((ev.clientX - g.x) / g.r.width * g.n), px = dn * g.r.width / g.n, l = g.l;
        g.dn = dn;
        g.cp = g.p;
        g.d = g.bord === "d" ? l.d : decale(g, l.d, dn);
        g.e = l.infini ? INFINI : g.bord === "g" ? l.e : decale(g, l.e, dn);
        if (g.bord) {
            if (!g.copie.parentNode) g.piste.append(g.copie);
            const largeur = g.el.offsetWidth + (g.bord === "d" ? px : -px);
            g.copie.style.width = Math.max(6, largeur) + "px";
            g.copie.style.transform = g.bord === "g" ? `translateX(${Math.min(px, g.el.offsetWidth - 6)}px)` : "";
        } else {
            const cible = document.elementFromPoint(ev.clientX, ev.clientY), ligne = cible && cible.closest(".lo-ligne[data-p]");
            $$(".lo-ligne.cible").forEach(x => x.classList.remove("cible"));
            if (ligne) {g.cp = +ligne.dataset.p; ligne.classList.add("cible"); ligne.querySelector(".lo-piste").append(g.copie); if (g.cp !== g.p) g.copie.style.top = "4px"; else g.copie.style.top = g.el.style.top;}
            else {g.piste.append(g.copie);}
            g.copie.style.transform = `translateX(${px}px)`;
        }
        g.ok = g.e > g.d && (!l.bl || reste(g.cp, g.d, g.e, l) >= l.q);
        g.copie.classList.toggle("non", !g.ok);
        const b = g.copie.querySelector("b");
        if (b) b.textContent = horaires({d: g.d, e: g.e, infini: l.infini});
    } else {
        const i = Math.max(0, Math.min(g.n - 1, Math.floor((ev.clientX - g.r.left) / g.r.width * g.n))), x0 = Math.min(i, g.i0), x1 = Math.max(i, g.i0) + 1;
        g.copie.style.left = x0 / g.n * 100 + "%";
        g.copie.style.width = (x1 - x0) / g.n * 100 + "%";
        // Jour : heures exactes. Semaine et mois : de 9h le premier jour à 18h le dernier
        g.d = g.J1 ? instant(g, x0) : plusMinutes(instant(g, x0), 9 * 60);
        g.e = g.J1 ? instant(g, x1) : plusMinutes(instant(g, x1 - 1), 18 * 60);
        g.copie.classList.toggle("non", reste(g.p, g.d, g.e) < 1);
    }
});
document.addEventListener("pointerup", ev => {
    const g = glisse;
    glisse = null;
    if (!g || !g.actif) {if (bloque) setTimeout(() => {bloque = false;}, 0); return;}
    bloque = true;
    setTimeout(() => {bloque = false;}, 0);
    if (!g.l) {creation(g.p, g.d, g.e, ev.clientX + 8, ev.clientY + 12); return;}
    if (!g.dn && g.cp === g.p) {dessine(); return;}
    if (g.e <= g.d) {dessine(); toastr.error("La date de fin doit être supérieure à la date de début"); return;}
    if (!g.ok) {dessine(); toastr.error(`Déplacement impossible : ${H(P[g.cp].nom)} n'est pas disponible sur cette période`); return;}
    post(CFG.urls.modifier, {idlocation: g.l.id, produit: g.cp, date_debut: isoHeure(g.d), date_fin: g.l.infini ? "" : isoHeure(g.e)}).done(data => {
        const toast = toastr.success(`Location modifiée : ${H(P[g.cp].nom)}, ${F(g.d, FORMAT_FICHE)}, ${horaires({d: g.d, e: g.e, infini: g.l.infini})} <a href="#" class="lien-annuler">Annuler</a>`, "", {timeOut: 12000, extendedTimeOut: 5000});
        toast.find(".lien-annuler").on("click", ev => {
            ev.preventDefault();
            post(CFG.urls.modifier, Object.assign({idlocation: g.l.id}, data.retour)).done(() => {toastr.clear(); toastr.success("Déplacement annulé"); actualise();}).fail(r => {erreur(r); actualise();});
        });
        if (data.avertissement) toastr.warning(H(data.avertissement));
        actualise();
    }).fail(r => {erreur(r); actualise();});
});
document.addEventListener("pointercancel", () => {if (glisse) annuleGlisser();});

/* ------------------------------ Démarrage ------------------------------ */
// Les fenêtres et les messages doivent rester visibles en plein écran
document.addEventListener("fullscreenchange", () => {
    const plein = !!document.fullscreenElement;
    $("#lo_plein_ecran i").toggleClass("fa-expand", !plein).toggleClass("fa-compress", plein);
    $("#toast-container").remove();
    toastr.options.target = plein ? "#lo_app" : "body";
    $.fn.datepicker.defaults.container = plein ? "#lo_app" : "body";
});
$("#modal_detail_location, #modal_parametres, #modal_supprimer_occurences, #modal_action, #modal_pdf").appendTo(app);
selectFamille($("#lo_filtre_famille"), $(app), true);
$("#lo_filtre_famille").on("change", function () {
    const choix = $(this).select2("data")[0];
    E.famille = +$(this).val() || 0;
    E.nomFamille = E.famille && choix ? choix.text : "";
    dessine();
});
// Retour depuis une fiche ou actualisation de la page : on retrouve la période affichée
const navigation = (performance.getEntriesByType("navigation")[0] || {}).type;
if (navigation === "reload" || navigation === "back_forward") {
    try {
        const memoire = JSON.parse(sessionStorage.getItem("planning_locations"));
        if (memoire) {E.vue = memoire.vue; E.mode = memoire.mode; E.date = new Date(memoire.date + "T00:00");}
    } catch (e) { /* stockage indisponible */ }
} else if (innerWidth < 760) {
    E.mode = "liste";
}
// Arrivée depuis le widget de la page d'accueil : #date=2026-12-18, avec &location=12, &produit=3&heure=14 ou &ajouter=1
const lien = new URLSearchParams(location.hash.slice(1)), dateLien = /^(\d{4})-(\d{2})-(\d{2})$/.exec(lien.get("date") || "");
let ajouteLien = false;
if (dateLien) {
    E.vue = "jour";
    E.date = new Date(+dateLien[1], dateLien[2] - 1, +dateLien[3]);
    const produit = P[lien.get("produit")], heure = parseInt(lien.get("heure"));
    if (lien.get("location")) E.aOuvrir = +lien.get("location");
    else if (produit && heure >= 0 && heure < 24) {const d = plusMinutes(E.date, heure * 60); E.aCreer = {p: produit.id, d: d, e: plusMinutes(d, 60)};}
    else ajouteLien = lien.has("ajouter");
    // La fenêtre ne doit pas se rouvrir si la page est actualisée
    history.replaceState(null, "", location.pathname + location.search);
}
cale();
cadreProduits();
charge();
if (ajouteLien) ajoute("CONFIRMEE");
})();
