"""Listes de prix TPT : public, comptant, revendeur, interne.

- « Prix public » = le prix de vente de la fiche produit (les listes « Default » d'Odoo, renommées).
- « Prix comptant », « Prix revendeur » : % de remise sur le prix public ; « Prix interne » : prix
  d'achat + marge, pour les ventes entre TPT et TPT Négoce. Les % se changent dans
  Ventes > Produits > Listes de prix.
- Un prix tapé à la main sur la fiche produit (tableau des variantes) devient une règle « prix
  fixe » sur la variante, qui passe avant la règle en % (Odoo applique d'abord la règle la plus
  précise).
"""
from odoo import api, models

TPT_PRICELISTS = [
    ("comptant", "tpt_ui.pricelist_comptant", "Comptant"),
    ("revendeur", "tpt_ui.pricelist_revendeur", "Revendeur"),
    ("interne", "tpt_ui.pricelist_interne", "Interne"),
]


class ProductPricelist(models.Model):
    _inherit = "product.pricelist"

    @api.model
    def _tpt_pricelists(self):
        """[(clé, liste, libellé)] des listes TPT existantes (archivées ou supprimées : ignorées)."""
        out = []
        for key, xmlid, label in TPT_PRICELISTS:
            pricelist = self.env.ref(xmlid, raise_if_not_found=False)
            if pricelist and pricelist.active:
                out.append((key, pricelist.sudo(), label))
        return out

    @api.model
    def _tpt_setup_pricelists(self):
        Pricelist = self.sudo().with_context(active_test=False)
        # « Default » d'Odoo = prix de la fiche : renommée « Prix public » (aucune donnée supprimée).
        for pricelist in Pricelist.search([]):
            if pricelist.with_context(lang="en_US").name == "Default":
                pricelist.with_context(lang="fr_FR").name = "Prix public"
                pricelist.with_context(lang="en_US").name = "Prix public"
        # Ventes entre les deux sociétés : le client « société sœur » reçoit le prix interne.
        interne = self.env.ref("tpt_ui.pricelist_interne", raise_if_not_found=False)
        if interne:
            companies = self.env["res.company"].sudo().search([])
            for company in companies:
                for other in companies - company:
                    partner = other.partner_id.with_company(company)
                    current = partner.property_product_pricelist
                    if not current or current.with_context(lang="en_US").name in ("Default", "Prix public"):
                        partner.property_product_pricelist = interne
        return True


class ProductProduct(models.Model):
    _inherit = "product.product"

    def _tpt_pricelist_cells(self):
        """{clé: {"price": prix HT selon la liste, "manual": prix fixé à la main ?}} pour la fiche."""
        self.ensure_one()
        cells = {}
        for key, pricelist, _label in self.env["product.pricelist"]._tpt_pricelists():
            item = self._tpt_manual_item(pricelist)
            cells[key] = {
                "price": pricelist._get_product_price(self, 1.0),
                "manual": bool(item),
            }
        return cells

    def _tpt_manual_item(self, pricelist):
        return self.env["product.pricelist.item"].sudo().search([
            ("pricelist_id", "=", pricelist.id), ("applied_on", "=", "0_product_variant"),
            ("product_id", "=", self.id), ("compute_price", "=", "fixed"),
            ("min_quantity", "<=", 1), ("date_start", "=", False), ("date_end", "=", False),
        ], limit=1)

    def _tpt_set_manual_price(self, key, price):
        """Prix fixé à la main pour une liste (None = revenir à la règle en %)."""
        self.ensure_one()
        lists = {k: p for k, p, _l in self.env["product.pricelist"]._tpt_pricelists()}
        pricelist = lists.get(key)
        if not pricelist:
            return
        item = self._tpt_manual_item(pricelist)
        if price is None:
            item.unlink()  # la règle « prix fixe » seulement ; le produit et la liste restent
        elif item:
            item.fixed_price = price
        else:
            self.env["product.pricelist.item"].sudo().create({
                "pricelist_id": pricelist.id, "applied_on": "0_product_variant",
                "product_tmpl_id": self.product_tmpl_id.id, "product_id": self.id,
                "compute_price": "fixed", "fixed_price": price,
            })


class DecimalPrecision(models.Model):
    _inherit = "decimal.precision"

    @api.model
    def _tpt_price_millimes(self):
        """Prix unitaires au millime (3 décimales, comme le dinar) : un prix tapé TTC (caisse,
        commande) retombe sur le bon montant. Odoo livre 2 décimales, ce qui laissait des écarts de
        quelques millimes (15 TTC → 14,994). On ne fait qu'augmenter : aucune valeur n'est arrondie."""
        price = self.env.ref("product.decimal_price", raise_if_not_found=False)
        if price and price.digits < 3:
            price.digits = 3
