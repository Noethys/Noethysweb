/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Paillettes dorées » (Noël) : une pluie de paillettes dorées qui papillonnent sur un velours rouge.
 *  Le pointeur les fait tourbillonner autour de lui ; un clic fait éclater une gerbe de confettis rouge et or.
 */

NoethysFondsAnimes.Enregistrer("paillettes_dorees", (function () {
    var OR = ["#FAC775", "#EF9F27", "#F6E3A1", "#D4A84B"];
    var CONFETTIS = OR.concat(["#E24B4A", "#A32D2D", "#F09595", "#FFFFFF"]);

    function Nouvelle_paillette(f, partout) {
        return {
            x: f.hasard(0, f.largeur),
            y: partout ? f.hasard(0, f.hauteur) : -6,
            taille: f.hasard(2, 5.5),
            v: f.hasard(0.3, 1),
            phase: f.hasard(0, 6),
            couleur: f.choisir(OR),
            vx: 0, vy: 0,
            rotation: f.hasard(0, 6)
        };
    }

    return {
        init: function (f) {
            // Nombre de paillettes proportionnel à la surface de l'écran
            var nbre = Math.round(Math.min(650, Math.max(120, f.largeur * f.hauteur / 980)));
            f.etat.paillettes = [];
            f.etat.confettis = [];
            for (var i = 0; i < nbre; i++) f.etat.paillettes.push(Nouvelle_paillette(f, true));
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur;

            // Velours rouge
            var cx = f.largeur / 2, cy = f.hauteur / 2;
            var degrade = ctx.createRadialGradient(cx, cy, 20, cx, cy, Math.max(f.largeur, f.hauteur) * 0.8);
            degrade.addColorStop(0, "#9B1C1F");
            degrade.addColorStop(1, "#3D0709");
            ctx.fillStyle = degrade;
            ctx.fillRect(0, 0, f.largeur, f.hauteur);

            // Paillettes
            f.etat.paillettes.forEach(function (q) {
                if (p.actif) {
                    var dx = p.x - q.x, dy = p.y - q.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < 150 && d > 5) {
                        var force = (1 - d / 150) * 0.25;
                        q.vx += -dy / d * force + dx / d * force * 0.15;
                        q.vy += dx / d * force + dy / d * force * 0.15;
                    }
                }
                q.vx *= 0.96;
                q.vy *= 0.96;
                q.x += q.vx + Math.sin(t / 1500 + q.phase) * 0.4;
                q.y += q.v + q.vy;
                q.rotation += 0.03;
                if (q.y > f.hauteur + 6) { q.y = -6; q.x = f.hasard(0, f.largeur); }
                if (q.x < -6) q.x = f.largeur + 6;
                if (q.x > f.largeur + 6) q.x = -6;

                // La paillette se retourne : elle s'affine puis brille
                var reflet = Math.abs(Math.cos(t / 300 + q.phase));
                ctx.save();
                ctx.translate(q.x, q.y);
                ctx.rotate(q.rotation);
                ctx.globalAlpha = 0.5 + 0.5 * reflet;
                ctx.fillStyle = reflet > 0.85 ? "#FFF6D8" : q.couleur;
                ctx.fillRect(-q.taille / 2, -q.taille * reflet / 2, q.taille, q.taille * reflet + 0.5);
                ctx.restore();
            });
            ctx.globalAlpha = 1;

            // Clic : gerbe de confettis
            if (p.clic) {
                p.clic = false;
                for (var i = 0; i < 70; i++) {
                    var angle = f.hasard(0, Math.PI * 2), vitesse = f.hasard(0.8, 4);
                    f.etat.confettis.push({x: p.x, y: p.y, vx: Math.cos(angle) * vitesse, vy: Math.sin(angle) * vitesse,
                                           vie: 1, couleur: f.choisir(CONFETTIS), r: f.hasard(1, 3)});
                }
            }
            f.etat.confettis = f.etat.confettis.filter(function (c) {
                c.x += c.vx;
                c.y += c.vy;
                c.vx *= 0.97;
                c.vy = c.vy * 0.97 + 0.04;
                c.vie -= 0.01;
                if (c.vie <= 0) return false;
                ctx.globalAlpha = c.vie;
                ctx.fillStyle = c.couleur;
                ctx.beginPath();
                ctx.arc(c.x, c.y, c.r, 0, Math.PI * 2);
                ctx.fill();
                return true;
            });
            ctx.globalAlpha = 1;
        }
    };
})());
