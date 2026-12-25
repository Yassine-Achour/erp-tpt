import { patch } from "@web/core/utils/patch";
import { useBus } from "@web/core/utils/hooks";
import { useState } from "@odoo/owl";
import { Orderline } from "@point_of_sale/app/components/orderline/orderline";
import { OrderSummary } from "@point_of_sale/app/screens/product_screen/order_summary/order_summary";

/**
 * Caisse (demande du gérant, 25/12/2026) : la valeur en cours de saisie (quantité, prix ou remise)
 * s'affiche dans une case, sur la ligne choisie. Affichage seulement : aucun calcul n'est changé.
 */
Orderline.props = { ...Orderline.props, tptEdit: { type: Object, optional: true } };

patch(OrderSummary.prototype, {
    setup() {
        super.setup(...arguments);
        // null : rien de tapé, la case montre la valeur actuelle de la ligne.
        this.tptTyping = useState({ text: null });
        useBus(this.numberBuffer, "buffer-update", () => {
            // Une fenêtre (remise, quantité...) peut utiliser le même tampon : on l'ignore.
            if (this.numberBuffer.component !== this) {
                return;
            }
            const text = this.numberBuffer.isReset ? null : this.numberBuffer.get();
            // « -0 » : touche +/- sur la valeur actuelle, Odoo inverse lui-même la ligne.
            this.tptTyping.text = text === "-0" ? null : text;
        });
    },
    tptEditFor(line) {
        if (!line.isSelected() || line.combo_parent_id) {
            return undefined;
        }
        const mode = this.pos.numpadMode;
        const typed = this.tptTyping.text;
        const edit = { mode, typing: typed !== null };
        if (mode === "quantity") {
            return { ...edit, text: typed ?? line.getQuantityStr().qtyStr };
        }
        if (mode === "discount") {
            return { ...edit, label: "Remise", suffix: "%", text: typed ?? line.getDiscountStr() };
        }
        if (mode === "price") {
            const incl = this.pos.tptPriceIncl;
            const prices = line.unitPrices;
            const current = incl
                ? prices.no_discount_total_included
                : prices.no_discount_total_excluded;
            return {
                ...edit,
                label: incl ? "Prix TTC" : "Prix HT",
                suffix: `DT / ${line.product_id.uom_id?.name || "unité"}`,
                text: typed ?? this.env.utils.formatCurrency(current, false),
            };
        }
        return undefined;
    },
});
