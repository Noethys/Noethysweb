/*  Noethysweb - Editeur Summernote avec Bootstrap 5
    La version « bs5 » de Summernote 0.8.20 génère encore l'attribut data-toggle="dropdown" de Bootstrap 4 :
    sans ce script, les menus déroulants de la barre d'outils (style, police, taille, couleur...) ne s'ouvrent pas.
*/
(function () {
    function fermer_menus(sauf) {
        document.querySelectorAll(".note-editor .dropdown-menu.show, .note-popover .dropdown-menu.show").forEach(function (menu) {
            if (menu === sauf) {return}
            menu.classList.remove("show");
            var bouton = menu.parentElement.querySelector('[data-toggle="dropdown"]');
            if (bouton) {
                bouton.classList.remove("show");
                bouton.setAttribute("aria-expanded", "false");
            }
        });
    }

    document.addEventListener("click", function (event) {
        if (!(event.target instanceof Element)) {return}
        var bouton = event.target.closest('.note-editor [data-toggle="dropdown"], .note-popover [data-toggle="dropdown"]');
        var menu = bouton ? bouton.parentElement.querySelector(".dropdown-menu") : null;
        fermer_menus(menu);
        if (menu) {
            event.preventDefault();
            var ouvert = menu.classList.toggle("show");
            bouton.classList.toggle("show", ouvert);
            bouton.setAttribute("aria-expanded", ouvert ? "true" : "false");
        }
    });

    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape") {fermer_menus(null)}
    });
})();
