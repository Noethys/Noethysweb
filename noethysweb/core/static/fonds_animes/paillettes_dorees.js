/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Paillettes dorées » (Noël) : une pluie de paillettes dorées qui papillonnent sur un velours rouge.
 *  Le pointeur les fait tourbillonner autour de lui ; un clic fait éclater une gerbe de confettis rouge et or.
 *  De temps en temps, le père Noël traverse le haut de l'écran sur son traîneau, en silhouette dorée.
 */

NoethysFondsAnimes.Enregistrer("paillettes_dorees", (function () {
    var OR = ["#FAC775", "#EF9F27", "#F6E3A1", "#D4A84B"];
    var CONFETTIS = OR.concat(["#E24B4A", "#A32D2D", "#F09595", "#FFFFFF"]);

    // Passages du père Noël (en millisecondes)
    var PREMIER_PASSAGE = [5000, 9000];
    var ENTRE_PASSAGES = [25000, 45000];
    var DUREE_PASSAGE = 11000;
    var COULEUR_SILHOUETTE = "#F6E3A1";

    function Nouvelle_paillette(f, partout) {
        return {
            x: f.hasard(0, f.largeur),
            y: partout ? f.hasard(0, f.hauteur) : -6,
            taille: f.hasard(2, 5.5),
            v: f.hasard(0.3, 1),
            phase: f.hasard(0, 6),
            couleur: f.choisir(OR),
            vx: 0, vy: 0,
            rotation: f.hasard(0, 6)
        };
    }

    // ----------------------------------------------------------------------------------------------------
    // Père Noël sur son traîneau (dessiné de profil, tourné vers la droite, origine au centre du traîneau)
    // ----------------------------------------------------------------------------------------------------

    function Dessiner_renne(ctx, x, y, galop) {
        // Corps
        ctx.beginPath();
        ctx.ellipse(x, y, 15, 6, -0.08, 0, Math.PI * 2);
        ctx.fill();
        // Cou et tête
        ctx.beginPath();
        ctx.moveTo(x + 9, y - 4);
        ctx.quadraticCurveTo(x + 16, y - 9, x + 17, y - 17);
        ctx.lineTo(x + 21, y - 16);
        ctx.quadraticCurveTo(x + 18, y - 6, x + 13, y + 1);
        ctx.fill();
        ctx.beginPath();
        ctx.ellipse(x + 22, y - 16, 5.5, 2.8, 0.35, 0, Math.PI * 2);
        ctx.fill();
        // Queue
        ctx.beginPath();
        ctx.moveTo(x - 14, y - 3);
        ctx.lineTo(x - 19, y - 6);
        ctx.lineTo(x - 15, y);
        ctx.fill();
        // Bois
        ctx.beginPath();
        ctx.moveTo(x + 18, y - 18);
        ctx.quadraticCurveTo(x + 13, y - 24, x + 9, y - 30);
        ctx.moveTo(x + 14, y - 23);
        ctx.lineTo(x + 18, y - 28);
        ctx.moveTo(x + 11, y - 27);
        ctx.lineTo(x + 13, y - 32);
        ctx.moveTo(x + 20, y - 19);
        ctx.quadraticCurveTo(x + 18, y - 25, x + 17, y - 31);
        ctx.stroke();
        // Pattes au galop : antérieures et postérieures s'ouvrent et se referment
        var a = Math.sin(galop) * 0.7;
        [[x + 9, 1], [x + 6, 1], [x - 9, -1], [x - 12, -1]].forEach(function (patte, i) {
            var angle = (patte[1] > 0 ? 0.9 : -0.9) * (0.5 + a * patte[1]) + (i % 2 ? 0.25 : 0);
            var genou_x = patte[0] + Math.sin(angle) * 7, genou_y = y + 4 + Math.cos(angle) * 7;
            ctx.beginPath();
            ctx.moveTo(patte[0], y + 3);
            ctx.lineTo(genou_x, genou_y);
            ctx.lineTo(genou_x + Math.sin(angle * 0.4) * 6, genou_y + 6);
            ctx.stroke();
        });
    }

    function Dessiner_traineau(ctx, t) {
        var galop = t / 110;
        ctx.fillStyle = COULEUR_SILHOUETTE;
        ctx.strokeStyle = COULEUR_SILHOUETTE;
        ctx.lineWidth = 1.6;
        ctx.lineCap = "round";
        ctx.lineJoin = "round";

        // Patin avec sa crosse recourbée
        ctx.beginPath();
        ctx.moveTo(-46, 15);
        ctx.lineTo(22, 15);
        ctx.quadraticCurveTo(34, 15, 34, 6);
        ctx.quadraticCurveTo(34, 0, 28, 2);
        ctx.moveTo(-32, 15);
        ctx.lineTo(-32, 8);
        ctx.moveTo(10, 15);
        ctx.lineTo(10, 8);
        ctx.stroke();

        // Caisse du traîneau
        ctx.beginPath();
        ctx.moveTo(-50, -12);
        ctx.quadraticCurveTo(-52, 9, -36, 9);
        ctx.lineTo(14, 9);
        ctx.quadraticCurveTo(26, 9, 26, -3);
        ctx.quadraticCurveTo(26, -9, 20, -7);
        ctx.lineTo(10, -2);
        ctx.lineTo(-40, -2);
        ctx.quadraticCurveTo(-42, -12, -50, -12);
        ctx.fill();

        // Hotte pleine de cadeaux
        ctx.beginPath();
        ctx.arc(-38, -10, 10, 0, Math.PI * 2);
        ctx.fill();
        ctx.beginPath();
        ctx.moveTo(-40, -19);
        ctx.lineTo(-45, -27);
        ctx.lineTo(-36, -22);
        ctx.fill();

        // Père Noël : corps, tête, barbe, bonnet à pompon
        ctx.beginPath();
        ctx.ellipse(-14, -12, 11, 12, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.beginPath();
        ctx.arc(-10, -28, 6, 0, Math.PI * 2);
        ctx.fill();
        ctx.beginPath();
        ctx.moveTo(-8, -26);
        ctx.quadraticCurveTo(-2, -20, -6, -15);
        ctx.lineTo(-11, -22);
        ctx.fill();
        var bonnet = Math.sin(t / 260) * 1.5;
        ctx.beginPath();
        ctx.moveTo(-17, -30);
        ctx.lineTo(-4, -32);
        ctx.quadraticCurveTo(-12, -42, -24, -39 + bonnet);
        ctx.fill();
        ctx.beginPath();
        ctx.arc(-25, -38 + bonnet, 2.4, 0, Math.PI * 2);
        ctx.fill();
        // Bras tenant les rênes
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(-8, -17);
        ctx.lineTo(4, -15);
        ctx.stroke();

        // Rênes et attelage
        ctx.lineWidth = 0.8;
        ctx.beginPath();
        ctx.moveTo(4, -15);
        ctx.quadraticCurveTo(40, -4 + Math.sin(galop) * 2, 66, -8);
        ctx.moveTo(26, 0);
        ctx.lineTo(54, -2);
        ctx.lineTo(96, -6);
        ctx.stroke();

        // Deux rennes, légèrement décalés en hauteur et dans le galop
        ctx.lineWidth = 1.6;
        Dessiner_renne(ctx, 62, -2 + Math.sin(galop) * 1.5, galop);
        Dessiner_renne(ctx, 102, -6 + Math.sin(galop + 1.2) * 1.5, galop + 1.2);
    }

    function Gerer_pere_noel(f, t) {
        var ctx = f.ctx, s = f.etat.pere_noel;
        if (!s) s = f.etat.pere_noel = {prochain: t + f.hasard(PREMIER_PASSAGE[0], PREMIER_PASSAGE[1]), debut: null, etincelles: []};

        if (s.debut === null && t >= s.prochain) {
            s.debut = t;
            s.sens = Math.random() < 0.5 ? 1 : -1;
            s.echelle = Math.max(0.6, Math.min(1, f.largeur / 1400));
            s.y0 = f.hasard(f.hauteur * 0.08, f.hauteur * 0.2) + 30 * s.echelle;
            s.montee = f.hasard(20, 50);
        }

        if (s.debut !== null) {
            var u = (t - s.debut) / DUREE_PASSAGE;
            if (u >= 1) {
                s.debut = null;
                s.prochain = t + f.hasard(ENTRE_PASSAGES[0], ENTRE_PASSAGES[1]);
            } else {
                // Trajectoire : traverse l'écran en remontant légèrement, avec un petit balancement
                var marge = 160 * s.echelle;
                var x = s.sens > 0 ? -marge + u * (f.largeur + 2 * marge) : f.largeur + marge - u * (f.largeur + 2 * marge);
                var y = s.y0 - s.montee * u + Math.sin(t / 700) * 4;
                var inclinaison = -0.06 + Math.cos(t / 700) * 0.02;

                ctx.save();
                ctx.translate(x, y);
                ctx.scale(s.echelle * s.sens, s.echelle);
                ctx.rotate(inclinaison);
                ctx.globalAlpha = 0.85;
                ctx.shadowColor = "rgba(250, 199, 117, 0.8)";
                ctx.shadowBlur = 10;
                Dessiner_traineau(ctx, t);
                ctx.restore();

                // Étincelles semées derrière le traîneau
                for (var i = 0; i < 2; i++) {
                    s.etincelles.push({x: x - s.sens * 48 * s.echelle + f.hasard(-4, 4), y: y + 14 * s.echelle + f.hasard(-3, 3),
                                       vx: -s.sens * f.hasard(0.1, 0.5), vy: f.hasard(0.1, 0.5), vie: 1,
                                       taille: f.hasard(1, 2.6), couleur: f.choisir(OR), phase: f.hasard(0, 6)});
                }
            }
        }

        s.etincelles = s.etincelles.filter(function (e) {
            e.x += e.vx;
            e.y += e.vy;
            e.vie -= 0.009;
            if (e.vie <= 0) return false;
            ctx.globalAlpha = e.vie * (0.5 + 0.5 * Math.abs(Math.cos(t / 200 + e.phase)));
            ctx.fillStyle = e.couleur;
            ctx.fillRect(e.x - e.taille / 2, e.y - e.taille / 2, e.taille, e.taille);
            return true;
        });
        ctx.globalAlpha = 1;
    }

    return {
        init: function (f) {
            // Nombre de paillettes proportionnel à la surface de l'écran
            var nbre = Math.round(Math.min(650, Math.max(120, f.largeur * f.hauteur / 980)));
            f.etat.paillettes = [];
            f.etat.confettis = [];
            for (var i = 0; i < nbre; i++) f.etat.paillettes.push(Nouvelle_paillette(f, true));
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur;

            // Velours rouge
            var cx = f.largeur / 2, cy = f.hauteur / 2;
            var degrade = ctx.createRadialGradient(cx, cy, 20, cx, cy, Math.max(f.largeur, f.hauteur) * 0.8);
            degrade.addColorStop(0, "#9B1C1F");
            degrade.addColorStop(1, "#3D0709");
            ctx.fillStyle = degrade;
            ctx.fillRect(0, 0, f.largeur, f.hauteur);

            // Le père Noël passe derrière les paillettes
            Gerer_pere_noel(f, t);

            // Paillettes
            f.etat.paillettes.forEach(function (q) {
                if (p.actif) {
                    var dx = p.x - q.x, dy = p.y - q.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < 150 && d > 5) {
                        var force = (1 - d / 150) * 0.25;
                        q.vx += -dy / d * force + dx / d * force * 0.15;
                        q.vy += dx / d * force + dy / d * force * 0.15;
                    }
                }
                q.vx *= 0.96;
                q.vy *= 0.96;
                q.x += q.vx + Math.sin(t / 1500 + q.phase) * 0.4;
                q.y += q.v + q.vy;
                q.rotation += 0.03;
                if (q.y > f.hauteur + 6) { q.y = -6; q.x = f.hasard(0, f.largeur); }
                if (q.x < -6) q.x = f.largeur + 6;
                if (q.x > f.largeur + 6) q.x = -6;

                // La paillette se retourne : elle s'affine puis brille
                var reflet = Math.abs(Math.cos(t / 300 + q.phase));
                ctx.save();
                ctx.translate(q.x, q.y);
                ctx.rotate(q.rotation);
                ctx.globalAlpha = 0.5 + 0.5 * reflet;
                ctx.fillStyle = reflet > 0.85 ? "#FFF6D8" : q.couleur;
                ctx.fillRect(-q.taille / 2, -q.taille * reflet / 2, q.taille, q.taille * reflet + 0.5);
                ctx.restore();
            });
            ctx.globalAlpha = 1;

            // Clic : gerbe de confettis
            if (p.clic) {
                p.clic = false;
                for (var i = 0; i < 70; i++) {
                    var angle = f.hasard(0, Math.PI * 2), vitesse = f.hasard(0.8, 4);
                    f.etat.confettis.push({x: p.x, y: p.y, vx: Math.cos(angle) * vitesse, vy: Math.sin(angle) * vitesse,
                                           vie: 1, couleur: f.choisir(CONFETTIS), r: f.hasard(1, 3)});
                }
            }
            f.etat.confettis = f.etat.confettis.filter(function (c) {
                c.x += c.vx;
                c.y += c.vy;
                c.vx *= 0.97;
                c.vy = c.vy * 0.97 + 0.04;
                c.vie -= 0.01;
                if (c.vie <= 0) return false;
                ctx.globalAlpha = c.vie;
                ctx.fillStyle = c.couleur;
                ctx.beginPath();
                ctx.arc(c.x, c.y, c.r, 0, Math.PI * 2);
                ctx.fill();
                return true;
            });
            ctx.globalAlpha = 1;
        }
    };
})());
