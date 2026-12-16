from odoo import _, api, fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    tpt_stamp = fields.Boolean(
        "Avec cachet",
        copy=False,
        help="Le cachet de la société est imprimé sur cette facture. Choisi à chaque impression ou envoi.",
    )
    tpt_signature = fields.Boolean(
        "Avec signature",
        copy=False,
        help="La signature est imprimée à côté du cachet. Choisie à chaque impression ou envoi.",
    )
    tpt_company_has_stamp = fields.Boolean(compute="_compute_tpt_company_has_stamp")
    tpt_company_has_signature = fields.Boolean(compute="_compute_tpt_company_has_stamp")

    @api.depends("company_id.tpt_stamp", "company_id.tpt_signature")
    def _compute_tpt_company_has_stamp(self):
        for move in self:
            move.tpt_company_has_stamp = bool(move.company_id.tpt_stamp)
            move.tpt_company_has_signature = bool(move.company_id.tpt_signature)

    def tpt_set_stamp(self, stamp, signature=None):
        """Enregistre le choix « sans cachet / cachet seulement / cachet + signature ».

        ``stamp`` : booléen, ou l'un de "none", "stamp", "stamp_signature" (caisse).
        Odoo garde le PDF de la facture après le premier envoi et le réutilise : s'il a été fait
        avec un autre choix, on le détache pour qu'il soit refait au prochain envoi.
        """
        if isinstance(stamp, str):
            stamp, signature = stamp in ("stamp", "stamp_signature"), stamp == "stamp_signature"
        stamp = bool(stamp)
        signature = bool(signature)
        changed = self.filtered(lambda move: move.tpt_stamp != stamp or move.tpt_signature != signature)
        if changed:
            changed.write({"tpt_stamp": stamp, "tpt_signature": signature})
            changed.sudo().invoice_pdf_report_id.unlink()
        return True

    def action_print_pdf(self):
        if self.env.context.get("tpt_stamp_chosen") or not (
            self.company_id.tpt_stamp or self.company_id.tpt_signature
        ):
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
    tpt_company_has_stamp = fields.Boolean(related="move_id.tpt_company_has_stamp")
    tpt_company_has_signature = fields.Boolean(related="move_id.tpt_company_has_signature")
    tpt_stamp = fields.Boolean("Avec cachet")
    tpt_signature = fields.Boolean("Avec signature")

    def action_print(self):
        self.ensure_one()
        self.move_id.tpt_set_stamp(self.tpt_stamp, self.tpt_signature)
        return self.move_id.with_context(tpt_stamp_chosen=True).action_print_pdf()


class AccountMoveSendWizard(models.TransientModel):
    _inherit = "account.move.send.wizard"

    tpt_stamp = fields.Boolean("Avec cachet")
    tpt_signature = fields.Boolean("Avec signature")
    tpt_company_has_stamp = fields.Boolean(related="move_id.tpt_company_has_stamp")
    tpt_company_has_signature = fields.Boolean(related="move_id.tpt_company_has_signature")

    def action_send_and_print(self, allow_fallback_pdf=False):
        for wizard in self:
            wizard.move_id.tpt_set_stamp(wizard.tpt_stamp, wizard.tpt_signature)
        return super().action_send_and_print(allow_fallback_pdf=allow_fallback_pdf)
