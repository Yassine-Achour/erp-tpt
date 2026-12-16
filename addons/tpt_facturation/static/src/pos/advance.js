import { patch } from "@web/core/utils/patch";
import OrderPaymentValidation from "@point_of_sale/app/utils/order_payment_validation";

// Avance en caisse : la partie non payée se met sur « Compte client » (client obligatoire).
// Dans ce cas la facture est rendue obligatoire : c'est elle qui porte le reste à payer,
// et une échéance « À encaisser » est créée pour ce reste (Facturation > Échéances clients).
patch(OrderPaymentValidation.prototype, {
    async isOrderValid(isForceValidate) {
        const payLater = this.order.payment_ids.some((p) => p.payment_method_id.type === "pay_later");
        if (payLater && !this.order.isToInvoice()) {
            this.order.setToInvoice(true);
            this.pos.notification.add(
                "Reste à payer sur le compte client : la facture est ajoutée automatiquement.",
                { type: "info" }
            );
        }
        return await super.isOrderValid(...arguments);
    },
});
