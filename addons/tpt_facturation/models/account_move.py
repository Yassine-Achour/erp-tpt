from odoo import Command, _, api, fields, models

STAMP_TAX_XMLID = "l10n_tn_tax_vat_sale_tax_stamp"  # « 1DT TF – Timbre fiscal » du plan comptable l10n_tn


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    tpt_is_fiscal_stamp = fields.Boolean("Ligne de timbre fiscal", copy=True, readonly=True)


class AccountMove(models.Model):
    _inherit = "account.move"

    tpt_installment_ids = fields.One2many(
        "tpt.payment.installment", "move_id", string="Échéancier", copy=False,
    )
    tpt_installment_count = fields.Integer(compute="_compute_tpt_installments")
    tpt_installment_total = fields.Monetary("Total de l'échéancier", compute="_compute_tpt_installments")
    tpt_installment_gap = fields.Monetary("Écart avec la facture", compute="_compute_tpt_installments")
    tpt_installment_late = fields.Integer("Échéances en retard", compute="_compute_tpt_installments")

    @api.depends("tpt_installment_ids.amount", "tpt_installment_ids.state", "tpt_installment_ids.due_date",
                 "amount_total")
    def _compute_tpt_installments(self):
        today = fields.Date.context_today(self)
        for move in self:
            lines = move.tpt_installment_ids
            move.tpt_installment_count = len(lines)
            move.tpt_installment_total = sum(lines.mapped("amount"))
            move.tpt_installment_gap = (move.amount_total - move.tpt_installment_total) if lines else 0.0
            move.tpt_installment_late = len(lines.filtered(lambda l: l.state == "todo" and l.due_date < today))

    # --- Timbre fiscal --------------------------------------------------------------------------

    def _tpt_stamp_tax(self):
        self.ensure_one()
        return self.env["account.chart.template"].with_company(self.company_id).ref(
            STAMP_TAX_XMLID, raise_if_not_found=False
        )

    def _tpt_needs_fiscal_stamp(self):
        self.ensure_one()
        return (
            self.move_type == "out_invoice"
            and self.state == "draft"
            and self.company_id.tpt_fiscal_stamp_auto
            and not self.commercial_partner_id.tpt_fiscal_stamp_exempt
            and not self.sudo().pos_order_ids
            and not self.env.context.get("tpt_no_fiscal_stamp")
            and not self.env.context.get("linked_to_pos")
        )

    def _tpt_sync_fiscal_stamp(self):
        """Une seule ligne « Timbre fiscal » (taxe 1DT TF, montant hors taxe nul) sur les factures concernées."""
        for move in self.filtered(lambda m: m.state == "draft" and m.move_type == "out_invoice"):
            stamp_lines = move.invoice_line_ids.filtered("tpt_is_fiscal_stamp")
            tax = move._tpt_stamp_tax()
            if move._tpt_needs_fiscal_stamp() and tax:
                if not stamp_lines:
                    move.write({"invoice_line_ids": [Command.create({
                        "name": _("Timbre fiscal"),
                        "quantity": 1.0,
                        "price_unit": 0.0,
                        "tax_ids": [Command.set(tax.ids)],
                        "tpt_is_fiscal_stamp": True,
                        "sequence": 99999,
                    })]})
                elif len(stamp_lines) > 1:
                    move.write({"invoice_line_ids": [Command.unlink(l.id) for l in stamp_lines[1:]]})
            elif stamp_lines:
                move.write({"invoice_line_ids": [Command.unlink(l.id) for l in stamp_lines]})

    @api.model_create_multi
    def create(self, vals_list):
        moves = super().create(vals_list)
        moves._tpt_sync_fiscal_stamp()
        return moves

    def _post(self, soft=True):
        self._tpt_sync_fiscal_stamp()
        return super()._post(soft=soft)

    def _get_move_lines_to_report(self):
        # Le timbre apparaît dans les totaux (« Timbre Fiscal 1,000 »), pas comme une ligne d'article.
        return super()._get_move_lines_to_report().filtered(lambda line: not line.tpt_is_fiscal_stamp)

    # --- Échéancier ---------------------------------------------------------------------------

    def action_tpt_generate_installments(self):
        self.ensure_one()
        return {
            "name": _("Générer l'échéancier"),
            "type": "ir.actions.act_window",
            "res_model": "tpt.installment.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_move_id": self.id},
        }

    def action_tpt_open_installments(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("tpt_facturation.action_installments")
        action["domain"] = [("move_id", "=", self.id)]
        action["context"] = {"default_move_id": self.id}
        return action
