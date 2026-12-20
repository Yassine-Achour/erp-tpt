from odoo import Command
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "tpt")
class TestTptSaleFlow(TransactionCase):
    """Commande, BL et facture qui se suivent (maquette docs/maquettes/ventes.html)."""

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
            "name": "Encre flux test", "is_storable": True, "list_price": 100.0,
            "standard_price": 60.0, "invoice_policy": "order",
            "taxes_id": [Command.set(cls.vat.ids)],
        })
        cls.partner = cls.env["res.partner"].create({"name": "Client flux"})
        warehouse = cls.env["stock.warehouse"].search([("company_id", "=", cls.company.id)], limit=1)
        cls.stock = warehouse.lot_stock_id
        cls.env["stock.quant"]._update_available_quantity(cls.product, cls.stock, 50)

    def _order(self, qty=2, price=100.0):
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [Command.create({
                "product_id": self.product.id, "product_uom_qty": qty, "price_unit": price,
                "tax_ids": [Command.set(self.vat.ids)],
            })],
        })
        order.action_confirm()
        return order

    def _deliver(self, order):
        picking = order.tpt_picking_id
        for move in picking.move_ids:
            move.quantity = move.product_uom_qty
            move.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        return picking

    def test_price_incl_vat(self):
        order = self._order()
        line = order.order_line
        self.assertAlmostEqual(line.tpt_price_unit_incl, 119.0)
        line.tpt_price_unit_incl = 142.8
        self.assertAlmostEqual(line.price_unit, 120.0)

    def test_draft_invoice_follows_order(self):
        order = self._order()
        order.tpt_action_create_invoice()
        invoice = order.tpt_invoice_id
        self.assertEqual(invoice.state, "draft")
        order.order_line.write({"product_uom_qty": 5, "price_unit": 90.0})
        inv_line = invoice.invoice_line_ids.filtered(lambda l: l.sale_line_ids)
        self.assertEqual(inv_line.quantity, 5)
        self.assertAlmostEqual(inv_line.price_unit, 90.0)
        self.assertFalse(order.tpt_invoice_outdated)

    def test_posted_invoice_update_makes_refund_and_new_invoice(self):
        order = self._order()
        order.tpt_action_create_invoice()
        order.tpt_action_post_invoice()
        first = order.tpt_invoice_id
        self.assertFalse(order.tpt_invoice_outdated)
        order.order_line.write({"product_uom_qty": 3})
        self.assertTrue(order.tpt_invoice_outdated)
        order.tpt_action_update_invoice()
        self.assertEqual(first.payment_state, "reversed")
        new = order.tpt_invoice_id
        self.assertNotEqual(new, first)
        self.assertEqual(new.state, "posted")
        self.assertEqual(new.invoice_line_ids.filtered(lambda l: l.sale_line_ids).quantity, 3)
        self.assertEqual(order.tpt_refund_count, 1)
        self.assertFalse(order.tpt_invoice_outdated)

    def test_cancel_delivery_returns_stock_and_new_bl(self):
        order = self._order(qty=2)
        first = self._deliver(order)
        self.assertEqual(self.product.qty_available, 48)
        order.order_line.write({"product_uom_qty": 4})
        self.assertTrue(order.tpt_delivery_outdated)
        order.tpt_action_cancel_delivery()
        self.assertEqual(self.product.qty_available, 50)  # la marchandise est revenue
        new = order.tpt_picking_id
        self.assertNotEqual(new, first)
        self.assertNotIn(new.state, ("done", "cancel"))
        self.assertEqual(sum(new.move_ids.mapped("product_uom_qty")), 4)
        self.assertEqual(order.order_line.qty_delivered, 0)

    def test_invoice_from_bl(self):
        order = self._order()
        order.tpt_picking_id.tpt_action_invoice()
        self.assertEqual(order.tpt_invoice_id.state, "draft")
