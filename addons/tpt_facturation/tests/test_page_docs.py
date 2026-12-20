from odoo import Command
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "tpt")
class TestTptPageDocs(TransactionCase):
    """Pages organisées comme la commande : cartes de la facture, de l'achat et du BL."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.ref("base.main_company")
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=[cls.company.id]))
        cls.product = cls.env["product.product"].create({
            "name": "Encre cartes test", "is_storable": True, "list_price": 50.0,
            "standard_price": 30.0, "invoice_policy": "order", "purchase_method": "receive",
        })
        cls.partner = cls.env["res.partner"].create({"name": "Tiers cartes"})
        warehouse = cls.env["stock.warehouse"].search([("company_id", "=", cls.company.id)], limit=1)
        cls.env["stock.quant"]._update_available_quantity(cls.product, warehouse.lot_stock_id, 20)

    def test_sale_invoice_pdf_and_origin(self):
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [Command.create({"product_id": self.product.id, "product_uom_qty": 2})],
        })
        order.action_confirm()
        order.tpt_action_create_invoice()
        action = order.tpt_action_view_invoice_pdf()
        # Sans agencement de document (base de test), Odoo propose d'abord de le configurer
        reports = ("ir.actions.report", "ir.actions.act_window")
        self.assertIn(action["type"], reports)
        invoice = order.tpt_invoice_id
        self.assertEqual(invoice.tpt_sale_order_id, order)
        self.assertEqual(invoice.tpt_origin_picking_id, order.tpt_picking_id)
        self.assertIn(invoice.tpt_action_print_invoice()["type"], reports)
        self.assertEqual(order.tpt_picking_id.tpt_invoice_id, invoice)

    def test_purchase_receipt_and_bill(self):
        po = self.env["purchase.order"].create({
            "partner_id": self.partner.id,
            "order_line": [Command.create({"product_id": self.product.id, "product_qty": 4, "price_unit": 30})],
        })
        po.button_confirm()
        self.assertTrue(po.tpt_po_picking_id)
        self.assertFalse(po.tpt_po_received)
        po.tpt_action_validate_receipt()
        self.assertEqual(po.tpt_po_picking_state, "done")
        self.assertTrue(po.tpt_po_received)
        po.action_create_invoice()
        self.assertTrue(po.tpt_po_invoice_id)
        self.assertEqual(po.tpt_po_invoice_id.tpt_purchase_order_id, po)
