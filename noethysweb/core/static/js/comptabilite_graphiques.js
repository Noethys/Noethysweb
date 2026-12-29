/*  Copyright (c) 2019-2026 Ivan LUCAS.
    Noethysweb, application de gestion multi-activités.
    Distribué sous licence GNU GPL.
    Graphiques de la trésorerie : page Suivi de la trésorerie et tableau de bord (données : suivi_tresorerie.View.Get_resultats) */

function Style_graphique_compta() {
    const style = getComputedStyle(document.querySelector(".cpt-app"));
    const couleur = nom => style.getPropertyValue(nom).trim();
    const formater = valeur => valeur.toLocaleString("fr-FR", {minimumFractionDigits: 2, maximumFractionDigits: 2}) + " €";
    return {
        couleur: couleur,
        get_options: annotations => ({
            responsive: true, maintainAspectRatio: false,
            interaction: {mode: "index", intersect: false},
            scales: {
                x: {grid: {display: false}, ticks: {color: couleur("--co-discret")}},
                y: {beginAtZero: true, grid: {color: couleur("--co-bordure")}, ticks: {color: couleur("--co-discret"), maxTicksLimit: 6, callback: valeur => valeur.toLocaleString("fr-FR") + " €"}},
            },
            plugins: {
                legend: {display: false},
                tooltip: {callbacks: {label: contexte => contexte.dataset.label + " : " + formater(contexte.parsed.y)}, filter: element => element.parsed.y !== null},
                annotation: {annotations: annotations},
            },
        }),
    };
}

// Soldes en fin de mois : la courbe prévisionnelle part du solde du jour
function Graphique_soldes(id, donnees) {
    const style = Style_graphique_compta(), couleur = style.couleur("--cpt-entrees"), nbre = donnees.soldes.length;
    const courbes = [{label: "Solde", data: donnees.soldes, borderColor: couleur, backgroundColor: couleur, borderWidth: 2, pointRadius: 4}];
    if (donnees.previsions.length) {
        courbes.push({label: "Solde prévu", data: [...Array(nbre - 1).fill(null), donnees.soldes[nbre - 1], ...donnees.previsions], borderColor: couleur, backgroundColor: couleur,
            borderWidth: 2, borderDash: [5, 4], pointRadius: contexte => contexte.dataIndex < nbre ? 0 : 4, pointStyle: "rectRot"});
    }
    const annotations = donnees.seuil === null ? {} : {seuil: {type: "line", yMin: donnees.seuil, yMax: donnees.seuil, borderColor: style.couleur("--cpt-negatif"), borderWidth: 1.5, borderDash: [4, 4]}};
    return new Chart(document.getElementById(id), {type: "line", data: {labels: [...donnees.mois, ...donnees.mois_futurs], datasets: courbes}, options: style.get_options(annotations)});
}

// Entrées et sorties par mois
function Graphique_mouvements(id, donnees) {
    const style = Style_graphique_compta();
    return new Chart(document.getElementById(id), {type: "bar", data: {labels: donnees.mois, datasets: [
        {label: "Entrées", data: donnees.entrees, backgroundColor: style.couleur("--cpt-entrees"), borderRadius: 4, maxBarThickness: 20},
        {label: "Sorties", data: donnees.sorties, backgroundColor: style.couleur("--cpt-sorties"), borderRadius: 4, maxBarThickness: 20},
    ]}, options: style.get_options({})});
}
