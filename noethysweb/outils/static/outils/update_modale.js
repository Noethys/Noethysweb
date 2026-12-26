/*
 * Modale d'attente pendant l'installation d'une mise à jour (outils/update_modale.html).
 *
 * Les étapes avancent au minuteur (la mise à jour dure environ 20 à 25 secondes),
 * la dernière attend la réponse réelle du serveur.
 *
 * Utilisation :
 *   ModaleMiseAJour.lancer({url: "...", csrf: "..."});
 *
 * Options :
 *   url          URL qui lance la mise à jour en POST (obligatoire)
 *   csrf         jeton CSRF (sinon lu dans le cookie csrftoken)
 *   urlPing      URL interrogée si la connexion est coupée pendant le redémarrage
 *                (par défaut : la page courante)
 *   apresSucces  fonction appelée à la fin (par défaut : rechargement de la page)
 *
 * Réponse attendue : JSON {"succes": true} ou {"succes": false, "message": "..."}.
 */
(function (window, $) {
  "use strict";

  // Durée de chaque étape en secondes. La dernière attend la réponse du serveur.
  var DUREES = [3, 5, 6, 6];
  var DUREE_TOTALE = 20;           // fin de l'étape 4
  var PING_INTERVALLE = 2000;      // ms
  var PING_DELAI_MAX = 120000;     // ms avant d'abandonner

  var $modal, $etapes, $barre, $barreConteneur, $pct, $statut;
  var debut, minuteur, etapeCourante, termine;

  function lireCookie(nom) {
    var m = document.cookie.match("(^|;)\\s*" + nom + "=([^;]*)");
    return m ? decodeURIComponent(m[2]) : null;
  }

  function afficherEtape(index) {
    etapeCourante = index;
    $etapes.each(function (i) {
      this.className = i < index ? "is-done" : (i === index ? "is-active" : "is-todo");
    });
    if (index < $etapes.length) {
      $statut.text("Étape " + (index + 1) + " sur " + $etapes.length);
    }
  }

  function afficherPourcentage(p) {
    var v = Math.round(p);
    $barre.css("width", v + "%");
    $pct.text(v + " %");
    $barreConteneur.attr("aria-valuenow", v);
  }

  function boucle() {
    if (termine) return;
    var t = (Date.now() - debut) / 1000;

    // Étape selon le temps écoulé, sans jamais dépasser l'avant-dernière + 1
    var cumul = 0, index = 0;
    for (var i = 0; i < DUREES.length; i++) {
      cumul += DUREES[i];
      if (t >= cumul) index = i + 1;
    }
    if (index !== etapeCourante) afficherEtape(index);

    // 0 → 85 % sur les 20 premières secondes, puis approche lente de 90 %
    var p = t <= DUREE_TOTALE ? t / DUREE_TOTALE * 85
                              : 85 + 5 * (1 - Math.exp(-(t - DUREE_TOTALE) / 5));
    afficherPourcentage(p);
  }

  function succes(options) {
    termine = true;
    clearInterval(minuteur);
    // Coche les étapes restantes l'une après l'autre
    var i = etapeCourante;
    (function suivante() {
      if (i < $etapes.length) {
        $etapes.eq(i).attr("class", "is-done");
        i++;
        setTimeout(suivante, 150);
        return;
      }
      afficherPourcentage(100);
      $statut.text("Terminé, rechargement…");
      $(window).off("beforeunload.maj");
      setTimeout(function () {
        if (typeof options.apresSucces === "function") options.apresSucces();
        else window.location.reload();
      }, 1200);
    })();
  }

  function erreur(message) {
    termine = true;
    clearInterval(minuteur);
    $etapes.eq(Math.min(etapeCourante, $etapes.length - 1)).attr("class", "is-error");
    $statut.text("La mise à jour a échoué");
    $modal.addClass("is-error").find(".maj-erreur-message")
      .text(message || "La mise à jour a échoué. Veuillez réessayer ou consulter les journaux du serveur.");
    $(window).off("beforeunload.maj");
  }

  // Le serveur redémarre : on attend qu'il réponde de nouveau
  function attendreServeur(options) {
    var limite = Date.now() + PING_DELAI_MAX;
    (function ping() {
      fetch(options.urlPing || window.location.href, { method: "GET", cache: "no-store", credentials: "same-origin" })
        .then(function (r) {
          if (r.ok) succes(options);
          else throw new Error("HTTP " + r.status);
        })
        .catch(function () {
          if (Date.now() < limite) setTimeout(ping, PING_INTERVALLE);
          else erreur("Le serveur ne répond plus. Patientez quelques minutes puis rechargez la page.");
        });
    })();
  }

  function lancer(options) {
    options = options || {};
    $modal = $("#modal-maj");
    $etapes = $modal.find(".maj-etapes li");
    $barre = $modal.find(".maj-barre-remplissage");
    $barreConteneur = $modal.find(".maj-barre");
    $pct = $modal.find(".maj-pourcentage");
    $statut = $modal.find(".maj-statut");

    // Insère les icônes dans chaque étape (une seule fois)
    var modele = document.getElementById("modal-maj-icones");
    $etapes.each(function () {
      if (modele && !this.querySelector("svg")) {
        this.insertBefore(modele.content.cloneNode(true), this.firstChild);
      }
    });

    // Réinitialisation
    termine = false;
    etapeCourante = -1;
    $modal.removeClass("is-error");
    afficherEtape(0);
    afficherPourcentage(0);

    new bootstrap.Modal($modal[0], { backdrop: "static", keyboard: false }).show();
    $(".modal-backdrop").last().addClass("maj-backdrop");

    // Avertit si l'utilisateur tente de quitter la page pendant l'opération
    $(window).on("beforeunload.maj", function () { return true; });

    debut = Date.now();
    minuteur = setInterval(boucle, 250);

    fetch(options.url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "X-CSRFToken": options.csrf || lireCookie("csrftoken") || "", "X-Requested-With": "XMLHttpRequest" }
    })
      .then(function (r) {
        return r.json()
          .then(function (data) {
            if (r.ok && data && data.succes) succes(options);
            else erreur(data && data.message);
          })
          .catch(function () {
            // Réponse illisible : succès si le code HTTP est bon, sinon erreur
            if (r.ok) succes(options);
            else erreur("Erreur du serveur (code " + r.status + ").");
          });
      })
      .catch(function () {
        // Connexion coupée : très probablement le redémarrage de l'application
        attendreServeur(options);
      });
  }

  window.ModaleMiseAJour = { lancer: lancer };
})(window, jQuery);
