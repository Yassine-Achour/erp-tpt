import { patch } from "@web/core/utils/patch";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { ConnectionLostError } from "@web/core/network/rpc";
import { PosStore } from "@point_of_sale/app/services/pos_store";
import { ControlButtons } from "@point_of_sale/app/screens/product_screen/control_buttons/control_buttons";
import OrderPaymentValidation from "@point_of_sale/app/utils/order_payment_validation";

/**
 * Bouton « Client exonéré » : retire la TVA du ticket (position fiscale « Exonération » du plan
 * comptable tunisien) pour un client dont l'attestation est en cours de validité. La facture est
 * alors obligatoire. Le serveur refait les mêmes contrôles.
 */
patch(PosStore.prototype, {
    get tptExemption() {
        return this.models["account.fiscal.position"].find((fp) => fp.tpt_is_exemption);
    },
    tptIsExempt(order) {
        return Boolean(order?.fiscal_position_id?.tpt_is_exemption);
    },
    /** Vrai si le client peut acheter sans TVA ; sinon explique quoi compléter. */
    async tptCheckExemption(partner) {
        let problems;
        try {
            problems = await this.data.call("res.partner", "tpt_check_vat_exemption", [partner.id]);
        } catch (error) {
            if (!(error instanceof ConnectionLostError)) {
                throw error;
            }
            problems = ["pas de connexion : l'attestation ne peut pas être vérifiée"];
        }
        if (!problems.length) {
            return true;
        }
        this.dialog.add(AlertDialog, {
            title: "Vente sans TVA impossible",
            body:
                `${partner.name} : ${problems.join(", ")}. ` +
                "Complétez la fiche du client, onglet « Ventes & Achats ».",
        });
        return false;
    },
});

patch(ControlButtons.prototype, {
    get tptCanExempt() {
        return Boolean(this.pos.tptExemption) && this.pos.cashier?._role !== "minimal";
    },
    get tptExemptClass() {
        return this.pos.tptIsExempt(this.currentOrder)
            ? this.buttonClass.replace("btn-secondary", "btn-primary")
            : this.buttonClass;
    },
    async tptToggleExempt() {
        const order = this.currentOrder;
        if (this.pos.tptIsExempt(order)) {
            order.fiscal_position_id = this.pos.config.default_fiscal_position_id || false;
            return;
        }
        const partner = order.getPartner() || (await this.pos.selectPartner());
        if (!partner || !(await this.pos.tptCheckExemption(partner))) {
            return;
        }
        if (this.pos.tptIsPassager(order)) {
            this.pos.tptSetPassager(order, false);
        }
        order.fiscal_position_id = this.pos.tptExemption;
        order.setToInvoice(true);
    },
});

patch(OrderPaymentValidation.prototype, {
    async isOrderValid(isForceValidate) {
        const isSale = this.order.lines.some((line) => !line.refunded_orderline_id);
        if (isSale && this.pos.tptIsExempt(this.order)) {
            const partner = this.order.getPartner();
            if (partner && !(await this.pos.tptCheckExemption(partner))) {
                return false;
            }
            if (!this.order.isToInvoice()) {
                this.order.setToInvoice(true);
                this.pos.notification.add("Client exonéré : la facture est ajoutée automatiquement.", {
                    type: "info",
                });
            }
        }
        return await super.isOrderValid(...arguments);
    },
});
