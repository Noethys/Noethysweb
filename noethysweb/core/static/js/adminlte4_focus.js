/* AdminLTE 4 place le focus sur le premier bouton des fenêtres modales à leur ouverture (la croix de fermeture, le plus souvent).
   On conserve le comportement d'AdminLTE 3 : focus sur la modale, ou sur l'élément choisi par la page ou par bootbox. */
(function () {
    var element = null;
    document.addEventListener("shown.bs.modal", function () {element = document.activeElement});
    window.addEventListener("shown.bs.modal", function (event) {
        var choix_adminlte = event.target.querySelector("[autofocus]") || event.target.querySelector("button, [href], input, select, textarea, [tabindex]:not([tabindex=\"-1\"])");
        if (element === choix_adminlte || document.activeElement !== choix_adminlte) {return}
        if (event.target.contains(element)) {
            element.focus();
        } else {
            if (!event.target.hasAttribute("tabindex")) {event.target.setAttribute("tabindex", "-1")}
            event.target.focus();
        }
    });
})();
