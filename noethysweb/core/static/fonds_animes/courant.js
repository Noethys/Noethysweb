/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Courant animé » : des bulles montent sur un dégradé bleu-vert.
 *  Elles sont entraînées vers le pointeur et tourbillonnent autour ; un clic en souffle de nouvelles.
 *
 *  Modèle pour créer un nouveau fond : copier ce fichier, changer le code ci-dessous,
 *  puis déclarer le fond dans core/utils/utils_page_connexion.py (liste FONDS_ANIMES).
 */

NoethysFondsAnimes.Enregistrer("courant", (function () {
    var COULEURS = ["#85B7EB", "#9FE1CB", "#AFA9EC", "#FFFFFF"];
    var NBRE_MAX_BULLES = 220;

    function Nouvelle_bulle(f, partout) {
        return {
            x: f.hasard(0, f.largeur),
            y: partout ? f.hasard(0, f.hauteur) : f.hauteur + 40,
            r: f.hasard(6, 40),
            v: f.hasard(0.2, 0.8),
            couleur: f.choisir(COULEURS),
            vx: 0, vy: 0,
            phase: f.hasard(0, 6)
        };
    }

    return {
        init: function (f) {
            // Nombre de bulles proportionnel à la surface de l'écran
            var nbre = Math.round(Math.min(110, Math.max(25, f.largeur * f.hauteur / 7800)));
            f.etat.nbre_base = nbre;
            f.etat.bulles = [];
            for (var i = 0; i < nbre; i++) f.etat.bulles.push(Nouvelle_bulle(f, true));
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, bulles = f.etat.bulles;

            var degrade = ctx.createLinearGradient(0, 0, f.largeur, f.hauteur);
            degrade.addColorStop(0, "#185FA5");
            degrade.addColorStop(1, "#1D9E75");
            ctx.fillStyle = degrade;
            ctx.fillRect(0, 0, f.largeur, f.hauteur);

            // Clic : une gerbe de bulles part du pointeur
            if (p.clic) {
                p.clic = false;
                for (var k = 0; k < 14; k++) {
                    var angle = f.hasard(0, Math.PI * 2), vitesse = f.hasard(1, 4);
                    bulles.push({x: p.x, y: p.y, r: f.hasard(4, 18), v: f.hasard(0.3, 0.8), couleur: f.choisir(COULEURS),
                                 vx: Math.cos(angle) * vitesse, vy: Math.sin(angle) * vitesse, phase: f.hasard(0, 6), temporaire: true});
                }
                if (bulles.length > NBRE_MAX_BULLES) bulles.splice(f.etat.nbre_base, bulles.length - NBRE_MAX_BULLES);
            }

            for (var i = bulles.length - 1; i >= 0; i--) {
                var b = bulles[i];
                // Attraction et tourbillon autour du pointeur
                if (p.actif) {
                    var dx = p.x - b.x, dy = p.y - b.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < 260 && d > 8) {
                        var force = (1 - d / 260) * 0.08;
                        b.vx += dx / d * force - dy / d * force * 1.2;
                        b.vy += dy / d * force + dx / d * force * 1.2;
                    }
                }
                b.vx *= 0.97;
                b.vy *= 0.97;
                b.x += b.vx + Math.sin(t / 2000 + b.phase) * 0.2;
                b.y += b.vy - b.v;

                if (b.y < -b.r - 10) {
                    if (b.temporaire) { bulles.splice(i, 1); continue; }
                    bulles[i] = Nouvelle_bulle(f, false);
                    continue;
                }
                ctx.globalAlpha = 0.25;
                ctx.fillStyle = b.couleur;
                ctx.beginPath();
                ctx.arc(b.x, b.y, b.r, 0, Math.PI * 2);
                ctx.fill();
            }
            ctx.globalAlpha = 1;
        }
    };
})());
