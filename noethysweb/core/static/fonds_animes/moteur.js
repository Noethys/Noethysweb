/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Moteur des fonds animés de la page de connexion.
 *
 *  Chaque fond est déclaré dans son propre fichier (voir courant.js) :
 *
 *      NoethysFondsAnimes.Enregistrer("code", {
 *          init: function (f) { ... },        // au démarrage et à chaque redimensionnement
 *          dessiner: function (f, t) { ... }, // à chaque image (t = temps en millisecondes)
 *          images_figees: 90                   // facultatif : nombre d'images calculées avant de figer le fond
 *      });                                     // quand les animations sont réduites (90 par défaut)
 *
 *  L'objet f transmis au fond contient :
 *      f.ctx                  contexte 2D du canvas (déjà mis à l'échelle de l'écran)
 *      f.largeur, f.hauteur   dimensions en pixels CSS
 *      f.etat                 objet libre où le fond range ses données
 *      f.pointeur             {x, y, vx, vy, actif, clic} : position et vitesse de la souris ou du doigt,
 *                             actif = le pointeur est sur le fond, clic = un clic vient d'avoir lieu
 *                             (le fond remet clic à false après l'avoir traité)
 *      f.hasard(min, max)     nombre aléatoire
 *      f.choisir(liste)       élément aléatoire d'une liste
 *
 *  Le moteur gère : la taille du canvas, la souris et le tactile (ignorés au-dessus des éléments exclus,
 *  comme la carte de connexion), la réduction des animations (préférence du système ou réglage
 *  d'accessibilité du portail : le fond est alors affiché figé) et les erreurs (un fond en erreur s'arrête
 *  sans bloquer la page).
 */

(function () {
    "use strict";

    var fonds = {};
    var NBRE_MAX_ERREURS = 10;
    var NBRE_IMAGES_FIGEES = 90;

    function Enregistrer(code, definition) {
        fonds[code] = definition;
    }

    function Animations_reduites() {
        var html = document.documentElement, body = document.body;
        if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return true;
        if (html.classList.contains("a11y-no-animations")) return true;
        return !!(body && body.classList.contains("a11y-no-animations"));
    }

    /*
     *  Démarre un fond animé dans un canvas.
     *  options.zone       : élément qui reçoit la souris (par défaut : document)
     *  options.exclure    : sélecteur CSS des éléments au-dessus desquels la souris est ignorée
     *  options.interactif : false pour un fond qui ne réagit pas à la souris (vignettes)
     *  options.largeur_reference : largeur d'écran simulée (en pixels). Le fond est dessiné comme sur un écran
     *                      de cette largeur puis réduit : une vignette garde ainsi les proportions et la vitesse réelles
     *  Renvoie un objet {arreter: function, changer: function (code)}.
     */
    function Demarrer(canvas, code, options) {
        options = options || {};
        var ctx = canvas.getContext("2d");
        var zone = options.zone || document;
        var interactif = options.interactif !== false;
        var definition = fonds[code];
        var id_animation = null, nbre_erreurs = 0, arrete = false, echelle = 1;
        var f = {
            ctx: ctx, largeur: 0, hauteur: 0, etat: {},
            pointeur: {x: -9999, y: -9999, vx: 0, vy: 0, actif: false, clic: false},
            hasard: function (min, max) { return min + Math.random() * (max - min); },
            choisir: function (liste) { return liste[Math.floor(Math.random() * liste.length)]; }
        };

        function Executer(nom, t) {
            if (!definition || !definition[nom]) return;
            try {
                definition[nom](f, t);
                nbre_erreurs = 0;
            } catch (erreur) {
                nbre_erreurs += 1;
                if (window.console) console.error("Fond animé '" + code + "' :", erreur);
                if (nbre_erreurs >= NBRE_MAX_ERREURS) Stopper_boucle();
            }
        }

        function Redimensionner() {
            var rect = canvas.getBoundingClientRect();
            var ratio = Math.min(window.devicePixelRatio || 1, 2);
            if (!rect.width || !rect.height) return;
            echelle = options.largeur_reference ? rect.width / options.largeur_reference : 1;
            f.largeur = rect.width / echelle;
            f.hauteur = rect.height / echelle;
            canvas.width = Math.round(rect.width * ratio);
            canvas.height = Math.round(rect.height * ratio);
            ctx.setTransform(ratio * echelle, 0, 0, ratio * echelle, 0, 0);
            f.etat = {};
            Executer("init");
            if (Animations_reduites()) Dessiner_fige();
        }

        function Boucle(t) {
            id_animation = window.requestAnimationFrame(Boucle);
            if (f.largeur) Executer("dessiner", t);
        }

        function Lancer_boucle() {
            if (arrete || id_animation !== null || nbre_erreurs >= NBRE_MAX_ERREURS) return;
            id_animation = window.requestAnimationFrame(Boucle);
        }

        function Stopper_boucle() {
            if (id_animation !== null) window.cancelAnimationFrame(id_animation);
            id_animation = null;
        }

        function Dessiner_fige() {
            // Animations réduites : quelques images sont calculées d'un coup puis le fond reste figé
            Stopper_boucle();
            var nbre_images = (definition && definition.images_figees) || NBRE_IMAGES_FIGEES;
            for (var i = 0; i < nbre_images; i++) Executer("dessiner", i * 16);
        }

        function Actualiser_mode() {
            if (Animations_reduites()) Dessiner_fige(); else Lancer_boucle();
        }

        // Souris et tactile
        function Position(evt) {
            var rect = canvas.getBoundingClientRect();
            var x = evt.clientX - rect.left, y = evt.clientY - rect.top;
            var dedans = x >= 0 && y >= 0 && x <= rect.width && y <= rect.height;
            x = x / echelle;
            y = y / echelle;
            var exclu = options.exclure && evt.target && evt.target.closest && evt.target.closest(options.exclure);
            if (!dedans || exclu) {
                f.pointeur.actif = false;
                return false;
            }
            if (f.pointeur.actif) {
                f.pointeur.vx = x - f.pointeur.x;
                f.pointeur.vy = y - f.pointeur.y;
            }
            f.pointeur.x = x;
            f.pointeur.y = y;
            f.pointeur.actif = true;
            return true;
        }
        function Sur_mouvement(evt) { Position(evt); }
        function Sur_clic(evt) { if (Position(evt)) f.pointeur.clic = true; }
        function Sur_sortie() { f.pointeur.actif = false; f.pointeur.x = f.pointeur.y = -9999; }
        // Un clic maintenu sur le fond (pour jouer avec l'animation) ne doit pas sélectionner le texte de la page.
        // La sélection reste possible si elle commence dans un élément exclu (carte de connexion...) ou un champ.
        function Sur_debut_selection(evt) {
            var cible = evt.target && evt.target.nodeType === 3 ? evt.target.parentNode : evt.target;
            if (cible && cible.closest && (cible.closest("input, textarea, select, [contenteditable]") || (options.exclure && cible.closest(options.exclure)))) return;
            evt.preventDefault();
        }

        if (interactif) {
            zone.addEventListener("pointermove", Sur_mouvement);
            zone.addEventListener("pointerdown", Sur_clic);
            zone.addEventListener("pointerleave", Sur_sortie);
            zone.addEventListener("selectstart", Sur_debut_selection);
        }

        // Taille du canvas
        var observateur_taille = null;
        if (window.ResizeObserver) {
            observateur_taille = new ResizeObserver(Redimensionner);
            observateur_taille.observe(canvas);
        } else {
            window.addEventListener("resize", Redimensionner);
        }

        // Réduction des animations : préférence du système et réglage d'accessibilité du portail
        var media = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
        if (media && media.addEventListener) media.addEventListener("change", Actualiser_mode);
        var observateur_classes = null;
        if (window.MutationObserver) {
            observateur_classes = new MutationObserver(Actualiser_mode);
            observateur_classes.observe(document.documentElement, {attributes: true, attributeFilter: ["class"]});
            if (document.body) observateur_classes.observe(document.body, {attributes: true, attributeFilter: ["class"]});
        }

        Redimensionner();
        Actualiser_mode();

        return {
            arreter: function () {
                arrete = true;
                Stopper_boucle();
                if (interactif) {
                    zone.removeEventListener("pointermove", Sur_mouvement);
                    zone.removeEventListener("pointerdown", Sur_clic);
                    zone.removeEventListener("pointerleave", Sur_sortie);
                    zone.removeEventListener("selectstart", Sur_debut_selection);
                }
                if (observateur_taille) observateur_taille.disconnect(); else window.removeEventListener("resize", Redimensionner);
                if (observateur_classes) observateur_classes.disconnect();
                if (media && media.removeEventListener) media.removeEventListener("change", Actualiser_mode);
            },
            changer: function (nouveau_code) {
                code = nouveau_code;
                definition = fonds[code];
                nbre_erreurs = 0;
                f.etat = {};
                Executer("init");
                Actualiser_mode();
            }
        };
    }

    window.NoethysFondsAnimes = {
        Enregistrer: Enregistrer,
        Demarrer: Demarrer,
        Animations_reduites: Animations_reduites,
        Liste: function () { return Object.keys(fonds); }
    };
})();
