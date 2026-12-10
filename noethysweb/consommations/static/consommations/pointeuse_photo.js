// Pointeuse compacte : prise de photo d'un individu.
// Un appui sur l'avatar ouvre la caméra dans une fenêtre, sans quitter la pointeuse. La photo est recadrée en carré
// par l'utilisateur (déplacement et zoom), réduite dans le navigateur puis envoyée au serveur qui la réencode.

(function () {
    "use strict";

    if (typeof pc_photo === "undefined") {return}

    var TAILLE_APERCU = 240;        // Côté de l'aperçu (px CSS)
    var TAILLE_MAX_CAPTURE = 1000;  // Côté maximal de l'image capturée (avant recadrage)
    var CLE_CAMERA = "noethysweb_pointeuse_compacte_camera";

    var etat = {
        flux: null,             // MediaStream en cours
        camera: lire_camera(),  // "environment" (arrière) ou "user" (avant)
        idindividu: null,
        avatar: null,           // Bouton avatar à l'origine de l'ouverture (pour le retour du focus)
        source: null,           // Canvas carré de l'image capturée
        zoom: 1, dx: 0, dy: 0,  // Recadrage de l'aperçu (décalage en px CSS)
        glisser: null,
        envoi: false,
        ouverte: false,
    };

    function lire_camera() {
        try {return localStorage.getItem(CLE_CAMERA) === "user" ? "user" : "environment"} catch (e) {return "environment"}
    }

    function memoriser_camera() {
        try {localStorage.setItem(CLE_CAMERA, etat.camera)} catch (e) {}
    }


    // ------------------------------------ Étapes de la fenêtre ------------------------------------

    function afficher_etape(etape) {
        $("#pc_photo_etape_camera").prop("hidden", etape !== "camera");
        $("#pc_photo_etape_apercu").prop("hidden", etape !== "apercu");
        $("#pc_photo_erreur").prop("hidden", etape !== "erreur");
        $("#pc_photo_reprendre, #pc_photo_enregistrer").prop("hidden", etape !== "apercu");
    }

    function afficher_erreur(texte) {
        arreter_camera();
        $("#pc_photo_erreur").text(texte);
        afficher_etape("erreur");
    }

    function ouvrir(avatar) {
        var $carte = $(avatar).closest(".pc-carte");
        etat.idindividu = parseInt($carte.attr("data-individu")) || null;
        if (!etat.idindividu) {return}
        etat.avatar = avatar;
        etat.source = null;
        etat.envoi = false;
        etat.ouverte = true;
        $("#pc_photo_nom").text($.trim($carte.find(".pc-nom").text()).replace(/\s+/g, " "));
        $("#pc_photo_enregistrer").prop("disabled", false);
        afficher_etape("camera");
        $("#modal_pc_photo").modal("show");
        demarrer_camera();
    }


    // ------------------------------------ Caméra ------------------------------------

    function demarrer_camera() {
        arreter_camera();
        $("#pc_photo_declencher").prop("disabled", true);
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            afficher_erreur(window.isSecureContext ? "Ce navigateur ne permet pas d'utiliser la caméra." :
                "La caméra n'est accessible qu'avec une connexion sécurisée (HTTPS).");
            return;
        }
        var contraintes = {audio: false, video: {facingMode: {ideal: etat.camera}, width: {ideal: 1280}, height: {ideal: 1280}}};
        navigator.mediaDevices.getUserMedia(contraintes).then(function (flux) {
            // La fenêtre a pu être fermée pendant la demande d'autorisation
            if (!etat.ouverte) {
                flux.getTracks().forEach(function (piste) {piste.stop()});
                return;
            }
            etat.flux = flux;
            var video = document.getElementById("pc_photo_video");
            video.srcObject = flux;
            $(video).toggleClass("pc-photo-miroir", etat.camera === "user");
            var lecture = video.play();
            if (lecture && lecture.catch) {lecture.catch(function () {})}
            verifier_cameras();
        }).catch(function (erreur) {
            var nom = erreur && erreur.name;
            if (nom === "NotAllowedError" || nom === "SecurityError") {
                afficher_erreur("L'accès à la caméra a été refusé. Autorisez-le dans les réglages du navigateur puis réessayez.");
            } else if (nom === "NotFoundError" || nom === "OverconstrainedError") {
                afficher_erreur("Aucune caméra n'a été trouvée sur cet appareil.");
            } else if (nom === "NotReadableError") {
                afficher_erreur("La caméra est déjà utilisée par une autre application.");
            } else {
                afficher_erreur("Impossible d'accéder à la caméra.");
            }
        });
    }

    function arreter_camera() {
        if (etat.flux) {
            etat.flux.getTracks().forEach(function (piste) {piste.stop()});
            etat.flux = null;
        }
        var video = document.getElementById("pc_photo_video");
        if (video) {video.srcObject = null}
    }

    // Le bouton de changement de caméra n'est proposé que s'il y a plusieurs caméras
    function verifier_cameras() {
        if (!navigator.mediaDevices.enumerateDevices) {return}
        navigator.mediaDevices.enumerateDevices().then(function (appareils) {
            var nbre = appareils.filter(function (appareil) {return appareil.kind === "videoinput"}).length;
            $("#pc_photo_changer").css("visibility", nbre > 1 ? "visible" : "hidden");
        }).catch(function () {});
    }

    function capturer() {
        var video = document.getElementById("pc_photo_video");
        if (!video.videoWidth || !video.videoHeight) {return}
        // Carré central de l'image de la caméra
        var cote = Math.min(video.videoWidth, video.videoHeight);
        var taille = Math.min(cote, TAILLE_MAX_CAPTURE);
        var source = document.createElement("canvas");
        source.width = source.height = taille;
        var ctx = source.getContext("2d");
        if (etat.camera === "user") {
            // Caméra avant : la photo est enregistrée telle qu'elle a été vue à l'écran
            ctx.translate(taille, 0);
            ctx.scale(-1, 1);
        }
        ctx.drawImage(video, (video.videoWidth - cote) / 2, (video.videoHeight - cote) / 2, cote, cote, 0, 0, taille, taille);
        etat.source = source;
        etat.zoom = 1;
        etat.dx = etat.dy = 0;
        $("#pc_photo_zoom").val(100);
        arreter_camera();
        afficher_etape("apercu");
        dessiner_apercu();
    }


    // ------------------------------------ Aperçu et recadrage ------------------------------------

    // Taille de l'image dans l'aperçu et décalages maximaux (l'image couvre toujours tout le cadre)
    function geometrie() {
        var cote = TAILLE_APERCU * etat.zoom;
        var max = (cote - TAILLE_APERCU) / 2;
        etat.dx = Math.max(-max, Math.min(max, etat.dx));
        etat.dy = Math.max(-max, Math.min(max, etat.dy));
        return {cote: cote, x: (TAILLE_APERCU - cote) / 2 + etat.dx, y: (TAILLE_APERCU - cote) / 2 + etat.dy};
    }

    function dessiner(canvas, taille) {
        var g = geometrie();
        var ratio = taille / TAILLE_APERCU;
        var ctx = canvas.getContext("2d");
        ctx.imageSmoothingEnabled = true;
        ctx.imageSmoothingQuality = "high";
        ctx.fillStyle = "#ffffff";
        ctx.fillRect(0, 0, taille, taille);
        ctx.drawImage(etat.source, g.x * ratio, g.y * ratio, g.cote * ratio, g.cote * ratio);
    }

    function dessiner_apercu() {
        if (!etat.source) {return}
        var canvas = document.getElementById("pc_photo_apercu");
        var taille = Math.round(TAILLE_APERCU * (window.devicePixelRatio || 1));
        if (canvas.width !== taille) {canvas.width = canvas.height = taille}
        dessiner(canvas, taille);
    }

    function debut_glisser(event) {
        if (!etat.source) {return}
        etat.glisser = {id: event.pointerId, x: event.clientX, y: event.clientY, dx: etat.dx, dy: etat.dy};
        this.setPointerCapture(event.pointerId);
    }

    function glisser(event) {
        if (!etat.glisser || etat.glisser.id !== event.pointerId) {return}
        etat.dx = etat.glisser.dx + event.clientX - etat.glisser.x;
        etat.dy = etat.glisser.dy + event.clientY - etat.glisser.y;
        dessiner_apercu();
    }

    function fin_glisser(event) {
        if (etat.glisser && etat.glisser.id === event.pointerId) {etat.glisser = null}
    }


    // ------------------------------------ Enregistrement ------------------------------------

    function enregistrer() {
        if (!etat.source || etat.envoi) {return}
        etat.envoi = true;
        $("#pc_photo_enregistrer, #pc_photo_reprendre").prop("disabled", true);
        var sortie = document.createElement("canvas");
        sortie.width = sortie.height = pc_photo.taille;
        dessiner(sortie, pc_photo.taille);
        sortie.toBlob(function (blob) {
            if (!blob) {
                echec_enregistrement("La photo n'a pas pu être préparée.");
                return;
            }
            var donnees = new FormData();
            donnees.append("csrfmiddlewaretoken", pc_photo.csrf);
            donnees.append("idindividu", etat.idindividu);
            donnees.append("photo", blob, "photo.jpg");
            $.ajax({
                type: "POST",
                url: pc_photo.url_enregistrer,
                data: donnees,
                processData: false,
                contentType: false,
                dataType: "json",
                timeout: 30000,
                success: function (reponse) {
                    mettre_a_jour_avatars(etat.idindividu, reponse.url);
                    toastr.success("Photo de " + $("#pc_photo_nom").text() + " enregistrée.");
                    $("#modal_pc_photo").modal("hide");
                },
                error: function (xhr) {
                    var erreur = xhr.responseJSON && xhr.responseJSON.erreur;
                    echec_enregistrement(erreur || "La photo n'a pas pu être enregistrée. Vérifiez la connexion et réessayez.");
                },
            });
        }, "image/jpeg", 0.92);
    }

    function echec_enregistrement(texte) {
        etat.envoi = false;
        $("#pc_photo_enregistrer, #pc_photo_reprendre").prop("disabled", false);
        toastr.error(texte);
    }

    // Les photos ne sont affichées dans la liste que si l'option "Afficher les photos" est activée
    function mettre_a_jour_avatars(idindividu, url) {
        if (!url || !document.body.classList.contains("pc-avec-photos")) {return}
        $(".pc-carte[data-individu='" + idindividu + "'] .pc-avatar").each(function () {
            var img = $("<img alt='' width='52' height='52' decoding='async'>").attr("src", url);
            $(this).removeClass("pc-av-0 pc-av-1 pc-av-2 pc-av-3").addClass("pc-avatar-photo").empty().append(img);
        });
    }


    // ------------------------------------ Initialisation ------------------------------------

    $(function () {
        // Appui sur l'avatar (en mode lot, l'appui coche ou décoche la carte comme ailleurs)
        $("#pc_liste").on("click", ".pc-avatar", function (event) {
            if (document.body.classList.contains("pc-mode-lot")) {return}
            event.stopPropagation();
            ouvrir(this);
        });

        $("#pc_photo_declencher").on("click", capturer);
        $("#pc_photo_video").on("loadedmetadata playing", function () {
            $("#pc_photo_declencher").prop("disabled", !this.videoWidth);
        });
        $("#pc_photo_changer").on("click", function () {
            etat.camera = etat.camera === "user" ? "environment" : "user";
            memoriser_camera();
            demarrer_camera();
        });
        $("#pc_photo_reprendre").on("click", function () {
            etat.source = null;
            afficher_etape("camera");
            demarrer_camera();
        });
        $("#pc_photo_enregistrer").on("click", enregistrer);
        $("#pc_photo_zoom").on("input", function () {
            etat.zoom = parseInt(this.value) / 100;
            dessiner_apercu();
        });

        var apercu = document.getElementById("pc_photo_apercu");
        apercu.addEventListener("pointerdown", debut_glisser);
        apercu.addEventListener("pointermove", glisser);
        apercu.addEventListener("pointerup", fin_glisser);
        apercu.addEventListener("pointercancel", fin_glisser);

        $("#modal_pc_photo").on("hidden.bs.modal", function () {
            etat.ouverte = false;
            arreter_camera();
            etat.source = null;
            etat.envoi = false;
            if (etat.avatar && document.body.contains(etat.avatar)) {
                try {etat.avatar.focus({preventScroll: true})} catch (e) {}
            }
            etat.avatar = null;
        });

        // Application mise en arrière-plan : la caméra est libérée
        document.addEventListener("visibilitychange", function () {
            if (document.hidden && etat.flux) {
                arreter_camera();
                $("#pc_photo_declencher").prop("disabled", true);
            } else if (!document.hidden && !etat.flux && !etat.source && etat.ouverte && !$("#pc_photo_etape_camera").prop("hidden")) {
                demarrer_camera();
            }
        });
    });

})();
