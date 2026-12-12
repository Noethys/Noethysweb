/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Petits fantômes » (Halloween) : de gentils fantômes flottent dans la brume d'une nuit violette,
 *  en se balançant doucement, au-dessus d'une colline plantée de quelques arbres, bordée d'une clôture en bois
 *  et de petites citrouilles.
 *  Interaction : les fantômes suivent le pointeur des yeux et deviennent timides (presque transparents)
 *  quand il s'approche ; un clic fait surgir un nouveau fantôme qui lance « Bouh ! ».
 */

NoethysFondsAnimes.Enregistrer("fantomes", (function () {
    var NBRE_MAX = 16;

    function Nouveau(f, x, y) {
        return {
            x: x !== undefined ? x : f.hasard(0, f.largeur), y: y !== undefined ? y : f.hasard(f.hauteur * 0.15, f.hauteur * 0.75),
            vx: f.hasard(-0.4, 0.4), vy: 0, cap: f.hasard(0, Math.PI * 2),
            taille: f.hasard(22, 40) * Math.min(1.3, Math.max(0.8, f.hauteur / 800)),
            phase: f.hasard(0, 6), opacite: 0, opacite_cible: 0.9,
            regard_x: 0, regard_y: 0, clin: f.hasard(100, 400), bouh: 0, rougit: 0
        };
    }

    function Dessiner_fantome(ctx, g, t) {
        var s = g.taille, ondule = t / 250 + g.phase;
        ctx.save();
        ctx.translate(g.x, g.y);
        ctx.rotate(Math.sin(g.phase + t / 1200) * 0.08 + g.vx * 0.05);
        ctx.globalAlpha = g.opacite;
        // Lueur
        var lueur = ctx.createRadialGradient(0, 0, s * 0.4, 0, 0, s * 1.8);
        lueur.addColorStop(0, "rgba(200, 220, 255, 0.25)");
        lueur.addColorStop(1, "rgba(200, 220, 255, 0)");
        ctx.fillStyle = lueur;
        ctx.fillRect(-s * 2, -s * 2, s * 4, s * 4);
        // Drap avec un bas ondulé
        ctx.fillStyle = "#F3F1FA";
        ctx.beginPath();
        ctx.moveTo(-s * 0.7, s * 0.2);
        ctx.arc(0, -s * 0.15, s * 0.7, Math.PI, 0);
        ctx.lineTo(s * 0.7, s * 0.85);
        for (var i = 0; i <= 4; i++) {
            var x = s * 0.7 - i * s * 0.35;
            ctx.quadraticCurveTo(x - s * 0.175, s * (0.85 + 0.18 * Math.sin(ondule + i * 1.7)) + s * 0.15, x - s * 0.35, s * 0.85 + s * 0.06 * Math.sin(ondule + i));
        }
        ctx.closePath();
        ctx.fill();
        // Petits bras
        ctx.beginPath();
        ctx.ellipse(-s * 0.72, s * 0.25, s * 0.15, s * 0.1, -0.6 + Math.sin(ondule) * 0.2, 0, Math.PI * 2);
        ctx.fill();
        ctx.beginPath();
        ctx.ellipse(s * 0.72, s * 0.25, s * 0.15, s * 0.1, 0.6 - Math.sin(ondule) * 0.2, 0, Math.PI * 2);
        ctx.fill();
        // Joues roses quand il est intimidé
        if (g.rougit > 0.05) {
            ctx.fillStyle = "rgba(255, 140, 170, " + (g.rougit * 0.7) + ")";
            ctx.beginPath();
            ctx.ellipse(-s * 0.38, s * 0.05, s * 0.13, s * 0.08, 0, 0, Math.PI * 2);
            ctx.moveTo(s * 0.51, s * 0.05);
            ctx.ellipse(s * 0.38, s * 0.05, s * 0.13, s * 0.08, 0, 0, Math.PI * 2);
            ctx.fill();
        }
        // Yeux qui suivent le pointeur (et clignent)
        ctx.fillStyle = "#2A2140";
        var ferme = g.clin < 8;
        [-1, 1].forEach(function (c) {
            var ex = c * s * 0.25 + g.regard_x * s * 0.08, ey = -s * 0.15 + g.regard_y * s * 0.08;
            ctx.beginPath();
            if (ferme) ctx.ellipse(ex, ey, s * 0.1, s * 0.025, 0, 0, Math.PI * 2);
            else ctx.ellipse(ex, ey, s * 0.09, s * 0.13, 0, 0, Math.PI * 2);
            ctx.fill();
        });
        // Bouche : ronde quand il dit « Bouh ! »
        ctx.beginPath();
        if (g.bouh > 0) ctx.ellipse(g.regard_x * s * 0.06, s * 0.15, s * 0.12, s * 0.16, 0, 0, Math.PI * 2);
        else ctx.ellipse(g.regard_x * s * 0.06, s * 0.13, s * 0.07, s * 0.04, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
        // Bulle « Bouh ! »
        if (g.bouh > 0) {
            ctx.save();
            ctx.globalAlpha = Math.min(1, g.bouh * 2);
            ctx.font = "bold " + Math.round(s * 0.55) + "px sans-serif";
            ctx.textAlign = "center";
            ctx.fillStyle = "#FFFFFF";
            ctx.fillText("Bouh !", g.x + s * 0.9, g.y - s * 1.05 - (1 - g.bouh) * 20);
            ctx.restore();
        }
    }

    return {
        init: function (f) {
            var e = f.etat;
            var nbre = Math.max(4, Math.min(9, Math.round(f.largeur / 180)));
            e.nbre_base = nbre;
            e.fantomes = [];
            for (var i = 0; i < nbre; i++) {
                var g = Nouveau(f);
                g.opacite = 0.9;
                e.fantomes.push(g);
            }
            e.brumes = [];
            for (var k = 0; k < 10; k++) e.brumes.push({x: f.hasard(0, f.largeur), y: f.hauteur - f.hasard(10, 120), r: f.hasard(120, 260), v: f.hasard(0.1, 0.35) * (Math.random() < 0.5 ? 1 : -1)});
            e.etoiles = [];
            for (var j = 0; j < f.largeur * f.hauteur / 9000; j++) e.etoiles.push({x: f.hasard(0, f.largeur), y: f.hasard(0, f.hauteur * 0.7), r: f.hasard(0.4, 1.2), phase: f.hasard(0, 6)});
            // Arbres nus aux branches arrondies (positions en fraction de largeur, taille relative)
            e.arbres = [];
            var positions = f.largeur < 700 ? [[0.1, 1], [0.88, 0.8]] : [[0.06, 1], [0.27, 0.65], [0.73, 0.7], [0.93, 0.9]];
            positions.forEach(function (pos) {
                e.arbres.push({x: f.largeur * pos[0], h: Math.min(260, f.hauteur * 0.32) * pos[1] * f.hasard(0.9, 1.1), graine: Math.floor(f.hasard(1, 10000))});
            });

            // Clôture en bois et petites citrouilles sur la colline
            e.piquets = [];
            for (var s = 6; s < f.largeur; s += 26) e.piquets.push({x: s, h: f.hasard(30, 38), penche: f.hasard(-0.06, 0.06)});
            e.citrouilles = [];
            for (var c = f.hasard(40, 120); c < f.largeur; c += f.hasard(150, 320)) e.citrouilles.push({x: c, r: f.hasard(12, 19), phase: f.hasard(0, 6)});
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat;
            var H = f.hauteur, W = f.largeur;

            var ciel = ctx.createLinearGradient(0, 0, 0, H);
            ciel.addColorStop(0, "#16102E");
            ciel.addColorStop(0.65, "#36265A");
            ciel.addColorStop(1, "#4A3466");
            ctx.fillStyle = ciel;
            ctx.fillRect(0, 0, W, H);
            ctx.fillStyle = "#ffffff";
            e.etoiles.forEach(function (s) {
                ctx.globalAlpha = 0.35 + 0.35 * Math.sin(t / 900 + s.phase);
                ctx.fillRect(s.x, s.y, s.r * 2, s.r * 2);
            });
            ctx.globalAlpha = 1;
            // Croissant de lune
            var lx = W * 0.86, ly = H * 0.16;
            ctx.fillStyle = "#F4EFCF";
            ctx.beginPath();
            ctx.arc(lx, ly, 34, 0, Math.PI * 2);
            ctx.fill();
            ctx.fillStyle = "#1C1436";
            ctx.beginPath();
            ctx.arc(lx + 14, ly - 8, 30, 0, Math.PI * 2);
            ctx.fill();

            // Colline
            function Sol(x) { return H - 45 - Math.sin(x * 0.006 + 2) * 12; }
            ctx.fillStyle = "#1E1532";
            ctx.beginPath();
            ctx.moveTo(0, H);
            for (var x = 0; x <= W + 20; x += 20) ctx.lineTo(x, Sol(x));
            ctx.lineTo(W, H);
            ctx.closePath();
            ctx.fill();

            // Arbres : branches qui s'enroulent légèrement et se balancent avec le vent
            ctx.strokeStyle = "#2B2045";
            ctx.lineCap = "round";
            e.arbres.forEach(function (a) {
                var graine = a.graine;
                function Hasard() { graine = (graine * 9301 + 49297) % 233280; return graine / 233280; }
                var vent = Math.sin(t / 2200 + a.graine) * 0.025;
                function Branche(x, y, angle, longueur, epaisseur, niveau) {
                    var courbe = (Hasard() - 0.5) * 0.9;
                    var x2 = x + Math.cos(angle) * longueur, y2 = y + Math.sin(angle) * longueur;
                    var cx = (x + x2) / 2 + Math.cos(angle + Math.PI / 2) * longueur * courbe * 0.3;
                    var cy = (y + y2) / 2 + Math.sin(angle + Math.PI / 2) * longueur * courbe * 0.3;
                    ctx.lineWidth = epaisseur;
                    ctx.beginPath();
                    ctx.moveTo(x, y);
                    ctx.quadraticCurveTo(cx, cy, x2, y2);
                    ctx.stroke();
                    if (niveau <= 0) {
                        // Bout de branche enroulé en petite boucle
                        ctx.lineWidth = Math.max(1.5, epaisseur * 0.8);
                        ctx.beginPath();
                        var sens = Hasard() < 0.5 ? 1 : -1;
                        ctx.arc(x2 + Math.cos(angle + sens * Math.PI / 2) * 4, y2 + Math.sin(angle + sens * Math.PI / 2) * 4, 4, angle - sens * Math.PI / 2, angle + sens * Math.PI, sens < 0);
                        ctx.stroke();
                        return;
                    }
                    var nbre = niveau > 2 ? 2 : (Hasard() < 0.5 ? 2 : 3);
                    for (var i = 0; i < nbre; i++) {
                        var ecart = (i - (nbre - 1) / 2) * 0.75 + (Hasard() - 0.5) * 0.3;
                        Branche(x2, y2, angle + ecart + vent * (4 - niveau), longueur * (0.62 + Hasard() * 0.15), epaisseur * 0.66, niveau - 1);
                    }
                }
                var base = Sol(a.x) + 8;
                // Tronc un peu évasé à la base
                ctx.fillStyle = "#2B2045";
                ctx.beginPath();
                ctx.moveTo(a.x - a.h * 0.07, base);
                ctx.quadraticCurveTo(a.x - a.h * 0.025, base - a.h * 0.2, a.x - a.h * 0.02, base - a.h * 0.38);
                ctx.lineTo(a.x + a.h * 0.02, base - a.h * 0.38);
                ctx.quadraticCurveTo(a.x + a.h * 0.025, base - a.h * 0.2, a.x + a.h * 0.07, base);
                ctx.closePath();
                ctx.fill();
                Branche(a.x, base - a.h * 0.36, -Math.PI / 2 + vent, a.h * 0.3, a.h * 0.04, 4);
            });

            // Clôture en bois (piquets pointus reliés par deux traverses)
            ctx.fillStyle = "#3A2C52";
            ctx.strokeStyle = "#3A2C52";
            ctx.lineWidth = 4;
            [0.45, 0.8].forEach(function (k) {
                ctx.beginPath();
                e.piquets.forEach(function (pq, i) {
                    var y = Sol(pq.x) + 6 - pq.h * k;
                    if (i === 0) ctx.moveTo(pq.x, y); else ctx.lineTo(pq.x, y);
                });
                ctx.stroke();
            });
            e.piquets.forEach(function (pq) {
                ctx.save();
                ctx.translate(pq.x, Sol(pq.x) + 6);
                ctx.rotate(pq.penche);
                ctx.beginPath();
                ctx.moveTo(-5, 0);
                ctx.lineTo(-5, -pq.h);
                ctx.lineTo(0, -pq.h - 7);
                ctx.lineTo(5, -pq.h);
                ctx.lineTo(5, 0);
                ctx.closePath();
                ctx.fill();
                ctx.restore();
            });

            // Petites citrouilles éclairées devant la clôture
            e.citrouilles.forEach(function (c) {
                var y = Sol(c.x) + 4 - c.r * 0.7, r = c.r;
                var lueur = 0.6 + 0.2 * Math.sin(t / 110 + c.phase) + 0.1 * Math.sin(t / 43 + c.phase);
                var halo = ctx.createRadialGradient(c.x, y, 0, c.x, y, r * 3);
                halo.addColorStop(0, "rgba(255, 150, 50, " + (lueur * 0.35) + ")");
                halo.addColorStop(1, "rgba(255, 150, 50, 0)");
                ctx.fillStyle = halo;
                ctx.fillRect(c.x - r * 3, y - r * 3, r * 6, r * 6);
                ctx.fillStyle = "#E0701A";
                ctx.beginPath();
                ctx.ellipse(c.x - r * 0.35, y, r * 0.6, r * 0.75, 0, 0, Math.PI * 2);
                ctx.ellipse(c.x + r * 0.35, y, r * 0.6, r * 0.75, 0, 0, Math.PI * 2);
                ctx.fill();
                ctx.fillStyle = "#F28A26";
                ctx.beginPath();
                ctx.ellipse(c.x, y, r * 0.55, r * 0.78, 0, 0, Math.PI * 2);
                ctx.fill();
                ctx.fillStyle = "#4E6B2A";
                ctx.fillRect(c.x - 1.5, y - r * 0.95, 3, r * 0.3);
                // Petit visage souriant
                ctx.fillStyle = "rgba(255, 230, 120, " + lueur + ")";
                ctx.beginPath();
                ctx.moveTo(c.x - r * 0.42, y - r * 0.05);
                ctx.lineTo(c.x - r * 0.28, y - r * 0.32);
                ctx.lineTo(c.x - r * 0.14, y - r * 0.05);
                ctx.closePath();
                ctx.moveTo(c.x + r * 0.14, y - r * 0.05);
                ctx.lineTo(c.x + r * 0.28, y - r * 0.32);
                ctx.lineTo(c.x + r * 0.42, y - r * 0.05);
                ctx.closePath();
                ctx.moveTo(c.x - r * 0.4, y + r * 0.15);
                ctx.quadraticCurveTo(c.x, y + r * 0.6, c.x + r * 0.4, y + r * 0.15);
                ctx.closePath();
                ctx.fill();
            });

            // Brume au ras du sol
            e.brumes.forEach(function (b) {
                b.x += b.v;
                if (b.x - b.r > W) b.x = -b.r;
                if (b.x + b.r < 0) b.x = W + b.r;
                var g = ctx.createRadialGradient(b.x, b.y, 0, b.x, b.y, b.r);
                g.addColorStop(0, "rgba(190, 180, 230, 0.16)");
                g.addColorStop(1, "rgba(190, 180, 230, 0)");
                ctx.fillStyle = g;
                ctx.save();
                ctx.translate(b.x, b.y);
                ctx.scale(1, 0.3);
                ctx.translate(-b.x, -b.y);
                ctx.fillRect(b.x - b.r, b.y - b.r, b.r * 2, b.r * 2);
                ctx.restore();
            });

            if (p.clic) {
                p.clic = false;
                var nouveau = Nouveau(f, p.x, p.y);
                nouveau.bouh = 1;
                nouveau.opacite = 0.2;
                e.fantomes.push(nouveau);
                if (e.fantomes.length > NBRE_MAX) e.fantomes.splice(e.nbre_base, 1);
            }

            e.fantomes.forEach(function (g) {
                g.cap += f.hasard(-0.05, 0.05);
                g.vx += Math.cos(g.cap) * 0.015;
                g.vy += Math.sin(g.cap) * 0.01;
                if (g.y < H * 0.1) g.vy += 0.03;
                if (g.y > H * 0.78) g.vy -= 0.03;
                if (g.x < 30) g.vx += 0.03;
                if (g.x > W - 30) g.vx -= 0.03;
                var tx = 0, ty = 0, timide = 0;
                if (p.actif) {
                    var dx = p.x - g.x, dy = p.y - g.y, d = Math.sqrt(dx * dx + dy * dy) || 1;
                    tx = dx / d;
                    ty = dy / d;
                    if (d < g.taille * 3.5) {
                        timide = 1 - d / (g.taille * 3.5);
                        g.vx -= dx / d * timide * 0.08;
                        g.vy -= dy / d * timide * 0.08;
                    }
                }
                g.regard_x += (tx - g.regard_x) * 0.1;
                g.regard_y += (ty - g.regard_y) * 0.1;
                g.rougit += (timide - g.rougit) * 0.1;
                g.opacite += (0.9 - timide * 0.7 - g.opacite) * 0.05;
                g.vx *= 0.97;
                g.vy *= 0.97;
                g.x += g.vx;
                g.y += g.vy + Math.sin(t / 900 + g.phase) * 0.3;
                g.clin -= 1;
                if (g.clin < 0) g.clin = f.hasard(150, 450);
                if (g.bouh > 0) g.bouh -= 0.008;
                Dessiner_fantome(ctx, g, t);
            });
            p.vx *= 0.6;
            p.vy *= 0.6;
        }
    };
})());
