import { patch } from "@web/core/utils/patch";
import { AlertDialog, ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { InvoiceButton } from "@point_of_sale/app/screens/ticket_screen/invoice_button/invoice_button";
import { printInvoicePdf } from "@tpt_ui/pos/receipt_invoice";

/** Demande « avec ou sans cachet » si la société en a un. null = fenêtre fermée (on n'imprime pas). */
export async function askInvoiceStamp(pos, dialog, moveId) {
    const [move] = await pos.data.call("account.move", "read", [[moveId], ["tpt_company_has_stamp"]]);
    if (!move?.tpt_company_has_stamp) {
        return false;
    }
    return new Promise((resolve) => {
        dialog.add(
            ConfirmationDialog,
            {
                title: "Imprimer la facture",
                body: "Ajouter le cachet de la société sur la facture ?",
                // « Sans cachet » est le bouton principal : le cachet n'est jamais mis d'office.
                confirmLabel: "Sans cachet",
                cancelLabel: "Avec cachet",
                confirm: () => resolve(false),
                cancel: () => resolve(true),
                dismiss: () => resolve(null),
            },
            { onClose: () => resolve(null) }
        );
    });
}

// Caisse > « Commandes » > bouton « Facture » / « Réimprimer une facture » : au lieu de télécharger
// le PDF, on demande le cachet puis on ouvre la fenêtre d'impression (comme sur l'écran du reçu).
patch(InvoiceButton.prototype, {
    async _downloadInvoice(orderId) {
        const orders = await this.pos.data.loadServerOrders([["id", "=", orderId]]);
        const order = orders[0];
        const moveId = order?.raw?.account_move;
        if (moveId) {
            const stamp = await askInvoiceStamp(this.pos, this.dialog, moveId);
            if (stamp !== null) {
                await this.pos.data.call("account.move", "tpt_set_stamp", [[moveId], stamp]);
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
