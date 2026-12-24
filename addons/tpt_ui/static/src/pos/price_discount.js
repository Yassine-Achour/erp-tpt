import { patch } from "@web/core/utils/patch";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { PosStore } from "@point_of_sale/app/services/pos_store";
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";
import { OrderSummary } from "@point_of_sale/app/screens/product_screen/order_summary/order_summary";
import { ControlButtons } from "@point_of_sale/app/screens/product_screen/control_buttons/control_buttons";
import { NumberPopup } from "@point_of_sale/app/components/popups/number_popup/number_popup";
import { makeAwaitable } from "@point_of_sale/app/utils/make_awaitable_dialog";

/**
 * Caisse (demande du gérant, 24/12/2026) :
 * - le caissier change le prix d'un article avec la touche « Prix » et choisit si le chiffre tapé
 *   est TTC ou HT (Odoo le prenait toujours pour du HT alors que la caisse affiche du TTC) ;
 * - bouton « Remise » : un pourcentage appliqué à toutes les lignes du ticket (la touche « % »
 *   reste pour une seule ligne).
 */
const PRICE_MODE_KEY = "tpt_pos_price_incl";

patch(PosStore.prototype, {
    async setup() {
        // Par défaut TTC, comme l'affichage de la caisse ; le choix du caissier est gardé sur ce poste.
        this.tptPriceIncl = localStorage.getItem(PRICE_MODE_KEY) !== "0";
        return await super.setup(...arguments);
    },
});

patch(ProductScreen.prototype, {
    getNumpadButtons() {
        return super.getNumpadButtons().map((button) => {
            if (button.value === "price") {
                return { ...button, text: this.pos.tptPriceIncl ? "Prix TTC" : "Prix HT" };
            }
            if (button.value === "discount") {
                return { ...button, text: "Rem. %" };
            }
            return button;
        });
    },
    tptSetPriceIncl(incl) {
        this.pos.tptPriceIncl = incl;
        localStorage.setItem(PRICE_MODE_KEY, incl ? "1" : "0");
        // Le prochain chiffre tapé repart de zéro, dans le nouveau mode.
        this.numberBuffer.reset();
    },
});

/** Prix HT de la ligne qui donne le prix TTC tapé (au plus près, à l'arrondi des prix). */
export function tptSetLinePriceIncl(line, typed) {
    const order = line.order_id;
    const read = (price) => {
        line.setUnitPrice(price);
        order.triggerRecomputeAllPrices();
        return line.unitPrices;
    };
    // Avec price_unit = chiffre tapé, le HT unitaire (remise comprise) est la cible TTC.
    const atTyped = read(typed);
    const target = atTyped.total_excluded;
    if (!atTyped.total_included || atTyped.total_included === atTyped.total_excluded) {
        return; // pas de taxe : HT = TTC, le prix tapé est déjà le bon
    }
    const base = (typed * atTyped.total_excluded) / atTyped.total_included;
    const precision = line.unitPricePrecision;
    const step = precision.rounding || Math.pow(10, -(precision.digits ?? precision.decimal_places ?? 2));
    let best = null;
    for (const candidate of [base - step, base, base + step]) {
        const diff = Math.abs(read(candidate).total_included - target);
        if (best === null || diff < best.diff - 1e-9) {
            best = { price: line.price_unit, diff };
        }
    }
    read(best.price);
}

patch(OrderSummary.prototype, {
    async setLinePrice(line, price) {
        const typed = parseFloat(price);
        if (!this.pos.tptPriceIncl || isNaN(typed)) {
            return await super.setLinePrice(line, price);
        }
        line.price_type = "manual";
        tptSetLinePriceIncl(line, typed);
    },
});

patch(ControlButtons.prototype, {
    get tptCanDiscount() {
        return this.pos.config.manual_discount && this.pos.cashier?._role !== "minimal";
    },
    async tptClickGlobalDiscount() {
        const order = this.pos.getOrder();
        const lines = order.lines.filter((l) => !l.combo_parent_id && !l.isTipLine());
        if (!lines.length) {
            return;
        }
        const rates = new Set(lines.map((l) => l.getDiscount()));
        const current = rates.size === 1 ? [...rates][0] : 0;
        const value = await makeAwaitable(this.dialog, NumberPopup, {
            title: "Remise sur le total (%)",
            subtitle: "Le pourcentage s'applique à tous les articles du ticket. 0 pour l'enlever.",
            startingValue: current || "",
            confirmButtonLabel: "Appliquer",
        });
        if (value === undefined || value === null || value === "") {
            return;
        }
        const rate = parseFloat(value);
        if (isNaN(rate) || rate < 0 || rate > 100) {
            this.dialog.add(AlertDialog, {
                title: "Remise",
                body: "Tapez un pourcentage entre 0 et 100.",
            });
            return;
        }
        for (const line of lines) {
            await this.pos.setDiscountFromUI(line, rate);
        }
    },
});
