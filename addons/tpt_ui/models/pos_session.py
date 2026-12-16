from odoo import _, models


class PosSession(models.Model):
    _inherit = "pos.session"

    def _tpt_cash_moves(self):
        """Entrées/sorties d'espèces saisies en caisse (« Cash entrant/sortant »).

        Odoo les enregistre comme lignes de relevé de la session, libellées
        « <session>-<in|out>-<motif> » ; la ligne de clôture porte le nom seul.
        """
        lines = self.env["account.bank.statement.line"].sudo()
        for session in self:
            lines |= session.sudo().statement_line_ids.filtered(
                lambda line, name=session.name: (line.payment_ref or "").startswith(name + "-")
            )
        return lines

    def action_tpt_cash_moves(self):
        self.ensure_one()
        return {
            "name": _("Entrées/sorties d'espèces"),
            "type": "ir.actions.act_window",
            "res_model": "account.bank.statement.line",
            "view_mode": "list",
            "views": [(self.env.ref("tpt_ui.view_tpt_cash_moves_list").id, "list")],
            "domain": [("id", "in", self._tpt_cash_moves().ids)],
            "context": {"create": False, "edit": False, "delete": False},
        }
