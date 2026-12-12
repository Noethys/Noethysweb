/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Montagne » (camps, fond clair) : un paysage d'alpage en plusieurs plans, avec ses sommets
 *  enneigés, ses sapins, ses nuages et un aigle qui plane ; dans la prairie, des marmottes sortent parfois
 *  la tête de leur terrier.
 *  Interaction : le paysage suit le pointeur en perspective ; un clic fait sortir les marmottes les plus
 *  proches, qui sifflent avant de rentrer.
 */

NoethysFondsAnimes.Enregistrer("montagne_marmottes", (function () {
    var HAUTEUR_BAS = 34;

    function Profil(f, base, amplitude, frequence, pointu) {
        var pts = [];
        for (var x = -80; x <= f.largeur + 80; x += 16) {
            var v = Math.sin(x * frequence + base) * 0.5 + Math.sin(x * frequence * 2.3 + base * 2) * 0.3 + Math.sin(x * frequence * 5.1) * 0.2;
            if (pointu) v = 1 - Math.abs(v) * 1.2;
            pts.push({x: x, y: v * amplitude});
        }
        return pts;
    }

    return {
        init: function (f) {
            var e = f.etat;
            var W = f.largeur, H = f.hauteur;
            var echelle = Math.min(1.3, Math.max(0.75, H / 800));
            e.plans = [
                {pts: Profil(f, 1, H * 0.16, 0.004, true), base: H * 0.45, couleur: "#9BB4CF", neige: true, parallaxe: 6},
                {pts: Profil(f, 3, H * 0.1, 0.006, true), base: H * 0.55, couleur: "#7A9BB8", neige: true, parallaxe: 12},
                {pts: Profil(f, 5, H * 0.05, 0.005, false), base: H * 0.68, couleur: "#6E9E58", neige: false, parallaxe: 22},
                {pts: Profil(f, 7, H * 0.03, 0.007, false), base: H * 0.8, couleur: "#86B868", neige: false, parallaxe: 34}
            ];
            e.sapins = [];
            for (var s = 0; s < W / 40; s++) e.sapins.push({x: f.hasard(-40, W + 40), plan: f.hasard(0, 1) < 0.5 ? 2 : 3, h: f.hasard(30, 60) * echelle});
            e.terriers = [];
            var nbre = Math.max(3, Math.min(7, Math.round(W / 220)));
            for (var t2 = 0; t2 < nbre; t2++) e.terriers.push({x: W * (t2 + 0.5) / nbre + f.hasard(-40, 40), y: H * f.hasard(0.84, 0.9), sortie: 0, cible: 0, minuterie: f.hasard(100, 600), siffle: 0, taille: f.hasard(16, 22) * echelle});
            e.nuages = [];
            for (var n = 0; n < 4; n++) e.nuages.push({x: f.hasard(0, W), y: f.hasard(H * 0.06, H * 0.3), r: f.hasard(25, 45), v: f.hasard(0.08, 0.2)});
            e.aigle = {x: W * 0.3, y: H * 0.2, angle: 0, phase: 0};
            e.decalage = 0;
            e.echelle = echelle;
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat;
            var W = f.largeur, H = f.hauteur;

            var cible = p.actif ? (p.x / W - 0.5) * 2 : Math.sin(t / 8000) * 0.3;
            e.decalage += (cible - e.decalage) * 0.04;

            var ciel = ctx.createLinearGradient(0, 0, 0, H * 0.6);
            ciel.addColorStop(0, "#5DA9E0");
            ciel.addColorStop(1, "#D8ECF7");
            ctx.fillStyle = ciel;
            ctx.fillRect(0, 0, W, H);
            ctx.fillStyle = "rgba(255, 255, 255, 0.9)";
            e.nuages.forEach(function (nu) {
                nu.x += nu.v;
                if (nu.x - nu.r * 3 > W) nu.x = -nu.r * 3;
                var x = nu.x - e.decalage * 4;
                ctx.beginPath();
                ctx.arc(x, nu.y, nu.r, 0, Math.PI * 2);
                ctx.arc(x + nu.r, nu.y + nu.r * 0.2, nu.r * 0.7, 0, Math.PI * 2);
                ctx.arc(x - nu.r, nu.y + nu.r * 0.25, nu.r * 0.6, 0, Math.PI * 2);
                ctx.fill();
            });

            // Aigle qui décrit de grands cercles
            var ai = e.aigle;
            ai.phase += 0.004;
            ai.x = W * 0.5 + Math.cos(ai.phase) * W * 0.35;
            ai.y = H * 0.2 + Math.sin(ai.phase * 2) * H * 0.06;
            ctx.strokeStyle = "#3A2E28";
            ctx.lineWidth = 3;
            ctx.lineCap = "round";
            var batt = Math.sin(t / 400) * 3;
            ctx.beginPath();
            ctx.moveTo(ai.x - 22, ai.y - 4 + batt);
            ctx.quadraticCurveTo(ai.x - 10, ai.y - 8, ai.x, ai.y);
            ctx.quadraticCurveTo(ai.x + 10, ai.y - 8, ai.x + 22, ai.y - 4 + batt);
            ctx.stroke();

            // Plans de montagne avec parallaxe
            e.plans.forEach(function (pl, i) {
                var dx = -e.decalage * pl.parallaxe;
                ctx.fillStyle = pl.couleur;
                ctx.beginPath();
                ctx.moveTo(-80 + dx, H);
                pl.pts.forEach(function (pt) { ctx.lineTo(pt.x + dx, pl.base - pt.y); });
                ctx.lineTo(W + 80 + dx, H);
                ctx.closePath();
                ctx.fill();
                if (pl.neige) {
                    // Neige sur les crêtes au-dessus d'une certaine altitude
                    ctx.save();
                    ctx.clip();
                    ctx.fillStyle = "rgba(255, 255, 255, 0.92)";
                    ctx.beginPath();
                    ctx.moveTo(-80 + dx, 0);
                    pl.pts.forEach(function (pt) {
                        ctx.lineTo(pt.x + dx, pl.base - pt.y + Math.max(8, pt.y * 0.35) + Math.sin(pt.x * 0.1) * 4);
                    });
                    ctx.lineTo(W + 80 + dx, 0);
                    ctx.closePath();
                    ctx.fill();
                    ctx.restore();
                }
                // Sapins posés sur ce plan
                e.sapins.forEach(function (sa) {
                    if (sa.plan !== i) return;
                    var x = sa.x + dx, idx = Math.max(0, Math.min(pl.pts.length - 1, Math.round((sa.x + 80) / 16)));
                    var y = pl.base - pl.pts[idx].y + 6;
                    ctx.fillStyle = i === 2 ? "#3E6B3A" : "#2F5A2C";
                    ctx.beginPath();
                    ctx.moveTo(x, y - sa.h);
                    ctx.lineTo(x + sa.h * 0.3, y);
                    ctx.lineTo(x - sa.h * 0.3, y);
                    ctx.closePath();
                    ctx.fill();
                });
            });

            // Clic : les marmottes proches sortent
            if (p.clic) {
                p.clic = false;
                e.terriers.forEach(function (te) {
                    if (Math.abs(te.x - p.x) < 260) { te.cible = 1; te.minuterie = f.hasard(150, 260); te.siffle = 60; }
                });
            }

            // Marmottes
            var s0 = e.echelle;
            e.terriers.forEach(function (te) {
                te.minuterie -= 1;
                if (te.minuterie <= 0) {
                    te.cible = te.cible ? 0 : 1;
                    te.minuterie = te.cible ? f.hasard(150, 300) : f.hasard(300, 900);
                }
                te.sortie += (te.cible - te.sortie) * 0.08;
                var x = te.x - e.decalage * 34, y = te.y, m = te.taille;
                // Terrier
                ctx.fillStyle = "#4A3A26";
                ctx.beginPath();
                ctx.ellipse(x, y, m * 1.1, m * 0.35, 0, 0, Math.PI * 2);
                ctx.fill();
                if (te.sortie > 0.05) {
                    ctx.save();
                    ctx.beginPath();
                    ctx.rect(x - m * 2, y - m * 4, m * 4, m * 4);
                    ctx.clip();
                    var h = m * 2.4 * te.sortie;
                    ctx.fillStyle = "#9C7448";
                    ctx.beginPath();
                    ctx.ellipse(x, y - h * 0.5, m * 0.75, h * 0.55, 0, 0, Math.PI * 2);
                    ctx.fill();
                    ctx.beginPath();
                    ctx.arc(x, y - h + m * 0.1, m * 0.6, 0, Math.PI * 2);
                    ctx.fill();
                    // Ventre, oreilles, yeux, museau, pattes
                    ctx.fillStyle = "#D8B98A";
                    ctx.beginPath();
                    ctx.ellipse(x, y - h * 0.4, m * 0.45, h * 0.35, 0, 0, Math.PI * 2);
                    ctx.fill();
                    ctx.fillStyle = "#7A5A36";
                    ctx.beginPath();
                    ctx.arc(x - m * 0.45, y - h - m * 0.3, m * 0.16, 0, Math.PI * 2);
                    ctx.moveTo(x + m * 0.61, y - h - m * 0.3);
                    ctx.arc(x + m * 0.45, y - h - m * 0.3, m * 0.16, 0, Math.PI * 2);
                    ctx.fill();
                    ctx.fillStyle = "#1A1A1A";
                    ctx.beginPath();
                    ctx.arc(x - m * 0.22, y - h, m * 0.08, 0, Math.PI * 2);
                    ctx.moveTo(x + m * 0.3, y - h);
                    ctx.arc(x + m * 0.22, y - h, m * 0.08, 0, Math.PI * 2);
                    ctx.fill();
                    ctx.fillStyle = "#D8B98A";
                    ctx.beginPath();
                    ctx.ellipse(x, y - h + m * 0.3, m * 0.25, m * 0.18, 0, 0, Math.PI * 2);
                    ctx.fill();
                    ctx.fillStyle = "#3A2A1A";
                    ctx.beginPath();
                    ctx.arc(x, y - h + m * 0.22, m * 0.07, 0, Math.PI * 2);
                    ctx.fill();
                    ctx.restore();
                    // Sifflement
                    if (te.siffle > 0 && te.sortie > 0.7) {
                        te.siffle -= 1;
                        ctx.strokeStyle = "rgba(255, 255, 255, " + te.siffle / 60 + ")";
                        ctx.lineWidth = 2;
                        for (var k = 1; k <= 3; k++) {
                            ctx.beginPath();
                            ctx.arc(x + m * 0.3, y - h + m * 0.2, m * 0.5 * k + (60 - te.siffle) * 0.3, -0.7, -0.1);
                            ctx.stroke();
                        }
                    }
                }
            });

            ctx.fillStyle = "#4E7A3A";
            ctx.fillRect(0, H - HAUTEUR_BAS, W, HAUTEUR_BAS);
            p.vx *= 0.6;
            p.vy *= 0.6;
        }
    };
})());
