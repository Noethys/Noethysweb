/*
 *  Copyright (c) 2019-2026 Ivan LUCAS.
 *  Noethysweb, application de gestion multi-activités.
 *  Distribué sous licence GNU GPL.
 *
 *  Fond animé « Ballons » : des ballons de baudruche s'envolent en se balançant dans un ciel clair.
 *  Interaction : le pointeur bouscule les ballons ; un clic sur un ballon le fait éclater (confettis, la ficelle tombe),
 *  un clic dans le ciel gonfle un nouveau ballon qui s'envole à son tour.
 */

NoethysFondsAnimes.Enregistrer("ballons", (function () {
    var COULEURS = ["#E24B4A", "#EF9F27", "#FAC775", "#639922", "#1D9E75", "#378ADD", "#7F77DD", "#D4537E"];
    var NBRE_MAX_BALLONS = 60;

    function Nouveau_ballon(f, partout) {
        return {
            x: f.hasard(0, f.largeur),
            y: partout ? f.hasard(f.hauteur * 0.1, f.hauteur * 1.3) : f.hauteur + f.hasard(40, 120),
            r: f.hasard(16, 30),
            v: f.hasard(0.35, 0.8),
            phase: f.hasard(0, 6),
            couleur: f.choisir(COULEURS),
            vx: 0, vy: 0,
            gonflage: 1
        };
    }

    function Dessiner_ballon(ctx, b, t) {
        var r = b.r * b.gonflage, x = b.x + Math.sin(t / 1500 + b.phase) * 14, y = b.y;
        b.affiche_x = x;
        if (r < 1) return;
        // Ficelle
        ctx.strokeStyle = "rgba(68, 68, 68, 0.35)";
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(x, y + r * 1.25);
        ctx.quadraticCurveTo(x + 8 + Math.sin(t / 700 + b.phase) * 4, y + r * 2.1, x, y + r * 3.2);
        ctx.stroke();
        // Ballon et nœud
        ctx.fillStyle = b.couleur;
        ctx.beginPath();
        ctx.ellipse(x, y, r, r * 1.2, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.beginPath();
        ctx.moveTo(x - 4 * b.gonflage, y + r * 1.32);
        ctx.lineTo(x + 4 * b.gonflage, y + r * 1.32);
        ctx.lineTo(x, y + r * 1.16);
        ctx.fill();
        // Reflet
        ctx.fillStyle = "rgba(255, 255, 255, 0.45)";
        ctx.beginPath();
        ctx.ellipse(x - r * 0.35, y - r * 0.45, r * 0.2, r * 0.32, -0.5, 0, Math.PI * 2);
        ctx.fill();
    }

    return {
        init: function (f) {
            var nbre = Math.round(Math.min(26, Math.max(8, f.largeur * f.hauteur / 40000)));
            f.etat.nbre_base = nbre;
            f.etat.ballons = [];
            f.etat.morceaux = [];
            f.etat.ficelles = [];
            for (var i = 0; i < nbre; i++) f.etat.ballons.push(Nouveau_ballon(f, true));
        },

        dessiner: function (f, t) {
            var ctx = f.ctx, p = f.pointeur, e = f.etat;

            var ciel = ctx.createLinearGradient(0, 0, 0, f.hauteur);
            ciel.addColorStop(0, "#B5D4F4");
            ciel.addColorStop(1, "#E6F1FB");
            ctx.fillStyle = ciel;
            ctx.fillRect(0, 0, f.largeur, f.hauteur);

            // Clic : éclate le ballon visé, ou gonfle un nouveau ballon dans le ciel
            if (p.clic) {
                p.clic = false;
                var cible = null;
                e.ballons.forEach(function (b) {
                    var dx = (p.x - (b.affiche_x || b.x)) / b.r, dy = (p.y - b.y) / (b.r * 1.2);
                    if (dx * dx + dy * dy <= 1.2) cible = b;
                });
                if (cible) {
                    for (var k = 0; k < 18; k++) {
                        var angle = f.hasard(0, Math.PI * 2), vitesse = f.hasard(1.5, 5);
                        e.morceaux.push({x: cible.affiche_x, y: cible.y, vx: Math.cos(angle) * vitesse, vy: Math.sin(angle) * vitesse,
                                         angle: f.hasard(0, 6), va: f.hasard(-0.3, 0.3), taille: f.hasard(3, 7), couleur: cible.couleur, vie: 1});
                    }
                    e.morceaux.push({anneau: true, x: cible.affiche_x, y: cible.y, r: cible.r, couleur: cible.couleur, vie: 1});
                    e.ficelles.push({x: cible.affiche_x, y: cible.y + cible.r * 1.3, vy: 0, longueur: cible.r * 2, vie: 1});
                    e.ballons.splice(e.ballons.indexOf(cible), 1);
                    if (e.ballons.length < e.nbre_base) e.ballons.push(Nouveau_ballon(f, false));
                } else if (e.ballons.length < NBRE_MAX_BALLONS) {
                    var nouveau = Nouveau_ballon(f, false);
                    nouveau.x = p.x;
                    nouveau.y = p.y;
                    nouveau.phase = -t / 1500;  // le balancement démarre au point du clic
                    nouveau.gonflage = 0;
                    nouveau.temporaire = true;
                    e.ballons.push(nouveau);
                }
            }

            // Ballons
            for (var i = e.ballons.length - 1; i >= 0; i--) {
                var b = e.ballons[i];
                if (b.gonflage < 1) b.gonflage = Math.min(1, b.gonflage + 0.04);
                // Survol : le pointeur bouscule le ballon
                if (p.actif) {
                    var dx = (b.affiche_x || b.x) - p.x, dy = b.y - p.y, d = Math.sqrt(dx * dx + dy * dy), zone = b.r + 30;
                    if (d < zone && d > 0) {
                        var force = (1 - d / zone) * 1.2;
                        b.vx += dx / d * force + p.vx * 0.05;
                        b.vy += dy / d * force + p.vy * 0.05;
                    }
                }
                b.vx *= 0.94;
                b.vy *= 0.94;
                b.x += b.vx;
                b.y += b.vy - (b.gonflage < 1 ? 0 : b.v);
                if (b.x < -60) b.x = f.largeur + 60;
                if (b.x > f.largeur + 60) b.x = -60;
                if (b.y < -b.r * 4) {
                    if (b.temporaire) { e.ballons.splice(i, 1); continue; }
                    e.ballons[i] = Nouveau_ballon(f, false);
                    continue;
                }
                Dessiner_ballon(ctx, b, t);
            }

            // Ficelles qui tombent
            e.ficelles = e.ficelles.filter(function (fi) {
                fi.vy += 0.15;
                fi.y += fi.vy;
                fi.vie -= 0.012;
                if (fi.vie <= 0 || fi.y > f.hauteur + 20) return false;
                ctx.globalAlpha = fi.vie;
                ctx.strokeStyle = "rgba(68, 68, 68, 0.5)";
                ctx.lineWidth = 1;
                ctx.beginPath();
                ctx.moveTo(fi.x, fi.y);
                ctx.quadraticCurveTo(fi.x - 6, fi.y + fi.longueur / 2, fi.x + 2, fi.y + fi.longueur);
                ctx.stroke();
                ctx.globalAlpha = 1;
                return true;
            });

            // Morceaux de baudruche et onde de l'éclatement
            e.morceaux = e.morceaux.filter(function (m) {
                m.vie -= m.anneau ? 0.06 : 0.018;
                if (m.vie <= 0) return false;
                ctx.globalAlpha = m.vie;
                if (m.anneau) {
                    ctx.strokeStyle = m.couleur;
                    ctx.lineWidth = 2;
                    ctx.beginPath();
                    ctx.arc(m.x, m.y, m.r + (1 - m.vie) * 30, 0, Math.PI * 2);
                    ctx.stroke();
                } else {
                    m.vx *= 0.97;
                    m.vy = m.vy * 0.97 + 0.12;
                    m.x += m.vx;
                    m.y += m.vy;
                    m.angle += m.va;
                    ctx.save();
                    ctx.translate(m.x, m.y);
                    ctx.rotate(m.angle);
                    ctx.fillStyle = m.couleur;
                    ctx.fillRect(-m.taille / 2, -m.taille / 4, m.taille, m.taille / 2);
                    ctx.restore();
                }
                ctx.globalAlpha = 1;
                return true;
            });
        }
    };
})());
