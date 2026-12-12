/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Cerisier en fleurs » (printemps, fond clair) : des branches fleuries encadrent le haut de l'écran
 *  et laissent s'échapper des pétales roses qui tombent en virevoltant jusqu'à l'herbe.
 *  Interaction : les pétales tourbillonnent dans le sillage du pointeur ; un clic secoue les branches
 *  et libère une pluie de pétales.
 */

NoethysFondsAnimes.Enregistrer("cerisier_fleurs", (function () {
    var ROSES = ["#F7B6CC", "#F49AB8", "#FAD0DE", "#FFFFFF", "#F28DB0"];
    var NBRE_MAX_PETALES = 260;
    var NBRE_MAX_POSES = 120;

    function Branche(ctx, f, x, y, angle, longueur, epaisseur, fleurs, profondeur) {
        var x2 = x + Math.cos(angle) * longueur, y2 = y + Math.sin(angle) * longueur;
        ctx.strokeStyle = "#5B3A3A";
        ctx.lineWidth = epaisseur;
        ctx.lineCap = "round";
        ctx.beginPath();
        ctx.moveTo(x, y);
        ctx.quadraticCurveTo((x + x2) / 2 + f.hasard(-10, 10), (y + y2) / 2 + f.hasard(-10, 10), x2, y2);
        ctx.stroke();
        if (profondeur <= 0 || longueur < 14) {
            fleurs.push({x: x2, y: y2});
            return;
        }
        if (profondeur < 3) fleurs.push({x: (x + x2) / 2, y: (y + y2) / 2});
        var nbre = profondeur > 3 ? 2 : 3;
        for (var i = 0; i < nbre; i++) {
            Branche(ctx, f, x2, y2, angle + f.hasard(-0.7, 0.7), longueur * f.hasard(0.6, 0.78), epaisseur * 0.68, fleurs, profondeur - 1);
        }
    }

    function Fleur(ctx, f, x, y, r) {
        ctx.fillStyle = f.choisir(ROSES);
        for (var i = 0; i < 5; i++) {
            var a = i / 5 * Math.PI * 2 + 0.3;
            ctx.beginPath();
            ctx.ellipse(x + Math.cos(a) * r * 0.6, y + Math.sin(a) * r * 0.6, r * 0.55, r * 0.4, a, 0, Math.PI * 2);
            ctx.fill();
        }
        ctx.fillStyle = "#D9466F";
        ctx.beginPath();
        ctx.arc(x, y, r * 0.22, 0, Math.PI * 2);
        ctx.fill();
    }

    function Nouveau_petale(f, x, y) {
        var e = f.etat;
        var source = (x === undefined && e.fleurs.length) ? f.choisir(e.fleurs) : null;
        return {
            x: x !== undefined ? x : (source ? source.x : f.hasard(0, f.largeur)),
            y: y !== undefined ? y : (source ? source.y : -10),
            vx: 0, vy: 0, v: f.hasard(0.4, 0.9),
            taille: f.hasard(4, 8), couleur: f.choisir(ROSES),
            angle: f.hasard(0, 6), bascule: f.hasard(0, 6), vitesse_bascule: f.hasard(0.04, 0.1), phase: f.hasard(0, 6)
        };
    }

    return {
        init: function (f) {
            var e = f.etat;
            // Branches dessinées une fois dans un canvas hors écran
            e.calque = document.createElement("canvas");
            var ratio = 1.5;
            e.calque.width = Math.ceil(f.largeur * ratio);
            e.calque.height = Math.ceil(f.hauteur * ratio);
            var ctx = e.calque.getContext("2d");
            ctx.scale(ratio, ratio);
            var points = [];
            var echelle = Math.min(1.4, Math.max(0.7, f.largeur / 1300));
            Branche(ctx, f, -10, f.hauteur * 0.08, 0.25, 150 * echelle, 16 * echelle, points, 5);
            Branche(ctx, f, f.largeur + 10, f.hauteur * 0.03, Math.PI - 0.3, 170 * echelle, 18 * echelle, points, 5);
            if (f.largeur > 900) Branche(ctx, f, f.largeur * 0.45, -10, Math.PI / 2 + 0.2, 90 * echelle, 10 * echelle, points, 4);
            e.fleurs = points;
            points.forEach(function (pt) {
                for (var k = 0; k < 3; k++) Fleur(ctx, f, pt.x + f.hasard(-12, 12), pt.y + f.hasard(-12, 12), f.hasard(5, 9) * echelle);
            });
            e.secousse = 0;
            e.petales = [];
            var nbre = Math.round(Math.min(110, Math.max(40, f.largeur * f.hauteur / 10000)));
            e.nbre_base = nbre;
            for (var i = 0; i < nbre; i++) e.petales.push(Nouveau_petale(f, f.hasard(0, f.largeur), f.hasard(0, f.hauteur)));
            e.poses = [];
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat;
            var H = f.hauteur, W = f.largeur;

            var ciel = ctx.createLinearGradient(0, 0, 0, H);
            ciel.addColorStop(0, "#CFE8F7");
            ciel.addColorStop(0.7, "#FBE6EE");
            ciel.addColorStop(1, "#FDF1F4");
            ctx.fillStyle = ciel;
            ctx.fillRect(0, 0, W, H);

            // Pelouse
            ctx.fillStyle = "#A9D48A";
            ctx.beginPath();
            ctx.moveTo(0, H);
            for (var x = 0; x <= W + 20; x += 20) ctx.lineTo(x, H - 40 - Math.sin(x * 0.005 + 2) * 10);
            ctx.lineTo(W, H);
            ctx.closePath();
            ctx.fill();

            // Pétales posés dans l'herbe
            e.poses = e.poses.filter(function (q) {
                q.vie -= 0.0015;
                if (q.vie <= 0) return false;
                ctx.globalAlpha = Math.min(1, q.vie * 2);
                ctx.fillStyle = q.couleur;
                ctx.beginPath();
                ctx.ellipse(q.x, q.y, q.taille, q.taille * 0.45, q.angle, 0, Math.PI * 2);
                ctx.fill();
                return true;
            });
            ctx.globalAlpha = 1;

            // Clic : secousse et pluie de pétales
            if (p.clic) {
                p.clic = false;
                e.secousse = 1;
                for (var k = 0; k < 40; k++) {
                    var pe = Nouveau_petale(f);
                    pe.vx = f.hasard(-2, 2);
                    pe.vy = f.hasard(0, 2);
                    pe.temporaire = true;
                    e.petales.push(pe);
                }
                for (var k2 = 0; k2 < 12; k2++) {
                    var a = f.hasard(0, Math.PI * 2), v = f.hasard(1, 4);
                    var pc = Nouveau_petale(f, p.x, p.y);
                    pc.vx = Math.cos(a) * v; pc.vy = Math.sin(a) * v; pc.temporaire = true;
                    e.petales.push(pc);
                }
                if (e.petales.length > NBRE_MAX_PETALES) e.petales.splice(e.nbre_base, e.petales.length - NBRE_MAX_PETALES);
            }

            // Branches (avec la secousse)
            e.secousse *= 0.94;
            var dx_secousse = Math.sin(t / 35) * e.secousse * 5;
            ctx.drawImage(e.calque, dx_secousse, Math.cos(t / 45) * e.secousse * 2, W, H);

            // Pétales en vol
            var brise = 0.3 + 0.3 * Math.sin(t / 5000);
            for (var i = e.petales.length - 1; i >= 0; i--) {
                var q = e.petales[i];
                if (p.actif) {
                    var dx = q.x - p.x, dy = q.y - p.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < 140 && d > 0) {
                        var kf = 1 - d / 140;
                        // Tourbillon dans le sillage du pointeur
                        q.vx += p.vx * 0.06 * kf - dy / d * kf * 0.3;
                        q.vy += p.vy * 0.06 * kf + dx / d * kf * 0.3;
                    }
                }
                q.vx = q.vx * 0.96 + brise * 0.02;
                q.vy *= 0.96;
                q.phase += 0.03;
                q.bascule += q.vitesse_bascule;
                q.angle += 0.02;
                q.x += q.vx + Math.sin(q.phase) * 0.8;
                q.y += q.vy + q.v;
                if (q.y > H - 30 - f.hasard(0, 20)) {
                    e.poses.push({x: q.x, y: q.y, taille: q.taille, couleur: q.couleur, angle: q.angle, vie: 1});
                    if (e.poses.length > NBRE_MAX_POSES) e.poses.shift();
                    if (q.temporaire) { e.petales.splice(i, 1); continue; }
                    e.petales[i] = Nouveau_petale(f);
                    continue;
                }
                if (q.x < -30 || q.x > W + 30) {
                    if (q.temporaire) { e.petales.splice(i, 1); continue; }
                    e.petales[i] = Nouveau_petale(f);
                    continue;
                }
                ctx.save();
                ctx.translate(q.x, q.y);
                ctx.rotate(q.angle);
                ctx.scale(Math.cos(q.bascule), 1);
                ctx.fillStyle = q.couleur;
                ctx.beginPath();
                ctx.ellipse(0, 0, q.taille, q.taille * 0.55, 0, 0, Math.PI * 2);
                ctx.fill();
                ctx.restore();
            }
            p.vx *= 0.6;
            p.vy *= 0.6;
        }
    };
})());
