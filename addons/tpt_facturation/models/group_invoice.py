"""Une seule facture pour plusieurs commandes d'un même client (demande du gérant, 21/12/2026).

Cas d'usage : un client (souvent exonéré) reçoit plusieurs commandes livrées avec leur BL, sans
facture ; après un ou deux mois, une facture unique reprend toutes ces commandes. Les commandes et
leurs BL restent tels quels (rien n'est fusionné ni supprimé) : chacune pointe vers la facture
commune, et la facture porte un titre par commande (« Commande S00012 du 03/12/2026 · BL … »).
Le regroupement lui-même est celui d'Odoo (`_create_invoices` sans `grouped`).
"""
from odoo import Command, _, api, fields, models
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _get_invoice_grouping_keys(self):
        keys = super()._get_invoice_grouping_keys()
        if self.env.context.get("tpt_group_invoice"):
            # Une adresse de livraison différente ne doit pas couper la facture en deux.
            keys = [k for k in keys if k != "partner_shipping_id"]
        return keys

    def _prepare_invoice(self):
        vals = super()._prepare_invoice()
        if self.env.context.get("tpt_group_invoice"):
            vals["invoice_line_ids"] = [Command.create({
                "display_type": "line_section", "name": self._tpt_group_section_title(), "sequence": 0,
            })] + list(vals.get("invoice_line_ids") or [])
        return vals

    def _tpt_group_section_title(self):
        self.ensure_one()
        date = fields.Date.context_today(self, self.date_order)
        title = _("Commande %(order)s du %(date)s", order=self.name, date=date.strftime("%d/%m/%Y"))
        bls = self.picking_ids.filtered(lambda p: p.picking_type_code == "outgoing" and p.state == "done")
        if bls:
            title += " · " + _("BL %s", ", ".join(bls.sorted("id").mapped("name")))
        return title

    def tpt_action_group_invoice(self):
        """Liste des commandes › sélection › « Une facture pour ces commandes »."""
        self.env["tpt.group.invoice"]._tpt_check_orders(self)
        return {
            "type": "ir.actions.act_window", "name": _("Une facture pour ces commandes"),
            "res_model": "tpt.group.invoice", "view_mode": "form", "target": "new",
            "context": {"default_order_ids": [Command.set(self.ids)]},
        }


class TptGroupInvoice(models.TransientModel):
    _name = "tpt.group.invoice"
    _description = "Une facture pour plusieurs commandes"

    order_ids = fields.Many2many("sale.order", string="Commandes")
    partner_id = fields.Many2one("res.partner", string="Client", compute="_compute_summary")
    currency_id = fields.Many2one("res.currency", compute="_compute_summary")
    amount_total = fields.Monetary("Total TTC", compute="_compute_summary")
    count = fields.Integer(compute="_compute_summary")

    @api.depends("order_ids")
    def _compute_summary(self):
        for wizard in self:
            orders = wizard.order_ids
            wizard.partner_id = orders.partner_id[:1]
            wizard.currency_id = orders.currency_id[:1] or self.env.company.currency_id
            wizard.amount_total = sum(orders.mapped("amount_total"))
            wizard.count = len(orders)

    @api.model
    def _tpt_check_orders(self, orders):
        if len(orders) < 2:
            raise UserError(_("Cochez au moins deux commandes du même client."))
        problems = []
        not_confirmed = orders.filtered(lambda o: o.state != "sale")
        if not_confirmed:
            problems.append(_("Pas encore confirmées (devis ou annulées) : %s.",
                              ", ".join(not_confirmed.mapped("name"))))
        done = (orders - not_confirmed).filtered(lambda o: o.invoice_status != "to invoice")
        if done:
            problems.append(_("Déjà facturées (ou facture brouillon en cours) : %s.",
                              ", ".join(done.mapped("name"))))
        if len(orders.partner_id) > 1:
            problems.append(_("Clients différents : %s. Une facture = un seul client.",
                              ", ".join(orders.partner_id.mapped("display_name"))))
        if len(orders.company_id) > 1:
            problems.append(_("Sociétés différentes : %s.", ", ".join(orders.company_id.mapped("name"))))
        if len(orders.currency_id) > 1:
            problems.append(_("Devises différentes."))
        if len(orders.fiscal_position_id) > 1 or (orders.fiscal_position_id and orders.filtered(
                lambda o: not o.fiscal_position_id)):
            problems.append(_(
                "Régimes fiscaux différents (ex. exonéré et non exonéré) : %s. Elles ne peuvent pas aller "
                "sur la même facture.", ", ".join(
                    f"{o.name} : {o.fiscal_position_id.name or _('normal')}" for o in orders)))
        if problems:
            raise UserError(_("Impossible de faire une seule facture :\n\n%s", "\n".join(f"• {p}" for p in problems)))

    def _tpt_create(self):
        self.ensure_one()
        orders = self.order_ids.sorted(lambda o: (o.date_order, o.id))
        self._tpt_check_orders(orders)
        invoices = orders.with_context(tpt_group_invoice=True)._create_invoices(final=True)
        if len(invoices) != 1:
            raise UserError(_("Ces commandes ne peuvent pas aller sur une seule facture."))
        for order in orders:
            order.message_post(body=_("Facturée avec %(others)s sur la facture %(invoice)s.",
                                      others=", ".join((orders - order).mapped("name")),
                                      invoice=invoices.display_name))
        return orders, invoices

    def action_create(self):
        orders, invoice = self._tpt_create()
        return orders[:1].action_view_invoice(invoice)

    def action_create_post(self):
        orders, invoice = self._tpt_create()
        invoice.action_post()
        return orders[:1].action_view_invoice(invoice)
