/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Feu de camp » (camps) : une nuit étoilée au bord de la forêt ; devant les tentes, un feu de camp
 *  crépite et envoie des étincelles vers le ciel, des lucioles volettent et parfois une étoile filante passe.
 *  Interaction : les étincelles sont attirées par le pointeur ; un clic ajoute une bûche : les flammes
 *  s'emballent et projettent une gerbe d'étincelles.
 */

NoethysFondsAnimes.Enregistrer("feu_de_camp", (function () {
    var HAUTEUR_SOL = 60;

    return {
        init: function (f) {
            var e = f.etat;
            var W = f.largeur, H = f.hauteur;
            var echelle = Math.min(1.3, Math.max(0.75, H / 800));
            e.feu = {x: W < 700 ? W * 0.5 : W * 0.2, y: H - HAUTEUR_SOL - 6, taille: 60 * echelle, intensite: 1};
            e.etincelles = [];
            e.lucioles = [];
            for (var k = 0; k < 18; k++) e.lucioles.push({x: f.hasard(0, W), y: f.hasard(H * 0.45, H - HAUTEUR_SOL), cap: f.hasard(0, 6), phase: f.hasard(0, 6)});
            e.etoiles = [];
            for (var s = 0; s < W * H / 4000; s++) e.etoiles.push({x: f.hasard(0, W), y: f.hasard(0, H * 0.6), r: f.hasard(0.4, 1.5), phase: f.hasard(0, 6)});
            e.filante = null;
            e.echelle = echelle;
            // Forêt de sapins en silhouette (dessinée une fois)
            e.foret = document.createElement("canvas");
            e.foret.width = W;
            e.foret.height = H;
            var c = e.foret.getContext("2d");
            [["#0E1A24", 0.62, 0.6], ["#08121A", 0.7, 1]].forEach(function (rang) {
                c.fillStyle = rang[0];
                for (var x = -20; x < W + 40; x += f.hasard(18, 34) * rang[2]) {
                    var h = f.hasard(70, 150) * rang[2] * echelle, base = H * rang[1] + f.hasard(-10, 10);
                    c.beginPath();
                    c.moveTo(x - h * 0.28, base);
                    for (var n = 0; n < 4; n++) {
                        var yn = base - n * h * 0.24;
                        c.lineTo(x - h * (0.28 - n * 0.05), yn);
                        c.lineTo(x - h * (0.12 - n * 0.02), yn - h * 0.06);
                    }
                    c.lineTo(x, base - h);
                    for (var m = 3; m >= 0; m--) {
                        var ym = base - m * h * 0.24;
                        c.lineTo(x + h * (0.12 - m * 0.02), ym - h * 0.06);
                        c.lineTo(x + h * (0.28 - m * 0.05), ym);
                    }
                    c.closePath();
                    c.fill();
                }
                c.fillRect(0, H * rang[1], W, H);
            });
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat, fe = e.feu;
            var W = f.largeur, H = f.hauteur, s = e.echelle;

            var ciel = ctx.createLinearGradient(0, 0, 0, H);
            ciel.addColorStop(0, "#050A1A");
            ciel.addColorStop(0.65, "#13223F");
            ciel.addColorStop(1, "#1C2B44");
            ctx.fillStyle = ciel;
            ctx.fillRect(0, 0, W, H);
            ctx.fillStyle = "#FFFFFF";
            e.etoiles.forEach(function (st) {
                ctx.globalAlpha = 0.35 + 0.45 * Math.abs(Math.sin(t / 1200 + st.phase));
                ctx.fillRect(st.x, st.y, st.r, st.r);
            });
            ctx.globalAlpha = 1;
            // Voie lactée discrète
            var voie = ctx.createLinearGradient(W * 0.3, 0, W * 0.9, H * 0.5);
            voie.addColorStop(0, "rgba(200, 210, 255, 0)");
            voie.addColorStop(0.5, "rgba(200, 210, 255, 0.07)");
            voie.addColorStop(1, "rgba(200, 210, 255, 0)");
            ctx.fillStyle = voie;
            ctx.fillRect(0, 0, W, H * 0.6);

            // Étoile filante de temps en temps
            if (!e.filante && Math.random() < 0.003) e.filante = {x: f.hasard(W * 0.3, W), y: f.hasard(0, H * 0.25), vie: 1};
            if (e.filante) {
                var fl = e.filante;
                fl.x -= 9; fl.y += 4; fl.vie -= 0.025;
                var g = ctx.createLinearGradient(fl.x, fl.y, fl.x + 90, fl.y - 40);
                g.addColorStop(0, "rgba(255, 255, 255, " + fl.vie + ")");
                g.addColorStop(1, "rgba(255, 255, 255, 0)");
                ctx.strokeStyle = g;
                ctx.lineWidth = 2;
                ctx.beginPath();
                ctx.moveTo(fl.x, fl.y);
                ctx.lineTo(fl.x + 90, fl.y - 40);
                ctx.stroke();
                if (fl.vie <= 0) e.filante = null;
            }

            ctx.drawImage(e.foret, 0, 0, W, H);

            // Lueur du feu sur la clairière
            fe.intensite += (1 - fe.intensite) * 0.02;
            var vacille = 0.85 + 0.15 * Math.sin(t / 70) * Math.sin(t / 130);
            var lueur = ctx.createRadialGradient(fe.x, fe.y, 0, fe.x, fe.y, fe.taille * 6 * fe.intensite);
            lueur.addColorStop(0, "rgba(255, 150, 50, " + 0.45 * vacille + ")");
            lueur.addColorStop(1, "rgba(255, 150, 50, 0)");
            ctx.fillStyle = lueur;
            ctx.fillRect(0, 0, W, H);

            // Sol
            ctx.fillStyle = "#1A140F";
            ctx.fillRect(0, H - HAUTEUR_SOL, W, HAUTEUR_SOL);

            // Tentes éclairées par le feu
            [[fe.x + 150 * s, 1], [fe.x - 140 * s, 0.75]].forEach(function (te, i) {
                if (te[0] < -100 || te[0] > W + 100) return;
                var tl = 90 * s * te[1], th = 70 * s * te[1], base = H - HAUTEUR_SOL;
                ctx.fillStyle = i ? "#2E5A4A" : "#C4562E";
                ctx.beginPath();
                ctx.moveTo(te[0] - tl, base);
                ctx.lineTo(te[0], base - th);
                ctx.lineTo(te[0] + tl, base);
                ctx.closePath();
                ctx.fill();
                ctx.fillStyle = "rgba(0, 0, 0, 0.35)";
                ctx.beginPath();
                ctx.moveTo(te[0], base - th);
                ctx.lineTo(te[0] + tl, base);
                ctx.lineTo(te[0], base);
                ctx.closePath();
                ctx.fill();
                ctx.fillStyle = "#120C08";
                ctx.beginPath();
                ctx.moveTo(te[0] - tl * 0.25, base);
                ctx.lineTo(te[0], base - th * 0.55);
                ctx.lineTo(te[0] + tl * 0.25, base);
                ctx.closePath();
                ctx.fill();
            });

            // Bûches
            ctx.strokeStyle = "#5A3A22";
            ctx.lineWidth = 9 * s;
            ctx.lineCap = "round";
            ctx.beginPath();
            ctx.moveTo(fe.x - fe.taille * 0.6, fe.y + 6); ctx.lineTo(fe.x + fe.taille * 0.5, fe.y - 4);
            ctx.moveTo(fe.x - fe.taille * 0.5, fe.y - 4); ctx.lineTo(fe.x + fe.taille * 0.6, fe.y + 6);
            ctx.stroke();
            // Pierres autour
            ctx.fillStyle = "#4A4440";
            for (var pi = 0; pi < 7; pi++) {
                ctx.beginPath();
                ctx.ellipse(fe.x - fe.taille * 0.8 + pi * fe.taille * 0.27, fe.y + 10, 9 * s, 6 * s, 0, 0, Math.PI * 2);
                ctx.fill();
            }

            // Flammes : plusieurs langues qui dansent
            ctx.globalCompositeOperation = "lighter";
            var h = fe.taille * 1.6 * fe.intensite * vacille;
            [["255, 90, 30", 1, 0.7], ["255, 160, 40", 0.75, 0.5], ["255, 230, 120", 0.45, 0.3]].forEach(function (couche) {
                for (var k = -2; k <= 2; k++) {
                    var lx = fe.x + k * fe.taille * 0.16 * couche[2] / 0.3 * 0.5;
                    var lh = h * couche[1] * (1 - Math.abs(k) * 0.18) * (0.85 + 0.15 * Math.sin(t / 90 + k * 2));
                    var lg = ctx.createLinearGradient(lx, fe.y, lx, fe.y - lh);
                    lg.addColorStop(0, "rgba(" + couche[0] + ", 0.9)");
                    lg.addColorStop(1, "rgba(" + couche[0] + ", 0)");
                    ctx.fillStyle = lg;
                    ctx.beginPath();
                    ctx.moveTo(lx - fe.taille * 0.16, fe.y);
                    ctx.quadraticCurveTo(lx - fe.taille * 0.18, fe.y - lh * 0.5, lx + Math.sin(t / 110 + k) * fe.taille * 0.1, fe.y - lh);
                    ctx.quadraticCurveTo(lx + fe.taille * 0.18, fe.y - lh * 0.5, lx + fe.taille * 0.16, fe.y);
                    ctx.fill();
                }
            });

            // Clic : une bûche de plus
            if (p.clic) {
                p.clic = false;
                fe.intensite = 1.7;
                for (var n = 0; n < 60; n++) e.etincelles.push({x: fe.x + f.hasard(-15, 15), y: fe.y - h * 0.4, vx: f.hasard(-2.5, 2.5), vy: -f.hasard(2, 7), vie: 1, r: f.hasard(1, 2.5)});
            }
            if (Math.random() < 0.5) e.etincelles.push({x: fe.x + f.hasard(-12, 12), y: fe.y - h * 0.5, vx: f.hasard(-0.5, 0.5), vy: -f.hasard(1, 2.5), vie: 1, r: f.hasard(0.8, 1.8)});
            e.etincelles = e.etincelles.filter(function (q) {
                if (p.actif) {
                    var dx = p.x - q.x, dy = p.y - q.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < 250 && d > 5) { q.vx += dx / d * 0.08; q.vy += dy / d * 0.08; }
                }
                q.vx = q.vx * 0.98 + Math.sin(q.y * 0.05 + t / 300) * 0.03;
                q.vy = q.vy * 0.98 - 0.01;
                q.x += q.vx;
                q.y += q.vy;
                q.vie -= 0.008;
                if (q.vie <= 0) return false;
                ctx.fillStyle = "rgba(255, " + Math.round(140 + 100 * q.vie) + ", 60, " + q.vie + ")";
                ctx.beginPath();
                ctx.arc(q.x, q.y, q.r, 0, Math.PI * 2);
                ctx.fill();
                return true;
            });
            if (e.etincelles.length > 300) e.etincelles.splice(0, e.etincelles.length - 300);

            // Lucioles
            e.lucioles.forEach(function (lu) {
                lu.cap += f.hasard(-0.2, 0.2);
                lu.x += Math.cos(lu.cap) * 0.5;
                lu.y += Math.sin(lu.cap) * 0.3;
                if (lu.y < H * 0.4) lu.cap = Math.PI / 2;
                if (lu.y > H - HAUTEUR_SOL) lu.cap = -Math.PI / 2;
                if (lu.x < 0) lu.x = W;
                if (lu.x > W) lu.x = 0;
                lu.phase += 0.04;
                var a = Math.max(0, Math.sin(lu.phase));
                var lg2 = ctx.createRadialGradient(lu.x, lu.y, 0, lu.x, lu.y, 8);
                lg2.addColorStop(0, "rgba(220, 255, 120, " + a + ")");
                lg2.addColorStop(1, "rgba(220, 255, 120, 0)");
                ctx.fillStyle = lg2;
                ctx.fillRect(lu.x - 8, lu.y - 8, 16, 16);
            });
            ctx.globalCompositeOperation = "source-over";
            p.vx *= 0.6;
            p.vy *= 0.6;
        }
    };
})());
