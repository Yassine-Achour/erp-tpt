from odoo import Command
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "tpt")
class TestTptDeliveryPrices(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.ref("base.main_company")
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=[cls.company.id]))
        cls.vat = cls.env["account.tax"].search([
            ("company_id", "=", cls.company.id), ("type_tax_use", "=", "sale"),
            ("amount_type", "=", "percent"), ("amount", "=", 19),
        ], limit=1)
        cls.product = cls.env["product.product"].create({
            "name": "Encre BL test", "is_storable": True, "list_price": 999.0,
            "taxes_id": [Command.set(cls.vat.ids)],
        })
        order = cls.env["sale.order"].create({
            "partner_id": cls.env["res.partner"].create({"name": "Client BL"}).id,
            "order_line": [Command.create({
                "product_id": cls.product.id, "product_uom_qty": 2, "price_unit": 120.0,
                "discount": 10.0, "tax_ids": [Command.set(cls.vat.ids)],
            })],
        })
        order.action_confirm()
        cls.order = order
        cls.picking = order.picking_ids

    def test_prices_come_from_the_sale(self):
        v = self.picking._tpt_valued_lines()
        self.assertEqual(len(v["lines"]), 1)
        line = v["lines"][0]
        self.assertEqual(line["qty"], 2)
        self.assertEqual(line["price"], 120.0)  # prix de la commande, pas celui de la fiche (999)
        self.assertAlmostEqual(v["untaxed"], 216.0)  # 2 x 120 - 10 %
        self.assertAlmostEqual(v["total"], self.order.amount_total)

    def test_report_with_and_without_prices(self):
        report = self.env.ref("stock.action_report_delivery")
        html = report._render_qweb_html(report.report_name, self.picking.ids)[0].decode()
        self.assertIn("Total TTC", html)
        self.picking.write({"tpt_print_prices": False, "tpt_declared_value": 50.0})
        html = report._render_qweb_html(report.report_name, self.picking.ids)[0].decode()
        self.assertNotIn("Total TTC", html)
        self.assertNotIn("Valeur déclarée", html)  # option retirée le 20/12/2026

    def test_print_button_gives_delivery_slip(self):
        action = self.picking.do_print_picking()
        # Base de test sans mise en page de documents : Odoo intercale l’assistant de mise en page.
        action = action.get("context", {}).get("report_action", action)
        self.assertEqual(action.get("report_name"), "stock.report_deliveryslip")
