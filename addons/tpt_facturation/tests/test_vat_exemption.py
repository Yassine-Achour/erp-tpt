import base64
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "tpt")
class TestTptVatExemption(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.ref("base.main_company")
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=[cls.company.id]))
        cls.today = fields.Date.context_today(cls.env.user)
        cls.exemption = cls.env["account.fiscal.position"]._tpt_exemption(cls.company)
        cls.vat = cls.env["account.tax"].search([
            ("company_id", "=", cls.company.id), ("type_tax_use", "=", "sale"),
            ("amount_type", "=", "percent"), ("amount", "=", 19),
        ], limit=1)
        cls.product = cls.env["product.product"].create({
            "name": "Filament test", "list_price": 100.0, "taxes_id": [Command.set(cls.vat.ids)],
            "available_in_pos": True,
        })
        cls.partner = cls.env["res.partner"].create({
            "name": "Société exonérée",
            "tpt_vat_exempt": True,
            "tpt_vat_exempt_number": "ATT-2026-15",
            "tpt_vat_exempt_until": cls.today + timedelta(days=30),
            "tpt_vat_exempt_file": base64.b64encode(b"scan"),
        })
        cls.cash = cls.env["pos.payment.method"].create({
            "name": "Espèces test",
            "journal_id": cls.env["account.journal"].create({
                "name": "Caisse test", "type": "cash", "code": "CTST", "company_id": cls.company.id,
            }).id,
        })
        cls.config = cls.env["pos.config"].create({
            "name": "Caisse test exonération", "payment_method_ids": [Command.set(cls.cash.ids)],
        })
        cls.config.open_ui()
        cls.session = cls.config.current_session_id

    def _pay(self, partner=None, to_invoice=True, position=None):
        """Ticket de 100 HT payé en caisse, sans TVA sauf si position=False."""
        position = self.exemption if position is None else position
        total = 100.0 if position else 119.0
        order = self.env["pos.order"].create({
            "session_id": self.session.id,
            "partner_id": partner.id if partner else False,
            "fiscal_position_id": position.id if position else False,
            "to_invoice": to_invoice,
            "amount_tax": total - 100.0, "amount_total": total, "amount_paid": 0.0, "amount_return": 0.0,
            "lines": [Command.create({
                "product_id": self.product.id, "full_product_name": self.product.name,
                "qty": 1, "price_unit": 100.0, "tax_ids": [Command.set(self.vat.ids)],
                "price_subtotal": 100.0, "price_subtotal_incl": total,
            })],
        })
        order.add_payment({
            "pos_order_id": order.id, "amount": total, "payment_method_id": self.cash.id,
        })
        order.action_pos_order_paid()
        return order

    def test_exemption_comes_from_tunisian_chart(self):
        self.assertTrue(self.exemption.tpt_is_exemption)
        self.assertEqual(self.exemption.map_tax(self.vat).mapped("amount"), [0.0])
        loaded = self.env["account.fiscal.position"].search(
            self.env["account.fiscal.position"]._load_pos_data_domain({"pos.preset": []}, self.config)
        )
        self.assertIn(self.exemption, loaded)

    def test_exempt_sale_invoiced_without_vat(self):
        order = self._pay(self.partner)
        order.action_pos_order_invoice()
        invoice = order.account_move
        self.assertEqual(invoice.state, "posted")
        self.assertAlmostEqual(invoice.amount_tax, 0.0)
        self.assertAlmostEqual(invoice.amount_total, 100.0)
        self.assertIn("ATT-2026-15", invoice.narration)

    def test_refused_without_customer_or_invoice(self):
        with self.assertRaises(ValidationError):
            self._pay(None)
        with self.assertRaises(ValidationError):
            self._pay(self.partner, to_invoice=False)

    def test_refused_without_valid_certificate(self):
        cases = [
            {"tpt_vat_exempt": False},
            {"tpt_vat_exempt_number": False},
            {"tpt_vat_exempt_file": False},
            {"tpt_vat_exempt_until": False},
            {"tpt_vat_exempt_until": self.today - timedelta(days=1)},
            {"tpt_vat_exempt_from": self.today + timedelta(days=1)},
        ]
        for vals in cases:
            partner = self.partner.copy({"tpt_vat_exempt_file": self.partner.tpt_vat_exempt_file})
            self.assertFalse(partner.tpt_check_vat_exemption(), vals)
            partner.write(vals)
            self.assertEqual(len(partner.tpt_check_vat_exemption()), 1, vals)
            with self.assertRaises(ValidationError):
                self._pay(partner)

    def test_normal_sale_unchanged(self):
        order = self._pay(self.partner, to_invoice=False, position=False)
        self.assertEqual(order.state, "paid")
        self.assertAlmostEqual(order.amount_tax, 19.0)
