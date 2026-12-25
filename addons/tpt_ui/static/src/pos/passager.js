import { patch } from "@web/core/utils/patch";
import { roundPrecision } from "@web/core/utils/numbers";
import { accountTaxHelpers } from "@account/helpers/account_tax";
import { PosStore } from "@point_of_sale/app/services/pos_store";
import { PosOrder } from "@point_of_sale/app/models/pos_order";
import { PosOrderline } from "@point_of_sale/app/models/pos_order_line";
import { ProductTemplateAccounting } from "@point_of_sale/app/models/accounting/product_template_accounting";
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";
import { OrderDisplay } from "@point_of_sale/app/components/order_display/order_display";

/**
 * Bouton « Passager » (demande du gérant, 25/12/2026) : le ticket passe à la liste « Prix passager »,
 * dont les montants sont TTC. Le client paie exactement ce montant ; la TVA est comprise dedans,
 * enregistrée normalement et détaillée sur le ticket imprimé.
 */
const PRICE_STEP = 1e-6;

/** Prix HT qui donne ce montant TTC (même calcul que `_tpt_price_excl` côté serveur). */
function priceExcl(product, amount) {
    const details = accountTaxHelpers.get_tax_details(product.taxes_id, amount, 1.0, {
        rounding_method: "round_globally",
        product,
        special_mode: "total_included",
    });
    const included = details.taxes_data
        .filter((data) => data.tax.price_include)
        .reduce((sum, data) => sum + data.tax_amount, 0);
    return roundPrecision(details.total_excluded + included, PRICE_STEP);
}

patch(ProductTemplateAccounting.prototype, {
    getPrice(pricelist) {
        const price = super.getPrice(...arguments);
        return pricelist?.tpt_tax_included ? priceExcl(this, price) : price;
    },
});

patch(PosOrderline.prototype, {
    setUnitPrice(price) {
        super.setUnitPrice(price);
        // Le prix HT garde ses décimales : arrondi au millime, 10 × 65,000 donnerait 650,002.
        if (this.price_type !== "manual" && this.order_id?.pricelist_id?.tpt_tax_included && !isNaN(price)) {
            this.price_unit = roundPrecision(Number(price) || 0, PRICE_STEP);
        }
    },
});

patch(PosOrder.prototype, {
    updatePricelistAndFiscalPosition() {
        // Choisir un client ne fait pas quitter le prix passager : c'est le bouton qui décide.
        const passager = this.pricelist_id?.tpt_tax_included && this.pricelist_id;
        super.updatePricelistAndFiscalPosition(...arguments);
        if (passager) {
            this.setPricelist(passager);
        }
    },
});

patch(PosStore.prototype, {
    get tptPassagerList() {
        return this.models["product.pricelist"].find((pricelist) => pricelist.tpt_tax_included);
    },
    tptIsPassager(order) {
        return Boolean(order?.pricelist_id?.tpt_tax_included);
    },
    tptSetPassager(order, active) {
        if (active) {
            order.setPricelist(this.tptPassagerList);
            return;
        }
        // Retour au prix normal : celui du client choisi, sinon celui de la caisse.
        const partnerList = order.getPartner()?.property_product_pricelist;
        order.setPricelist(
            this.config.available_pricelist_ids.find((pricelist) => pricelist.id === partnerList?.id) ||
                this.config.pricelist_id
        );
    },
});

patch(ProductScreen.prototype, {
    tptTogglePassager() {
        this.pos.tptSetPassager(this.currentOrder, !this.pos.tptIsPassager(this.currentOrder));
    },
});

patch(OrderDisplay.prototype, {
    get tptHideTaxes() {
        return Boolean(this.order.pricelist_id?.tpt_tax_included);
    },
});
