/*
 * Service worker du portail famille Noethysweb.
 * Ne met jamais en cache les pages HTML (données personnelles des familles) :
 * seuls les fichiers statiques et la page hors connexion sont conservés.
 */
"use strict";

const SCOPE = "{{ url_portail|escapejs }}";
const PREFIXE_CACHE = "noethysweb-portail:" + SCOPE + ":";
// Révision du service worker : à incrémenter pour vider les caches existants sans changer de version
const REVISION_SW = 2;
const CACHE = PREFIXE_CACHE + "{{ version|escapejs }}:" + REVISION_SW;

{% if actif %}
const URL_HORS_LIGNE = "{{ url_hors_ligne|escapejs }}";
const URL_STATIC = "{{ url_static|escapejs }}";
const PREFIXES_EXCLUS = {{ prefixes_exclus|safe }};

self.addEventListener("install", (event) => {
    event.waitUntil(caches.open(CACHE).then((cache) => cache.add(new Request(URL_HORS_LIGNE, {cache: "reload"}))));
    self.skipWaiting();
});

self.addEventListener("activate", (event) => {
    // Supprime uniquement les anciens caches de cette instance (plusieurs instances peuvent partager le même domaine)
    event.waitUntil(
        caches.keys()
            .then((cles) => Promise.all(cles.filter((cle) => cle.startsWith(PREFIXE_CACHE) && cle !== CACHE).map((cle) => caches.delete(cle))))
            .then(() => self.clients.claim())
    );
});

function Est_exclu(chemin) {
    return PREFIXES_EXCLUS.some((prefixe) => chemin === prefixe || chemin.startsWith(prefixe + "/"));
}

// Page à l'origine de la requête (espace professionnels, administration...) : le portail étant à la racine,
// sa portée couvre aussi ces pages, qui ne doivent jamais recevoir de fichiers depuis le cache du portail
function Referent_exclu(requete) {
    try {
        return requete.referrer ? Est_exclu(new URL(requete.referrer).pathname) : false;
    } catch (erreur) {
        return false;
    }
}

function Page_exclue(event) {
    if (!event.clientId) return Promise.resolve(Referent_exclu(event.request));
    return self.clients.get(event.clientId)
        .then((client) => client ? Est_exclu(new URL(client.url).pathname) : Referent_exclu(event.request))
        .catch(() => Referent_exclu(event.request));
}

function Depuis_cache(requete) {
    return caches.match(requete).then((reponse_cache) => reponse_cache || fetch(requete).then((reponse) => {
        if (reponse.ok && reponse.type === "basic") {
            const copie = reponse.clone();
            caches.open(CACHE).then((cache) => cache.put(requete, copie));
        }
        return reponse;
    }));
}

self.addEventListener("fetch", (event) => {
    const requete = event.request;
    if (requete.method !== "GET") return;
    if (requete.cache === "only-if-cached" && requete.mode !== "same-origin") return;

    const url = new URL(requete.url);
    if (url.origin !== self.location.origin) return;
    if (Est_exclu(url.pathname)) return;

    // Pages : toujours le réseau, page hors connexion en secours
    if (requete.mode === "navigate") {
        event.respondWith(fetch(requete).catch(() => caches.match(URL_HORS_LIGNE)));
        return;
    }

    // Fichiers statiques versionnés (?v=<version>) : cache d'abord
    if (url.pathname.startsWith(URL_STATIC)) {
        const parametres = Array.from(url.searchParams.keys());
        if (parametres.some((cle) => cle !== "v")) return;
        // Requête d'une page hors portail : réseau direct (sans passer par le service worker si possible)
        if (Referent_exclu(requete)) return;
        event.respondWith(Page_exclue(event).then((exclue) => exclue ? fetch(requete) : Depuis_cache(requete)));
    }
});

{% else %}
// Application désactivée dans le paramétrage du portail : le service worker supprime ses caches et se désinstalle
self.addEventListener("install", () => self.skipWaiting());

self.addEventListener("activate", (event) => {
    event.waitUntil(
        caches.keys()
            .then((cles) => Promise.all(cles.filter((cle) => cle.startsWith(PREFIXE_CACHE)).map((cle) => caches.delete(cle))))
            .then(() => self.registration.unregister())
    );
});
{% endif %}
