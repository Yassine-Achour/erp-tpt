from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    tpt_stamp = fields.Image(
        "Cachet",
        max_width=800,
        max_height=800,
        help="Image du cachet de la société (PNG à fond transparent conseillé). "
        "Imprimée en bas des factures et avoirs validés.",
    )
    tpt_signature = fields.Image(
        "Signature",
        max_width=800,
        max_height=400,
        help="Image de la signature du gérant (PNG à fond transparent conseillé). "
        "Imprimée à côté du cachet si on choisit « Avec signature ».",
    )
