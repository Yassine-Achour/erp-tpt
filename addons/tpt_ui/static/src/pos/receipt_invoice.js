import { patch } from "@web/core/utils/patch";
import { useTrackedAsync } from "@point_of_sale/app/hooks/hooks";
import { useState } from "@odoo/owl";
import OrderPaymentValidation from "@point_of_sale/app/utils/order_payment_validation";
import { ReceiptScreen } from "@point_of_sale/app/screens/receipt_screen/receipt_screen";

// Caisse TPT : la facture est créée au clic sur « Valider » (case Facture cochée), mais son PDF
// n'est plus téléchargé automatiquement. Un bouton « Imprimer la facture » sur l'écran du reçu
// ouvre la fenêtre d'impression du navigateur à la demande.
patch(OrderPaymentValidation.prototype, {
    shouldDownloadInvoice() {
        return false;
    },
});

/**
 * Ouvre la fenêtre d'impression pour la facture (même rapport que le bouton « Imprimer » de la facture).
 * Le PDF est servi sans en-tête de téléchargement : les gestionnaires de téléchargement (IDM…)
 * ne l'interceptent pas et rien n'est enregistré sur le poste de caisse.
 */
export async function printInvoicePdf(moveId) {
    const reportUrl = `/report/pdf/account.report_invoice_with_payments/${moveId}`;
    const response = await fetch(reportUrl, { credentials: "same-origin" });
    const blob = response.ok ? await response.blob() : null;
    if (!blob || !blob.size || blob.type !== "application/pdf") {
        // PDF bloqué ou en erreur : on l'ouvre dans un onglet, où le navigateur peut l'imprimer.
        if (!window.open(reportUrl, "_blank")) {
            throw new Error(`PDF de facture indisponible (${response.status})`);
        }
        return;
    }
    const url = URL.createObjectURL(blob);
    const frame = document.createElement("iframe");
    frame.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0;";
    frame.src = url;
    document.body.appendChild(frame);
    await new Promise((resolve) => (frame.onload = resolve));
    try {
        frame.contentWindow.focus();
        frame.contentWindow.print();
    } catch {
        // Navigateur qui refuse l'impression d'un PDF intégré : on l'ouvre dans un onglet.
        window.open(url, "_blank");
    }
    // Laisse le temps à la fenêtre d'impression de lire le document avant de nettoyer.
    setTimeout(() => {
        frame.remove();
        URL.revokeObjectURL(url);
    }, 60000);
}

patch(ReceiptScreen.prototype, {
    setup() {
        super.setup(...arguments);
        // Cachet : jamais d'office. Le choix vaut pour l'impression ET l'e-mail de cette facture.
        this.tptStamp = useState({ value: false });
        this.doInvoicePrint = useTrackedAsync(async () => {
            try {
                await this.tptSaveStamp();
                await printInvoicePdf(this.invoiceMoveId);
            } catch (error) {
                this.notification.add("Impossible d'imprimer la facture. Réessayez, ou imprimez-la depuis Factures clients.", {
                    type: "danger",
                });
                throw error;
            }
        });
    },
    get invoiceMoveId() {
        const move = this.currentOrder.account_move;
        return (move && move.id) || this.currentOrder.raw?.account_move || false;
    },
    async tptSaveStamp() {
        if (this.invoiceMoveId) {
            await this.pos.data.call("account.move", "tpt_set_stamp", [[this.invoiceMoveId], this.tptStamp.value]);
        }
    },
    async onTptStampChange(ev) {
        this.tptStamp.value = ev.target.checked;
        await this.tptSaveStamp();
    },
    async _sendReceiptToCustomer() {
        await this.tptSaveStamp();
        return await super._sendReceiptToCustomer(...arguments);
    },
});
