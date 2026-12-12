/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Fruits rebondissants » (repas) : des pommes, oranges, citrons, fraises et tomates tombent,
 *  rebondissent et s'entassent sur une étagère en bois.
 *  Interaction : un geste du pointeur bouscule et projette les fruits ; un clic fait tomber un nouveau fruit.
 */

NoethysFondsAnimes.Enregistrer("fruits_rebondissants", (function () {
    var TYPES = ["pomme", "orange", "citron", "fraise", "tomate", "pomme_verte", "prune"];
    var NBRE_MAX = 45;
    var HAUTEUR_ETAGERE = 46;
    var GRAVITE = 0.35;

    function Nouveau_fruit(f, x, y) {
        var echelle = Math.min(1.3, Math.max(0.75, f.hauteur / 800));
        return {
            x: x !== undefined ? x : f.hasard(40, f.largeur - 40), y: y !== undefined ? y : f.hasard(-400, -40),
            vx: f.hasard(-1, 1), vy: 0, r: f.hasard(18, 30) * echelle,
            type: f.choisir(TYPES), angle: f.hasard(-0.5, 0.5), va: 0, vie: 1, disparait: false
        };
    }

    function Dessiner_fruit(ctx, fr) {
        var r = fr.r;
        ctx.save();
        ctx.translate(fr.x, fr.y);
        ctx.rotate(fr.angle);
        ctx.globalAlpha = fr.vie;
        var couleurs = {pomme: ["#E5383B", "#B21E2F"], pomme_verte: ["#8BC34A", "#5E8F2A"], orange: ["#FF9F1C", "#E07A00"],
                        citron: ["#FFE14D", "#E3B800"], tomate: ["#F05A3C", "#C2361E"], fraise: ["#F0384F", "#B3162E"], prune: ["#8E4FB8", "#5E2D82"]}[fr.type];
        var degrade = ctx.createRadialGradient(-r * 0.35, -r * 0.35, r * 0.1, 0, 0, r);
        degrade.addColorStop(0, couleurs[0]);
        degrade.addColorStop(1, couleurs[1]);
        ctx.fillStyle = degrade;
        ctx.beginPath();
        if (fr.type === "citron") ctx.ellipse(0, 0, r * 1.1, r * 0.85, 0, 0, Math.PI * 2);
        else if (fr.type === "fraise") {
            ctx.moveTo(0, r);
            ctx.bezierCurveTo(-r * 1.1, r * 0.2, -r * 1.0, -r * 0.9, 0, -r * 0.75);
            ctx.bezierCurveTo(r * 1.0, -r * 0.9, r * 1.1, r * 0.2, 0, r);
        } else if (fr.type === "pomme" || fr.type === "pomme_verte") {
            ctx.moveTo(0, -r * 0.7);
            ctx.bezierCurveTo(r * 0.5, -r * 1.1, r * 1.15, -r * 0.6, r * 0.95, r * 0.25);
            ctx.bezierCurveTo(r * 0.8, r * 0.95, r * 0.25, r * 1.05, 0, r * 0.85);
            ctx.bezierCurveTo(-r * 0.25, r * 1.05, -r * 0.8, r * 0.95, -r * 0.95, r * 0.25);
            ctx.bezierCurveTo(-r * 1.15, -r * 0.6, -r * 0.5, -r * 1.1, 0, -r * 0.7);
        } else ctx.arc(0, 0, r, 0, Math.PI * 2);
        ctx.fill();
        // Détails
        if (fr.type === "fraise") {
            ctx.fillStyle = "#FFE680";
            for (var i = 0; i < 9; i++) {
                ctx.beginPath();
                ctx.ellipse(((i % 3) - 1) * r * 0.42, -r * 0.25 + Math.floor(i / 3) * r * 0.38, r * 0.05, r * 0.08, 0, 0, Math.PI * 2);
                ctx.fill();
            }
            ctx.fillStyle = "#3E9B3A";
            ctx.beginPath();
            for (var k = 0; k < 5; k++) {
                var a = -Math.PI / 2 + (k - 2) * 0.55;
                ctx.moveTo(0, -r * 0.75);
                ctx.lineTo(Math.cos(a - 0.2) * r * 0.25, -r * 0.75 + Math.sin(a - 0.2) * r * 0.25 + r * 0.2);
                ctx.lineTo(Math.cos(a) * r * 0.5, -r * 0.75 + Math.sin(a) * r * 0.1 + r * 0.3);
                ctx.closePath();
            }
            ctx.fill();
        } else if (fr.type === "orange" || fr.type === "citron") {
            ctx.fillStyle = "rgba(255, 255, 255, 0.25)";
            for (var j = 0; j < 7; j++) {
                ctx.beginPath();
                ctx.arc(Math.cos(j * 2.4) * r * 0.55, Math.sin(j * 2.4) * r * 0.5, r * 0.05, 0, Math.PI * 2);
                ctx.fill();
            }
            ctx.fillStyle = "#4E7A2A";
            ctx.beginPath();
            ctx.arc(fr.type === "citron" ? r * 1.05 : 0, fr.type === "citron" ? 0 : -r * 0.95, r * 0.1, 0, Math.PI * 2);
            ctx.fill();
        } else if (fr.type === "tomate") {
            ctx.fillStyle = "#3E9B3A";
            ctx.beginPath();
            for (var m = 0; m < 5; m++) {
                var b = m / 5 * Math.PI * 2;
                ctx.moveTo(0, -r * 0.85);
                ctx.lineTo(Math.cos(b) * r * 0.45, -r * 0.85 + Math.sin(b) * r * 0.25);
            }
            ctx.lineWidth = r * 0.12;
            ctx.strokeStyle = "#3E9B3A";
            ctx.lineCap = "round";
            ctx.stroke();
        } else {
            // Queue et feuille (pommes, prune)
            ctx.strokeStyle = "#6B4423";
            ctx.lineWidth = r * 0.1;
            ctx.lineCap = "round";
            ctx.beginPath();
            ctx.moveTo(0, -r * 0.7);
            ctx.quadraticCurveTo(r * 0.05, -r * 1.05, r * 0.15, -r * 1.15);
            ctx.stroke();
            if (fr.type !== "prune") {
                ctx.fillStyle = "#4CAF50";
                ctx.beginPath();
                ctx.ellipse(r * 0.38, -r * 0.98, r * 0.28, r * 0.12, -0.5, 0, Math.PI * 2);
                ctx.fill();
            }
        }
        // Reflet
        ctx.fillStyle = "rgba(255, 255, 255, 0.35)";
        ctx.beginPath();
        ctx.ellipse(-r * 0.4, -r * 0.35, r * 0.18, r * 0.1, -0.7, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
    }

    return {
        images_figees: 400,

        init: function (f) {
            var e = f.etat;
            var nbre = Math.round(Math.min(30, Math.max(12, f.largeur / 50)));
            e.fruits = [];
            for (var i = 0; i < nbre; i++) e.fruits.push(Nouveau_fruit(f));
            e.relance = 300;
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat;
            var H = f.hauteur, W = f.largeur, sol = H - HAUTEUR_ETAGERE;

            var fond = ctx.createLinearGradient(0, 0, 0, H);
            fond.addColorStop(0, "#FFF4DC");
            fond.addColorStop(1, "#FCE3C0");
            ctx.fillStyle = fond;
            ctx.fillRect(0, 0, W, H);
            // Carrelage de cuisine discret
            ctx.strokeStyle = "rgba(200, 150, 100, 0.15)";
            ctx.lineWidth = 1;
            ctx.beginPath();
            for (var x = 0; x < W; x += 60) { ctx.moveTo(x, 0); ctx.lineTo(x, sol); }
            for (var y = 0; y < sol; y += 60) { ctx.moveTo(0, y); ctx.lineTo(W, y); }
            ctx.stroke();

            if (p.clic) {
                p.clic = false;
                var nouveau = Nouveau_fruit(f, p.x, p.y);
                nouveau.vy = -3;
                e.fruits.push(nouveau);
                // Trop de fruits : les plus anciens s'effacent
                var vivants = e.fruits.filter(function (fr) { return !fr.disparait; });
                if (vivants.length > NBRE_MAX) vivants[0].disparait = true;
            }

            // De temps en temps, un fruit saute tout seul
            e.relance -= 1;
            if (e.relance <= 0 && e.fruits.length) {
                var saut = f.choisir(e.fruits);
                saut.vy = -f.hasard(6, 10);
                saut.vx = f.hasard(-3, 3);
                saut.va = f.hasard(-0.2, 0.2);
                e.relance = f.hasard(200, 450);
            }

            // Physique : gravité, rebonds, pointeur
            var fruits = e.fruits;
            fruits.forEach(function (fr) {
                fr.vy += GRAVITE;
                if (p.actif) {
                    var dx = fr.x - p.x, dy = fr.y - p.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < fr.r + 30 && d > 0) {
                        fr.vx += dx / d * 1.2 + p.vx * 0.25;
                        fr.vy += dy / d * 1.2 + p.vy * 0.25;
                        fr.va += p.vx * 0.01;
                    }
                }
                fr.vx *= 0.995;
                fr.x += fr.vx;
                fr.y += fr.vy;
                fr.angle += fr.va;
                if (fr.y + fr.r > sol) {
                    fr.y = sol - fr.r;
                    fr.vy *= -0.45;
                    fr.vx *= 0.9;
                    fr.va = fr.vx / fr.r;
                    if (Math.abs(fr.vy) < 0.8) fr.vy = 0;
                }
                if (fr.x - fr.r < 0) { fr.x = fr.r; fr.vx = Math.abs(fr.vx) * 0.6; }
                if (fr.x + fr.r > W) { fr.x = W - fr.r; fr.vx = -Math.abs(fr.vx) * 0.6; }
            });
            // Collisions entre fruits
            for (var i = 0; i < fruits.length; i++) {
                for (var j = i + 1; j < fruits.length; j++) {
                    var a = fruits[i], b = fruits[j];
                    var dx = b.x - a.x, dy = b.y - a.y, d = Math.sqrt(dx * dx + dy * dy), mini = (a.r + b.r) * 0.92;
                    if (d < mini && d > 0) {
                        var nx = dx / d, ny = dy / d, chevauchement = (mini - d) / 2;
                        a.x -= nx * chevauchement; a.y -= ny * chevauchement;
                        b.x += nx * chevauchement; b.y += ny * chevauchement;
                        var vrel = (b.vx - a.vx) * nx + (b.vy - a.vy) * ny;
                        if (vrel < 0) {
                            var impulsion = -vrel * 0.75;
                            a.vx -= nx * impulsion; a.vy -= ny * impulsion;
                            b.vx += nx * impulsion; b.vy += ny * impulsion;
                        }
                    }
                }
            }
            e.fruits = fruits.filter(function (fr) {
                if (fr.disparait) fr.vie -= 0.03;
                return fr.vie > 0;
            });

            // Étagère en bois
            ctx.fillStyle = "#7A4A26";
            ctx.fillRect(0, sol, W, HAUTEUR_ETAGERE);
            ctx.fillStyle = "#9A6236";
            ctx.fillRect(0, sol, W, 8);
            ctx.strokeStyle = "rgba(60, 30, 10, 0.25)";
            ctx.beginPath();
            for (var v = 0; v < W; v += 140) { ctx.moveTo(v, sol + 14); ctx.quadraticCurveTo(v + 70, sol + 20, v + 140, sol + 14); }
            ctx.stroke();
            // Ombres puis fruits
            ctx.fillStyle = "rgba(90, 50, 20, 0.18)";
            e.fruits.forEach(function (fr) {
                var hauteur = sol - fr.y - fr.r;
                if (hauteur > 200) return;
                ctx.beginPath();
                ctx.ellipse(fr.x, sol, fr.r * (1 - hauteur / 300), fr.r * 0.18, 0, 0, Math.PI * 2);
                ctx.fill();
            });
            e.fruits.forEach(function (fr) { Dessiner_fruit(ctx, fr); });
            p.vx *= 0.6;
            p.vy *= 0.6;
        }
    };
})());
