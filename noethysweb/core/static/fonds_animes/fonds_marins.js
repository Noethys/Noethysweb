/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Fonds marins » (été) : des bancs de poissons colorés nagent dans une eau turquoise traversée
 *  de rayons de lumière, au-dessus d'algues qui ondulent.
 *  Interaction : les poissons fuient le pointeur et les algues s'écartent ; un clic lâche des bulles
 *  qui effraient les poissons alentour.
 */

NoethysFondsAnimes.Enregistrer("fonds_marins", (function () {
    var ESPECES = [
        {corps: "#FF8A2B", rayure: "#FFFFFF", taille: [14, 19]},    // poisson-clown
        {corps: "#FFD23F", rayure: "#F2A900", taille: [11, 16]},
        {corps: "#3FA9F5", rayure: "#1B5FAF", taille: [12, 17]},
        {corps: "#F45B9A", rayure: "#B8306A", taille: [10, 14]}
    ];

    function Sprite_poisson(espece) {
        var c = document.createElement("canvas");
        c.width = 64;
        c.height = 40;
        var x = c.getContext("2d");
        x.translate(30, 20);
        // Queue
        x.fillStyle = espece.rayure;
        x.beginPath();
        x.moveTo(-16, 0);
        x.lineTo(-28, -11);
        x.lineTo(-25, 0);
        x.lineTo(-28, 11);
        x.closePath();
        x.fill();
        // Corps
        x.fillStyle = espece.corps;
        x.beginPath();
        x.ellipse(0, 0, 20, 11, 0, 0, Math.PI * 2);
        x.fill();
        // Rayures
        x.save();
        x.clip();
        x.fillStyle = espece.rayure;
        x.globalAlpha = 0.85;
        x.fillRect(-6, -12, 4, 24);
        x.fillRect(5, -12, 3, 24);
        x.restore();
        // Nageoire et œil
        x.fillStyle = espece.rayure;
        x.beginPath();
        x.moveTo(-4, -10);
        x.lineTo(4, -15);
        x.lineTo(8, -9);
        x.closePath();
        x.fill();
        x.fillStyle = "#ffffff";
        x.beginPath();
        x.arc(12, -3, 3, 0, Math.PI * 2);
        x.fill();
        x.fillStyle = "#111111";
        x.beginPath();
        x.arc(12.8, -3, 1.6, 0, Math.PI * 2);
        x.fill();
        return c;
    }

    var sprites = null;
    function Get_sprites() {
        if (!sprites) sprites = ESPECES.map(Sprite_poisson);
        return sprites;
    }

    function Nouveau_banc(f, espece) {
        var banc = {
            espece: espece,
            x: f.hasard(0, f.largeur), y: f.hasard(f.hauteur * 0.2, f.hauteur * 0.75),
            cap: f.hasard(0, Math.PI * 2), poissons: []
        };
        var nbre = Math.round(f.hasard(6, 14));
        for (var i = 0; i < nbre; i++) {
            banc.poissons.push({
                x: banc.x + f.hasard(-60, 60), y: banc.y + f.hasard(-40, 40), vx: 0, vy: 0,
                taille: f.hasard(ESPECES[espece].taille[0], ESPECES[espece].taille[1]),
                decalage_x: f.hasard(-70, 70), decalage_y: f.hasard(-40, 40), phase: f.hasard(0, 6)
            });
        }
        return banc;
    }

    return {
        init: function (f) {
            var e = f.etat;
            e.bancs = [];
            var nbre = Math.max(3, Math.min(6, Math.round(f.largeur / 280)));
            for (var i = 0; i < nbre; i++) e.bancs.push(Nouveau_banc(f, i % ESPECES.length));
            e.algues = [];
            for (var a = f.hasard(0, 30); a < f.largeur; a += f.hasard(18, 50)) {
                e.algues.push({x: a, h: f.hasard(50, 150) * Math.min(1.3, f.hauteur / 800), phase: f.hasard(0, 6), ecart: 0,
                               couleur: f.choisir(["#1F7A5C", "#2E8F5E", "#3B9C6B", "#7A5C2E"])});
            }
            e.bulles = [];
            e.rayons = [];
            for (var r = 0; r < 6; r++) e.rayons.push({x: f.hasard(0, f.largeur), largeur: f.hasard(40, 120), phase: f.hasard(0, 6)});
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat;
            var H = f.hauteur, W = f.largeur;

            var eau = ctx.createLinearGradient(0, 0, 0, H);
            eau.addColorStop(0, "#1BA3C6");
            eau.addColorStop(0.5, "#0B6F95");
            eau.addColorStop(1, "#053A5A");
            ctx.fillStyle = eau;
            ctx.fillRect(0, 0, W, H);

            // Rayons de lumière depuis la surface
            e.rayons.forEach(function (r) {
                var x = r.x + Math.sin(t / 4000 + r.phase) * 60;
                var a = 0.08 + 0.05 * Math.sin(t / 2500 + r.phase);
                var g = ctx.createLinearGradient(0, 0, 0, H * 0.85);
                g.addColorStop(0, "rgba(255, 255, 255, " + a + ")");
                g.addColorStop(1, "rgba(255, 255, 255, 0)");
                ctx.fillStyle = g;
                ctx.beginPath();
                ctx.moveTo(x - r.largeur * 0.3, 0);
                ctx.lineTo(x + r.largeur * 0.3, 0);
                ctx.lineTo(x + r.largeur + 80, H * 0.85);
                ctx.lineTo(x - r.largeur + 80, H * 0.85);
                ctx.closePath();
                ctx.fill();
            });

            // Clic : bulles et frayeur
            if (p.clic) {
                p.clic = false;
                for (var k = 0; k < 18; k++) e.bulles.push({x: p.x + f.hasard(-10, 10), y: p.y + f.hasard(-10, 10), r: f.hasard(2, 7), v: f.hasard(0.8, 2), phase: f.hasard(0, 6)});
                e.bancs.forEach(function (b) {
                    b.poissons.forEach(function (po) {
                        var dx = po.x - p.x, dy = po.y - p.y, d = Math.sqrt(dx * dx + dy * dy);
                        if (d < 220 && d > 0) { po.vx += dx / d * 6; po.vy += dy / d * 6; }
                    });
                });
            }
            // Quelques bulles montent en continu depuis le fond
            if (Math.random() < 0.04) e.bulles.push({x: f.hasard(0, W), y: H, r: f.hasard(1.5, 4), v: f.hasard(0.5, 1.2), phase: f.hasard(0, 6)});

            // Sable du fond
            ctx.fillStyle = "#0A3A4F";
            ctx.beginPath();
            ctx.moveTo(0, H);
            for (var x = 0; x <= W + 20; x += 20) ctx.lineTo(x, H - 22 - Math.sin(x * 0.01) * 6 - Math.sin(x * 0.027) * 3);
            ctx.lineTo(W, H);
            ctx.closePath();
            ctx.fill();

            // Algues
            ctx.lineCap = "round";
            e.algues.forEach(function (a) {
                var cible = 0;
                if (p.actif && p.y > H - a.h - 30) {
                    var dx = a.x - p.x;
                    if (Math.abs(dx) < 80) cible = (dx > 0 ? 1 : -1) * (1 - Math.abs(dx) / 80) * 40;
                }
                a.ecart += (cible - a.ecart) * 0.06;
                ctx.strokeStyle = a.couleur;
                ctx.lineWidth = 5;
                ctx.beginPath();
                ctx.moveTo(a.x, H);
                for (var s = 1; s <= 8; s++) {
                    var u = s / 8;
                    ctx.lineTo(a.x + Math.sin(t / 1200 + a.phase + u * 3) * 10 * u + a.ecart * u * u, H - a.h * u);
                }
                ctx.stroke();
            });

            // Bancs de poissons : chaque banc suit un cap qui dérive, chaque poisson suit sa place dans le banc
            var sprs = Get_sprites();
            e.bancs.forEach(function (b) {
                b.cap += f.hasard(-0.03, 0.03);
                b.cap = Math.atan2(Math.sin(b.cap), Math.cos(b.cap));
                // Reste dans l'écran
                if (b.x < W * 0.1) b.cap += (0 - b.cap) * 0.02;
                if (b.y < H * 0.15) b.cap += (Math.PI / 2 - b.cap) * 0.03;
                if (b.y > H * 0.75) b.cap += (-Math.PI / 2 - b.cap) * 0.03;
                if (b.x > W * 0.9) b.cap += ((b.cap > 0 ? Math.PI : -Math.PI) - b.cap) * 0.02;
                b.x += Math.cos(b.cap) * 0.9;
                b.y += Math.sin(b.cap) * 0.5;
                b.poissons.forEach(function (po) {
                    var tx = b.x + po.decalage_x, ty = b.y + po.decalage_y;
                    po.vx += (tx - po.x) * 0.004 + Math.cos(b.cap) * 0.03;
                    po.vy += (ty - po.y) * 0.004 + Math.sin(b.cap) * 0.02;
                    if (p.actif) {
                        var dx = po.x - p.x, dy = po.y - p.y, d = Math.sqrt(dx * dx + dy * dy);
                        if (d < 120 && d > 0) { po.vx += dx / d * (1 - d / 120) * 1.2; po.vy += dy / d * (1 - d / 120) * 1.2; }
                    }
                    po.vx *= 0.94;
                    po.vy *= 0.94;
                    po.x += po.vx;
                    po.y += po.vy;
                    po.phase += 0.2 + Math.abs(po.vx) * 0.1;
                    var gauche = po.vx < 0;
                    ctx.save();
                    ctx.translate(po.x, po.y);
                    ctx.scale(gauche ? -1 : 1, 1);
                    ctx.rotate(Math.max(-0.5, Math.min(0.5, po.vy / (Math.abs(po.vx) + 0.5) * 0.5)) * (gauche ? -1 : 1));
                    ctx.scale(1 + Math.sin(po.phase) * 0.04, 1);
                    var s = po.taille / 20;
                    ctx.drawImage(sprs[b.espece], -30 * s, -20 * s, 64 * s, 40 * s);
                    ctx.restore();
                });
            });

            // Bulles
            ctx.strokeStyle = "rgba(220, 245, 255, 0.7)";
            ctx.lineWidth = 1.2;
            e.bulles = e.bulles.filter(function (q) {
                q.y -= q.v;
                q.phase += 0.08;
                q.x += Math.sin(q.phase) * 0.5;
                if (q.y < -10) return false;
                ctx.beginPath();
                ctx.arc(q.x, q.y, q.r, 0, Math.PI * 2);
                ctx.stroke();
                return true;
            });
            p.vx *= 0.6;
            p.vy *= 0.6;
        }
    };
})());
