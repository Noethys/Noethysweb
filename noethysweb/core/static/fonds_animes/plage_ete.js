/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Plage » (été, fond clair) : sous un grand soleil, les vagues viennent mourir sur le sable
 *  pendant que des mouettes traversent le ciel.
 *  Interaction : la mer se soulève sous le pointeur et les mouettes l'évitent ; un clic fait jaillir
 *  une gerbe d'éclaboussures et s'envoler des mouettes.
 */

NoethysFondsAnimes.Enregistrer("plage_ete", (function () {
    var COUCHES_MER = [
        {niveau: 0.60, amplitude: 5, longueur: 0.010, vitesse: 0.0006, couleur: "#1E8FB5"},
        {niveau: 0.66, amplitude: 7, longueur: 0.008, vitesse: -0.0008, couleur: "#2BA3C4"},
        {niveau: 0.72, amplitude: 8, longueur: 0.006, vitesse: 0.0010, couleur: "#48B9D4"}
    ];
    var NBRE_MAX_MOUETTES = 12;
    var PAS = 8;

    function Nouvelle_mouette(f, x, y, vx) {
        var sens = vx !== undefined ? (vx > 0 ? 1 : -1) : (Math.random() < 0.5 ? 1 : -1);
        return {
            x: x !== undefined ? x : (sens > 0 ? -40 : f.largeur + 40),
            y: y !== undefined ? y : f.hasard(f.hauteur * 0.08, f.hauteur * 0.45),
            vx: vx !== undefined ? vx : sens * f.hasard(0.8, 1.8), vy: 0,
            taille: f.hasard(10, 18), phase: f.hasard(0, 6), vitesse_ailes: f.hasard(0.12, 0.2)
        };
    }

    function Bosse(f, x) {
        // Soulèvement de la mer autour du pointeur
        var e = f.etat;
        var d = x - e.bosse_x;
        return -e.bosse * 28 * Math.exp(-d * d / 9000);
    }

    return {
        init: function (f) {
            var e = f.etat;
            e.mouettes = [];
            for (var i = 0; i < Math.max(3, Math.round(f.largeur / 320)); i++) {
                var m = Nouvelle_mouette(f);
                m.x = f.hasard(0, f.largeur);
                e.mouettes.push(m);
            }
            e.gouttes = [];
            e.bosse = 0;
            e.bosse_x = f.largeur / 2;
            e.ecume = [];
            for (var j = 0; j < 40; j++) e.ecume.push({x: f.hasard(0, f.largeur), r: f.hasard(2, 6), phase: f.hasard(0, 6)});
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat;
            var H = f.hauteur, W = f.largeur;

            var ciel = ctx.createLinearGradient(0, 0, 0, H * 0.62);
            ciel.addColorStop(0, "#6EC1E4");
            ciel.addColorStop(1, "#D6F1F8");
            ctx.fillStyle = ciel;
            ctx.fillRect(0, 0, W, H);

            // Soleil
            var sx = W * 0.8, sy = H * 0.16;
            var halo = ctx.createRadialGradient(sx, sy, 0, sx, sy, H * 0.45);
            halo.addColorStop(0, "rgba(255, 240, 180, 0.9)");
            halo.addColorStop(0.12, "rgba(255, 230, 150, 0.5)");
            halo.addColorStop(1, "rgba(255, 230, 150, 0)");
            ctx.fillStyle = halo;
            ctx.fillRect(0, 0, W, H);
            ctx.fillStyle = "#FFF4C2";
            ctx.beginPath();
            ctx.arc(sx, sy, 34, 0, Math.PI * 2);
            ctx.fill();

            // Pointer au-dessus de la mer : soulèvement
            var sur_mer = p.actif && p.y > H * 0.5 && p.y < H * 0.85;
            e.bosse += ((sur_mer ? 1 : 0) - e.bosse) * 0.05;
            if (p.actif) e.bosse_x += (p.x - e.bosse_x) * 0.1;

            // Clic : éclaboussures et mouettes qui s'envolent
            if (p.clic) {
                p.clic = false;
                for (var k = 0; k < 40; k++) {
                    var a = f.hasard(-Math.PI * 0.95, -Math.PI * 0.05), v = f.hasard(2, 7);
                    e.gouttes.push({x: p.x, y: p.y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, r: f.hasard(1.5, 3.5), vie: 1});
                }
                for (var n = 0; n < 2 && e.mouettes.length < NBRE_MAX_MOUETTES; n++) {
                    e.mouettes.push(Nouvelle_mouette(f, p.x, p.y, (n ? 1 : -1) * f.hasard(2, 3)));
                    e.mouettes[e.mouettes.length - 1].vy = -f.hasard(1.5, 2.5);
                    e.mouettes[e.mouettes.length - 1].temporaire = true;
                }
            }

            // Mer en trois couches
            COUCHES_MER.forEach(function (c, i) {
                ctx.fillStyle = c.couleur;
                ctx.beginPath();
                ctx.moveTo(0, H);
                for (var x = 0; x <= W + PAS; x += PAS) {
                    var y = H * c.niveau + Math.sin(x * c.longueur + t * c.vitesse) * c.amplitude + Math.sin(x * c.longueur * 2.7 - t * c.vitesse * 1.3) * c.amplitude * 0.4;
                    y += Bosse(f, x) * (0.5 + i * 0.25);
                    ctx.lineTo(x, y);
                }
                ctx.lineTo(W, H);
                ctx.lineTo(0, H);
                ctx.closePath();
                ctx.fill();
            });

            // Rivage : la vague monte sur le sable puis se retire
            var flux = 0.5 + 0.5 * Math.sin(t / 2600);
            var rivage = H * (0.80 + 0.05 * flux);
            // Sable
            var sable = ctx.createLinearGradient(0, H * 0.76, 0, H);
            sable.addColorStop(0, "#E9C98E");
            sable.addColorStop(1, "#F4DDB0");
            ctx.fillStyle = sable;
            ctx.beginPath();
            ctx.moveTo(0, H);
            for (var x1 = 0; x1 <= W + PAS; x1 += PAS) ctx.lineTo(x1, H * 0.79 + Math.sin(x1 * 0.005 + 1) * 3);
            ctx.lineTo(W, H);
            ctx.closePath();
            ctx.fill();
            // Sable mouillé
            ctx.fillStyle = "rgba(200, 160, 100, 0.35)";
            ctx.beginPath();
            ctx.moveTo(0, H * 0.79);
            for (var x2 = 0; x2 <= W + PAS; x2 += PAS) ctx.lineTo(x2, H * 0.86 + Math.sin(x2 * 0.012) * 5);
            ctx.lineTo(W, H * 0.79);
            ctx.closePath();
            ctx.fill();
            // Nappe d'eau
            var nappe = ctx.createLinearGradient(0, H * 0.75, 0, H * 0.82);
            nappe.addColorStop(0, "rgba(72, 185, 212, 0)");
            nappe.addColorStop(1, "rgba(90, 200, 220, 0.8)");
            ctx.fillStyle = nappe;
            ctx.beginPath();
            ctx.moveTo(0, H * 0.75);
            var bord = [];
            for (var x3 = 0; x3 <= W + PAS; x3 += PAS) {
                var y3 = rivage + Math.sin(x3 * 0.011 + t / 1500) * 6 + Math.sin(x3 * 0.031) * 3;
                bord.push(y3);
                ctx.lineTo(x3, y3);
            }
            ctx.lineTo(W, H * 0.75);
            ctx.closePath();
            ctx.fill();
            // Écume le long du bord
            ctx.strokeStyle = "rgba(255, 255, 255, " + (0.5 + 0.4 * flux) + ")";
            ctx.lineWidth = 3;
            ctx.beginPath();
            bord.forEach(function (y, i) { if (i === 0) ctx.moveTo(0, y); else ctx.lineTo(i * PAS, y); });
            ctx.stroke();
            ctx.fillStyle = "rgba(255, 255, 255, 0.7)";
            e.ecume.forEach(function (q) {
                var i = Math.min(bord.length - 1, Math.round(q.x / PAS));
                ctx.beginPath();
                ctx.arc(q.x, bord[i] - 2 + Math.sin(t / 500 + q.phase) * 2, q.r * (0.6 + 0.4 * flux), 0, Math.PI * 2);
                ctx.fill();
            });

            // Reflets du soleil sur l'eau
            ctx.fillStyle = "rgba(255, 255, 255, 0.6)";
            for (var r = 0; r < 14; r++) {
                var rx = sx + Math.sin(r * 12.9 + t / 900) * 120 * (r / 14 + 0.3);
                var ry = H * 0.63 + r * H * 0.008;
                ctx.fillRect(rx, ry, 10 + (r % 3) * 6, 2);
            }

            // Gouttes
            ctx.fillStyle = "rgba(255, 255, 255, 0.9)";
            e.gouttes = e.gouttes.filter(function (g) {
                g.vy += 0.18;
                g.x += g.vx;
                g.y += g.vy;
                g.vie -= 0.015;
                if (g.vie <= 0 || g.y > H) return false;
                ctx.globalAlpha = g.vie;
                ctx.beginPath();
                ctx.arc(g.x, g.y, g.r, 0, Math.PI * 2);
                ctx.fill();
                return true;
            });
            ctx.globalAlpha = 1;

            // Mouettes
            ctx.strokeStyle = "#3A4A55";
            ctx.lineWidth = 2;
            ctx.lineCap = "round";
            for (var i = e.mouettes.length - 1; i >= 0; i--) {
                var m = e.mouettes[i];
                if (p.actif) {
                    var dx = m.x - p.x, dy = m.y - p.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < 140 && d > 0) m.vy += dy / d * (1 - d / 140) * 0.4;
                }
                m.vy *= 0.95;
                m.phase += m.vitesse_ailes;
                m.x += m.vx;
                m.y += m.vy + Math.sin(m.phase * 0.3) * 0.2;
                if (m.y > H * 0.55) m.vy -= 0.1;
                if (m.x < -60 || m.x > W + 60 || m.y < -60) {
                    if (m.temporaire) { e.mouettes.splice(i, 1); continue; }
                    e.mouettes[i] = Nouvelle_mouette(f);
                    continue;
                }
                var battement = Math.sin(m.phase) * m.taille * 0.45, s = m.taille;
                ctx.beginPath();
                ctx.moveTo(m.x - s, m.y - battement);
                ctx.quadraticCurveTo(m.x - s * 0.45, m.y - s * 0.35 - battement * 0.3, m.x, m.y);
                ctx.quadraticCurveTo(m.x + s * 0.45, m.y - s * 0.35 - battement * 0.3, m.x + s, m.y - battement);
                ctx.stroke();
            }
            p.vx *= 0.6;
            p.vy *= 0.6;
        }
    };
})());
