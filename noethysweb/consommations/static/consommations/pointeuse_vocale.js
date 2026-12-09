//  Copyright (c) 2019-2026 Ivan LUCAS.
//  Noethysweb, application de gestion multi-activités.
//  Distribué sous licence GNU GPL.

// Recherche vocale des prénoms (pointeuse compacte).
// Reconnaissance faite sur l'appareil par Vosk (vosk-browser, WebAssembly) : aucun son n'est envoyé au serveur.
// La reconnaissance est limitée aux prénoms de la liste (grammaire restreinte). Les prénoms absents du vocabulaire
// du modèle (ex : Maël, Noah, Kylian) sont remplacés par une graphie proche connue du modèle ("mael", "noa", "killian")
// ou par deux mots qui se prononcent pareil ("li am" pour Liam).
//
// vosk.js (5,8 Mo, installé sur le serveur avec le modèle) et le modèle (45 Mo) ne sont chargés qu'à l'appel de charger(), c'est-à-dire
// au premier appui sur le micro (puis automatiquement aux visites suivantes, une fois mis en cache par le navigateur).
//
//   var vocal = new PointeuseVocale({
//       url_vosk: "...", url_modele: "...", url_vocabulaire: "...",
//       individus: [{id: 12, prenom: "Léa"}, ...],
//       on_resultat: function (individus, texte) {...},   // individus = [] si aucun prénom reconnu
//       on_partiel: function (texte) {...},               // texte en cours de reconnaissance (facultatif)
//       on_etat: function (etat) {...},                   // "inactif", "chargement", "pret", "ecoute", "erreur"
//   });
//   vocal.charger();
//   vocal.brancher_bouton(document.getElementById("pc_micro"));

(function (global) {
    "use strict";

    // ---------------------- Forme reconnaissable d'un prénom absent du vocabulaire ----------------------

    var VOYELLE = /[aeiouyàâéèêëîïôûüÿ]/;
    var REGLES = [
        [/[ëê]/g, "e"], [/ï/g, "i"], [/ÿ/g, "i"], [/y/g, "i"], [/i/g, "y"], [/h$/, ""], [/h/g, ""],
        [/ph/g, "f"], [/k/g, "c"], [/c(?=[aou]|$)/g, "k"], [/qu/g, "k"], [/(.)\1/g, "$1"], [/([lnmt])/, "$1$1"],
        [/e$/, ""], [/([^e])$/, "$1e"], [/a$/, "ah"], [/an/g, "en"], [/en/g, "an"], [/é/g, "e"],
        [/e(?=[^aeiouy]*$)/, "é"], [/^e/, "é"], [/è/g, "ai"], [/ai/g, "è"], [/o/g, "au"], [/au/g, "o"],
        [/s$/, ""], [/z/g, "s"], [/x$/, ""], [/w/g, "ou"], [/ou/g, "w"], [/j/g, "g"], [/g(?=[ei])/g, "j"], [/ç/g, "s"]
    ];

    function sans_accents(texte) {return texte.normalize("NFD").replace(/[̀-ͯ]/g, "")}

    function variantes(mot, profondeur) {
        var vues = new Map([[mot, 0]]);
        var front = [mot];
        var simple = sans_accents(mot);
        if (!vues.has(simple)) {vues.set(simple, 1); front.push(simple)}
        for (var d = 1; d <= profondeur; d++) {
            var suivant = [];
            front.forEach(function (v) {
                REGLES.forEach(function (regle) {
                    var n = v.replace(regle[0], regle[1]);
                    if (n && n !== v && !vues.has(n)) {vues.set(n, d); suivant.push(n)}
                });
            });
            front = suivant;
        }
        return Array.from(vues.entries()).sort(function (a, b) {return a[1] - b[1]}).map(function (e) {return e[0]});
    }

    function chercher_mot(mot, vocabulaire, profondeur) {
        var liste = variantes(mot, profondeur);
        for (var i = 0; i < liste.length; i++) {if (vocabulaire.has(liste[i])) {return liste[i]}}
        return null;
    }

    function forme_reconnaissable(prenom, vocabulaire) {
        var parties = prenom.toLowerCase().replace(/[-']/g, " ").split(/\s+/).filter(Boolean);
        var resultat = [];
        for (var p = 0; p < parties.length; p++) {
            var trouve = chercher_mot(parties[p], vocabulaire, 2);
            if (!trouve) {
                // Découpage en deux mots connus
                var meilleur = null;
                var liste = variantes(parties[p], 1);
                for (var v = 0; v < liste.length && !meilleur; v++) {
                    for (var i = 1; i < liste[v].length; i++) {
                        var a = chercher_mot(liste[v].slice(0, i), vocabulaire, 1);
                        var b = chercher_mot(liste[v].slice(i), vocabulaire, 1);
                        if (a && b && VOYELLE.test(a) && VOYELLE.test(b)) {
                            var score = Math.min(a.length, b.length);
                            if (!meilleur || score > meilleur.score) {meilleur = {score: score, forme: a + " " + b}}
                        }
                    }
                }
                trouve = meilleur ? meilleur.forme : null;
            }
            if (!trouve) {return null}
            resultat.push(trouve);
        }
        return resultat.join(" ");
    }

    // ---------------------------------------- Module ----------------------------------------

    var DUREE_MAX_ECOUTE = 8000;     // Arrêt automatique si le bouton reste appuyé
    var DELAI_RESULTAT_FINAL = 1500; // Attente maximale du dernier résultat après le relâchement

    function PointeuseVocale(options) {
        this.options = options;
        this.on_resultat = options.on_resultat || function () {};
        this.on_partiel = options.on_partiel || function () {};
        this.on_etat = options.on_etat || function () {};
        this.traitement_audio = !!options.traitement_audio;
        this.modele = null;
        this.vocabulaire = null;
        this.recognizer = null;
        this.audio_context = null;
        this.flux = null;
        this.ecoute = false;
        this.session = null;
        this.cache_formes = new Map();
        this.correspondances = new Map();
        this.grammaire = "[]";
        this.individus = options.individus || [];
        this.etat = "inactif";
        this.promesse_chargement = null;
    }

    PointeuseVocale.forme_reconnaissable = forme_reconnaissable;

    PointeuseVocale.prototype._changer_etat = function (etat) {
        this.etat = etat;
        this.on_etat(etat);
    };

    function charger_script(url) {
        return new Promise(function (resolve, reject) {
            if (window.Vosk) {resolve(); return}
            var script = document.createElement("script");
            script.src = url;
            script.onload = function () {window.Vosk ? resolve() : reject(new Error("vosk.js chargé mais Vosk non défini"))};
            script.onerror = function () {reject(new Error("Impossible de charger " + url))};
            document.head.appendChild(script);
        });
    }

    // Chargement de vosk.js, du modèle et du vocabulaire (une seule fois)
    PointeuseVocale.prototype.charger = function () {
        var self = this;
        if (!self.promesse_chargement) {
            self._changer_etat("chargement");
            self.promesse_chargement = charger_script(self.options.url_vosk).then(function () {return self._charger()});
            self.promesse_chargement.catch(function (erreur) {
                console.error("Recherche vocale : échec du chargement", erreur);
                self.promesse_chargement = null;
                self._changer_etat("erreur");
            });
        }
        return self.promesse_chargement;
    };

    PointeuseVocale.prototype._charger = function () {
        var self = this;
        // URL absolues : le modèle est téléchargé depuis un Web Worker
        var url_modele = new URL(self.options.url_modele, window.location.href).href;
        var url_vocabulaire = new URL(self.options.url_vocabulaire, window.location.href).href;
        return Promise.all([
            Vosk.createModel(url_modele),
            fetch(url_vocabulaire, {credentials: "same-origin"}).then(function (reponse) {
                if (!reponse.ok) {throw new Error("Vocabulaire introuvable (" + reponse.status + ")")}
                return reponse.text();
            })
        ]).then(function (resultats) {
            self.modele = resultats[0];
            self.vocabulaire = new Set(resultats[1].split(/\r?\n/));
            self.set_individus(self.individus);
            self._changer_etat("pret");
        });
    };

    // À rappeler si la liste des individus change
    PointeuseVocale.prototype.set_individus = function (individus) {
        var self = this;
        self.individus = individus;
        if (!self.vocabulaire) {return}
        self.correspondances = new Map();
        individus.forEach(function (individu) {
            var cle = (individu.prenom || "").trim().toLowerCase();
            if (!cle) {return}
            if (!self.cache_formes.has(cle)) {self.cache_formes.set(cle, forme_reconnaissable(cle, self.vocabulaire))}
            var forme = self.cache_formes.get(cle);
            if (!forme) {return}
            if (!self.correspondances.has(forme)) {self.correspondances.set(forme, [])}
            self.correspondances.get(forme).push(individu);
        });
        self.grammaire = JSON.stringify(Array.from(self.correspondances.keys()).concat(["[unk]"]));
    };

    // Diagnostic : [{prenom, forme, statut: "exact" | "alias" | "introuvable"}]
    PointeuseVocale.prototype.diagnostic = function () {
        var self = this;
        return self.individus.map(function (individu) {
            var cle = (individu.prenom || "").trim().toLowerCase();
            var forme = self.cache_formes.get(cle) || null;
            var normal = cle.replace(/[-']/g, " ").replace(/\s+/g, " ");
            return {prenom: individu.prenom, forme: forme, statut: !forme ? "introuvable" : (forme === normal ? "exact" : "alias")};
        });
    };

    // Ouverture du micro au premier appui (obligatoirement à la suite d'un geste de l'utilisateur)
    PointeuseVocale.prototype._ouvrir_micro = function () {
        var self = this;
        if (self.flux) {return Promise.resolve()}
        return navigator.mediaDevices.getUserMedia({
            video: false,
            audio: {channelCount: 1, echoCancellation: self.traitement_audio, noiseSuppression: self.traitement_audio, autoGainControl: self.traitement_audio}
        }).then(function (flux) {
            self.flux = flux;
            self.audio_context = new (window.AudioContext || window.webkitAudioContext)();
            var source = self.audio_context.createMediaStreamSource(flux);
            var processeur = self.audio_context.createScriptProcessor(4096, 1, 1);
            processeur.onaudioprocess = function (event) {
                if (!self.ecoute || !self.recognizer) {return}
                try {self.recognizer.acceptWaveform(event.inputBuffer)} catch (erreur) {console.error(erreur)}
            };
            source.connect(processeur);
            processeur.connect(self.audio_context.destination);
        });
    };

    PointeuseVocale.prototype.demarrer = function () {
        var self = this;
        if (self.etat !== "pret" || self.ecoute || self.session) {return}
        self.session = {textes: [], attente_finale: false, minuteur: null, demarrage: true};
        self._ouvrir_micro().then(function () {
            if (!self.session) {return}
            return self.audio_context.state === "suspended" ? self.audio_context.resume() : null;
        }).then(function () {
            if (!self.session) {return}
            var session = self.session;
            if (self.recognizer) {self.recognizer.remove()}
            self.recognizer = new self.modele.KaldiRecognizer(self.audio_context.sampleRate, self.grammaire);
            self.recognizer.on("result", function (message) {self._resultat(session, message.result.text)});
            self.recognizer.on("partialresult", function (message) {
                if (message.result.partial && message.result.partial !== "[unk]") {self.on_partiel(message.result.partial)}
            });
            session.demarrage = false;
            self.ecoute = true;
            self._changer_etat("ecoute");
            session.minuteur = setTimeout(function () {self.arreter()}, DUREE_MAX_ECOUTE);
            // Bouton relâché pendant l'ouverture du micro
            if (session.arret_demande) {self.arreter()}
        }).catch(function (erreur) {
            console.error("Recherche vocale : micro inaccessible", erreur);
            self.session = null;
            self._changer_etat("erreur");
        });
    };

    PointeuseVocale.prototype.arreter = function () {
        var self = this;
        var session = self.session;
        if (!session || session.attente_finale) {return}
        if (session.demarrage) {session.arret_demande = true; return}
        clearTimeout(session.minuteur);
        self.ecoute = false;
        session.attente_finale = true;
        self.recognizer.retrieveFinalResult();
        // Sécurité si le dernier résultat n'arrive pas
        session.minuteur = setTimeout(function () {self._terminer(session)}, DELAI_RESULTAT_FINAL);
    };

    PointeuseVocale.prototype._resultat = function (session, texte) {
        texte = (texte || "").replace(/\[unk\]/g, " ").replace(/\s+/g, " ").trim();
        if (texte) {session.textes.push(texte)}
        if (session.attente_finale) {this._terminer(session)}
    };

    PointeuseVocale.prototype._terminer = function (session) {
        if (this.session !== session) {return}
        clearTimeout(session.minuteur);
        this.session = null;
        var texte = session.textes.join(" ");
        var trouves = [];
        var vus = new Set();
        this.correspondances.forEach(function (individus, forme) {
            if ((" " + texte + " ").indexOf(" " + forme + " ") !== -1) {
                individus.forEach(function (individu) {
                    if (!vus.has(individu.id)) {vus.add(individu.id); trouves.push(individu)}
                });
            }
        });
        this._changer_etat("pret");
        this.on_resultat(trouves, texte);
    };

    // Bouton "talkie-walkie" : maintenir appuyé (doigt, souris, ou touche Espace / Entrée) pour parler
    PointeuseVocale.prototype.brancher_bouton = function (bouton) {
        var self = this;
        bouton.addEventListener("pointerdown", function (e) {
            if (e.button !== undefined && e.button !== 0) {return}
            e.preventDefault();
            if (bouton.setPointerCapture) {try {bouton.setPointerCapture(e.pointerId)} catch (erreur) {}}
            self.demarrer();
        });
        ["pointerup", "pointercancel", "lostpointercapture"].forEach(function (evt) {
            bouton.addEventListener(evt, function () {self.arreter()});
        });
        bouton.addEventListener("keydown", function (e) {
            if ((e.key === " " || e.key === "Enter") && !e.repeat) {e.preventDefault(); self.demarrer()}
        });
        bouton.addEventListener("keyup", function (e) {
            if (e.key === " " || e.key === "Enter") {e.preventDefault(); self.arreter()}
        });
        bouton.addEventListener("contextmenu", function (e) {e.preventDefault()});
    };

    PointeuseVocale.prototype.detruire = function () {
        if (this.recognizer) {this.recognizer.remove()}
        if (this.flux) {this.flux.getTracks().forEach(function (piste) {piste.stop()})}
        if (this.audio_context) {this.audio_context.close()}
        if (this.modele) {this.modele.terminate()}
    };

    global.PointeuseVocale = PointeuseVocale;

})(window);
