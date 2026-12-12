/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Notes volantes » (musique) : une portée ondule en bas de l'écran et laisse s'envoler
 *  des notes de musique colorées qui montent en se balançant.
 *  Interaction : les notes tourbillonnent autour du pointeur et la portée se soulève sous lui ;
 *  un clic fait jaillir une gerbe de notes.
 */

NoethysFondsAnimes.Enregistrer("notes_volantes", (function () {
    var COULEURS = ["#FFD45A", "#FF8AD8", "#7FE3FF", "#B9F27C", "#FFFFFF", "#FFA36B"];
    var FORMES = ["noire", "croche", "double", "blanche"];
    var NBRE_MAX = 140;

    function Nouvelle_note(f, x, y) {
        return {
            x: x, y: y, vx: f.hasard(-0.3, 0.3), vy: -f.hasard(0.4, 1.1),
            taille: f.hasard(10, 20), forme: f.choisir(FORMES), couleur: f.choisir(COULEURS),
            angle: f.hasard(-0.3, 0.3), va: f.hasard(-0.01, 0.01), phase: f.hasard(0, 6), vie: 1
        };
    }

    function Dessiner_note(ctx, n) {
        var s = n.taille;
        ctx.save();
        ctx.translate(n.x, n.y);
        ctx.rotate(n.angle);
        ctx.globalAlpha = n.vie;
        ctx.fillStyle = n.couleur;
        ctx.strokeStyle = n.couleur;
        ctx.lineWidth = Math.max(1.5, s * 0.12);
        ctx.lineCap = "round";
        if (n.forme === "double") {
            // Deux croches liées par une barre
            [[-s * 0.55, 0], [s * 0.55, -s * 0.15]].forEach(function (t) {
                ctx.beginPath();
                ctx.ellipse(t[0], t[1], s * 0.38, s * 0.27, -0.4, 0, Math.PI * 2);
                ctx.fill();
                ctx.beginPath();
                ctx.moveTo(t[0] + s * 0.33, t[1] - s * 0.05);
                ctx.lineTo(t[0] + s * 0.33, t[1] - s * 1.35);
                ctx.stroke();
            });
            ctx.lineWidth = s * 0.25;
            ctx.beginPath();
            ctx.moveTo(-s * 0.22, -s * 1.3);
            ctx.lineTo(s * 0.88, -s * 1.45);
            ctx.stroke();
        } else {
            ctx.beginPath();
            ctx.ellipse(0, 0, s * 0.42, s * 0.3, -0.4, 0, Math.PI * 2);
            if (n.forme === "blanche") {
                ctx.stroke();
            } else ctx.fill();
            ctx.beginPath();
            ctx.moveTo(s * 0.37, -s * 0.05);
            ctx.lineTo(s * 0.37, -s * 1.4);
            ctx.stroke();
            if (n.forme === "croche") {
                ctx.beginPath();
                ctx.moveTo(s * 0.37, -s * 1.4);
                ctx.quadraticCurveTo(s * 1.0, -s * 1.0, s * 0.85, -s * 0.45);
                ctx.stroke();
            }
        }
        ctx.restore();
    }

    return {
        init: function (f) {
            var e = f.etat;
            e.notes = [];
            e.portee_y = f.hauteur * 0.8;
            for (var i = 0; i < 40; i++) {
                var n = Nouvelle_note(f, f.hasard(0, f.largeur), f.hasard(0, e.portee_y));
                n.vie = f.hasard(0.4, 1);
                e.notes.push(n);
            }
            e.soulevement = 0;
            e.soulevement_x = f.largeur / 2;
            e.etincelles = [];
            for (var k = 0; k < f.largeur * f.hauteur / 9000; k++) e.etincelles.push({x: f.hasard(0, f.largeur), y: f.hasard(0, f.hauteur * 0.75), phase: f.hasard(0, 6)});
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat;
            var W = f.largeur, H = f.hauteur, py = e.portee_y, ecart = Math.max(9, Math.min(14, H / 60));

            var fond = ctx.createLinearGradient(0, 0, 0, H);
            fond.addColorStop(0, "#1E1440");
            fond.addColorStop(0.6, "#4A2A78");
            fond.addColorStop(1, "#5A2F7A");
            ctx.fillStyle = fond;
            ctx.fillRect(0, 0, W, H);
            ctx.fillStyle = "#FFFFFF";
            e.etincelles.forEach(function (s) {
                ctx.globalAlpha = 0.2 + 0.25 * Math.sin(t / 700 + s.phase);
                ctx.fillRect(s.x, s.y, 1.5, 1.5);
            });
            ctx.globalAlpha = 1;

            // Portée : cinq lignes qui ondulent, soulevées sous le pointeur
            var pres = p.actif && Math.abs(p.y - py) < 150;
            e.soulevement += ((pres ? 1 : 0) - e.soulevement) * 0.06;
            if (p.actif) e.soulevement_x += (p.x - e.soulevement_x) * 0.15;
            function Y_portee(x, ligne) {
                var d = x - e.soulevement_x;
                return py + (ligne - 2) * ecart + Math.sin(x * 0.006 + t / 900) * 14 + Math.sin(x * 0.013 - t / 1300) * 6
                    - e.soulevement * 40 * Math.exp(-d * d / 12000);
            }
            ctx.strokeStyle = "rgba(255, 255, 255, 0.55)";
            ctx.lineWidth = 1.5;
            for (var l = 0; l < 5; l++) {
                ctx.beginPath();
                for (var x = 0; x <= W + 10; x += 10) {
                    if (x === 0) ctx.moveTo(x, Y_portee(x, l)); else ctx.lineTo(x, Y_portee(x, l));
                }
                ctx.stroke();
            }
            // Barres de mesure
            ctx.beginPath();
            for (var b = 160; b < W; b += 320) {
                ctx.moveTo(b, Y_portee(b, 0));
                ctx.lineTo(b, Y_portee(b, 4));
            }
            ctx.stroke();

            // Les notes naissent sur la portée
            if (Math.random() < 0.12 && e.notes.length < NBRE_MAX) {
                var nx = f.hasard(0, W);
                e.notes.push(Nouvelle_note(f, nx, Y_portee(nx, Math.floor(f.hasard(0, 5)))));
            }
            if (p.clic) {
                p.clic = false;
                for (var k = 0; k < 18; k++) {
                    var nn = Nouvelle_note(f, p.x, p.y);
                    var a = f.hasard(0, Math.PI * 2), v = f.hasard(2, 6);
                    nn.vx = Math.cos(a) * v;
                    nn.vy = Math.sin(a) * v - 1;
                    nn.va = f.hasard(-0.1, 0.1);
                    e.notes.push(nn);
                }
                if (e.notes.length > NBRE_MAX) e.notes.splice(0, e.notes.length - NBRE_MAX);
            }

            // Notes
            e.notes = e.notes.filter(function (n) {
                if (p.actif) {
                    var dx = n.x - p.x, dy = n.y - p.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < 160 && d > 5) {
                        var force = (1 - d / 160) * 0.15;
                        n.vx += -dy / d * force + dx / d * force * 0.4;
                        n.vy += dx / d * force + dy / d * force * 0.4;
                    }
                }
                n.phase += 0.03;
                n.vx = n.vx * 0.97 + Math.sin(n.phase) * 0.02;
                n.vy = n.vy * 0.97 - 0.02;
                n.x += n.vx;
                n.y += n.vy;
                n.angle += n.va + Math.sin(n.phase) * 0.004;
                if (n.y < H * 0.35) n.vie -= 0.006;
                if (n.vie <= 0 || n.y < -40 || n.x < -40 || n.x > W + 40) return false;
                Dessiner_note(ctx, n);
                return true;
            });
            p.vx *= 0.6;
            p.vy *= 0.6;
        }
    };
})());
