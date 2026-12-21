"""« Supprimer » des produits depuis la liste Produits.

Un produit jamais utilisé est supprimé. Un produit déjà présent dans une commande, une facture, un
ticket ou un mouvement de stock ne peut pas l'être (l'historique en dépend) : il est archivé, ce
qu'Odoo fait déjà avec `_unlink_or_archive`. Une fiche qui n'a plus aucune variante active est
archivée aussi : sinon elle reste proposée dans la recherche des devis et de la caisse.
"""
from odoo import _, api, fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    def _tpt_archive_if_empty(self):
        empty = self.filtered(
            lambda t: t.active and not t.product_variant_ids and not t.has_dynamic_attributes())
        empty.write({"active": False})
        return empty

    @api.model
    def _tpt_archive_empty_templates(self):
        """Mise à jour : fiches actives sans variante active (restes d'anciennes variantes)."""
        return self.search([])._tpt_archive_if_empty()


class TptProductDelete(models.TransientModel):
    _name = "tpt.product.delete"
    _description = "Supprimer des produits"

    product_ids = fields.Many2many("product.product", string="Produits")
    count = fields.Integer(compute="_compute_count")

    @api.depends("product_ids")
    def _compute_count(self):
        for wizard in self:
            wizard.count = len(wizard.product_ids)

    def action_delete(self):
        self.ensure_one()
        products = self.product_ids.exists()
        templates = products.product_tmpl_id
        products._unlink_or_archive()
        kept = products.exists()
        templates.exists()._tpt_archive_if_empty()
        deleted = len(products) - len(kept)
        parts = []
        if deleted:
            parts.append(_("%s produit(s) supprimé(s).", deleted))
        if kept:
            parts.append(_("%(n)s archivé(s) car déjà utilisé(s) dans des commandes, factures ou le stock : %(names)s.",
                           n=len(kept), names=", ".join(kept.mapped("display_name"))))
        return {
            "type": "ir.actions.client", "tag": "display_notification",
            "params": {
                "title": _("Produits"), "message": " ".join(parts), "type": "success", "sticky": bool(kept),
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }


class ProductProduct(models.Model):
    _inherit = "product.product"

    def tpt_action_delete(self):
        return {
            "type": "ir.actions.act_window", "name": _("Supprimer des produits"),
            "res_model": "tpt.product.delete", "view_mode": "form", "target": "new",
            "context": {"default_product_ids": [fields.Command.set(self.ids)]},
        }
