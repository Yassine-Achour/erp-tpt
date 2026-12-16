from odoo import models


class AccountPaymentRegister(models.TransientModel):
    _inherit = "account.payment.register"

    def _create_payments(self):
        payments = super()._create_payments()
        installment_id = self.env.context.get("tpt_installment_id")
        if installment_id and payments:
            installment = self.env["tpt.payment.installment"].browse(installment_id).exists()
            if installment:
                installment.write({
                    "state": "paid",
                    "paid_date": self.payment_date,
                    "payment_id": payments[:1].id,
                })
        return payments
