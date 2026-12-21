from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import tagged

from .test_sale_flow import TestTptSaleFlow


@tagged("post_install", "-at_install", "tpt")
class TestTptGroupInvoice(TestTptSaleFlow):
    """« Une facture pour ces commandes » : plusieurs commandes livrées d'un client, une facture."""

    def _wizard(self, orders):
        action = orders.tpt_action_group_invoice()
        return self.env["tpt.group.invoice"].with_context(action["context"]).create({})

    def test_one_invoice_for_several_orders(self):
        first, second = self._order(qty=2), self._order(qty=3, price=50.0)
        bl1, bl2 = self._deliver(first), self._deliver(second)
        wizard = self._wizard(first | second)
        self.assertEqual(wizard.partner_id, self.partner)
        self.assertAlmostEqual(wizard.amount_total, first.amount_total + second.amount_total)
        wizard.action_create_post()
        invoice = first.tpt_invoice_id
        self.assertTrue(invoice)
        self.assertEqual(second.tpt_invoice_id, invoice)
        self.assertEqual(invoice.state, "posted")
        products = invoice.invoice_line_ids.filtered(lambda l: l.display_type == "product" and l.sale_line_ids)
        self.assertAlmostEqual(sum(products.mapped("price_subtotal")), 2 * 100.0 + 3 * 50.0)
        sections = invoice.invoice_line_ids.filtered(lambda l: l.display_type == "line_section")
        self.assertEqual(len(sections), 2)
        self.assertIn(first.name, sections[0].name)
        self.assertIn(bl1.name, sections[0].name)
        self.assertIn(bl2.name, sections[1].name)
        # Chaque titre est suivi des lignes de sa commande.
        lines = invoice.invoice_line_ids.sorted("sequence").filtered(
            lambda l: l.display_type in ("line_section", "product") and (l.sale_line_ids or l.display_type != "product"))
        self.assertEqual([l.sale_line_ids.order_id or l.name for l in lines][1], first)
        self.assertTrue(first.tpt_is_invoiced and second.tpt_is_invoiced)
        self.assertEqual(invoice.tpt_sale_order_ids, first | second)
        self.assertEqual(invoice.tpt_sale_picking_ids, bl1 | bl2)
        self.assertEqual(invoice.tpt_action_open_origin()["domain"], [("id", "in", invoice.tpt_sale_order_ids.ids)])

    def test_refused_cases(self):
        order = self._order()
        with self.assertRaises(UserError):
            order.tpt_action_group_invoice()  # une seule commande
        other_client = self.env["sale.order"].create({
            "partner_id": self.env["res.partner"].create({"name": "Autre client"}).id,
            "order_line": [Command.create({"product_id": self.product.id, "product_uom_qty": 1})],
        })
        other_client.action_confirm()
        with self.assertRaises(UserError):
            (order | other_client).tpt_action_group_invoice()
        invoiced = self._order()
        invoiced.tpt_action_create_invoice()
        with self.assertRaises(UserError):
            (order | invoiced).tpt_action_group_invoice()
        exempt = self.env["account.fiscal.position"].create({"name": "Exonéré test"})
        other_regime = self._order()
        other_regime.fiscal_position_id = exempt
        with self.assertRaises(UserError):
            (order | other_regime).tpt_action_group_invoice()

    def test_update_shared_invoice_keeps_all_orders(self):
        first, second = self._order(qty=2), self._order(qty=1)
        self._wizard(first | second).action_create_post()
        shared = first.tpt_invoice_id
        first.order_line.write({"product_uom_qty": 4})
        self.assertTrue(first.tpt_invoice_outdated)
        first.tpt_action_update_invoice()
        new = first.tpt_invoice_id
        self.assertNotEqual(new, shared)
        self.assertEqual(second.tpt_invoice_id, new)
        self.assertEqual(shared.payment_state, "reversed")
        qty = {l.sale_line_ids.order_id: l.quantity for l in new.invoice_line_ids if l.sale_line_ids}
        self.assertEqual(qty, {first: 4, second: 1})
        self.assertFalse(first.tpt_invoice_outdated or second.tpt_invoice_outdated)
