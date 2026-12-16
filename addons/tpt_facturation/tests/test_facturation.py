from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "tpt")
class TestTptFacturation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.ref("base.main_company")
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=[cls.company.id]))
        cls.partner = cls.env["res.partner"].create({"name": "Client facilité"})
        cls.vat = cls.env["account.tax"].search([
            ("company_id", "=", cls.company.id), ("type_tax_use", "=", "sale"),
            ("amount_type", "=", "percent"), ("amount", "=", 19),
        ], limit=1)

    def _invoice(self, partner=None, price=100.0):
        return self.env["account.move"].create({
            "move_type": "out_invoice",
            "partner_id": (partner or self.partner).id,
            "invoice_line_ids": [Command.create({
                "name": "Article", "quantity": 2, "price_unit": price,
                "tax_ids": [Command.set(self.vat.ids)],
            })],
        })

    # --- Timbre fiscal ------------------------------------------------------------------------

    def test_fiscal_stamp_added_once(self):
        move = self._invoice()
        # À la création : ajouté par create(). Dans le processus qui installe les modules, le
        # module d'audit (auditlog) enveloppe encore l'ancien create : on vérifie donc aussi la
        # garantie au moment de la validation, qui ne dépend pas de ce mécanisme.
        move._tpt_sync_fiscal_stamp()
        stamp = move.invoice_line_ids.filtered("tpt_is_fiscal_stamp")
        self.assertEqual(len(stamp), 1)
        self.assertEqual(stamp.tax_ids.amount, 1.0)
        self.assertEqual(stamp.tax_ids.amount_type, "fixed")
        # 2 x 100 HT + TVA 19 % + 1 DT de timbre
        self.assertAlmostEqual(move.amount_total, 239.0)
        move.action_post()
        self.assertEqual(len(move.invoice_line_ids.filtered("tpt_is_fiscal_stamp")), 1)
        self.assertAlmostEqual(move.amount_total, 239.0)
        # Pas de ligne « Timbre fiscal » dans les articles du PDF (il est dans les totaux)
        self.assertNotIn(stamp, move._get_move_lines_to_report())

    def test_fiscal_stamp_added_at_validation(self):
        move = self._invoice()
        move.invoice_line_ids.filtered("tpt_is_fiscal_stamp").unlink()
        move.action_post()
        self.assertEqual(len(move.invoice_line_ids.filtered("tpt_is_fiscal_stamp")), 1)
        self.assertAlmostEqual(move.amount_total, 239.0)

    def test_fiscal_stamp_exempt_and_pos(self):
        exempt = self.env["res.partner"].create({"name": "Exonéré", "tpt_fiscal_stamp_exempt": True})
        self.assertFalse(self._invoice(exempt).invoice_line_ids.filtered("tpt_is_fiscal_stamp"))
        move = self.env["account.move"].with_context(tpt_no_fiscal_stamp=True).create({
            "move_type": "out_invoice", "partner_id": self.partner.id,
            "invoice_line_ids": [Command.create({"name": "Ticket", "quantity": 1, "price_unit": 50})],
        })
        self.assertFalse(move.invoice_line_ids.filtered("tpt_is_fiscal_stamp"))

    def test_fiscal_stamp_company_switch(self):
        self.company.tpt_fiscal_stamp_auto = False
        self.assertFalse(self._invoice().invoice_line_ids.filtered("tpt_is_fiscal_stamp"))

    def test_partner_becomes_exempt_before_post(self):
        move = self._invoice()
        self.partner.tpt_fiscal_stamp_exempt = True
        move.action_post()
        self.assertFalse(move.invoice_line_ids.filtered("tpt_is_fiscal_stamp"))

    # --- Échéancier ---------------------------------------------------------------------------

    def test_installments_generate_and_pay(self):
        move = self._invoice(price=500.0)
        move.action_post()
        wizard = self.env["tpt.installment.wizard"].with_context(default_move_id=move.id).create({
            "count": 3, "first_date": fields.Date.today(), "interval_months": 1, "method": "cheque",
        })
        self.assertAlmostEqual(wizard.amount_to_split, move.amount_residual)
        wizard.action_generate()
        inst = move.tpt_installment_ids.sorted("due_date")
        self.assertEqual(len(inst), 3)
        self.assertAlmostEqual(sum(inst.mapped("amount")), move.amount_total)
        self.assertEqual(inst[2].due_date, fields.Date.today() + relativedelta(months=2))
        self.assertFalse(move.tpt_installment_gap)
        self.assertIn("1/3", inst[0].name)

        # Encaisser la 1re échéance par l'assistant de paiement standard
        action = inst[0].action_register_payment()
        register = self.env["account.payment.register"].with_context(**action["context"]).create({})
        self.assertAlmostEqual(register.amount, inst[0].amount)
        register.action_create_payments()
        self.assertEqual(inst[0].state, "paid")
        self.assertTrue(inst[0].payment_id)
        self.assertAlmostEqual(move.amount_residual, move.amount_total - inst[0].amount)

        # Rejet puis retour à encaisser
        inst[1].action_mark_unpaid()
        self.assertEqual(inst[1].state, "unpaid")
        inst[1].action_reset_todo()
        self.assertEqual(inst[1].state, "todo")

    def test_installment_late_and_reminder(self):
        move = self._invoice()
        move.action_post()
        Inst = self.env["tpt.payment.installment"]
        today = fields.Date.context_today(Inst)  # date locale (Tunis), comme le calcul du retard
        late = Inst.create({"move_id": move.id, "due_date": today - relativedelta(days=5),
                            "amount": 100.0, "method": "traite", "reference": "T-001"})
        soon = Inst.create({"move_id": move.id, "due_date": today + relativedelta(days=2),
                            "amount": 50.0, "method": "cheque"})
        far = Inst.create({"move_id": move.id, "due_date": today + relativedelta(days=40),
                           "amount": 89.0, "method": "cheque"})
        self.assertTrue(late.is_late)
        self.assertEqual(late.days_late, 5)
        self.assertIn(late, Inst.search([("is_late", "=", True)]))
        self.assertNotIn(soon, Inst.search([("is_late", "=", True)]))

        Inst._cron_installment_reminders()
        self.assertTrue(late.reminder_done and soon.reminder_done)
        self.assertFalse(far.reminder_done)
        summaries = move.activity_ids.mapped("summary")
        self.assertEqual(len([s for s in summaries if "Encaisser" in s]), 2)
        # Pas de doublon le lendemain
        Inst._cron_installment_reminders()
        self.assertEqual(len([s for s in move.activity_ids.mapped("summary") if "Encaisser" in s]), 2)

    def test_installments_on_invoice_pdf(self):
        move = self._invoice()
        move.action_post()
        self.env["tpt.payment.installment"].create({
            "move_id": move.id, "due_date": fields.Date.today(), "amount": 239.0, "method": "traite",
            "reference": "TR-42",
        })
        html = self.env["ir.actions.report"]._render_qweb_html("account.report_invoice", move.ids)[0].decode()
        self.assertIn("Échéancier de paiement", html)
        self.assertIn("TR-42", html)

    # --- Toutes les ventes --------------------------------------------------------------------

    def test_all_sales_list(self):
        direct = self._invoice()
        direct.action_post()
        product = self.env["product.product"].create({"name": "Article commande", "type": "consu", "list_price": 50})
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [Command.create({"product_id": product.id, "product_uom_qty": 2, "price_unit": 50,
                                           "tax_id": [Command.clear()]} if "tax_id" in self.env["sale.order.line"]._fields
                                          else {"product_id": product.id, "product_uom_qty": 2, "price_unit": 50,
                                                "tax_ids": [Command.clear()]})],
        })
        order.action_confirm()
        order_invoice = order._create_invoices()
        order_invoice.action_post()
        self.env.flush_all()
        Sales = self.env["tpt.all.sales"]
        rows = Sales.search([("partner_id", "=", self.partner.id)])
        by_ref = {r.reference: r for r in rows}
        # Facture directe : une ligne, reste dû = total
        self.assertIn(direct.name, by_ref)
        self.assertEqual(by_ref[direct.name].source, "invoice")
        self.assertAlmostEqual(by_ref[direct.name].amount_due, direct.amount_total)
        # Commande : une ligne ; sa facture n'apparaît pas une seconde fois
        self.assertIn(order.name, by_ref)
        self.assertEqual(by_ref[order.name].source, "order")
        self.assertTrue(by_ref[order.name].invoiced)
        self.assertNotIn(order_invoice.name, by_ref)
        action = by_ref[order.name].action_open_source()
        self.assertEqual((action["res_model"], action["res_id"]), ("sale.order", order.id))
        # Timbre fiscal sur la facture de la commande : le total suit la facture, jamais de reste négatif
        row = by_ref[order.name]
        self.assertAlmostEqual(row.amount_total, order_invoice.amount_total)
        self.assertAlmostEqual(row.amount_due, order_invoice.amount_total)
        self.assertGreaterEqual(row.amount_due, 0.0)
