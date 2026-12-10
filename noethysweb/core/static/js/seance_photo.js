// Séance photo : prise de photo des individus ou des collaborateurs avec la caméra d'une tablette ou d'un smartphone.
// Les personnes sont photographiées à la suite (ou une seule, depuis sa vignette) : caméra, recadrage carré
// (déplacement et zoom), puis envoi au serveur qui réencode la photo et l'enregistre dans la fiche.

(function () {
    "use strict";

    if (typeof seance_photo === "undefined") {return}

    var TAILLE_APERCU = 360;        // Côté de l'aperçu (px CSS)
    var TAILLE_MAX_CAPTURE = 1000;  // Côté maximal de l'image capturée (avant recadrage)
    var CLE_CAMERA = "noethysweb_seance_photo_camera";

    var seance = {
        file: [],               // Personnes de la séance : {id, nom, infos, initiales, photo, statut}
        index: 0,
        nbre_photos: 0,
        nbre_passes: 0,
        ouverte: false,
        envoi: false,
    };

    var camera = {
        flux: null,
        sens: lire_camera(),    // "environment" (arrière) ou "user" (avant)
        source: null,           // Canvas carré de l'image capturée
        zoom: 1, dx: 0, dy: 0,  // Recadrage de l'aperçu (décalage en px CSS)
        glisser: null,
        erreur: null,
    };

    function lire_camera() {
        try {return localStorage.getItem(CLE_CAMERA) === "user" ? "user" : "environment"} catch (e) {return "environment"}
    }

    function memoriser_camera() {
        try {localStorage.setItem(CLE_CAMERA, camera.sens)} catch (e) {}
    }


    // ------------------------------------ Séance ------------------------------------

    function demarrer(cartes) {
        seance.file = cartes.map(function (carte) {
            var vignette = carte.querySelector(".sp-vignette");
            return {
                id: parseInt(carte.getAttribute("data-id")),
                nom: vignette.getAttribute("data-nom"),
                infos: vignette.getAttribute("data-infos"),
                initiales: vignette.getAttribute("data-initiales"),
                photo: !!carte.querySelector(".sp-photo img"),
                statut: "attente",
            };
        });
        if (!seance.file.length) {return}
        seance.index = 0;
        seance.nbre_photos = seance.nbre_passes = 0;
        seance.envoi = false;
        seance.ouverte = true;
        $("#modal_seance_photo").toggleClass("sp-seance-unique", seance.file.length === 1).modal("show");
        demarrer_camera();
        afficher_individu();
    }

    function individu_actuel() {return seance.file[seance.index]}

    function afficher_etape(etape) {
        ["camera", "apercu", "erreur", "fin"].forEach(function (nom) {
            $("#sp_etape_" + nom).prop("hidden", nom !== etape);
        });
    }

    function afficher_individu() {
        var individu = individu_actuel();
        individu.statut = "encours";
        $("#sp_nom").text(individu.nom);
        $("#sp_infos").text((individu.infos ? individu.infos + " · " : "") + (individu.photo ? "photo existante" : "aucune photo"));
        $("#sp_rang").text(seance.file.length > 1 ? (seance.index + 1) + " / " + seance.file.length : "").prop("hidden", seance.file.length === 1);
        $("#sp_valider_texte").text(seance.index < seance.file.length - 1 ? "Valider et suivant" : "Valider");
        var suivant = seance.file[seance.index + 1];
        $("#sp_suivant").text(suivant ? "Suivant : " + suivant.nom : "");
        camera.source = null;
        afficher_etape(camera.erreur ? "erreur" : "camera");
        rendre_file();
    }

    function individu_suivant(statut) {
        individu_actuel().statut = statut;
        if (statut === "fait") {seance.nbre_photos++}
        if (statut === "passe") {seance.nbre_passes++}
        if (seance.index >= seance.file.length - 1) {
            terminer();
            return;
        }
        seance.index++;
        afficher_individu();
    }

    function terminer() {
        arreter_camera();
        // Un seul individu : la fenêtre se ferme directement
        if (seance.file.length === 1) {
            $("#modal_seance_photo").modal("hide");
            return;
        }
        var bilan = seance.nbre_photos + " photo" + (seance.nbre_photos > 1 ? "s enregistrées" : " enregistrée");
        if (seance.nbre_passes) {bilan += " · " + seance.nbre_passes + (seance.nbre_passes > 1 ? " personnes passées" : " personne passée")}
        $("#sp_bilan").text(bilan + ".");
        $("#sp_nom").text("Séance photo");
        $("#sp_infos").text("");
        $("#sp_rang").prop("hidden", true);
        $("#sp_terminer").prop("hidden", true);
        afficher_etape("fin");
        rendre_file();
        $("#sp_fermer").trigger("focus");
    }

    function rendre_file() {
        var total = seance.file.length;
        var traites = seance.nbre_photos + seance.nbre_passes;
        $("#sp_progression").css("width", (total ? Math.round(traites * 100 / total) : 0) + "%");
        $("#sp_progression_texte").text(seance.nbre_photos + " photographié" + (seance.nbre_photos > 1 ? "s" : "") + " · " +
            seance.nbre_passes + " passé" + (seance.nbre_passes > 1 ? "s" : "") + " · " + (total - traites) + " restant" + (total - traites > 1 ? "s" : ""));
        var $liste = $("#sp_file").empty();
        var debut = Math.max(0, seance.index - 2);
        seance.file.slice(debut, debut + 9).forEach(function (individu) {
            var $ligne = $("<li class='sp-seance-ligne'></li>").addClass("sp-statut-" + individu.statut);
            $("<span class='sp-seance-pastille' aria-hidden='true'></span>").text(individu.initiales).appendTo($ligne);
            var $texte = $("<span class='sp-seance-ligne-texte'></span>").appendTo($ligne);
            $("<strong></strong>").text(individu.nom).appendTo($texte);
            var libelles = {attente: individu.photo ? "Photo existante" : "Sans photo", encours: "En cours", fait: "Photo enregistrée", passe: "Passé"};
            $("<small></small>").text(libelles[individu.statut]).appendTo($texte);
            if (individu.statut === "fait") {$("<i class='fa fa-check' aria-hidden='true'></i>").appendTo($ligne)}
            $liste.append($ligne);
        });
    }


    // ------------------------------------ Caméra ------------------------------------

    function demarrer_camera() {
        arreter_camera();
        camera.erreur = null;
        $("#sp_declencher").prop("disabled", true);
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            afficher_erreur(window.isSecureContext ? "Ce navigateur ne permet pas d'utiliser la caméra." :
                "La caméra n'est accessible qu'avec une connexion sécurisée (HTTPS).");
            return;
        }
        var contraintes = {audio: false, video: {facingMode: {ideal: camera.sens}, width: {ideal: 1920}, height: {ideal: 1920}}};
        navigator.mediaDevices.getUserMedia(contraintes).then(function (flux) {
            // La fenêtre a pu être fermée pendant la demande d'autorisation
            if (!seance.ouverte) {
                flux.getTracks().forEach(function (piste) {piste.stop()});
                return;
            }
            camera.flux = flux;
            var video = document.getElementById("sp_video");
            video.srcObject = flux;
            $(video).toggleClass("sp-miroir", camera.sens === "user");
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
        if (camera.flux) {
            camera.flux.getTracks().forEach(function (piste) {piste.stop()});
            camera.flux = null;
        }
        var video = document.getElementById("sp_video");
        if (video) {video.srcObject = null}
    }

    function afficher_erreur(texte) {
        camera.erreur = texte;
        arreter_camera();
        $("#sp_erreur").text(texte);
        afficher_etape("erreur");
    }

    // Le bouton de changement de caméra n'est proposé que s'il y a plusieurs caméras
    function verifier_cameras() {
        if (!navigator.mediaDevices.enumerateDevices) {return}
        navigator.mediaDevices.enumerateDevices().then(function (appareils) {
            var nbre = appareils.filter(function (appareil) {return appareil.kind === "videoinput"}).length;
            $("#sp_changer_camera").css("visibility", nbre > 1 ? "visible" : "hidden");
        }).catch(function () {});
    }

    function capturer() {
        var video = document.getElementById("sp_video");
        if (!video.videoWidth || !video.videoHeight) {return}
        // Carré central de l'image de la caméra
        var cote = Math.min(video.videoWidth, video.videoHeight);
        var taille = Math.min(cote, TAILLE_MAX_CAPTURE);
        var source = document.createElement("canvas");
        source.width = source.height = taille;
        var ctx = source.getContext("2d");
        if (camera.sens === "user") {
            // Caméra avant : la photo est enregistrée telle qu'elle a été vue à l'écran
            ctx.translate(taille, 0);
            ctx.scale(-1, 1);
        }
        ctx.drawImage(video, (video.videoWidth - cote) / 2, (video.videoHeight - cote) / 2, cote, cote, 0, 0, taille, taille);
        camera.source = source;
        camera.zoom = 1;
        camera.dx = camera.dy = 0;
        $("#sp_zoom").val(100);
        $("#sp_valider, #sp_reprendre").prop("disabled", false);
        afficher_etape("apercu");
        dessiner_apercu();
        $("#sp_valider").trigger("focus");
    }


    // ------------------------------------ Aperçu et recadrage ------------------------------------

    // Taille de l'image dans l'aperçu et décalages maximaux (l'image couvre toujours tout le cadre)
    function geometrie() {
        var cote = TAILLE_APERCU * camera.zoom;
        var max = (cote - TAILLE_APERCU) / 2;
        camera.dx = Math.max(-max, Math.min(max, camera.dx));
        camera.dy = Math.max(-max, Math.min(max, camera.dy));
        return {cote: cote, x: (TAILLE_APERCU - cote) / 2 + camera.dx, y: (TAILLE_APERCU - cote) / 2 + camera.dy};
    }

    function dessiner(canvas, taille) {
        var g = geometrie();
        var ratio = taille / TAILLE_APERCU;
        var ctx = canvas.getContext("2d");
        ctx.imageSmoothingEnabled = true;
        ctx.imageSmoothingQuality = "high";
        ctx.fillStyle = "#ffffff";
        ctx.fillRect(0, 0, taille, taille);
        ctx.drawImage(camera.source, g.x * ratio, g.y * ratio, g.cote * ratio, g.cote * ratio);
    }

    function dessiner_apercu() {
        if (!camera.source) {return}
        var canvas = document.getElementById("sp_apercu");
        var taille = Math.round(TAILLE_APERCU * (window.devicePixelRatio || 1));
        if (canvas.width !== taille) {canvas.width = canvas.height = taille}
        dessiner(canvas, taille);
    }


    // ------------------------------------ Enregistrement ------------------------------------

    function valider() {
        if (!camera.source || seance.envoi) {return}
        seance.envoi = true;
        var individu = individu_actuel();
        $("#sp_valider, #sp_reprendre").prop("disabled", true);
        $("#sp_valider i").attr("class", "fa fa-circle-o-notch fa-spin margin-r-5");
        var sortie = document.createElement("canvas");
        sortie.width = sortie.height = seance_photo.taille;
        dessiner(sortie, seance_photo.taille);
        sortie.toBlob(function (blob) {
            if (!blob) {
                echec_enregistrement("La photo n'a pas pu être préparée.");
                return;
            }
            var donnees = new FormData();
            donnees.append("csrfmiddlewaretoken", seance_photo.csrf);
            donnees.append(seance_photo.champ_id, individu.id);
            donnees.append("photo", blob, "photo.jpg");
            $.ajax({
                type: "POST",
                url: seance_photo.url_enregistrer,
                data: donnees,
                processData: false,
                contentType: false,
                dataType: "json",
                timeout: 30000,
                success: function (reponse) {
                    seance.envoi = false;
                    $("#sp_valider i").attr("class", "fa fa-check margin-r-5");
                    mettre_a_jour_vignette(individu.id, reponse.url_grande || reponse.url);
                    if (seance.file.length === 1) {toastr.success("Photo de " + individu.nom + " enregistrée.")}
                    individu_suivant("fait");
                },
                error: function (xhr) {
                    var erreur = xhr.responseJSON && xhr.responseJSON.erreur;
                    echec_enregistrement(erreur || "La photo n'a pas pu être enregistrée. Vérifiez la connexion et réessayez.");
                },
            });
        }, "image/jpeg", 0.92);
    }

    function echec_enregistrement(texte) {
        seance.envoi = false;
        $("#sp_valider i").attr("class", "fa fa-check margin-r-5");
        $("#sp_valider, #sp_reprendre").prop("disabled", false);
        toastr.error(texte);
    }

    function mettre_a_jour_vignette(id, url) {
        var $carte = $(".sp-carte[data-id='" + id + "']");
        if (url) {
            var img = $("<img alt='' width='200' height='200'>").attr("src", url);
            $carte.find(".sp-photo").removeClass("sp-photo-vide").empty().append(img);
        }
        var nbre = $("#sp_grille .sp-photo-vide").length;
        $("#sp_compteur_sans_photo").text(nbre + " sans photo");
    }


    // ------------------------------------ Initialisation ------------------------------------

    $(function () {
        // Démarrage : toutes les personnes affichées (selon la recherche), ou une seule depuis sa vignette
        $("#sp_demarrer").on("click", function () {
            demarrer($("#sp_grille .sp-carte:not([hidden])").toArray());
        });
        $("#sp_grille").on("click", ".sp-vignette", function () {
            demarrer([$(this).closest(".sp-carte")[0]]);
        });

        // Recherche dans le trombinoscope
        $("#sp_recherche").on("input", function () {
            var texte = this.value.trim().toLowerCase();
            var nbre = 0;
            $("#sp_grille .sp-carte").each(function () {
                var visible = !texte || this.getAttribute("data-recherche").toLowerCase().indexOf(texte) !== -1;
                this.hidden = !visible;
                if (visible) {nbre++}
            });
            $("#sp_nbre_seance").text(nbre);
            $("#sp_demarrer").prop("disabled", nbre === 0);
            $("#sp_vide").prop("hidden", nbre > 0);
        });

        // Caméra
        $("#sp_declencher").on("click", capturer);
        $("#sp_video").on("loadedmetadata playing", function () {
            $("#sp_declencher").prop("disabled", !this.videoWidth);
        });
        $("#sp_changer_camera").on("click", function () {
            camera.sens = camera.sens === "user" ? "environment" : "user";
            memoriser_camera();
            demarrer_camera();
        });
        $("#sp_passer_camera").on("click", function () {individu_suivant("passe")});

        // Aperçu
        $("#sp_valider").on("click", valider);
        $("#sp_reprendre").on("click", function () {
            camera.source = null;
            afficher_etape("camera");
        });
        $("#sp_zoom").on("input", function () {
            camera.zoom = parseInt(this.value) / 100;
            dessiner_apercu();
        });
        var apercu = document.getElementById("sp_apercu");
        apercu.addEventListener("pointerdown", function (event) {
            if (!camera.source) {return}
            camera.glisser = {id: event.pointerId, x: event.clientX, y: event.clientY, dx: camera.dx, dy: camera.dy};
            this.setPointerCapture(event.pointerId);
        });
        apercu.addEventListener("pointermove", function (event) {
            if (!camera.glisser || camera.glisser.id !== event.pointerId) {return}
            camera.dx = camera.glisser.dx + event.clientX - camera.glisser.x;
            camera.dy = camera.glisser.dy + event.clientY - camera.glisser.y;
            dessiner_apercu();
        });
        ["pointerup", "pointercancel"].forEach(function (nom) {
            apercu.addEventListener(nom, function (event) {
                if (camera.glisser && camera.glisser.id === event.pointerId) {camera.glisser = null}
            });
        });

        // Fin de la séance
        $("#sp_terminer, #sp_fermer").on("click", function () {$("#modal_seance_photo").modal("hide")});
        $("#modal_seance_photo").on("hidden.bs.modal", function () {
            seance.ouverte = false;
            arreter_camera();
            camera.source = null;
            $("#sp_terminer").prop("hidden", false);
            $("#sp_demarrer").trigger("focus");
        });

        // Application mise en arrière-plan : la caméra est libérée puis relancée au retour
        document.addEventListener("visibilitychange", function () {
            if (!seance.ouverte) {return}
            if (document.hidden) {
                arreter_camera();
                $("#sp_declencher").prop("disabled", true);
            } else if (!camera.flux && !$("#sp_etape_fin").is(":visible")) {
                demarrer_camera();
            }
        });
    });

})();
