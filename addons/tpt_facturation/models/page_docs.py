"""Pages organisées comme la commande (maquette docs/maquettes/ventes.html) : étapes en haut, une
rangée de cartes (tiers | documents liés), les lignes en dessous.

Ici : les informations des cartes de la facture, de la commande fournisseur et du BL, et leurs
boutons. Aucune règle comptable : on ne fait qu'afficher et ouvrir les documents d'Odoo.
"""
from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_is_zero


class AccountMove(models.Model):
    _inherit = "account.move"

    tpt_sale_order_id = fields.Many2one("sale.order", string="Commande client", compute="_compute_tpt_origin")
    tpt_purchase_order_id = fields.Many2one(
        "purchase.order", string="Commande fournisseur", compute="_compute_tpt_origin")
    tpt_origin_picking_id = fields.Many2one("stock.picking", string="BL / réception", compute="_compute_tpt_origin")
    # Facture commune à plusieurs commandes (« Une facture pour ces commandes »)
    tpt_sale_order_ids = fields.Many2many("sale.order", string="Commandes", compute="_compute_tpt_origin")
    tpt_sale_picking_ids = fields.Many2many("stock.picking", string="BL", compute="_compute_tpt_origin")
    tpt_sale_order_count = fields.Integer(compute="_compute_tpt_origin")

    @api.depends("invoice_line_ids.sale_line_ids", "invoice_line_ids.purchase_line_id")
    def _compute_tpt_origin(self):
        for move in self:
            sales = move.invoice_line_ids.sale_line_ids.order_id.sorted(lambda o: (o.date_order, o.id))
            sale = sales[:1]
            move.tpt_sale_order_ids = sales
            move.tpt_sale_order_count = len(sales)
            move.tpt_sale_picking_ids = sales.picking_ids.filtered(
                lambda p: p.picking_type_code == "outgoing" and p.state != "cancel").sorted("id")
            purchase = move.invoice_line_ids.purchase_line_id.order_id[:1]
            move.tpt_sale_order_id = sale
            move.tpt_purchase_order_id = purchase
            if sale:
                move.tpt_origin_picking_id = sale.tpt_picking_id
            elif purchase:
                move.tpt_origin_picking_id = purchase.tpt_po_picking_id
            else:
                move.tpt_origin_picking_id = False

    def tpt_action_print_invoice(self):
        """« Voir / imprimer » : aperçu PDF avec « Imprimer », sans quitter la facture."""
        self.ensure_one()
        return self.env.ref("account.account_invoices").report_action(self)

    def tpt_action_open_origin(self):
        self.ensure_one()
        if self.tpt_sale_order_count > 1:
            return {"type": "ir.actions.act_window", "name": _("Commandes de la facture %s", self.name or ""),
                    "res_model": "sale.order", "view_mode": "list,form", "views": [(False, "list"), (False, "form")],
                    "domain": [("id", "in", self.tpt_sale_order_ids.ids)], "target": "current"}
        order = self.tpt_sale_order_id or self.tpt_purchase_order_id
        if not order:
            raise UserError(_("Cette facture n'est liée à aucune commande."))
        return {"type": "ir.actions.act_window", "res_model": order._name, "res_id": order.id,
                "view_mode": "form", "views": [(False, "form")], "target": "current"}

    def tpt_action_open_origin_picking(self):
        self.ensure_one()
        if not self.tpt_origin_picking_id:
            raise UserError(_("Pas de BL lié à cette facture."))
        return self.tpt_origin_picking_id.get_formview_action()


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    tpt_po_picking_id = fields.Many2one("stock.picking", string="Réception", compute="_compute_tpt_po_docs")
    tpt_po_picking_state = fields.Selection(
        lambda self: self.env["stock.picking"]._fields["state"].selection, string="État de la réception",
        compute="_compute_tpt_po_docs")
    tpt_po_invoice_id = fields.Many2one("account.move", string="Facture fournisseur", compute="_compute_tpt_po_docs")
    tpt_po_invoice_state = fields.Selection(
        lambda self: self.env["account.move"]._fields["state"].selection, string="État de la facture",
        compute="_compute_tpt_po_docs")
    tpt_po_invoice_amount = fields.Monetary("Montant facturé", compute="_compute_tpt_po_docs")
    tpt_po_received = fields.Boolean("Reçue", compute="_compute_tpt_po_docs")
    tpt_po_invoiced = fields.Boolean("Facturée", compute="_compute_tpt_po_docs")

    @api.depends("picking_ids.state", "invoice_ids.state", "invoice_ids.amount_total",
                 "order_line.qty_received", "order_line.product_qty", "invoice_status")
    def _compute_tpt_po_docs(self):
        for order in self:
            receipts = order.picking_ids.filtered(
                lambda p: p.picking_type_code == "incoming" and p.state != "cancel")
            order.tpt_po_picking_id = receipts.sorted("id")[-1:] if receipts else False
            order.tpt_po_picking_state = order.tpt_po_picking_id.state or False
            bills = order.invoice_ids.filtered(lambda m: m.move_type == "in_invoice" and m.state != "cancel")
            order.tpt_po_invoice_id = bills.sorted("id")[-1:] if bills else False
            order.tpt_po_invoice_state = order.tpt_po_invoice_id.state or False
            order.tpt_po_invoice_amount = order.tpt_po_invoice_id.amount_total
            goods = order.order_line.filtered(lambda l: not l.display_type and l.product_id.type == "consu")
            order.tpt_po_received = order.state == "purchase" and all(
                float_is_zero(l.product_qty - l.qty_received,
                              precision_rounding=l.product_uom_id.rounding or 0.01) for l in goods)
            order.tpt_po_invoiced = order.state == "purchase" and order.invoice_status == "invoiced"

    def tpt_action_open_receipt(self):
        self.ensure_one()
        if not self.tpt_po_picking_id:
            raise UserError(_("Pas de réception : confirmez la commande."))
        return self.tpt_po_picking_id.get_formview_action()

    def tpt_action_validate_receipt(self):
        """« Valider la réception » : toute la marchandise commandée entre en stock."""
        self.ensure_one()
        picking = self.tpt_po_picking_id
        if not picking or picking.state in ("done", "cancel"):
            raise UserError(_("Rien à réceptionner."))
        for move in picking.move_ids.filtered(lambda m: m.state not in ("done", "cancel")):
            move.quantity = move.product_uom_qty
            move.picked = True
        res = picking.with_context(skip_backorder=True, picking_ids_not_to_backorder=picking.ids).button_validate()
        return res if isinstance(res, dict) else True

    def tpt_action_open_bill(self):
        self.ensure_one()
        if not self.tpt_po_invoice_id:
            raise UserError(_("Pas encore de facture fournisseur."))
        return self.tpt_po_invoice_id.get_formview_action()


class StockPicking(models.Model):
    _inherit = "stock.picking"

    tpt_invoice_id = fields.Many2one("account.move", string="Facture", compute="_compute_tpt_invoice")

    @api.depends("sale_id.invoice_ids.state", "purchase_id.invoice_ids.state")
    def _compute_tpt_invoice(self):
        for picking in self:
            if picking.sale_id:
                picking.tpt_invoice_id = picking.sale_id.tpt_invoice_id
            elif picking.purchase_id:
                picking.tpt_invoice_id = picking.purchase_id.tpt_po_invoice_id
            else:
                picking.tpt_invoice_id = False

    def tpt_action_open_order(self):
        self.ensure_one()
        order = self.sale_id or self.purchase_id
        if not order:
            raise UserError(_("Ce BL n'est lié à aucune commande."))
        return order.get_formview_action()

    def tpt_action_view_invoice_pdf(self):
        self.ensure_one()
        if not self.tpt_invoice_id:
            raise UserError(_("Pas encore de facture pour ce BL."))
        if self.tpt_invoice_id.move_type in ("in_invoice", "in_refund"):
            return self.tpt_invoice_id.get_formview_action()
        return self.env.ref("account.account_invoices").report_action(self.tpt_invoice_id)
