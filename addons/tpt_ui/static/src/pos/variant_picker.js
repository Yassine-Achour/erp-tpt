import { patch } from "@web/core/utils/patch";
import { ProductConfiguratorPopup } from "@point_of_sale/app/components/popups/product_configurator_popup/product_configurator_popup";

patch(ProductConfiguratorPopup.prototype, {
    /** Variantes réelles : chaque variante a son prix (fiche produit) et le titre affiche le prix de
     *  la variante choisie. Les « + x DT » d'attribut induiraient en erreur : on les masque. */
    get showExtraPrice() {
        const lines = this.attributes || [];
        if (lines.length && lines.every((l) => l.attribute_id.create_variant === "always")) {
            return false;
        }
        return super.showExtraPrice;
    },
});
