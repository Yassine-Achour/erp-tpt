"""Bon de livraison valorisé.

Les prix imprimés sur le BL sont TOUJOURS ceux de la vente (ligne de commande, sinon prix du
produit) : ils ne se saisissent pas sur le BL. Le gérant choisit seulement d'imprimer le BL avec
ou sans prix ; sans prix, il peut indiquer la valeur qu'il déclare au transporteur, imprimée
sous ce libellé.
"""
from odoo import api, fields, models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    tpt_print_prices = fields.Boolean(
        "Prix sur le BL", default=True,
        help="Coché : le BL imprime les prix de la commande et les totaux. Décoché : BL sans prix.")
    tpt_declared_value = fields.Monetary(
        "Valeur déclarée au transporteur", currency_field="tpt_currency_id",
        help="Imprimée sur le BL sans prix, sous ce libellé. N'a aucun effet sur la facture.")
    tpt_currency_id = fields.Many2one(related="company_id.currency_id", string="Devise")

    def _tpt_move_qty(self, move):
        if self.state == "done" or move.quantity:
            return move.quantity
        return move.product_uom_qty

    def _tpt_valued_lines(self):
        """Lignes du BL avec le prix de la vente, et les totaux HT / TVA / TTC."""
        self.ensure_one()
        currency = self.company_id.currency_id
        lines, untaxed, total = [], 0.0, 0.0
        for move in self.move_ids.filtered(lambda m: m.state != "cancel"):
            qty = self._tpt_move_qty(move)
            sol = move.sale_line_id
            if sol:
                price, discount, taxes = sol.price_unit, sol.discount, sol.tax_ids
                cur = sol.currency_id or currency
            else:
                price, discount, cur = move.product_id.lst_price, 0.0, currency
                taxes = move.product_id.taxes_id.filtered(lambda t: t.company_id == self.company_id)
            unit = price * (1 - discount / 100.0)
            res = taxes.compute_all(unit, cur, qty, product=move.product_id, partner=self.partner_id)
            untaxed += res["total_excluded"]
            total += res["total_included"]
            lines.append({
                "move": move,
                "qty": qty,
                "price": price,
                "discount": discount,
                "subtotal": res["total_excluded"],
                "currency": cur,
            })
        return {"lines": lines, "untaxed": untaxed, "tax": total - untaxed, "total": total,
                "currency": currency}

    def do_print_picking(self):
        """Bouton « Imprimer » d'une livraison : le bon de livraison (au lieu du bon de préparation)."""
        if self and all(p.picking_type_code == "outgoing" for p in self):
            self.write({"printed": True})
            return self.env.ref("stock.action_report_delivery").report_action(self)
        return super().do_print_picking()
