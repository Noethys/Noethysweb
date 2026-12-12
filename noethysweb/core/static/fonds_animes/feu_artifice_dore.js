/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Feu d'artifice doré » (jour de l'an) : des fusées rouge et or éclatent régulièrement
 *  en laissant des traînées scintillantes.
 *  Interaction : le pointeur trace une traînée d'étincelles comme un cierge magique ; un clic tire une fusée
 *  qui éclate à l'endroit visé.
 */

NoethysFondsAnimes.Enregistrer("feu_artifice_dore", (function () {
    var OR = ["#FAC775", "#EF9F27", "#F6E3A1", "#D4A84B"];
    var ROUGE = ["#E24B4A", "#F09595", "#A32D2D"];
    var FOND = "#14020A";
    var DELAI_FUSEES = 1400;
    var NBRE_MAX_PARTICULES = 1500;

    function Lancer(f, cible_x, cible_y) {
        f.etat.fusees.push({x: cible_x + f.hasard(-60, 60), y: f.hauteur + 5, cx: cible_x, cy: cible_y, couleurs: Math.random() < 0.6 ? OR : ROUGE});
    }

    function Eclater(f, x, y, couleurs) {
        for (var i = 0; i < 90; i++) {
            var angle = f.hasard(0, Math.PI * 2), vitesse = Math.sqrt(Math.random()) * 4.2;
            f.etat.particules.push({x: x, y: y, vx: Math.cos(angle) * vitesse, vy: Math.sin(angle) * vitesse, vie: 1,
                                    couleur: f.choisir(couleurs), scintille: Math.random() < 0.3, r: 1.6});
        }
    }

    return {
        // Fond figé (animations réduites) : peu d'images pour que les premières gerbes soient encore bien visibles
        images_figees: 28,

        init: function (f) {
            f.etat.fusees = [];
            f.etat.particules = [];
            f.etat.dernier_lancement = 0;
            f.ctx.fillStyle = FOND;
            f.ctx.fillRect(0, 0, f.largeur, f.hauteur);
            // Une première gerbe dès l'affichage (visible aussi quand le fond est figé)
            Eclater(f, f.largeur * 0.2, f.hauteur * 0.25, OR);
            Eclater(f, f.largeur * 0.8, f.hauteur * 0.3, ROUGE);
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat;

            // Voile sombre translucide : les particules laissent une traînée
            ctx.fillStyle = "rgba(20, 2, 10, 0.18)";
            ctx.fillRect(0, 0, f.largeur, f.hauteur);

            // Fusées automatiques et fusée tirée au clic
            if (t - e.dernier_lancement > DELAI_FUSEES) {
                Lancer(f, f.hasard(f.largeur * 0.08, f.largeur * 0.92), f.hasard(f.hauteur * 0.08, f.hauteur * 0.45));
                e.dernier_lancement = t;
            }
            if (p.clic) {
                p.clic = false;
                Lancer(f, p.x, p.y);
            }

            // Cierge magique : étincelles dorées sous le pointeur en mouvement
            if (p.actif && (Math.abs(p.vx) + Math.abs(p.vy)) > 0.5) {
                for (var k = 0; k < 4; k++) {
                    e.particules.push({x: p.x, y: p.y, vx: f.hasard(-1.5, 1.5), vy: f.hasard(-1.5, 0.8), vie: f.hasard(0.4, 0.8),
                                       couleur: f.choisir(OR), scintille: true, r: 1.2});
                }
            }
            p.vx *= 0.5;
            p.vy *= 0.5;

            e.fusees = e.fusees.filter(function (fu) {
                var dx = fu.cx - fu.x, dy = fu.cy - fu.y, d = Math.sqrt(dx * dx + dy * dy), pas = Math.min(7, d);
                if (d > 0) {
                    fu.x += dx / d * pas;
                    fu.y += dy / d * pas;
                }
                ctx.fillStyle = "#FFF6D8";
                ctx.beginPath();
                ctx.arc(fu.x, fu.y, 2, 0, Math.PI * 2);
                ctx.fill();
                ctx.globalAlpha = 0.7;
                ctx.fillStyle = "#EF9F27";
                ctx.beginPath();
                ctx.arc(fu.x + f.hasard(-1, 1), fu.y + 6, 1.2, 0, Math.PI * 2);
                ctx.fill();
                ctx.globalAlpha = 1;
                if (d < 8) {
                    Eclater(f, fu.x, fu.y, fu.couleurs);
                    return false;
                }
                return true;
            });

            if (e.particules.length > NBRE_MAX_PARTICULES) e.particules.splice(0, e.particules.length - NBRE_MAX_PARTICULES);
            e.particules = e.particules.filter(function (q) {
                q.vx *= 0.975;
                q.vy = q.vy * 0.975 + 0.04;
                q.x += q.vx;
                q.y += q.vy;
                q.vie -= 0.011;
                if (q.vie <= 0) return false;
                ctx.globalAlpha = q.vie;
                ctx.fillStyle = q.scintille && Math.random() < 0.5 ? "#ffffff" : q.couleur;
                ctx.beginPath();
                ctx.arc(q.x, q.y, q.r, 0, Math.PI * 2);
                ctx.fill();
                return true;
            });
            ctx.globalAlpha = 1;
        }
    };
})());
