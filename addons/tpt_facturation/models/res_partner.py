from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    tpt_fiscal_stamp_exempt = fields.Boolean(
        "Exonéré du timbre fiscal",
        help="Aucun timbre fiscal n'est ajouté à ses factures (cas à valider avec l'expert-comptable).",
    )
