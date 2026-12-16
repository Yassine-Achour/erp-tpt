from odoo import models


class PosOrder(models.Model):
    _inherit = "pos.order"

    def _get_invoice_post_context(self):
        # Facture d'un ticket déjà encaissé : pas de timbre ajouté, sinon il resterait 1 DT à payer.
        return {**super()._get_invoice_post_context(), "tpt_no_fiscal_stamp": True}
