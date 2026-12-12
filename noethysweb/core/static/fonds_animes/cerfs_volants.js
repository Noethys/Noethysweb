/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Cerfs-volants » (automne, fond clair) : des cerfs-volants colorés dansent dans le vent d'un ciel
 *  d'après-midi, leur queue à nœuds ondulant derrière eux, parmi quelques nuages et feuilles emportées.
 *  Interaction : le pointeur souffle sur les cerfs-volants et les feuilles ; un clic fait décoller un nouveau
 *  cerf-volant depuis le bas de l'écran.
 */

NoethysFondsAnimes.Enregistrer("cerfs_volants", (function () {
    var COULEURS_CERFS = [["#D9541E", "#F2B33D"], ["#2F7F8F", "#9FD3C7"], ["#B8321F", "#F4E1C1"], ["#6A4FA0", "#E8862A"], ["#3C7A3B", "#F2B33D"]];
    var COULEURS_FEUILLES = ["#D9541E", "#E8862A", "#F2B33D", "#B8321F", "#C9A227"];
    var NBRE_MAX_CERFS = 7;
    var NBRE_POINTS_QUEUE = 14;
    var LONGUEUR_SEGMENT = 11;

    function Sprite_feuille(couleur) {
        var c = document.createElement("canvas");
        c.width = c.height = 32;
        var x = c.getContext("2d");
        x.translate(16, 16);
        x.scale(13, 13);
        x.beginPath();
        x.moveTo(0, -0.95);
        x.bezierCurveTo(0.55, -0.55, 0.55, 0.45, 0, 0.8);
        x.bezierCurveTo(-0.55, 0.45, -0.55, -0.55, 0, -0.95);
        x.fillStyle = couleur;
        x.fill();
        return c;
    }
    var sprites = null;
    function Get_sprites() {
        if (!sprites) sprites = COULEURS_FEUILLES.map(Sprite_feuille);
        return sprites;
    }

    function Nouveau_cerf(f, x, au_sol) {
        var couleurs = f.choisir(COULEURS_CERFS);
        var ancre_x = x !== undefined ? x : f.hasard(f.largeur * 0.1, f.largeur * 0.9);
        var cerf = {
            ancre_x: ancre_x,
            // Position de repos dans le ciel, qui dérive lentement
            repos_x: ancre_x + f.hasard(-120, 160),
            repos_y: f.hasard(f.hauteur * 0.12, f.hauteur * 0.5),
            x: ancre_x, y: au_sol ? f.hauteur + 30 : 0,
            vx: 0, vy: 0,
            taille: f.hasard(34, 50),
            couleurs: couleurs,
            phase: f.hasard(0, 6),
            angle: 0,
            queue: []
        };
        if (!au_sol) { cerf.x = cerf.repos_x; cerf.y = cerf.repos_y; }
        for (var i = 0; i < NBRE_POINTS_QUEUE; i++) cerf.queue.push({x: cerf.x, y: cerf.y + i * LONGUEUR_SEGMENT});
        return cerf;
    }

    function Dessiner_cerf(ctx, c, f) {
        // Ficelle : courbe qui pend vers le bas de l'écran
        ctx.strokeStyle = "rgba(90, 60, 50, 0.45)";
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(c.x, c.y + c.taille * 0.4);
        ctx.quadraticCurveTo((c.x + c.ancre_x) / 2 + 40, (c.y + f.hauteur) / 2 + 60, c.ancre_x, f.hauteur + 20);
        ctx.stroke();

        // Queue
        ctx.strokeStyle = "rgba(70, 50, 40, 0.7)";
        ctx.beginPath();
        c.queue.forEach(function (q, i) { if (i === 0) ctx.moveTo(q.x, q.y); else ctx.lineTo(q.x, q.y); });
        ctx.stroke();
        c.queue.forEach(function (q, i) {
            if (i % 3 !== 2) return;
            ctx.fillStyle = c.couleurs[(i / 3 | 0) % 2];
            ctx.save();
            ctx.translate(q.x, q.y);
            ctx.rotate(Math.sin(c.phase * 3 + i) * 0.6);
            ctx.beginPath();
            ctx.moveTo(-7, -4); ctx.lineTo(0, 0); ctx.lineTo(-7, 4); ctx.closePath();
            ctx.moveTo(7, -4); ctx.lineTo(0, 0); ctx.lineTo(7, 4); ctx.closePath();
            ctx.fill();
            ctx.restore();
        });

        // Losange en deux couleurs, avec ses baguettes
        var s = c.taille;
        ctx.save();
        ctx.translate(c.x, c.y);
        ctx.rotate(c.angle);
        ctx.fillStyle = c.couleurs[0];
        ctx.beginPath();
        ctx.moveTo(0, -s); ctx.lineTo(s * 0.62, -s * 0.2); ctx.lineTo(0, s * 0.85); ctx.closePath();
        ctx.fill();
        ctx.fillStyle = c.couleurs[1];
        ctx.beginPath();
        ctx.moveTo(0, -s); ctx.lineTo(-s * 0.62, -s * 0.2); ctx.lineTo(0, s * 0.85); ctx.closePath();
        ctx.fill();
        ctx.strokeStyle = "rgba(60, 40, 30, 0.5)";
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.moveTo(0, -s); ctx.lineTo(0, s * 0.85);
        ctx.moveTo(-s * 0.62, -s * 0.2); ctx.lineTo(s * 0.62, -s * 0.2);
        ctx.stroke();
        ctx.restore();
    }

    return {
        init: function (f) {
            var e = f.etat;
            e.cerfs = [];
            var nbre = Math.max(2, Math.min(5, Math.round(f.largeur / 330)));
            for (var i = 0; i < nbre; i++) e.cerfs.push(Nouveau_cerf(f, f.largeur * (i + 0.5) / nbre + f.hasard(-60, 60), false));
            e.nuages = [];
            for (var j = 0; j < 6; j++) {
                e.nuages.push({x: f.hasard(-100, f.largeur), y: f.hasard(f.hauteur * 0.05, f.hauteur * 0.5), r: f.hasard(30, 60), v: f.hasard(0.1, 0.3)});
            }
            e.feuilles = [];
            for (var k = 0; k < Math.round(f.largeur / 45); k++) {
                e.feuilles.push({x: f.hasard(0, f.largeur), y: f.hasard(0, f.hauteur), vx: 0, vy: 0, v: f.hasard(0.6, 1.4),
                                 phase: f.hasard(0, 6), angle: f.hasard(0, 6), bascule: f.hasard(0, 6), taille: f.hasard(9, 15),
                                 sprite: f.choisir(Get_sprites())});
            }
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat;
            var vent = 0.8 + 0.6 * Math.sin(t / 4000);

            var ciel = ctx.createLinearGradient(0, 0, 0, f.hauteur);
            ciel.addColorStop(0, "#A9D1E6");
            ciel.addColorStop(0.65, "#F6E3C6");
            ciel.addColorStop(1, "#F1C894");
            ctx.fillStyle = ciel;
            ctx.fillRect(0, 0, f.largeur, f.hauteur);

            // Nuages
            ctx.fillStyle = "rgba(255, 255, 255, 0.8)";
            e.nuages.forEach(function (n) {
                n.x += n.v * vent;
                if (n.x - n.r * 3 > f.largeur) n.x = -n.r * 3;
                ctx.beginPath();
                ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
                ctx.arc(n.x + n.r * 0.9, n.y + n.r * 0.15, n.r * 0.75, 0, Math.PI * 2);
                ctx.arc(n.x - n.r * 0.9, n.y + n.r * 0.2, n.r * 0.65, 0, Math.PI * 2);
                ctx.arc(n.x + n.r * 1.8, n.y + n.r * 0.3, n.r * 0.5, 0, Math.PI * 2);
                ctx.fill();
            });

            // Prairie
            ctx.fillStyle = "#D9A25C";
            ctx.beginPath();
            ctx.moveTo(0, f.hauteur);
            for (var x = 0; x <= f.largeur + 20; x += 20) ctx.lineTo(x, f.hauteur - 34 - Math.sin(x * 0.006) * 10 - Math.sin(x * 0.017) * 5);
            ctx.lineTo(f.largeur, f.hauteur);
            ctx.closePath();
            ctx.fill();

            // Clic : un nouveau cerf-volant décolle sous le pointeur
            if (p.clic) {
                p.clic = false;
                var nouveau = Nouveau_cerf(f, p.x, true);
                nouveau.repos_x = p.x + f.hasard(-40, 40);
                nouveau.repos_y = Math.min(f.hauteur * 0.7, Math.max(f.hauteur * 0.1, p.y));
                e.cerfs.push(nouveau);
                if (e.cerfs.length > NBRE_MAX_CERFS) e.cerfs.shift();
            }

            // Cerfs-volants
            e.cerfs.forEach(function (c) {
                c.phase += 0.02;
                var cx = c.repos_x + Math.sin(c.phase * 0.7) * 50 * vent + Math.sin(c.phase * 2.1) * 12;
                var cy = c.repos_y + Math.cos(c.phase * 0.9) * 30 + Math.sin(c.phase * 3.3) * 6;
                c.vx += (cx - c.x) * 0.004;
                c.vy += (cy - c.y) * 0.004;
                if (p.actif) {
                    var dx = c.x - p.x, dy = c.y - p.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < 160 && d > 0) {
                        var k = 1 - d / 160;
                        c.vx += dx / d * k * 0.6 + p.vx * 0.04 * k;
                        c.vy += dy / d * k * 0.6 + p.vy * 0.04 * k;
                    }
                }
                c.vx *= 0.95;
                c.vy *= 0.95;
                c.x += c.vx;
                c.y += c.vy;
                c.angle += (c.vx * 0.06 + Math.sin(c.phase * 2.5) * 0.08 - c.angle) * 0.1;

                // Queue : chaque point suit le précédent, tiré vers le bas et par le vent
                var tete = c.queue[0];
                tete.x = c.x - Math.sin(c.angle) * c.taille * 0.85;
                tete.y = c.y + Math.cos(c.angle) * c.taille * 0.85;
                for (var i = 1; i < c.queue.length; i++) {
                    var q = c.queue[i], prec = c.queue[i - 1];
                    q.x += vent * 0.4 + Math.sin(c.phase * 4 + i * 0.6) * 0.6;
                    q.y += 0.9;
                    var ddx = q.x - prec.x, ddy = q.y - prec.y, dd = Math.sqrt(ddx * ddx + ddy * ddy) || 1;
                    q.x = prec.x + ddx / dd * LONGUEUR_SEGMENT;
                    q.y = prec.y + ddy / dd * LONGUEUR_SEGMENT;
                }
                Dessiner_cerf(ctx, c, f);
            });

            // Feuilles
            e.feuilles.forEach(function (fl) {
                if (p.actif) {
                    var dx = fl.x - p.x, dy = fl.y - p.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < 100 && d > 0) {
                        fl.vx += dx / d * (1 - d / 100) * 0.6 + p.vx * 0.06;
                        fl.vy += dy / d * (1 - d / 100) * 0.6 + p.vy * 0.06;
                    }
                }
                fl.vx *= 0.95;
                fl.vy *= 0.95;
                fl.phase += 0.03;
                fl.bascule += 0.07;
                fl.angle += 0.02;
                fl.x += fl.vx + vent * 1.2 + Math.sin(fl.phase) * 0.7;
                fl.y += fl.vy + fl.v * 0.6;
                if (fl.x > f.largeur + 20) fl.x = -20;
                if (fl.x < -30) fl.x = f.largeur + 20;
                if (fl.y > f.hauteur + 20) { fl.y = -20; fl.x = f.hasard(0, f.largeur); }
                ctx.save();
                ctx.translate(fl.x, fl.y);
                ctx.rotate(fl.angle);
                ctx.scale(Math.cos(fl.bascule), 1);
                ctx.drawImage(fl.sprite, -fl.taille, -fl.taille, fl.taille * 2, fl.taille * 2);
                ctx.restore();
            });
            p.vx *= 0.6;
            p.vy *= 0.6;
        }
    };
})());
