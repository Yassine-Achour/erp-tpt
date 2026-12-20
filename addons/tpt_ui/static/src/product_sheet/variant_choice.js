/** Choix des variantes dans les devis et commandes : comme à la caisse, chaque valeur est un
 *  bouton portant son nom (« Blanc », « Cyan »…), au lieu de pastilles de couleur sans nom. */
import { patch } from "@web/core/utils/patch";
import { ProductTemplateAttributeLine } from "@sale/js/product_template_attribute_line/product_template_attribute_line";

patch(ProductTemplateAttributeLine.prototype, {
    getPTAVTemplate() {
        if (["color", "radio", "select"].includes(this.props.attribute.display_type)) {
            return "sale.ptav_pills";
        }
        return super.getPTAVTemplate(...arguments);
    },
});
