/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Connexions » (ados) : un réseau de points lumineux reliés entre eux, façon réseau social ;
 *  des messages circulent le long des liens sous forme de petites impulsions colorées.
 *  Interaction : le pointeur se connecte aux points voisins et les attire doucement ; un clic ajoute
 *  de nouveaux points et envoie une salve de messages depuis cet endroit.
 */

NoethysFondsAnimes.Enregistrer("connexions", (function () {
    var COULEURS = ["#00E5FF", "#FF2E88", "#B388FF", "#FFE45C", "#7CFF6B"];
    var DISTANCE_LIEN = 150;
    var NBRE_MAX = 160;

    function Nouveau_point(f, x, y) {
        var gros = Math.random() < 0.15;
        return {x: x !== undefined ? x : f.hasard(0, f.largeur), y: y !== undefined ? y : f.hasard(0, f.hauteur),
                vx: f.hasard(-0.35, 0.35), vy: f.hasard(-0.35, 0.35), r: gros ? f.hasard(5, 8) : f.hasard(1.5, 3),
                gros: gros, couleur: f.choisir(COULEURS), phase: f.hasard(0, 6), eclat: 0};
    }

    return {
        init: function (f) {
            var e = f.etat;
            var nbre = Math.round(Math.min(110, Math.max(40, f.largeur * f.hauteur / 11000)));
            e.nbre_base = nbre;
            e.points = [];
            for (var i = 0; i < nbre; i++) e.points.push(Nouveau_point(f));
            e.messages = [];
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat;
            var W = f.largeur, H = f.hauteur, pts = e.points;

            var fond = ctx.createRadialGradient(W * 0.5, H * 0.4, 0, W * 0.5, H * 0.4, Math.max(W, H) * 0.8);
            fond.addColorStop(0, "#14204A");
            fond.addColorStop(1, "#060A1E");
            ctx.fillStyle = fond;
            ctx.fillRect(0, 0, W, H);

            if (p.clic) {
                p.clic = false;
                for (var k = 0; k < 6; k++) {
                    var np = Nouveau_point(f, p.x + f.hasard(-40, 40), p.y + f.hasard(-40, 40));
                    np.eclat = 1;
                    pts.push(np);
                }
                if (pts.length > NBRE_MAX) pts.splice(e.nbre_base, pts.length - NBRE_MAX);
                // Salve de messages vers les points proches
                pts.forEach(function (q) {
                    var dx = q.x - p.x, dy = q.y - p.y;
                    if (dx * dx + dy * dy < 250 * 250) e.messages.push({de: {x: p.x, y: p.y}, vers: q, avance: 0, vitesse: f.hasard(0.02, 0.04), couleur: f.choisir(COULEURS)});
                });
            }

            // Déplacement
            pts.forEach(function (q) {
                if (p.actif) {
                    var dx = p.x - q.x, dy = p.y - q.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < 200 && d > 30) { q.vx += dx / d * 0.015; q.vy += dy / d * 0.015; }
                }
                var v = Math.sqrt(q.vx * q.vx + q.vy * q.vy);
                if (v > 0.8) { q.vx *= 0.97; q.vy *= 0.97; }
                q.x += q.vx;
                q.y += q.vy;
                if (q.x < 0 || q.x > W) q.vx *= -1;
                if (q.y < 0 || q.y > H) q.vy *= -1;
                q.eclat *= 0.96;
            });

            // Liens entre points proches (et avec le pointeur)
            ctx.lineWidth = 1;
            for (var i = 0; i < pts.length; i++) {
                for (var j = i + 1; j < pts.length; j++) {
                    var a = pts[i], b = pts[j];
                    var dx2 = a.x - b.x, dy2 = a.y - b.y, d2 = dx2 * dx2 + dy2 * dy2;
                    if (d2 < DISTANCE_LIEN * DISTANCE_LIEN) {
                        var force = 1 - Math.sqrt(d2) / DISTANCE_LIEN;
                        ctx.strokeStyle = "rgba(130, 170, 255, " + force * 0.35 + ")";
                        ctx.beginPath();
                        ctx.moveTo(a.x, a.y);
                        ctx.lineTo(b.x, b.y);
                        ctx.stroke();
                        // Un message part de temps en temps sur ce lien
                        if (Math.random() < 0.0006) e.messages.push({de: a, vers: b, avance: 0, vitesse: f.hasard(0.01, 0.025), couleur: a.couleur});
                    }
                }
            }
            if (p.actif) {
                pts.forEach(function (q) {
                    var dx = q.x - p.x, dy = q.y - p.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < DISTANCE_LIEN * 1.3) {
                        ctx.strokeStyle = "rgba(0, 229, 255, " + (1 - d / (DISTANCE_LIEN * 1.3)) * 0.7 + ")";
                        ctx.beginPath();
                        ctx.moveTo(p.x, p.y);
                        ctx.lineTo(q.x, q.y);
                        ctx.stroke();
                    }
                });
            }

            // Messages : impulsions qui glissent le long des liens
            ctx.globalCompositeOperation = "lighter";
            e.messages = e.messages.filter(function (m) {
                m.avance += m.vitesse;
                if (m.avance >= 1) { if (m.vers.eclat !== undefined) m.vers.eclat = 1; return false; }
                var x = m.de.x + (m.vers.x - m.de.x) * m.avance, y = m.de.y + (m.vers.y - m.de.y) * m.avance;
                var g = ctx.createRadialGradient(x, y, 0, x, y, 8);
                g.addColorStop(0, m.couleur);
                g.addColorStop(1, "rgba(0, 0, 0, 0)");
                ctx.fillStyle = g;
                ctx.fillRect(x - 8, y - 8, 16, 16);
                return true;
            });
            if (e.messages.length > 200) e.messages.splice(0, e.messages.length - 200);

            // Points (les gros ont un anneau, comme des profils)
            pts.forEach(function (q) {
                var pulse = 1 + 0.15 * Math.sin(t / 600 + q.phase) + q.eclat * 0.8;
                if (q.gros) {
                    ctx.strokeStyle = q.couleur;
                    ctx.lineWidth = 2;
                    ctx.globalAlpha = 0.8;
                    ctx.beginPath();
                    ctx.arc(q.x, q.y, q.r * pulse + 4, 0, Math.PI * 2);
                    ctx.stroke();
                }
                ctx.globalAlpha = 0.9;
                ctx.fillStyle = q.couleur;
                ctx.beginPath();
                ctx.arc(q.x, q.y, q.r * pulse, 0, Math.PI * 2);
                ctx.fill();
            });
            ctx.globalAlpha = 1;
            ctx.globalCompositeOperation = "source-over";
            p.vx *= 0.6;
            p.vy *= 0.6;
        }
    };
})());
