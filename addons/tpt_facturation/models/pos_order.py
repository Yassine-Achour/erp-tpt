from dateutil.relativedelta import relativedelta

from odoo import _, fields, models


class PosOrder(models.Model):
    _inherit = "pos.order"

    def _get_invoice_post_context(self):
        # Facture d'un ticket déjà encaissé : pas de timbre ajouté, sinon il resterait 1 DT à payer.
        return {**super()._get_invoice_post_context(), "tpt_no_fiscal_stamp": True}

    def _generate_pos_order_invoice(self):
        result = super()._generate_pos_order_invoice()
        self._tpt_create_balance_installment()
        return result

    def _tpt_create_balance_installment(self):
        """Avance en caisse (« Compte client ») : une échéance « À encaisser » pour le reste dû."""
        for invoice in self.account_move.filtered(lambda m: m.state == "posted" and m.move_type == "out_invoice"):
            orders = self.filtered(lambda o, inv=invoice: o.account_move == inv)
            pay_later = sum(
                orders.payment_ids.filtered(lambda p: p.payment_method_id.type == "pay_later").mapped("amount")
            )
            balance = min(invoice.amount_residual, pay_later) if pay_later > 0 else 0.0
            if invoice.currency_id.is_zero(balance) or invoice.tpt_installment_ids:
                continue
            today = fields.Date.context_today(self)
            due = invoice.invoice_date_due if invoice.invoice_date_due and invoice.invoice_date_due > today \
                else today + relativedelta(days=30)
            paid_now = sum(orders.payment_ids.filtered(lambda p: p.payment_method_id.type != "pay_later").mapped("amount"))
            self.env["tpt.payment.installment"].sudo().create({
                "move_id": invoice.id,
                "due_date": due,
                "amount": balance,
                "method": "autre",
                "note": _(
                    "Reste à payer après l'avance en caisse (ticket %(ref)s) : avance %(paid)s. "
                    "Date d'échéance à confirmer avec le client.",
                    ref=", ".join(o.pos_reference or o.name for o in orders),
                    paid=invoice.currency_id.format(paid_now),
                ),
            })
