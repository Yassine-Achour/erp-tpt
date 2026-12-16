from odoo import _, api, fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    tpt_stamp = fields.Boolean(
        "Avec cachet",
        copy=False,
        help="Le cachet de la société est imprimé sur cette facture. Choisi à chaque impression ou envoi.",
    )
    tpt_company_has_stamp = fields.Boolean(compute="_compute_tpt_company_has_stamp")

    @api.depends("company_id.tpt_stamp")
    def _compute_tpt_company_has_stamp(self):
        for move in self:
            move.tpt_company_has_stamp = bool(move.company_id.tpt_stamp)

    def tpt_set_stamp(self, stamp):
        """Enregistre le choix « avec / sans cachet ».

        Odoo garde le PDF de la facture après le premier envoi et le réutilise : s'il a été fait
        avec l'autre choix, on le détache pour qu'il soit refait au prochain envoi.
        """
        stamp = bool(stamp)
        changed = self.filtered(lambda move: move.tpt_stamp != stamp)
        if changed:
            changed.write({"tpt_stamp": stamp})
            changed.sudo().invoice_pdf_report_id.unlink()
        return True

    def action_print_pdf(self):
        if self.env.context.get("tpt_stamp_chosen") or not self.company_id.tpt_stamp:
            return super().action_print_pdf()
        return {
            "name": _("Imprimer la facture"),
            "type": "ir.actions.act_window",
            "res_model": "tpt.invoice.print.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_move_id": self.id},
        }


class TptInvoicePrintWizard(models.TransientModel):
    _name = "tpt.invoice.print.wizard"
    _description = "Imprimer la facture avec ou sans cachet"

    move_id = fields.Many2one("account.move", required=True, ondelete="cascade")
    tpt_stamp = fields.Boolean("Avec cachet")

    def action_print(self):
        self.ensure_one()
        self.move_id.tpt_set_stamp(self.tpt_stamp)
        return self.move_id.with_context(tpt_stamp_chosen=True).action_print_pdf()


class AccountMoveSendWizard(models.TransientModel):
    _inherit = "account.move.send.wizard"

    tpt_stamp = fields.Boolean("Avec cachet")
    tpt_company_has_stamp = fields.Boolean(related="move_id.tpt_company_has_stamp")

    def action_send_and_print(self, allow_fallback_pdf=False):
        for wizard in self:
            wizard.move_id.tpt_set_stamp(wizard.tpt_stamp)
        return super().action_send_and_print(allow_fallback_pdf=allow_fallback_pdf)
