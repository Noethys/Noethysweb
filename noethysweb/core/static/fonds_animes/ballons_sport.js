/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Ballons de sport » : dans un gymnase, des ballons de football, basket, volley, rugby et des balles
 *  de tennis rebondissent sur le parquet et contre les murs.
 *  Interaction : le pointeur frappe les ballons qu'il touche ; un clic lance un nouveau ballon.
 */

NoethysFondsAnimes.Enregistrer("ballons_sport", (function () {
    var TYPES = ["football", "basket", "tennis", "volley", "rugby"];
    var NBRE_MAX = 26;
    var HAUTEUR_SOL = 44;
    var GRAVITE = 0.32;

    function Nouveau_ballon(f, x, y, type) {
        var echelle = Math.min(1.3, Math.max(0.75, f.hauteur / 800));
        type = type || f.choisir(TYPES);
        var r = (type === "tennis" ? f.hasard(12, 15) : f.hasard(24, 34)) * echelle;
        return {x: x !== undefined ? x : f.hasard(r, f.largeur - r), y: y !== undefined ? y : f.hasard(-300, f.hauteur * 0.5),
                vx: f.hasard(-3, 3), vy: f.hasard(-2, 2), r: r, type: type, angle: f.hasard(0, 6), vie: 1, disparait: false};
    }

    function Dessiner_ballon(ctx, b) {
        var r = b.r;
        ctx.save();
        ctx.translate(b.x, b.y);
        ctx.globalAlpha = b.vie;
        ctx.rotate(b.angle);
        ctx.lineWidth = Math.max(1.2, r * 0.07);
        if (b.type === "rugby") {
            ctx.fillStyle = "#A0522D";
            ctx.beginPath();
            ctx.ellipse(0, 0, r * 1.15, r * 0.75, 0, 0, Math.PI * 2);
            ctx.fill();
            ctx.strokeStyle = "#FFFFFF";
            ctx.beginPath();
            ctx.moveTo(-r * 0.4, 0); ctx.lineTo(r * 0.4, 0);
            for (var i = -2; i <= 2; i++) { ctx.moveTo(i * r * 0.16, -r * 0.12); ctx.lineTo(i * r * 0.16, r * 0.12); }
            ctx.stroke();
            ctx.strokeStyle = "rgba(60, 25, 10, 0.5)";
            ctx.beginPath();
            ctx.ellipse(0, 0, r * 1.15, r * 0.3, 0, Math.PI * 1.15, Math.PI * 1.85);
            ctx.stroke();
        } else {
            var fond = {football: "#FFFFFF", basket: "#E8761E", tennis: "#D4E63A", volley: "#FFFFFF"}[b.type];
            ctx.fillStyle = fond;
            ctx.beginPath();
            ctx.arc(0, 0, r, 0, Math.PI * 2);
            ctx.fill();
            ctx.save();
            ctx.clip();
            if (b.type === "football") {
                ctx.fillStyle = "#222222";
                var pentagone = function (cx, cy, s) {
                    ctx.beginPath();
                    for (var k = 0; k < 5; k++) {
                        var a = -Math.PI / 2 + k * Math.PI * 2 / 5;
                        if (k === 0) ctx.moveTo(cx + Math.cos(a) * s, cy + Math.sin(a) * s); else ctx.lineTo(cx + Math.cos(a) * s, cy + Math.sin(a) * s);
                    }
                    ctx.closePath();
                    ctx.fill();
                };
                pentagone(0, 0, r * 0.32);
                for (var k = 0; k < 5; k++) {
                    var a = -Math.PI / 2 + k * Math.PI * 2 / 5 + Math.PI / 5;
                    pentagone(Math.cos(a) * r * 0.85, Math.sin(a) * r * 0.85, r * 0.3);
                }
                ctx.strokeStyle = "#444444";
                ctx.lineWidth = r * 0.04;
                ctx.beginPath();
                for (var m = 0; m < 5; m++) {
                    var a2 = -Math.PI / 2 + m * Math.PI * 2 / 5;
                    ctx.moveTo(Math.cos(a2) * r * 0.32, Math.sin(a2) * r * 0.32);
                    ctx.lineTo(Math.cos(a2) * r * 0.62, Math.sin(a2) * r * 0.62);
                }
                ctx.stroke();
            } else if (b.type === "basket") {
                ctx.strokeStyle = "#3A1E0A";
                ctx.beginPath();
                ctx.moveTo(-r, 0); ctx.lineTo(r, 0);
                ctx.moveTo(0, -r); ctx.lineTo(0, r);
                ctx.moveTo(-r * 0.7, -r * 0.75); ctx.quadraticCurveTo(-r * 0.15, 0, -r * 0.7, r * 0.75);
                ctx.moveTo(r * 0.7, -r * 0.75); ctx.quadraticCurveTo(r * 0.15, 0, r * 0.7, r * 0.75);
                ctx.stroke();
            } else if (b.type === "tennis") {
                ctx.strokeStyle = "#FFFFFF";
                ctx.lineWidth = r * 0.12;
                ctx.beginPath();
                ctx.arc(-r * 1.1, 0, r * 0.85, -0.9, 0.9);
                ctx.moveTo(r * 1.1 - r * 0.85 * Math.cos(0.9), -r * 0.85 * Math.sin(0.9));
                ctx.arc(r * 1.1, 0, r * 0.85, Math.PI + 0.9, Math.PI - 0.9, true);
                ctx.stroke();
            } else {
                // Volley : trois bandes de couleur
                [["#2E6FD8", 0], ["#F5C518", Math.PI * 2 / 3]].forEach(function (c) {
                    ctx.fillStyle = c[0];
                    ctx.save();
                    ctx.rotate(c[1]);
                    ctx.beginPath();
                    ctx.moveTo(0, 0);
                    ctx.quadraticCurveTo(r * 0.6, -r * 0.4, r * 1.1, -r * 0.2);
                    ctx.lineTo(r * 1.1, r * 0.5);
                    ctx.quadraticCurveTo(r * 0.5, r * 0.2, 0, 0);
                    ctx.fill();
                    ctx.restore();
                });
                ctx.strokeStyle = "rgba(0, 0, 0, 0.25)";
                ctx.lineWidth = r * 0.04;
                ctx.beginPath();
                for (var v = 0; v < 3; v++) {
                    ctx.save();
                    ctx.rotate(v * Math.PI * 2 / 3);
                    ctx.moveTo(0, 0);
                    ctx.quadraticCurveTo(r * 0.6, -r * 0.4, r * 1.1, -r * 0.2);
                    ctx.restore();
                }
                ctx.stroke();
            }
            ctx.restore();
            // Ombre et reflet pour le volume
            var volume = ctx.createRadialGradient(-r * 0.35, -r * 0.35, r * 0.1, 0, 0, r);
            volume.addColorStop(0, "rgba(255, 255, 255, 0.35)");
            volume.addColorStop(0.6, "rgba(255, 255, 255, 0)");
            volume.addColorStop(1, "rgba(0, 0, 0, 0.25)");
            ctx.rotate(-b.angle);
            ctx.fillStyle = volume;
            ctx.beginPath();
            ctx.arc(0, 0, r, 0, Math.PI * 2);
            ctx.fill();
        }
        ctx.restore();
    }

    return {
        init: function (f) {
            var e = f.etat;
            var nbre = Math.round(Math.min(16, Math.max(7, f.largeur / 110)));
            e.ballons = [];
            for (var i = 0; i < nbre; i++) e.ballons.push(Nouveau_ballon(f, undefined, undefined, TYPES[i % TYPES.length]));
            e.relance = 120;
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat;
            var H = f.hauteur, W = f.largeur, sol = H - HAUTEUR_SOL;

            // Mur du gymnase et parquet
            var mur = ctx.createLinearGradient(0, 0, 0, sol);
            mur.addColorStop(0, "#DCE8F2");
            mur.addColorStop(1, "#F2EBDD");
            ctx.fillStyle = mur;
            ctx.fillRect(0, 0, W, sol);
            ctx.fillStyle = "rgba(120, 150, 180, 0.12)";
            for (var x = 0; x < W; x += 120) ctx.fillRect(x, 0, 4, sol);
            ctx.fillStyle = "#2E6FD8";
            ctx.globalAlpha = 0.18;
            ctx.fillRect(0, sol - 70, W, 8);
            ctx.globalAlpha = 1;
            ctx.fillStyle = "#B97A3E";
            ctx.fillRect(0, sol, W, HAUTEUR_SOL);
            ctx.strokeStyle = "rgba(70, 35, 10, 0.35)";
            ctx.lineWidth = 1;
            ctx.beginPath();
            for (var y = sol + 11; y < H; y += 11) { ctx.moveTo(0, y); ctx.lineTo(W, y); }
            for (var j = 0; j < W; j += 90) { var dec = (j / 90) % 2 ? 45 : 0; ctx.moveTo(j + dec, sol); ctx.lineTo(j + dec, sol + 11); ctx.moveTo(j + 30, sol + 11); ctx.lineTo(j + 30, sol + 22); }
            ctx.stroke();
            ctx.fillStyle = "#8A5428";
            ctx.fillRect(0, sol + 22, W, HAUTEUR_SOL - 22);

            if (p.clic) {
                p.clic = false;
                var nouveau = Nouveau_ballon(f, p.x, p.y);
                nouveau.vy = -f.hasard(8, 12);
                nouveau.vx = f.hasard(-4, 4);
                e.ballons.push(nouveau);
                var actifs = e.ballons.filter(function (b) { return !b.disparait; });
                if (actifs.length > NBRE_MAX) actifs[0].disparait = true;
            }

            // Des ballons repartent régulièrement pour garder de la vie
            e.relance -= 1;
            if (e.relance <= 0) {
                var b0 = f.choisir(e.ballons);
                if (b0 && b0.y > sol - b0.r - 5) { b0.vy = -f.hasard(9, 14); b0.vx = f.hasard(-5, 5); }
                e.relance = f.hasard(60, 160);
            }

            var ballons = e.ballons;
            ballons.forEach(function (b) {
                b.vy += GRAVITE;
                if (p.actif) {
                    var dx = b.x - p.x, dy = b.y - p.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < b.r + 25 && d > 0) {
                        b.vx += dx / d * 2 + p.vx * 0.4;
                        b.vy += dy / d * 2 + p.vy * 0.4 - 1;
                    }
                }
                b.vx *= 0.997;
                b.x += b.vx;
                b.y += b.vy;
                var rebond = b.type === "tennis" ? 0.82 : (b.type === "rugby" ? 0.55 : 0.72);
                if (b.y + b.r > sol) {
                    b.y = sol - b.r;
                    b.vy = -Math.abs(b.vy) * rebond;
                    b.vx *= 0.97;
                    // Rebond imprévisible du ballon de rugby
                    if (b.type === "rugby" && Math.abs(b.vy) > 2) b.vx += f.hasard(-2, 2);
                    if (Math.abs(b.vy) < 1) b.vy = 0;
                }
                if (b.y - b.r < 0 && b.vy < 0) { b.y = b.r; b.vy = -b.vy * 0.7; }
                if (b.x - b.r < 0) { b.x = b.r; b.vx = Math.abs(b.vx) * 0.8; }
                if (b.x + b.r > W) { b.x = W - b.r; b.vx = -Math.abs(b.vx) * 0.8; }
                b.angle += b.vx / b.r;
            });
            for (var i = 0; i < ballons.length; i++) {
                for (var k = i + 1; k < ballons.length; k++) {
                    var a = ballons[i], c = ballons[k];
                    var dx2 = c.x - a.x, dy2 = c.y - a.y, d2 = Math.sqrt(dx2 * dx2 + dy2 * dy2), mini = a.r + c.r;
                    if (d2 < mini && d2 > 0) {
                        var nx = dx2 / d2, ny = dy2 / d2, ch = (mini - d2) / 2;
                        a.x -= nx * ch; a.y -= ny * ch; c.x += nx * ch; c.y += ny * ch;
                        var vrel = (c.vx - a.vx) * nx + (c.vy - a.vy) * ny;
                        if (vrel < 0) {
                            var imp = -vrel * 0.9;
                            a.vx -= nx * imp; a.vy -= ny * imp; c.vx += nx * imp; c.vy += ny * imp;
                        }
                    }
                }
            }
            e.ballons = ballons.filter(function (b) { if (b.disparait) b.vie -= 0.03; return b.vie > 0; });

            // Ombres puis ballons
            ctx.fillStyle = "rgba(60, 30, 10, 0.25)";
            e.ballons.forEach(function (b) {
                var h = sol - b.y - b.r;
                if (h > 250) return;
                ctx.beginPath();
                ctx.ellipse(b.x, sol + 2, b.r * (1 - h / 350), b.r * 0.15, 0, 0, Math.PI * 2);
                ctx.fill();
            });
            e.ballons.forEach(function (b) { Dessiner_ballon(ctx, b); });
            p.vx *= 0.6;
            p.vy *= 0.6;
        }
    };
})());
