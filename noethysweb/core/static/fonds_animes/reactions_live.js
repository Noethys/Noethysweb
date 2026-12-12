/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Réactions en direct » (ados) : comme pendant un live, des réactions (cœurs, étoiles, flammes,
 *  smileys, éclairs, pouces) montent depuis le bas de l'écran en se balançant ; un compteur les additionne.
 *  Interaction : le pointeur laisse une traînée de petits cœurs ; un clic déclenche une explosion de réactions.
 */

NoethysFondsAnimes.Enregistrer("reactions_live", (function () {
    var TYPES = ["coeur", "coeur", "etoile", "flamme", "smiley", "eclair", "pouce"];
    var NBRE_MAX = 220;

    function Nouvelle(f, x, y, type) {
        return {x: x, y: y, vx: f.hasard(-0.6, 0.6), vy: -f.hasard(1.2, 2.6), taille: f.hasard(12, 22), type: type || f.choisir(TYPES),
                phase: f.hasard(0, 6), angle: f.hasard(-0.3, 0.3), vie: 1, apparition: 0};
    }

    function Dessiner(ctx, r) {
        var s = r.taille * Math.min(1, r.apparition * 1.3) * (r.apparition < 1 ? 1 + Math.sin(r.apparition * Math.PI) * 0.4 : 1);
        ctx.save();
        ctx.translate(r.x, r.y);
        ctx.rotate(r.angle + Math.sin(r.phase) * 0.15);
        ctx.globalAlpha = r.vie;
        ctx.shadowColor = "rgba(0, 0, 0, 0.3)";
        ctx.shadowBlur = 6;
        ctx.beginPath();
        if (r.type === "coeur") {
            ctx.fillStyle = "#FF3D6E";
            ctx.moveTo(0, s * 0.75);
            ctx.bezierCurveTo(-s * 1.2, -s * 0.05, -s * 0.6, -s * 1.0, 0, -s * 0.35);
            ctx.bezierCurveTo(s * 0.6, -s * 1.0, s * 1.2, -s * 0.05, 0, s * 0.75);
            ctx.fill();
        } else if (r.type === "etoile") {
            ctx.fillStyle = "#FFD23F";
            for (var i = 0; i < 10; i++) {
                var a = -Math.PI / 2 + i * Math.PI / 5, rr = i % 2 ? s * 0.42 : s;
                ctx.lineTo(Math.cos(a) * rr, Math.sin(a) * rr);
            }
            ctx.closePath();
            ctx.fill();
        } else if (r.type === "flamme") {
            ctx.fillStyle = "#FF7A1A";
            ctx.moveTo(0, -s);
            ctx.bezierCurveTo(s * 0.9, -s * 0.2, s * 0.8, s * 0.8, 0, s * 0.8);
            ctx.bezierCurveTo(-s * 0.8, s * 0.8, -s * 0.8, -s * 0.1, -s * 0.2, -s * 0.4);
            ctx.quadraticCurveTo(-s * 0.1, -s * 0.05, 0, -s);
            ctx.fill();
            ctx.fillStyle = "#FFD23F";
            ctx.beginPath();
            ctx.ellipse(0, s * 0.35, s * 0.32, s * 0.42, 0, 0, Math.PI * 2);
            ctx.fill();
        } else if (r.type === "smiley") {
            ctx.fillStyle = "#FFD23F";
            ctx.arc(0, 0, s * 0.85, 0, Math.PI * 2);
            ctx.fill();
            ctx.shadowBlur = 0;
            ctx.fillStyle = "#3A2A10";
            ctx.beginPath();
            ctx.ellipse(-s * 0.3, -s * 0.2, s * 0.1, s * 0.16, 0, 0, Math.PI * 2);
            ctx.moveTo(s * 0.4, -s * 0.2);
            ctx.ellipse(s * 0.3, -s * 0.2, s * 0.1, s * 0.16, 0, 0, Math.PI * 2);
            ctx.fill();
            ctx.strokeStyle = "#3A2A10";
            ctx.lineWidth = s * 0.1;
            ctx.lineCap = "round";
            ctx.beginPath();
            ctx.arc(0, s * 0.05, s * 0.45, 0.3, Math.PI - 0.3);
            ctx.stroke();
        } else if (r.type === "eclair") {
            ctx.fillStyle = "#B388FF";
            [[0.15, -1], [-0.45, 0.1], [0, 0.1], [-0.2, 1], [0.5, -0.15], [0.05, -0.15], [0.35, -1]].forEach(function (pt) { ctx.lineTo(pt[0] * s, pt[1] * s); });
            ctx.closePath();
            ctx.fill();
        } else {
            // Pouce levé dans une bulle bleue
            ctx.fillStyle = "#2E86FF";
            ctx.arc(0, 0, s * 0.9, 0, Math.PI * 2);
            ctx.fill();
            ctx.shadowBlur = 0;
            ctx.fillStyle = "#FFFFFF";
            ctx.beginPath();
            ctx.rect(-s * 0.5, -s * 0.05, s * 0.22, s * 0.55);
            ctx.moveTo(-s * 0.2, s * 0.5);
            ctx.lineTo(-s * 0.2, -s * 0.05);
            ctx.lineTo(0, -s * 0.55);
            ctx.quadraticCurveTo(s * 0.2, -s * 0.6, s * 0.12, -s * 0.15);
            ctx.lineTo(s * 0.45, -s * 0.15);
            ctx.quadraticCurveTo(s * 0.6, -s * 0.1, s * 0.5, s * 0.1);
            ctx.lineTo(s * 0.4, s * 0.45);
            ctx.quadraticCurveTo(s * 0.35, s * 0.5, s * 0.25, s * 0.5);
            ctx.closePath();
            ctx.fill();
        }
        ctx.restore();
    }

    function Format(n) {
        return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
    }

    return {
        init: function (f) {
            var e = f.etat;
            e.reactions = [];
            e.compteur = 12000 + Math.round(f.hasard(0, 3000));
            e.dernier = {x: -999, y: -999};
            e.sources = [f.largeur * 0.92, f.largeur * 0.08];
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat;
            var W = f.largeur, H = f.hauteur;

            var fond = ctx.createLinearGradient(0, 0, W, H);
            fond.addColorStop(0, "#12002A");
            fond.addColorStop(0.6, "#3B0A57");
            fond.addColorStop(1, "#6A1050");
            ctx.fillStyle = fond;
            ctx.fillRect(0, 0, W, H);
            // Halos colorés qui dérivent
            [["255, 61, 110", 0.25, 0.3], ["46, 134, 255", 0.75, 0.6], ["255, 210, 63", 0.5, 0.85]].forEach(function (h, i) {
                var hx = W * (h[1] + Math.sin(t / 5000 + i * 2) * 0.1), hy = H * (h[2] + Math.cos(t / 6000 + i) * 0.08);
                var g = ctx.createRadialGradient(hx, hy, 0, hx, hy, Math.max(W, H) * 0.35);
                g.addColorStop(0, "rgba(" + h[0] + ", 0.22)");
                g.addColorStop(1, "rgba(" + h[0] + ", 0)");
                ctx.fillStyle = g;
                ctx.fillRect(0, 0, W, H);
            });

            // Flux continu depuis les deux coins du bas
            if (Math.random() < 0.18) {
                var sx = f.choisir(e.sources);
                e.reactions.push(Nouvelle(f, sx + f.hasard(-20, 20), H - 40));
            }
            // Traînée de petits cœurs derrière le pointeur
            if (p.actif) {
                var dx = p.x - e.dernier.x, dy = p.y - e.dernier.y;
                if (dx * dx + dy * dy > 28 * 28) {
                    var c = Nouvelle(f, p.x, p.y, "coeur");
                    c.taille = f.hasard(7, 11);
                    c.vy = -f.hasard(0.5, 1.2);
                    e.reactions.push(c);
                    e.dernier = {x: p.x, y: p.y};
                }
            }
            if (p.clic) {
                p.clic = false;
                for (var k = 0; k < 24; k++) {
                    var r = Nouvelle(f, p.x, p.y);
                    var a = f.hasard(0, Math.PI * 2), v = f.hasard(2, 7);
                    r.vx = Math.cos(a) * v;
                    r.vy = Math.sin(a) * v - 2;
                    e.reactions.push(r);
                }
            }
            if (e.reactions.length > NBRE_MAX) e.reactions.splice(0, e.reactions.length - NBRE_MAX);

            e.reactions = e.reactions.filter(function (r) {
                r.apparition = Math.min(1, r.apparition + 0.06);
                r.phase += 0.05;
                r.vx = r.vx * 0.97 + Math.sin(r.phase) * 0.06;
                r.vy = r.vy * 0.98 - 0.02;
                r.x += r.vx;
                r.y += r.vy;
                if (r.y < H * 0.25) r.vie -= 0.015;
                if (r.vie <= 0 || r.y < -30) {
                    e.compteur += 1;
                    return false;
                }
                Dessiner(ctx, r);
                return true;
            });

            // Compteur façon live
            var s = Math.min(1.2, Math.max(0.85, H / 800));
            ctx.save();
            ctx.translate(W - 24, H * 0.06 + 160 * s);
            ctx.font = "bold " + Math.round(16 * s) + "px sans-serif";
            var texte = Format(e.compteur);
            var largeur = ctx.measureText(texte).width + 54 * s;
            ctx.fillStyle = "rgba(0, 0, 0, 0.35)";
            ctx.beginPath();
            if (ctx.roundRect) ctx.roundRect(-largeur, -18 * s, largeur, 36 * s, 18 * s); else ctx.rect(-largeur, -18 * s, largeur, 36 * s);
            ctx.fill();
            Dessiner(ctx, {x: -largeur + 20 * s, y: 0, taille: 9 * s, type: "coeur", phase: 0, angle: 0, vie: 1, apparition: 1});
            ctx.fillStyle = "#FFFFFF";
            ctx.textAlign = "right";
            ctx.textBaseline = "middle";
            ctx.fillText(texte, -14 * s, 1);
            ctx.restore();
            // Pastille « EN DIRECT »
            ctx.save();
            ctx.translate(24, H * 0.06 + 160 * s);
            ctx.fillStyle = "#FF3D6E";
            ctx.fillRect(0, -13 * s, 96 * s, 26 * s);
            ctx.fillStyle = "#FFFFFF";
            ctx.globalAlpha = 0.5 + 0.5 * Math.abs(Math.sin(t / 500));
            ctx.beginPath();
            ctx.arc(13 * s, 0, 4.5 * s, 0, Math.PI * 2);
            ctx.fill();
            ctx.globalAlpha = 1;
            ctx.font = "bold " + Math.round(12 * s) + "px sans-serif";
            ctx.textAlign = "left";
            ctx.textBaseline = "middle";
            ctx.fillText("EN DIRECT", 24 * s, 1);
            ctx.restore();
            p.vx *= 0.6;
            p.vy *= 0.6;
        }
    };
})());
