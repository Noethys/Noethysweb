/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Formes ludiques » : ronds, carrés, triangles et étoiles colorés flottent en tournant sur un fond crème.
 *  Interaction : les formes s'écartent du pointeur en tourbillonnant ; un clic fait jaillir une gerbe de nouvelles
 *  formes qui apparaissent avec un petit rebond, et bouscule celles qui sont tout près.
 */

NoethysFondsAnimes.Enregistrer("formes_ludiques", (function () {
    var COULEURS = ["#E24B4A", "#EF9F27", "#FAC775", "#639922", "#1D9E75", "#378ADD", "#7F77DD", "#D4537E"];
    var NBRE_MAX_FORMES = 160;

    function Nouvelle_forme(f, x, y) {
        return {
            x: x === undefined ? f.hasard(0, f.largeur) : x,
            y: y === undefined ? f.hasard(0, f.hauteur) : y,
            taille: f.hasard(8, 22),
            angle: f.hasard(0, 6),
            va: f.hasard(-0.01, 0.01),
            vx: f.hasard(-0.4, 0.4),
            vy: f.hasard(-0.4, 0.4),
            couleur: f.choisir(COULEURS),
            type: Math.floor(Math.random() * 4),
            echelle: 1,      // échelle affichée
            cible: 1,        // échelle visée (0 = la forme disparaît)
            vitesse_echelle: 0
        };
    }

    function Etoile(ctx, r) {
        ctx.beginPath();
        for (var i = 0; i < 10; i++) {
            var a = i * Math.PI / 5 - Math.PI / 2, q = i % 2 ? r * 0.45 : r;
            ctx.lineTo(Math.cos(a) * q, Math.sin(a) * q);
        }
        ctx.closePath();
    }

    function Dessiner_forme(ctx, forme) {
        var s = forme.taille * forme.echelle;
        if (s <= 0.2) return;
        ctx.save();
        ctx.translate(forme.x, forme.y);
        ctx.rotate(forme.angle);
        ctx.fillStyle = forme.couleur;
        ctx.beginPath();
        if (forme.type === 0) {
            ctx.arc(0, 0, s, 0, Math.PI * 2);
        } else if (forme.type === 1) {
            ctx.rect(-s, -s, s * 2, s * 2);
        } else if (forme.type === 2) {
            ctx.moveTo(0, -s * 1.2);
            ctx.lineTo(s * 1.1, s * 0.8);
            ctx.lineTo(-s * 1.1, s * 0.8);
            ctx.closePath();
        } else {
            Etoile(ctx, s * 1.3);
        }
        ctx.fill();
        ctx.restore();
    }

    return {
        init: function (f) {
            var nbre = Math.round(Math.min(70, Math.max(20, f.largeur * f.hauteur / 16000)));
            f.etat.nbre_base = nbre;
            f.etat.formes = [];
            for (var i = 0; i < nbre; i++) f.etat.formes.push(Nouvelle_forme(f));
        },

        dessiner: function (f) {
            var ctx = f.ctx, p = f.pointeur, formes = f.etat.formes;
            ctx.fillStyle = "#FFF8EC";
            ctx.fillRect(0, 0, f.largeur, f.hauteur);

            // Clic : gerbe de nouvelles formes et bousculade autour du point
            if (p.clic) {
                p.clic = false;
                formes.forEach(function (forme) {
                    var dx = forme.x - p.x, dy = forme.y - p.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < 140 && d > 0) {
                        forme.vx += dx / d * 6 * (1 - d / 140);
                        forme.vy += dy / d * 6 * (1 - d / 140);
                        forme.va += f.hasard(-0.15, 0.15);
                    }
                });
                for (var k = 0; k < 12; k++) {
                    var nouvelle = Nouvelle_forme(f, p.x, p.y), angle = k / 12 * Math.PI * 2, vitesse = f.hasard(2, 5);
                    nouvelle.vx = Math.cos(angle) * vitesse;
                    nouvelle.vy = Math.sin(angle) * vitesse;
                    nouvelle.va = f.hasard(-0.1, 0.1);
                    nouvelle.echelle = 0;
                    formes.push(nouvelle);
                }
                // Trop de formes : les plus anciennes ajoutées rapetissent puis disparaissent
                var surplus = formes.length - NBRE_MAX_FORMES;
                for (var i = f.etat.nbre_base; i < formes.length && surplus > 0; i++) {
                    if (formes[i].cible !== 0) { formes[i].cible = 0; surplus--; }
                }
            }

            ctx.globalAlpha = 0.78;
            for (var j = formes.length - 1; j >= 0; j--) {
                var forme = formes[j];

                // Survol : la forme s'écarte en tourbillonnant
                if (p.actif) {
                    var dx = forme.x - p.x, dy = forme.y - p.y, d = Math.sqrt(dx * dx + dy * dy);
                    if (d < 120 && d > 0) {
                        var force = (1 - d / 120) * 0.35;
                        forme.vx += dx / d * force - dy / d * force * 0.6;
                        forme.vy += dy / d * force + dx / d * force * 0.6;
                        forme.va += 0.004 * (forme.va >= 0 ? 1 : -1);
                    }
                }

                // Vitesse : retour progressif à une dérive tranquille
                var vitesse_actuelle = Math.sqrt(forme.vx * forme.vx + forme.vy * forme.vy);
                if (vitesse_actuelle > 0.45) {
                    forme.vx *= 0.96;
                    forme.vy *= 0.96;
                }
                forme.va = Math.max(-0.2, Math.min(0.2, forme.va * 0.99));
                forme.x += forme.vx;
                forme.y += forme.vy;
                forme.angle += forme.va;

                // Les formes réapparaissent de l'autre côté de l'écran
                var marge = forme.taille * 2;
                if (forme.x < -marge) forme.x = f.largeur + marge;
                if (forme.x > f.largeur + marge) forme.x = -marge;
                if (forme.y < -marge) forme.y = f.hauteur + marge;
                if (forme.y > f.hauteur + marge) forme.y = -marge;

                // Échelle avec rebond (ressort amorti)
                forme.vitesse_echelle += (forme.cible - forme.echelle) * 0.12;
                forme.vitesse_echelle *= 0.75;
                forme.echelle += forme.vitesse_echelle;
                if (forme.cible === 0 && forme.echelle < 0.03) {
                    formes.splice(j, 1);
                    continue;
                }
                Dessiner_forme(ctx, forme);
            }
            ctx.globalAlpha = 1;
        }
    };
})());
