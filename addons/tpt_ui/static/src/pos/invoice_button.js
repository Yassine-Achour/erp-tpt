import { patch } from "@web/core/utils/patch";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { InvoiceButton } from "@point_of_sale/app/screens/ticket_screen/invoice_button/invoice_button";
import { SelectionPopup } from "@point_of_sale/app/components/popups/selection_popup/selection_popup";
import { makeAwaitable } from "@point_of_sale/app/utils/make_awaitable_dialog";
import { printInvoicePdf, tptStampChoices } from "@tpt_ui/pos/receipt_invoice";

/** Demande le choix si la société a un cachet. null = fenêtre fermée (on n'imprime pas). */
export async function askInvoiceStamp(pos, dialog, moveId) {
    const choices = await tptStampChoices(pos, moveId);
    if (choices.length === 1) {
        return "none";
    }
    const picked = await makeAwaitable(dialog, SelectionPopup, {
        title: "Imprimer la facture",
        list: choices.map((c, i) => ({ id: i + 1, label: c.label, item: c.id, isSelected: c.id === "none" })),
    });
    return picked || null;
}

// Caisse > « Commandes » > bouton « Facture » / « Réimprimer une facture » : au lieu de télécharger
// le PDF, on demande le cachet puis on ouvre la fenêtre d'impression (comme sur l'écran du reçu).
patch(InvoiceButton.prototype, {
    async _downloadInvoice(orderId) {
        const orders = await this.pos.data.loadServerOrders([["id", "=", orderId]]);
        const order = orders[0];
        const moveId = order?.raw?.account_move;
        if (moveId) {
            const mode = await askInvoiceStamp(this.pos, this.dialog, moveId);
            if (mode !== null) {
                await this.pos.data.call("account.move", "tpt_set_stamp", [[moveId], mode]);
                try {
                    await printInvoicePdf(moveId);
                } catch {
                    this.dialog.add(AlertDialog, {
                        title: "Facture",
                        body: "Impossible d'imprimer la facture. Réessayez, ou imprimez-la depuis Factures clients.",
                    });
                }
            }
        }
        return order;
    },
});
