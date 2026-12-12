/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Feuilles d'automne » : des feuilles d'érable, de chêne et de hêtre tombent en virevoltant sur un ciel
 *  de fin de journée, poussées par des rafales de vent, et forment un petit tapis en bas de l'écran.
 *  Interaction : les feuilles s'écartent du pointeur et suivent ses gestes rapides ; un clic crée un tourbillon
 *  qui soulève les feuilles posées à proximité.
 */

NoethysFondsAnimes.Enregistrer("feuilles_automne", (function () {
    var COULEURS = ["#D9541E", "#E8862A", "#F2B33D", "#B8321F", "#9C4A1E", "#C9A227", "#E06A2C"];
    var FORMES = ["erable", "erable", "chene", "hetre"];
    var TAILLE_SPRITE = 64;
    var NBRE_MAX_POSEES = 140;      // feuilles du tapis au sol
    var NBRE_INITIAL_POSEES = 45;   // tapis déjà formé à l'affichage
    var NBRE_MAX_TEMPORAIRES = 120; // feuilles créées par les tourbillons
    var DUREE_POSEE = 1500;         // nombre d'images avant qu'une feuille posée commence à s'effacer

    // --------------------------------------------------------------------------------------------------------
    // Dessin des formes (dans un repère de -1 à 1, pétiole vers le bas)
    // --------------------------------------------------------------------------------------------------------
    function Chemin_erable(ctx) {
        // Lobes : angle (degrés, -90 = haut) et longueur
        var lobes = [[-90, 1], [-35, 0.88], [30, 0.55], [150, 0.55], [-145, 0.88]];
        var points = [];
        lobes.forEach(function (lobe, i) {
            var a = lobe[0], l = lobe[1];
            var suivant = lobes[(i + 1) % lobes.length][0];
            if (suivant < a) suivant += 360;
            // Dents de part et d'autre de la pointe
            points.push([a - 16, l * 0.6], [a - 9, l * 0.78], [a - 4, l * 0.7], [a, l], [a + 4, l * 0.7], [a + 9, l * 0.78], [a + 16, l * 0.6]);
            // Creux entre deux lobes (plus profond au niveau du pétiole)
            var milieu = (a + suivant) / 2;
            points.push([milieu, (i === 2) ? 0.12 : 0.32]);
        });
        ctx.beginPath();
        points.forEach(function (pt, i) {
            var r = pt[0] * Math.PI / 180;
            var x = Math.cos(r) * pt[1], y = Math.sin(r) * pt[1] + 0.12;
            if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        });
        ctx.closePath();
    }

    function Chemin_chene(ctx) {
        // Feuille allongée aux bords lobés
        ctx.beginPath();
        var nbre = 60;
        for (var i = 0; i <= nbre; i++) {
            var u = i / nbre * Math.PI * 2;
            var y = -Math.cos(u) * 0.95;
            var largeur = Math.sin(u) * 0.48 * (0.75 + 0.25 * Math.sin((y + 1) * 1.5));
            largeur *= 0.78 + 0.22 * Math.abs(Math.sin(u * 3.5));
            if (i === 0) ctx.moveTo(largeur, y); else ctx.lineTo(largeur, y);
        }
        ctx.closePath();
    }

    function Chemin_hetre(ctx) {
        // Feuille ovale et pointue
        ctx.beginPath();
        ctx.moveTo(0, -0.95);
        ctx.bezierCurveTo(0.55, -0.55, 0.55, 0.45, 0, 0.8);
        ctx.bezierCurveTo(-0.55, 0.45, -0.55, -0.55, 0, -0.95);
        ctx.closePath();
    }

    function Assombrir(couleur, k) {
        var n = parseInt(couleur.slice(1), 16);
        var r = Math.round(((n >> 16) & 255) * k), g = Math.round(((n >> 8) & 255) * k), b = Math.round((n & 255) * k);
        return "rgb(" + r + "," + g + "," + b + ")";
    }

    function Creer_sprite(forme, couleur) {
        var canvas = document.createElement("canvas");
        canvas.width = canvas.height = TAILLE_SPRITE;
        var ctx = canvas.getContext("2d");
        ctx.translate(TAILLE_SPRITE / 2, TAILLE_SPRITE / 2);
        ctx.scale(TAILLE_SPRITE * 0.44, TAILLE_SPRITE * 0.44);

        // Pétiole
        ctx.strokeStyle = Assombrir(couleur, 0.55);
        ctx.lineWidth = 0.06;
        ctx.lineCap = "round";
        ctx.beginPath();
        ctx.moveTo(0, 0.6);
        ctx.lineTo(0.03, 1.05);
        ctx.stroke();

        // Limbe avec un léger dégradé
        if (forme === "erable") Chemin_erable(ctx);
        else if (forme === "chene") Chemin_chene(ctx);
        else Chemin_hetre(ctx);
        var degrade = ctx.createLinearGradient(-0.8, -0.8, 0.8, 0.8);
        degrade.addColorStop(0, couleur);
        degrade.addColorStop(1, Assombrir(couleur, 0.78));
        ctx.fillStyle = degrade;
        ctx.fill();

        // Nervures
        ctx.save();
        ctx.clip();
        ctx.strokeStyle = Assombrir(couleur, 0.6);
        ctx.globalAlpha = 0.55;
        ctx.lineWidth = 0.035;
        ctx.beginPath();
        if (forme === "erable") {
            [-90, -35, 30, 150, -145].forEach(function (a) {
                var r = a * Math.PI / 180;
                ctx.moveTo(0, 0.12);
                ctx.lineTo(Math.cos(r) * 0.8, Math.sin(r) * 0.8 + 0.12);
            });
        } else {
            ctx.moveTo(0, 0.8);
            ctx.lineTo(0, -0.9);
            for (var k = -0.6; k <= 0.5; k += 0.28) {
                ctx.moveTo(0, k + 0.12);
                ctx.lineTo(0.42, k - 0.12);
                ctx.moveTo(0, k + 0.12);
                ctx.lineTo(-0.42, k - 0.12);
            }
        }
        ctx.stroke();
        ctx.restore();
        return canvas;
    }

    var sprites = null;
    function Get_sprites() {
        // Les sprites sont créés une seule fois et partagés (page de connexion et vignettes du paramétrage)
        if (!sprites) {
            sprites = {};
            ["erable", "chene", "hetre"].forEach(function (forme) {
                sprites[forme] = COULEURS.map(function (couleur) { return Creer_sprite(forme, couleur); });
            });
        }
        return sprites;
    }

    // --------------------------------------------------------------------------------------------------------
    // Feuilles
    // --------------------------------------------------------------------------------------------------------
    function Nouvelle_feuille(f, partout) {
        var lointaine = Math.random() < 0.35;   // feuilles d'arrière-plan : plus petites, plus pâles, plus lentes
        var forme = f.choisir(FORMES);
        var vent = f.etat.vent || 0;
        var x = f.hasard(0, f.largeur), y = partout ? f.hasard(-20, f.hauteur) : f.hasard(-60, -20);
        // Par grand vent, une partie des feuilles arrive par le côté
        if (!partout && Math.abs(vent) > 1 && Math.random() < 0.5) {
            x = vent > 0 ? -30 : f.largeur + 30;
            y = f.hasard(-20, f.hauteur * 0.6);
        }
        return {
            x: x, y: y,
            taille: lointaine ? f.hasard(7, 12) : f.hasard(15, 28),
            profondeur: lointaine ? 0.55 : 1,
            v: lointaine ? f.hasard(0.35, 0.6) : f.hasard(0.6, 1.1),
            sprite: f.choisir(Get_sprites()[forme]),
            angle: f.hasard(0, Math.PI * 2),
            rotation: f.hasard(-0.03, 0.03),
            bascule: f.hasard(0, Math.PI * 2),     // retournement de la feuille (effet 3D)
            vitesse_bascule: f.hasard(0.02, 0.06),
            phase: f.hasard(0, Math.PI * 2),
            amplitude: f.hasard(0.6, 1.6),
            vx: 0, vy: 0
        };
    }

    function Poser(f, feuille, x) {
        var posees = f.etat.posees;
        posees.push({
            x: x, y: f.hauteur - f.hasard(1, 12),
            taille: feuille.taille * (feuille.profondeur < 1 ? 1.3 : 1),
            sprite: feuille.sprite,
            angle: f.hasard(0, Math.PI * 2),
            aplatissement: f.hasard(0.45, 0.8),
            age: 0, opacite: 1
        });
        if (posees.length > NBRE_MAX_POSEES) posees.splice(0, posees.length - NBRE_MAX_POSEES);
    }

    function Dessiner_feuille(ctx, fe, echelle_x, opacite) {
        ctx.save();
        ctx.globalAlpha = opacite;
        ctx.translate(fe.x, fe.y);
        ctx.rotate(fe.angle);
        ctx.scale(echelle_x, 1);
        ctx.drawImage(fe.sprite, -fe.taille, -fe.taille, fe.taille * 2, fe.taille * 2);
        ctx.restore();
    }

    return {
        images_figees: 120,

        init: function (f) {
            var nbre = Math.round(Math.min(90, Math.max(30, f.largeur * f.hauteur / 14000)));
            var e = f.etat;
            e.vent = 0;
            e.rafale = 0;
            e.prochaine_rafale = f.hasard(300, 700);
            e.image = 0;
            e.feuilles = [];
            e.temporaires = [];
            e.posees = [];
            e.tourbillons = [];
            for (var i = 0; i < nbre; i++) e.feuilles.push(Nouvelle_feuille(f, true));
            for (var j = 0; j < NBRE_INITIAL_POSEES * Math.min(1, f.largeur / 1400); j++) {
                Poser(f, Nouvelle_feuille(f, true), f.hasard(0, f.largeur));
                e.posees[e.posees.length - 1].age = f.hasard(0, DUREE_POSEE * 0.6);
            }
            // Lueurs du soleil couchant (calculées une fois)
            e.lueurs = [];
            for (var k = 0; k < 7; k++) {
                e.lueurs.push({x: f.hasard(0, f.largeur), y: f.hasard(0, f.hauteur * 0.7), r: f.hasard(40, 140), phase: f.hasard(0, 6)});
            }
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat;
            e.image += 1;

            // Ciel de fin de journée
            var ciel = ctx.createLinearGradient(0, 0, 0, f.hauteur);
            ciel.addColorStop(0, "#2B1B33");
            ciel.addColorStop(0.55, "#5A2A24");
            ciel.addColorStop(1, "#8A4A1C");
            ctx.fillStyle = ciel;
            ctx.fillRect(0, 0, f.largeur, f.hauteur);

            // Halo du soleil bas sur l'horizon
            var soleil = ctx.createRadialGradient(f.largeur * 0.78, f.hauteur * 1.05, 10, f.largeur * 0.78, f.hauteur * 1.05, Math.max(f.largeur, f.hauteur) * 0.75);
            soleil.addColorStop(0, "rgba(255, 176, 80, 0.45)");
            soleil.addColorStop(1, "rgba(255, 176, 80, 0)");
            ctx.fillStyle = soleil;
            ctx.fillRect(0, 0, f.largeur, f.hauteur);

            // Lueurs flottantes (bokeh)
            e.lueurs.forEach(function (l) {
                var a = 0.05 + 0.03 * Math.sin(t / 3000 + l.phase);
                var g = ctx.createRadialGradient(l.x, l.y, 0, l.x, l.y, l.r);
                g.addColorStop(0, "rgba(255, 200, 120, " + a + ")");
                g.addColorStop(1, "rgba(255, 200, 120, 0)");
                ctx.fillStyle = g;
                ctx.fillRect(l.x - l.r, l.y - l.r, l.r * 2, l.r * 2);
            });

            // Vent : brise de fond qui ondule, et rafales régulières
            e.prochaine_rafale -= 1;
            if (e.prochaine_rafale <= 0) {
                e.rafale = f.hasard(1.5, 3) * (Math.random() < 0.7 ? 1 : -1);
                e.prochaine_rafale = f.hasard(500, 1100);
            }
            e.rafale *= 0.992;
            e.vent = 0.35 * Math.sin(t / 7000) + 0.2 * Math.sin(t / 2300 + 1) + e.rafale;

            // Clic : tourbillon qui soulève les feuilles posées et en fait tournoyer de nouvelles
            if (p.clic) {
                p.clic = false;
                e.tourbillons.push({x: p.x, y: p.y, vie: 1});
                e.posees = e.posees.filter(function (q) {
                    var dx = q.x - p.x, dy = q.y - p.y;
                    if (dx * dx + dy * dy > 220 * 220) return true;
                    var feuille = Nouvelle_feuille(f, true);
                    feuille.x = q.x; feuille.y = q.y; feuille.sprite = q.sprite; feuille.taille = q.taille; feuille.profondeur = 1;
                    feuille.vx = (dx > 0 ? 1 : -1) * f.hasard(1, 4);
                    feuille.vy = -f.hasard(4, 9);
                    feuille.temporaire = true;
                    e.temporaires.push(feuille);
                    return false;
                });
                for (var k = 0; k < 16; k++) {
                    var angle = f.hasard(0, Math.PI * 2), vitesse = f.hasard(2, 6);
                    var nouvelle = Nouvelle_feuille(f, true);
                    nouvelle.x = p.x; nouvelle.y = p.y; nouvelle.profondeur = 1; nouvelle.taille = f.hasard(12, 22);
                    nouvelle.vx = Math.cos(angle) * vitesse;
                    nouvelle.vy = Math.sin(angle) * vitesse - 2;
                    nouvelle.temporaire = true;
                    e.temporaires.push(nouvelle);
                }
                if (e.temporaires.length > NBRE_MAX_TEMPORAIRES) e.temporaires.splice(0, e.temporaires.length - NBRE_MAX_TEMPORAIRES);
            }
            e.tourbillons = e.tourbillons.filter(function (tb) { tb.vie -= 0.012; return tb.vie > 0; });

            // Tapis de feuilles posées (semi-transparent pour laisser lisible le pied de page)
            e.posees = e.posees.filter(function (q) {
                q.age += 1;
                if (q.age > DUREE_POSEE) q.opacite -= 0.004;
                if (q.opacite <= 0) return false;
                ctx.save();
                ctx.globalAlpha = 0.6 * q.opacite;
                ctx.translate(q.x, q.y);
                ctx.scale(1, q.aplatissement);
                ctx.rotate(q.angle);
                ctx.drawImage(q.sprite, -q.taille, -q.taille, q.taille * 2, q.taille * 2);
                ctx.restore();
                return true;
            });

            // Feuilles en vol : arrière-plan d'abord, puis premier plan et feuilles des tourbillons
            function Animer(fe) {
                var prof = fe.profondeur;
                // Pointeur : les feuilles s'écartent et suivent les gestes rapides
                if (p.actif) {
                    var dx = fe.x - p.x, dy = fe.y - p.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < 120 && d > 0) {
                        var k = (1 - d / 120) * prof;
                        fe.vx += dx / d * k * 0.6 + p.vx * 0.08 * k;
                        fe.vy += dy / d * k * 0.6 + p.vy * 0.08 * k;
                        fe.vitesse_bascule = Math.min(0.2, fe.vitesse_bascule + 0.01 * k);
                    }
                }
                // Tourbillons : rotation autour du point cliqué avec une aspiration vers le haut
                e.tourbillons.forEach(function (tb) {
                    var dx = fe.x - tb.x, dy = fe.y - tb.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < 200 && d > 5) {
                        var k = (1 - d / 200) * tb.vie * 0.5;
                        fe.vx += -dy / d * k;
                        fe.vy += dx / d * k - k * 0.4;
                    }
                });
                fe.vx = fe.vx * 0.96 + (e.vent * prof - fe.vx) * 0.01;
                fe.vy *= 0.96;
                fe.vitesse_bascule += (0.04 - fe.vitesse_bascule) * 0.01;
                fe.phase += 0.02;
                fe.bascule += fe.vitesse_bascule;
                fe.angle += fe.rotation + fe.vx * 0.004;
                // Chute oscillante : la feuille plane puis glisse
                var balancement = Math.sin(fe.phase) * fe.amplitude * prof;
                fe.x += fe.vx + balancement;
                fe.y += fe.vy + fe.v * (0.7 + 0.5 * Math.abs(Math.cos(fe.phase)));
            }

            function Traiter(liste, temporaire) {
                for (var i = liste.length - 1; i >= 0; i--) {
                    var fe = liste[i];
                    Animer(fe);
                    // Sortie par les côtés
                    if (fe.x < -60 || fe.x > f.largeur + 60) {
                        if (temporaire) { liste.splice(i, 1); continue; }
                        liste[i] = Nouvelle_feuille(f, false);
                        continue;
                    }
                    // Arrivée au sol : les feuilles de premier plan rejoignent le tapis
                    if (fe.y > f.hauteur - 6) {
                        if (fe.profondeur === 1 || Math.random() < 0.3) Poser(f, fe, fe.x);
                        if (temporaire) { liste.splice(i, 1); continue; }
                        liste[i] = Nouvelle_feuille(f, false);
                        continue;
                    }
                    Dessiner_feuille(ctx, fe, Math.cos(fe.bascule), fe.profondeur < 1 ? 0.5 : 0.95);
                }
            }
            e.feuilles.sort(function (a, b) { return a.profondeur - b.profondeur; });
            Traiter(e.feuilles, false);
            Traiter(e.temporaires, true);
            ctx.globalAlpha = 1;

            p.vx *= 0.6;
            p.vy *= 0.6;
        }
    };
})());
