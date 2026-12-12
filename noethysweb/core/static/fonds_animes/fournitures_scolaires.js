/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Fournitures scolaires » (rentrée, fond clair) : sur une page de cahier à grands carreaux,
 *  des crayons, gommes, règles, taille-crayons, trombones et pots de colle flottent en tournoyant doucement.
 *  Interaction : le pointeur bouscule les fournitures ; un clic vide une trousse : une gerbe de fournitures
 *  jaillit à cet endroit.
 */

NoethysFondsAnimes.Enregistrer("fournitures_scolaires", (function () {
    var TYPES = ["crayon", "crayon", "gomme", "regle", "taille_crayon", "trombone", "colle", "feutre"];
    var COULEURS_CRAYONS = ["#E8434F", "#2E86DE", "#F5C518", "#4CAF50", "#FF8A2B", "#9C4FC2"];
    var NBRE_MAX = 70;
    var HAUTEUR_BAS = 34;

    function Nouvel_objet(f, x, y) {
        var echelle = Math.min(1.3, Math.max(0.8, f.hauteur / 800));
        return {x: x !== undefined ? x : f.hasard(0, f.largeur), y: y !== undefined ? y : f.hasard(0, f.hauteur),
                vx: f.hasard(-0.3, 0.3), vy: f.hasard(-0.3, 0.3), angle: f.hasard(0, Math.PI * 2), va: f.hasard(-0.006, 0.006),
                type: f.choisir(TYPES), couleur: f.choisir(COULEURS_CRAYONS), taille: f.hasard(0.8, 1.2) * echelle, phase: f.hasard(0, 6)};
    }

    function Dessiner_objet(ctx, o) {
        var s = o.taille;
        ctx.save();
        ctx.translate(o.x, o.y);
        ctx.rotate(o.angle);
        ctx.scale(s, s);
        ctx.shadowColor = "rgba(0, 0, 0, 0.18)";
        ctx.shadowBlur = 6;
        ctx.shadowOffsetY = 3;
        if (o.type === "crayon") {
            ctx.fillStyle = o.couleur;
            ctx.fillRect(-40, -6, 62, 12);
            ctx.shadowBlur = 0;
            ctx.fillStyle = "rgba(255, 255, 255, 0.25)";
            ctx.fillRect(-40, -6, 62, 3);
            ctx.fillStyle = "#F2D3A2";
            ctx.beginPath();
            ctx.moveTo(22, -6); ctx.lineTo(40, 0); ctx.lineTo(22, 6);
            ctx.fill();
            ctx.fillStyle = o.couleur;
            ctx.beginPath();
            ctx.moveTo(34, -2); ctx.lineTo(40, 0); ctx.lineTo(34, 2);
            ctx.fill();
            ctx.fillStyle = "#C0C4CC";
            ctx.fillRect(-46, -6, 6, 12);
            ctx.fillStyle = "#F08FA8";
            ctx.fillRect(-52, -6, 6, 12);
        } else if (o.type === "feutre") {
            ctx.fillStyle = "#F4F4F4";
            ctx.fillRect(-30, -6, 50, 12);
            ctx.shadowBlur = 0;
            ctx.fillStyle = o.couleur;
            ctx.fillRect(-42, -7, 14, 14);
            ctx.fillRect(-20, -6, 30, 3);
            ctx.beginPath();
            ctx.moveTo(20, -5); ctx.lineTo(30, -2); ctx.lineTo(30, 2); ctx.lineTo(20, 5);
            ctx.fill();
        } else if (o.type === "gomme") {
            ctx.fillStyle = "#F7F2E8";
            ctx.fillRect(-18, -10, 36, 20);
            ctx.shadowBlur = 0;
            ctx.fillStyle = "#2E86DE";
            ctx.fillRect(-18, -10, 16, 20);
            ctx.fillStyle = "#FFFFFF";
            ctx.font = "bold 7px sans-serif";
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.fillText("GOMME", 8, 0);
        } else if (o.type === "regle") {
            ctx.fillStyle = "rgba(170, 220, 255, 0.85)";
            ctx.fillRect(-60, -9, 120, 18);
            ctx.shadowBlur = 0;
            ctx.strokeStyle = "rgba(20, 60, 110, 0.7)";
            ctx.lineWidth = 1;
            ctx.beginPath();
            for (var g = 0; g <= 22; g++) {
                var gx = -55 + g * 5;
                ctx.moveTo(gx, -9);
                ctx.lineTo(gx, g % 2 ? -5 : -2);
            }
            ctx.stroke();
        } else if (o.type === "taille_crayon") {
            ctx.fillStyle = o.couleur;
            ctx.fillRect(-12, -10, 24, 20);
            ctx.shadowBlur = 0;
            ctx.fillStyle = "#333333";
            ctx.beginPath();
            ctx.arc(-2, 0, 5, 0, Math.PI * 2);
            ctx.fill();
            ctx.fillStyle = "#C0C4CC";
            ctx.fillRect(4, -9, 6, 18);
        } else if (o.type === "trombone") {
            ctx.shadowBlur = 0;
            ctx.strokeStyle = "#8A9099";
            ctx.lineWidth = 2.2;
            ctx.lineCap = "round";
            ctx.beginPath();
            ctx.moveTo(-6, 6);
            ctx.lineTo(-6, -14);
            ctx.arc(0, -14, 6, Math.PI, 0);
            ctx.lineTo(6, 12);
            ctx.arc(1, 12, 5, 0, Math.PI);
            ctx.lineTo(-4, -10);
            ctx.arc(-0.5, -10, 3.5, Math.PI, 0);
            ctx.lineTo(3, 6);
            ctx.stroke();
        } else {
            // Pot de colle
            ctx.fillStyle = "#FFFFFF";
            ctx.fillRect(-11, -14, 22, 30);
            ctx.shadowBlur = 0;
            ctx.fillStyle = o.couleur;
            ctx.fillRect(-11, -20, 22, 8);
            ctx.fillRect(-11, -2, 22, 10);
        }
        ctx.restore();
    }

    return {
        init: function (f) {
            var e = f.etat;
            var nbre = Math.round(Math.min(32, Math.max(12, f.largeur * f.hauteur / 36000)));
            e.nbre_base = nbre;
            e.objets = [];
            for (var i = 0; i < nbre; i++) e.objets.push(Nouvel_objet(f));
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat;
            var W = f.largeur, H = f.hauteur;

            // Page de cahier à grands carreaux (Seyès)
            ctx.fillStyle = "#FFFEF7";
            ctx.fillRect(0, 0, W, H);
            var grand = 32, petit = grand / 4;
            ctx.lineWidth = 1;
            ctx.strokeStyle = "rgba(150, 170, 220, 0.25)";
            ctx.beginPath();
            for (var y = 0; y < H; y += petit) { ctx.moveTo(0, y + 0.5); ctx.lineTo(W, y + 0.5); }
            ctx.stroke();
            ctx.strokeStyle = "rgba(110, 130, 210, 0.5)";
            ctx.beginPath();
            for (var y2 = 0; y2 < H; y2 += grand) { ctx.moveTo(0, y2 + 0.5); ctx.lineTo(W, y2 + 0.5); }
            for (var x = grand * 3; x < W; x += grand) { ctx.moveTo(x + 0.5, 0); ctx.lineTo(x + 0.5, H); }
            ctx.stroke();
            // Marge rouge
            ctx.strokeStyle = "rgba(230, 60, 80, 0.6)";
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.moveTo(grand * 2.5, 0);
            ctx.lineTo(grand * 2.5, H);
            ctx.stroke();

            if (p.clic) {
                p.clic = false;
                for (var k = 0; k < 10; k++) {
                    var o = Nouvel_objet(f, p.x, p.y);
                    var a = f.hasard(0, Math.PI * 2), v = f.hasard(2, 6);
                    o.vx = Math.cos(a) * v;
                    o.vy = Math.sin(a) * v;
                    o.va = f.hasard(-0.12, 0.12);
                    e.objets.push(o);
                }
                if (e.objets.length > NBRE_MAX) e.objets.splice(e.nbre_base, e.objets.length - NBRE_MAX);
            }

            e.objets.forEach(function (o) {
                if (p.actif) {
                    var dx = o.x - p.x, dy = o.y - p.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < 110 && d > 0) {
                        var k2 = 1 - d / 110;
                        o.vx += dx / d * k2 * 0.6 + p.vx * 0.08 * k2;
                        o.vy += dy / d * k2 * 0.6 + p.vy * 0.08 * k2;
                        o.va += (p.vx * dy - p.vy * dx) * 0.00002;
                    }
                }
                o.phase += 0.01;
                o.vx = o.vx * 0.96 + Math.cos(o.phase) * 0.01;
                o.vy = o.vy * 0.96 + Math.sin(o.phase * 1.3) * 0.01;
                o.va = o.va * 0.98 + (Math.random() - 0.5) * 0.0004;
                o.x += o.vx;
                o.y += o.vy;
                o.angle += o.va;
                if (o.x < -60) o.x = W + 60;
                if (o.x > W + 60) o.x = -60;
                if (o.y < -60) o.y = H - HAUTEUR_BAS;
                if (o.y > H - HAUTEUR_BAS + 20) o.y = -50;
                Dessiner_objet(ctx, o);
            });

            // Bandeau uni pour le pied de page
            ctx.fillStyle = "#FFFEF7";
            ctx.fillRect(0, H - HAUTEUR_BAS, W, HAUTEUR_BAS);
            ctx.strokeStyle = "rgba(110, 130, 210, 0.5)";
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(0, H - HAUTEUR_BAS + 0.5);
            ctx.lineTo(W, H - HAUTEUR_BAS + 0.5);
            ctx.stroke();
            p.vx *= 0.6;
            p.vy *= 0.6;
        }
    };
})());
