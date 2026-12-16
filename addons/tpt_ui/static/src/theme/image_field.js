import { patch } from "@web/core/utils/patch";
import { ImageField } from "@web/views/fields/image/image_field";

// Champs image (logo de la société, photo produit…) : un clic sur l'image ouvre le choix du fichier.
// Sans image, Odoo affiche un appareil photo dessiné avec un crayon, qui n'était pas cliquable :
// seul un petit bouton apparaissait au survol, en bas de l'image.
patch(ImageField.prototype, {
    get tptCanPick() {
        return !this.props.readonly && this.fieldType !== "many2one";
    },
    tptPickImage(ev) {
        if (!this.tptCanPick) {
            return;
        }
        ev.currentTarget.parentElement.querySelector(".o_select_file_button")?.click();
    },
});
