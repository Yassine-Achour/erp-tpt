from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    tpt_fiscal_stamp_auto = fields.Boolean(
        "Timbre fiscal automatique",
        default=True,
        help="Ajoute le timbre fiscal (taxe « 1DT TF » du plan comptable tunisien) à chaque facture client. "
        "Pas sur les factures de la caisse ni pour les clients marqués « Exonéré du timbre fiscal ».",
    )
    tpt_installment_reminder_days = fields.Integer(
        "Rappel avant échéance (jours)",
        default=3,
        help="Nombre de jours avant la date d'une échéance où une activité « À encaisser » est créée.",
    )
