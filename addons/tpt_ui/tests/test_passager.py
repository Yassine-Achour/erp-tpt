from odoo import Command
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "tpt")
class TestTptPassager(TransactionCase):
    """Liste « Prix passager » : montants TTC, TVA comprise et toujours calculée."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.ref("base.main_company")
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=[cls.company.id]))
        cls.passager = cls.env.ref("tpt_ui.pricelist_passager")
        cls.vat = cls.env["account.tax"].search([
            ("company_id", "=", cls.company.id), ("type_tax_use", "=", "sale"),
            ("amount_type", "=", "percent"), ("amount", "=", 19),
        ], limit=1)
        cls.product = cls.env["product.product"].create({
            "name": "Filament passager", "list_price": 65.0, "taxes_id": [Command.set(cls.vat.ids)],
        })

    def _order(self, qty=1):
        return self.env["sale.order"].create({
            "partner_id": self.env["res.partner"].create({"name": "Passager"}).id,
            "pricelist_id": self.passager.id,
            "order_line": [Command.create({"product_id": self.product.id, "product_uom_qty": qty})],
        })

    def test_default_is_public_amount_vat_included(self):
        cell = self.product._tpt_pricelist_cells()["passager"]
        self.assertAlmostEqual(cell["price"], 65.0)
        self.assertFalse(cell["manual"])
        order = self._order()
        self.assertAlmostEqual(order.amount_untaxed, 54.622, 3)
        self.assertAlmostEqual(order.amount_tax, 10.378, 3)
        self.assertAlmostEqual(order.amount_total, 65.0, 3)

    def test_manual_price_and_quantities(self):
        self.product._tpt_set_manual_price("passager", 70.0)
        cell = self.product._tpt_pricelist_cells()["passager"]
        self.assertAlmostEqual(cell["price"], 70.0)
        self.assertTrue(cell["manual"])
        for qty in (1, 3, 10, 100):
            self.assertAlmostEqual(self._order(qty).amount_total, 70.0 * qty, 3)

    def test_product_without_tax(self):
        self.product.taxes_id = False
        self.assertAlmostEqual(self.passager._get_product_price(self.product, 1.0), 65.0)

    def test_other_lists_stay_excluding_tax(self):
        comptant = self.env.ref("tpt_ui.pricelist_comptant")
        self.assertAlmostEqual(comptant._get_product_price(self.product, 1.0), 61.75)

    def test_loaded_in_pos_without_config_change(self):
        config = self.env["pos.config"].create({"name": "Caisse test passager"})
        Pricelist = self.env["product.pricelist"]
        loaded = Pricelist.search(Pricelist._load_pos_data_domain({"pos.preset": []}, config))
        self.assertIn(self.passager, loaded)
        self.assertNotIn(self.passager, config.available_pricelist_ids)
        self.assertIn("tpt_tax_included", Pricelist._load_pos_data_fields(config))
