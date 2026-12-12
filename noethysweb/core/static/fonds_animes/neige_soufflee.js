/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Neige soufflée » (hiver) : la neige tombe sur un ciel nocturne et s'accumule en bas en une fine couche
 *  givrée qui fond doucement.
 *  Interaction : les flocons s'écartent du pointeur et un geste rapide crée une bourrasque ; un clic lance une
 *  boule de neige qui éclate en poudreuse.
 */

NoethysFondsAnimes.Enregistrer("neige_soufflee", (function () {
    var PAS_SOL = 4;
    var HAUTEUR_MAX_SOL = 40;
    var HAUTEUR_INITIALE_SOL = 6;   // fine couche déjà posée à l'affichage
    var DEPOT_FLOCON = 3;           // hauteur ajoutée par un flocon qui se pose
    var FONTE = 0.9996;             // la couche fond lentement (équilibre vers une dizaine de pixels)

    function Nouveau_flocon(f, partout) {
        return {
            x: f.hasard(0, f.largeur),
            y: partout ? f.hasard(0, f.hauteur) : f.hasard(-20, -4),
            r: f.hasard(0.8, 3.2),
            v: f.hasard(0.3, 1.1),
            phase: f.hasard(0, 6),
            vx: 0, vy: 0
        };
    }

    return {
        init: function (f) {
            var nbre = Math.round(Math.min(450, Math.max(120, f.largeur * f.hauteur / 2400)));
            f.etat.flocons = [];
            f.etat.poudreuse = [];
            f.etat.boules = [];
            f.etat.sol = new Float32Array(Math.ceil(f.largeur / PAS_SOL) + 2);
            for (var n = 0; n < f.etat.sol.length; n++) {
                f.etat.sol[n] = HAUTEUR_INITIALE_SOL + Math.sin(n * 0.09) * 2 + Math.sin(n * 0.023 + 1) * 2;
            }
            for (var i = 0; i < nbre; i++) f.etat.flocons.push(Nouveau_flocon(f, true));
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat, sol = e.sol;

            var ciel = ctx.createLinearGradient(0, 0, 0, f.hauteur);
            ciel.addColorStop(0, "#0b1a3c");
            ciel.addColorStop(1, "#1d4f7c");
            ctx.fillStyle = ciel;
            ctx.fillRect(0, 0, f.largeur, f.hauteur);

            // Clic : une boule de neige part du bas de l'écran vers le point visé
            if (p.clic) {
                p.clic = false;
                var depart_x = p.x < f.largeur / 2 ? f.largeur * 0.15 : f.largeur * 0.85;
                e.boules.push({x: depart_x, y: f.hauteur + 10, cx: p.x, cy: p.y, depart_x: depart_x, depart_y: f.hauteur + 10, avancement: 0});
            }

            // Flocons
            ctx.fillStyle = "#ffffff";
            ctx.globalAlpha = 0.85;
            e.flocons.forEach(function (fl) {
                if (p.actif) {
                    var dx = fl.x - p.x, dy = fl.y - p.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < 90 && d > 0) {
                        var k = 1 - d / 90;
                        fl.vx += dx / d * k * 0.8 + p.vx * 0.05 * k;
                        fl.vy += dy / d * k * 0.8 + p.vy * 0.05 * k;
                    }
                }
                fl.vx *= 0.95;
                fl.vy *= 0.95;
                fl.x += fl.vx + Math.sin(t / 1600 + fl.phase) * 0.4;
                fl.y += fl.v + fl.vy;
                if (fl.x < 0) fl.x += f.largeur;
                if (fl.x > f.largeur) fl.x -= f.largeur;
                if (fl.y < -30) fl.y = -5;
                // Le flocon se pose : la couche de neige monte à cet endroit
                var i = Math.max(0, Math.min(sol.length - 1, Math.round(fl.x / PAS_SOL)));
                if (fl.y > f.hauteur - sol[i]) {
                    sol[i] = Math.min(HAUTEUR_MAX_SOL, sol[i] + DEPOT_FLOCON);
                    var nouveau = Nouveau_flocon(f, false);
                    fl.x = nouveau.x; fl.y = nouveau.y; fl.vx = 0; fl.vy = 0;
                }
                ctx.beginPath();
                ctx.arc(fl.x, fl.y, fl.r, 0, Math.PI * 2);
                ctx.fill();
            });
            ctx.globalAlpha = 1;
            p.vx *= 0.6;
            p.vy *= 0.6;

            // Boules de neige : trajectoire en cloche, puis éclatement en poudreuse
            e.boules = e.boules.filter(function (b) {
                b.avancement = Math.min(1, b.avancement + 0.035);
                var a = b.avancement;
                b.x = b.depart_x + (b.cx - b.depart_x) * a;
                b.y = b.depart_y + (b.cy - b.depart_y) * a - Math.sin(a * Math.PI) * 80;
                if (a >= 1) {
                    for (var k = 0; k < 45; k++) {
                        var angle = f.hasard(0, Math.PI * 2), vitesse = f.hasard(0.5, 4.5);
                        e.poudreuse.push({x: b.cx, y: b.cy, vx: Math.cos(angle) * vitesse, vy: Math.sin(angle) * vitesse, r: f.hasard(1, 2.8), vie: 1});
                    }
                    return false;
                }
                var degrade = ctx.createRadialGradient(b.x - 3, b.y - 3, 1, b.x, b.y, 9);
                degrade.addColorStop(0, "#ffffff");
                degrade.addColorStop(1, "#cfe0f2");
                ctx.fillStyle = degrade;
                ctx.beginPath();
                ctx.arc(b.x, b.y, 9, 0, Math.PI * 2);
                ctx.fill();
                return true;
            });

            // Poudreuse
            ctx.fillStyle = "#ffffff";
            e.poudreuse = e.poudreuse.filter(function (q) {
                q.vx *= 0.94;
                q.vy = q.vy * 0.94 + 0.05;
                q.x += q.vx;
                q.y += q.vy;
                q.vie -= 0.012;
                if (q.vie <= 0) return false;
                ctx.globalAlpha = q.vie;
                ctx.beginPath();
                ctx.arc(q.x, q.y, q.r, 0, Math.PI * 2);
                ctx.fill();
                return true;
            });
            ctx.globalAlpha = 1;

            // Couche de neige givrée (semi-transparente pour laisser lisible le pied de page) qui fond doucement
            for (var j = 1; j < sol.length - 1; j++) sol[j] = sol[j] * FONTE + (sol[j - 1] + sol[j + 1] - 2 * sol[j]) * 0.05;
            ctx.fillStyle = "rgba(225, 236, 248, 0.35)";
            ctx.beginPath();
            ctx.moveTo(0, f.hauteur);
            for (var n = 0; n < sol.length; n++) ctx.lineTo(n * PAS_SOL, f.hauteur - sol[n]);
            ctx.lineTo(f.largeur, f.hauteur);
            ctx.closePath();
            ctx.fill();
        }
    };
})());
