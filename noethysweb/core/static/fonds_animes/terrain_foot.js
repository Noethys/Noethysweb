/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Terrain de foot » : vue du dessus d'une pelouse rayée avec ses lignes et ses buts ;
 *  un ballon roule tranquillement sur le terrain.
 *  Interaction : le ballon colle au pointeur comme lors d'un dribble ; un clic tire vers le but le plus proche.
 *  Un but marqué fait gonfler le filet et pleuvoir des confettis.
 */

NoethysFondsAnimes.Enregistrer("terrain_foot", (function () {
    var HAUTEUR_BORD = 38;
    var COULEURS_CONFETTIS = ["#F5C518", "#E8434F", "#2E86DE", "#FFFFFF", "#FF8A2B"];

    function Dessiner_ballon(ctx, b) {
        var r = b.r;
        ctx.save();
        ctx.translate(b.x, b.y);
        ctx.fillStyle = "rgba(0, 0, 0, 0.25)";
        ctx.beginPath();
        ctx.ellipse(r * 0.35, r * 0.45, r, r * 0.8, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.rotate(b.angle);
        ctx.fillStyle = "#FFFFFF";
        ctx.beginPath();
        ctx.arc(0, 0, r, 0, Math.PI * 2);
        ctx.fill();
        ctx.save();
        ctx.clip();
        ctx.fillStyle = "#222222";
        function Pentagone(cx, cy, s) {
            ctx.beginPath();
            for (var k = 0; k < 5; k++) {
                var a = -Math.PI / 2 + k * Math.PI * 2 / 5;
                if (k === 0) ctx.moveTo(cx + Math.cos(a) * s, cy + Math.sin(a) * s); else ctx.lineTo(cx + Math.cos(a) * s, cy + Math.sin(a) * s);
            }
            ctx.closePath();
            ctx.fill();
        }
        Pentagone(0, 0, r * 0.32);
        for (var k = 0; k < 5; k++) {
            var a = -Math.PI / 2 + k * Math.PI * 2 / 5 + Math.PI / 5;
            Pentagone(Math.cos(a) * r * 0.85, Math.sin(a) * r * 0.85, r * 0.3);
        }
        ctx.restore();
        ctx.rotate(-b.angle);
        var volume = ctx.createRadialGradient(-r * 0.3, -r * 0.3, r * 0.1, 0, 0, r);
        volume.addColorStop(0, "rgba(255, 255, 255, 0.3)");
        volume.addColorStop(1, "rgba(0, 0, 0, 0.3)");
        ctx.fillStyle = volume;
        ctx.beginPath();
        ctx.arc(0, 0, r, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
    }

    return {
        init: function (f) {
            var e = f.etat;
            var H = f.hauteur - HAUTEUR_BORD;
            e.terrain = {x: 30, y: 24, l: f.largeur - 60, h: H - 48};
            e.ballon = {x: f.largeur * 0.3, y: H * 0.6, vx: 1.2, vy: -0.6, r: Math.max(11, Math.min(16, f.hauteur / 50)), angle: 0};
            e.confettis = [];
            e.filets = [0, 0];
            e.score = [0, 0];
            e.annonce = 0;
            e.pause = 0;
            e.errance = f.hasard(0, 6);
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat, te = e.terrain, b = e.ballon;
            var W = f.largeur, H = f.hauteur;

            // Pelouse rayée
            var bandes = 12, lb = W / bandes;
            for (var i = 0; i < bandes; i++) {
                ctx.fillStyle = i % 2 ? "#4FA84A" : "#46A040";
                ctx.fillRect(i * lb, 0, lb + 1, H);
            }
            // Lignes du terrain
            var cx = te.x + te.l / 2, cy = te.y + te.h / 2;
            var hb = Math.min(te.h * 0.6, 260), lsurface = Math.min(te.l * 0.13, 150);
            var hbut = Math.min(te.h * 0.26, 120);
            ctx.strokeStyle = "rgba(255, 255, 255, 0.85)";
            ctx.lineWidth = 3;
            ctx.strokeRect(te.x, te.y, te.l, te.h);
            ctx.beginPath();
            ctx.moveTo(cx, te.y); ctx.lineTo(cx, te.y + te.h);
            ctx.moveTo(cx + Math.min(te.h * 0.18, 80), cy);
            ctx.arc(cx, cy, Math.min(te.h * 0.18, 80), 0, Math.PI * 2);
            ctx.stroke();
            ctx.strokeRect(te.x, cy - hb / 2, lsurface, hb);
            ctx.strokeRect(te.x + te.l - lsurface, cy - hb / 2, lsurface, hb);
            ctx.strokeRect(te.x, cy - hb * 0.25, lsurface * 0.4, hb * 0.5);
            ctx.strokeRect(te.x + te.l - lsurface * 0.4, cy - hb * 0.25, lsurface * 0.4, hb * 0.5);
            ctx.fillStyle = "rgba(255, 255, 255, 0.85)";
            [[cx, cy], [te.x + lsurface * 0.75, cy], [te.x + te.l - lsurface * 0.75, cy]].forEach(function (pt) {
                ctx.beginPath();
                ctx.arc(pt[0], pt[1], 3, 0, Math.PI * 2);
                ctx.fill();
            });

            // Buts avec filets (qui gonflent après un but)
            var buts = [{x: te.x, sens: -1}, {x: te.x + te.l, sens: 1}];
            buts.forEach(function (but, i) {
                e.filets[i] *= 0.95;
                var profondeur = 22 + e.filets[i] * 18;
                ctx.fillStyle = "rgba(255, 255, 255, 0.18)";
                ctx.beginPath();
                ctx.moveTo(but.x, cy - hbut / 2);
                ctx.quadraticCurveTo(but.x + but.sens * profondeur * 1.3, cy, but.x, cy + hbut / 2);
                ctx.closePath();
                ctx.fill();
                ctx.strokeStyle = "rgba(255, 255, 255, 0.45)";
                ctx.lineWidth = 1;
                ctx.beginPath();
                for (var k = 1; k < 6; k++) {
                    var yk = cy - hbut / 2 + hbut * k / 6;
                    ctx.moveTo(but.x, yk);
                    ctx.lineTo(but.x + but.sens * profondeur * (1 - Math.abs(k / 6 - 0.5) * 0.8), yk);
                }
                ctx.stroke();
                ctx.strokeStyle = "#FFFFFF";
                ctx.lineWidth = 5;
                ctx.beginPath();
                ctx.moveTo(but.x, cy - hbut / 2);
                ctx.lineTo(but.x, cy + hbut / 2);
                ctx.stroke();
            });

            // Clic : tir vers le but le plus proche
            if (p.clic) {
                p.clic = false;
                var cible = b.x < cx ? buts[0] : buts[1];
                var dx = cible.x - b.x, dy = cy + f.hasard(-hbut * 0.35, hbut * 0.35) - b.y, d = Math.sqrt(dx * dx + dy * dy) || 1;
                b.vx = dx / d * 16;
                b.vy = dy / d * 16;
                e.pause = 0;
            }

            // Dribble : le ballon suit le pointeur ; sinon il roule tout seul
            if (e.pause > 0) {
                e.pause -= 1;
                if (e.pause === 0) { b.x = cx; b.y = cy; b.vx = f.hasard(-1, 1); b.vy = f.hasard(-1, 1); }
            } else {
                if (p.actif) {
                    var px = p.x - b.x, py = p.y - b.y, pd = Math.sqrt(px * px + py * py);
                    if (pd < 220 && pd > b.r * 2) {
                        b.vx += px / pd * 0.35;
                        b.vy += py / pd * 0.35;
                    }
                } else {
                    e.errance += f.hasard(-0.05, 0.05);
                    b.vx += Math.cos(e.errance) * 0.03;
                    b.vy += Math.sin(e.errance) * 0.03;
                }
                b.vx *= 0.975;
                b.vy *= 0.975;
                b.x += b.vx;
                b.y += b.vy;
                b.angle += Math.sqrt(b.vx * b.vx + b.vy * b.vy) / b.r * (b.vx >= 0 ? 1 : -1);
                // But ?
                buts.forEach(function (but, i) {
                    var dedans = but.sens < 0 ? b.x - b.r < but.x : b.x + b.r > but.x;
                    if (dedans && Math.abs(b.y - cy) < hbut / 2 - b.r * 0.5) {
                        e.filets[i] = 1;
                        e.score[i === 0 ? 1 : 0] += 1;
                        e.annonce = 1;
                        e.pause = 90;
                        b.x = but.x + but.sens * 12;
                        b.vx = b.vy = 0;
                        for (var c = 0; c < 80; c++) {
                            e.confettis.push({x: but.x, y: cy + f.hasard(-hbut / 2, hbut / 2), vx: -but.sens * f.hasard(1, 7), vy: f.hasard(-4, 4),
                                              couleur: f.choisir(COULEURS_CONFETTIS), angle: f.hasard(0, 6), va: f.hasard(-0.3, 0.3), vie: 1});
                        }
                    }
                });
                // Rebonds sur les bords du terrain (hors des buts)
                if (e.pause === 0) {
                    if (b.x - b.r < te.x) { b.x = te.x + b.r; b.vx = Math.abs(b.vx) * 0.7; }
                    if (b.x + b.r > te.x + te.l) { b.x = te.x + te.l - b.r; b.vx = -Math.abs(b.vx) * 0.7; }
                    if (b.y - b.r < te.y) { b.y = te.y + b.r; b.vy = Math.abs(b.vy) * 0.7; }
                    if (b.y + b.r > te.y + te.h) { b.y = te.y + te.h - b.r; b.vy = -Math.abs(b.vy) * 0.7; }
                }
            }
            Dessiner_ballon(ctx, b);

            // Confettis
            e.confettis = e.confettis.filter(function (c) {
                c.vx *= 0.97;
                c.vy = c.vy * 0.97 + 0.05;
                c.x += c.vx;
                c.y += c.vy;
                c.angle += c.va;
                c.vie -= 0.01;
                if (c.vie <= 0) return false;
                ctx.save();
                ctx.globalAlpha = c.vie;
                ctx.translate(c.x, c.y);
                ctx.rotate(c.angle);
                ctx.fillStyle = c.couleur;
                ctx.fillRect(-4, -2, 8, 4);
                ctx.restore();
                return true;
            });
            if (e.annonce > 0) {
                e.annonce -= 0.012;
                ctx.save();
                ctx.globalAlpha = Math.min(1, e.annonce * 2);
                ctx.font = "900 " + Math.round(Math.min(64, W / 14)) + "px sans-serif";
                ctx.textAlign = "center";
                ctx.lineWidth = 6;
                ctx.strokeStyle = "rgba(0, 60, 20, 0.6)";
                var ty = te.y + te.h * 0.2 - (1 - e.annonce) * 20;
                ctx.strokeText("BUT !", W * (b.x < cx ? 0.22 : 0.78), ty);
                ctx.fillStyle = "#FFFFFF";
                ctx.fillText("BUT !", W * (b.x < cx ? 0.22 : 0.78), ty);
                ctx.restore();
            }

            // Bord du stade
            ctx.fillStyle = "#1E4A26";
            ctx.fillRect(0, H - HAUTEUR_BORD, W, HAUTEUR_BORD);
            p.vx *= 0.6;
            p.vy *= 0.6;
        }
    };
})());
