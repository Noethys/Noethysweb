/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Graffitis » (ados) : un mur de briques se couvre de traits de bombe de peinture colorés
 *  qui coulent un peu, puis s'effacent lentement pour laisser la place à de nouveaux.
 *  Interaction : le pointeur peint à la bombe là où il passe ; un clic pose un grand motif (étoile, cœur,
 *  éclair, couronne, tache) et change de couleur.
 */

NoethysFondsAnimes.Enregistrer("graffitis", (function () {
    var COULEURS = ["#FF2E88", "#00E5FF", "#FFE45C", "#7CFF6B", "#FF8A3D", "#B388FF", "#FFFFFF"];
    var MOTIFS = ["etoile", "coeur", "eclair", "couronne", "tache"];
    var HAUTEUR_TROTTOIR = 36;

    function Pulveriser(c, f, x, y, rayon, couleur, densite) {
        c.fillStyle = couleur;
        for (var i = 0; i < densite; i++) {
            var a = Math.random() * Math.PI * 2, r = Math.pow(Math.random(), 1.6) * rayon;
            c.globalAlpha = Math.random() * 0.5 + 0.3;
            c.fillRect(x + Math.cos(a) * r, y + Math.sin(a) * r, 1.6, 1.6);
        }
        c.globalAlpha = 1;
    }

    function Chemin_motif(c, motif, x, y, s) {
        c.beginPath();
        if (motif === "etoile") {
            for (var i = 0; i < 10; i++) {
                var a = -Math.PI / 2 + i * Math.PI / 5, r = i % 2 ? s * 0.42 : s;
                c.lineTo(x + Math.cos(a) * r, y + Math.sin(a) * r);
            }
        } else if (motif === "coeur") {
            c.moveTo(x, y + s * 0.8);
            c.bezierCurveTo(x - s * 1.3, y - s * 0.1, x - s * 0.6, y - s * 1.1, x, y - s * 0.35);
            c.bezierCurveTo(x + s * 0.6, y - s * 1.1, x + s * 1.3, y - s * 0.1, x, y + s * 0.8);
        } else if (motif === "eclair") {
            [[0.15, -1], [-0.45, 0.1], [0, 0.1], [-0.2, 1], [0.5, -0.15], [0.05, -0.15], [0.35, -1]].forEach(function (pt) { c.lineTo(x + pt[0] * s, y + pt[1] * s); });
        } else if (motif === "couronne") {
            [[-1, 0.6], [-1, -0.5], [-0.5, 0], [0, -0.8], [0.5, 0], [1, -0.5], [1, 0.6]].forEach(function (pt) { c.lineTo(x + pt[0] * s, y + pt[1] * s); });
        } else {
            for (var k = 0; k <= 16; k++) {
                var b = k / 16 * Math.PI * 2, rr = s * (0.6 + 0.4 * Math.abs(Math.sin(k * 2.7)));
                c.lineTo(x + Math.cos(b) * rr, y + Math.sin(b) * rr);
            }
        }
        c.closePath();
    }

    return {
        init: function (f) {
            var e = f.etat;
            var W = f.largeur, H = f.hauteur;
            // Mur de briques dessiné une fois
            e.mur = document.createElement("canvas");
            e.mur.width = W;
            e.mur.height = H;
            var m = e.mur.getContext("2d");
            m.fillStyle = "#3A3A44";
            m.fillRect(0, 0, W, H);
            var lb = 64, hb = 26;
            for (var l = 0; l * hb < H; l++) {
                for (var x = -(l % 2) * lb / 2; x < W; x += lb) {
                    var gris = Math.round(f.hasard(70, 100));
                    m.fillStyle = "rgb(" + (gris + 8) + "," + gris + "," + (gris + 6) + ")";
                    m.fillRect(x + 2, l * hb + 2, lb - 4, hb - 4);
                    m.fillStyle = "rgba(0, 0, 0, 0.12)";
                    m.fillRect(x + 2, l * hb + hb - 6, lb - 4, 4);
                }
            }
            // Calque de peinture (s'efface lentement)
            e.peinture = document.createElement("canvas");
            e.peinture.width = W;
            e.peinture.height = H;
            e.pc = e.peinture.getContext("2d");
            e.couleur = 0;
            e.coulures = [];
            e.artiste = {phase: f.hasard(0, 6), couleur: 1};
            e.image = 0;
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat, pc = e.pc;
            var W = f.largeur, H = f.hauteur;
            e.image += 1;

            // La peinture s'efface doucement
            if (e.image % 4 === 0) {
                pc.globalCompositeOperation = "destination-out";
                pc.fillStyle = "rgba(0, 0, 0, 0.012)";
                pc.fillRect(0, 0, W, H);
                pc.globalCompositeOperation = "source-over";
            }

            // Pointeur : bombe de peinture
            if (p.actif && p.y < H - HAUTEUR_TROTTOIR) {
                var vitesse = Math.sqrt(p.vx * p.vx + p.vy * p.vy);
                var etapes = Math.max(1, Math.ceil(vitesse / 6));
                for (var s = 0; s < etapes; s++) {
                    Pulveriser(pc, f, p.x - p.vx * s / etapes, p.y - p.vy * s / etapes, 16, COULEURS[e.couleur], 26);
                }
                // Coulure quand on reste au même endroit
                if (vitesse < 1 && Math.random() < 0.05) e.coulures.push({x: p.x + f.hasard(-8, 8), y: p.y + 8, longueur: f.hasard(20, 70), couleur: COULEURS[e.couleur], fait: 0});
            } else {
                // Un artiste invisible trace des volutes quand personne ne peint
                var a = e.artiste;
                a.phase += 0.012;
                var ax = W * (0.5 + 0.42 * Math.sin(a.phase * 1.3)), ay = (H - HAUTEUR_TROTTOIR) * (0.5 + 0.38 * Math.sin(a.phase * 2.1 + 1));
                Pulveriser(pc, f, ax, ay, 12, COULEURS[a.couleur], 18);
                if (Math.random() < 0.004) a.couleur = (a.couleur + 1) % COULEURS.length;
                if (Math.random() < 0.01) e.coulures.push({x: ax, y: ay + 6, longueur: f.hasard(20, 60), couleur: COULEURS[a.couleur], fait: 0});
            }

            // Clic : grand motif à la bombe et nouvelle couleur
            if (p.clic) {
                p.clic = false;
                e.couleur = (e.couleur + 1) % COULEURS.length;
                var motif = f.choisir(MOTIFS), taille = f.hasard(45, 80), coul = COULEURS[e.couleur];
                pc.save();
                Chemin_motif(pc, motif, p.x, p.y, taille);
                pc.clip();
                for (var k = 0; k < 40; k++) Pulveriser(pc, f, p.x + f.hasard(-taille, taille), p.y + f.hasard(-taille, taille), taille * 0.5, coul, 40);
                pc.restore();
                // Contour sombre façon graffiti
                pc.strokeStyle = "rgba(20, 10, 30, 0.85)";
                pc.lineWidth = 4;
                pc.lineJoin = "round";
                Chemin_motif(pc, motif, p.x, p.y, taille);
                pc.stroke();
                for (var c2 = 0; c2 < 3; c2++) e.coulures.push({x: p.x + f.hasard(-taille * 0.5, taille * 0.5), y: p.y + taille * 0.4, longueur: f.hasard(30, 90), couleur: coul, fait: 0});
                // Petit éclat blanc
                pc.fillStyle = "rgba(255, 255, 255, 0.8)";
                pc.beginPath();
                pc.arc(p.x - taille * 0.35, p.y - taille * 0.3, taille * 0.08, 0, Math.PI * 2);
                pc.fill();
            }

            // Coulures qui descendent
            e.coulures = e.coulures.filter(function (c) {
                if (c.fait >= c.longueur) return false;
                c.fait += 0.6;
                pc.fillStyle = c.couleur;
                pc.globalAlpha = 0.8;
                pc.fillRect(c.x - 1.2, c.y + c.fait, 2.4, 1.2);
                if (c.fait >= c.longueur - 1) {
                    pc.beginPath();
                    pc.arc(c.x, c.y + c.fait + 1, 2.4, 0, Math.PI * 2);
                    pc.fill();
                }
                pc.globalAlpha = 1;
                return true;
            });

            ctx.drawImage(e.mur, 0, 0, W, H);
            ctx.drawImage(e.peinture, 0, 0, W, H);

            // Trottoir
            ctx.fillStyle = "#24242C";
            ctx.fillRect(0, H - HAUTEUR_TROTTOIR, W, HAUTEUR_TROTTOIR);
            ctx.fillStyle = "#4A4A56";
            ctx.fillRect(0, H - HAUTEUR_TROTTOIR, W, 4);

            // Bombe de peinture sous le pointeur
            if (p.actif && p.y < H - HAUTEUR_TROTTOIR) {
                ctx.save();
                ctx.translate(p.x + 22, p.y + 22);
                ctx.rotate(-0.6);
                ctx.fillStyle = "#D8D8E0";
                ctx.fillRect(-7, -4, 14, 30);
                ctx.fillStyle = COULEURS[e.couleur];
                ctx.fillRect(-7, 4, 14, 10);
                ctx.fillStyle = "#222228";
                ctx.fillRect(-3, -10, 6, 6);
                ctx.restore();
            }
            p.vx *= 0.6;
            p.vy *= 0.6;
        }
    };
})());
