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

    def test_reseller_price_shown_directly(self):
        revendeur = self.env.ref("tpt_ui.pricelist_revendeur")
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id, "pricelist_id": revendeur.id,
            "order_line": [Command.create({"product_id": self.product.id, "product_uom_qty": 1})],
        })
        line = order.order_line
        self.assertAlmostEqual(line.price_unit, 85.0)
        self.assertFalse(line.discount)

    def test_price_incl_does_not_move_untaxed_price(self):
        order = self._order(price=18.5)
        line = order.order_line
        line._tpt_apply_price_incl()  # TTC non modifié : le HT ne bouge pas
        self.assertEqual(line.price_unit, 18.5)

    def test_validate_delivery_button(self):
        order = self._order(qty=2)
        order.tpt_action_validate_delivery()
        self.assertEqual(order.tpt_picking_id.state, "done")
        self.assertEqual(order.order_line.qty_delivered, 2)

    def test_validate_delivery_without_stock_explains(self):
        from odoo.exceptions import UserError
        order = self._order(qty=80)  # 50 en stock
        with self.assertRaisesRegex(UserError, "il manque 30"):
            order.tpt_action_validate_delivery()

    def test_decrease_after_delivery_says_cancel_first(self):
        from odoo.exceptions import UserError
        order = self._order(qty=3)
        self._deliver(order)
        with self.assertRaisesRegex(UserError, "Annuler la livraison"):
            order.order_line.write({"product_uom_qty": 2})
        order.tpt_action_cancel_delivery()
        order.order_line.write({"product_uom_qty": 2})
        self.assertEqual(sum(order.tpt_picking_id.move_ids.mapped("product_uom_qty")), 2)

    def test_cancelled_delivery_no_longer_counts(self):
        order = self._order(qty=2)
        self._deliver(order)
        self.assertTrue(order.tpt_has_done_delivery)
        order.tpt_action_cancel_delivery()
        self.assertFalse(order.tpt_has_done_delivery)
        self.assertFalse(order.tpt_delivery_outdated)
        self.assertEqual(order.tpt_return_count, 1)

    def test_invoice_from_bl_when_already_invoiced_opens_it(self):
        order = self._order()
        order.tpt_action_create_invoice()
        order.tpt_action_post_invoice()
        action = order.tpt_picking_id.tpt_action_invoice()
        self.assertEqual(action.get("res_id"), order.tpt_invoice_id.id)

    def test_pricelist_change_after_confirmation(self):
        from odoo.tests import Form
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [Command.create({"product_id": self.product.id, "product_uom_qty": 1,
                                           "tax_ids": [Command.set(self.vat.ids)]})],
        })
        order.action_confirm()
        self.assertAlmostEqual(order.order_line.price_unit, 100.0)
        order.tpt_action_create_invoice()
        revendeur = self.env.ref("tpt_ui.pricelist_revendeur")
        with Form(order) as form:
            form.pricelist_id = revendeur
        self.assertEqual(order.pricelist_id, revendeur)
        self.assertAlmostEqual(order.order_line.price_unit, 85.0, msg="prix recalculés tout seuls")
        inv_line = order.tpt_invoice_id.invoice_line_ids.filtered(lambda l: l.sale_line_ids)
        self.assertAlmostEqual(inv_line.price_unit, 85.0, msg="la facture brouillon suit")
        self.assertIn("Liste de prix changée", order.message_ids[:3].mapped("body")[0] + "".join(
            order.message_ids[:3].mapped("body")))

    def test_pricelist_back_and_forth_without_saving(self):
        """Revendeur → Comptant → Revendeur sans enregistrer : les prix reviennent à Revendeur."""
        from odoo.tests import Form
        revendeur = self.env.ref("tpt_ui.pricelist_revendeur")
        comptant = self.env.ref("tpt_ui.pricelist_comptant")
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id, "pricelist_id": revendeur.id,
            "order_line": [Command.create({"product_id": self.product.id, "product_uom_qty": 1})],
        })
        order.action_confirm()
        self.assertAlmostEqual(order.order_line.price_unit, 85.0)
        form = Form(order)
        form.pricelist_id = comptant
        self.assertAlmostEqual(form.order_line._records[0]["price_unit"], 95.0)
        form.pricelist_id = revendeur
        self.assertAlmostEqual(form.order_line._records[0]["price_unit"], 85.0)
        form.save()
        self.assertAlmostEqual(order.order_line.price_unit, 85.0)

    def test_global_discount_field(self):
        """« Remise sur le total » : le même % sur toutes les lignes ; une ligne changée ensuite reste."""
        from odoo.tests import Form
        self.env.user.write({"group_ids": [Command.link(self.env.ref("sale.group_discount_per_so_line").id)]})
        other = self.env["product.product"].create({"name": "Autre produit remise", "list_price": 50.0})
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [Command.create({"product_id": self.product.id, "product_uom_qty": 2}),
                           Command.create({"product_id": other.id, "product_uom_qty": 1})],
        })
        with Form(order) as form:
            form.tpt_global_discount = 10.0
        self.assertEqual(order.order_line.mapped("discount"), [10.0, 10.0])
        self.assertAlmostEqual(order.tpt_global_discount, 10.0)
        self.assertGreater(order.tpt_discount_amount, 0.0)
        with Form(order) as form:
            with form.order_line.edit(1) as line:
                line.discount = 5.0
        self.assertEqual(order.order_line.mapped("discount"), [10.0, 5.0])
        self.assertAlmostEqual(order.tpt_global_discount, 0.0)
