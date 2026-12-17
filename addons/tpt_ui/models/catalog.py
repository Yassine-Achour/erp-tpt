"""Une seule sorte de catégorie : la catégorie d'article (product.category).

La caisse a ses propres catégories (pos.category). Ici, chaque catégorie d'article a sa jumelle
de caisse, créée, renommée et supprimée avec elle ; et la catégorie de caisse d'un produit suit
sa catégorie d'article. On gère donc tout depuis une seule page : Stock > Catégories d'articles.
"""
import logging

from odoo import api, fields, models

_logger = logging.getLogger(__name__)

SAMPLE_MODULES = ("product", "point_of_sale")

FRENCH_BASE_NAMES = {
    "product.product_category_goods": "Divers",
    "product.product_category_services": "Services",
    "product.product_category_expenses": "Frais",
    "product.product_category_all": "Tous",
    "point_of_sale.product_category_food": "Alimentation",
}


class ProductCategory(models.Model):
    _inherit = "product.category"

    pos_category_id = fields.Many2one(
        "pos.category", string="Catégorie de caisse liée", ondelete="set null", copy=False, readonly=True,
        help="Créée et tenue à jour automatiquement : c'est l'onglet de cette catégorie dans la caisse.",
    )

    def _tpt_pos_values(self):
        self.ensure_one()
        return {"name": self.name, "parent_id": self.parent_id.pos_category_id.id or False}

    def _tpt_sync_pos_category(self):
        for categ in self.sorted(lambda c: c.parent_path or ""):
            if categ.pos_category_id:
                vals = {k: v for k, v in categ._tpt_pos_values().items() if categ.pos_category_id[k] != v
                        and not (k == "parent_id" and categ.pos_category_id.parent_id.id == v)}
                if vals:
                    categ.pos_category_id.sudo().write(vals)
            else:
                pos_categ = self.env["pos.category"].sudo().create(categ._tpt_pos_values())
                categ.sudo().pos_category_id = pos_categ
                # Caisse encore « limitée » à certaines catégories : la nouvelle y est ajoutée.
                for config in self.env["pos.config"].sudo().search([("limit_categories", "=", True)]):
                    config.iface_available_categ_ids = [(4, pos_categ.id)]

    @api.model_create_multi
    def create(self, vals_list):
        categs = super().create(vals_list)
        if not self.env.context.get("tpt_no_pos_sync"):
            categs._tpt_sync_pos_category()
        return categs

    def write(self, vals):
        res = super().write(vals)
        if {"name", "parent_id"} & set(vals):
            self._tpt_sync_pos_category()
        return res

    def unlink(self):
        pos_categs = self.pos_category_id
        res = super().unlink()
        for pos_categ in pos_categs.exists():
            try:
                with self.env.cr.savepoint():
                    pos_categ.sudo().unlink()
            except Exception as exc:  # noqa: BLE001 - une caisse ouverte bloque la suppression
                _logger.info("Catégorie de caisse %s gardée : %s", pos_categ.name, exc)
        return res

    @api.model
    def _tpt_merge_categories(self):
        """Fusion à l'installation / mise à jour : une catégorie d'article par catégorie de caisse existante.

        1. Chaque catégorie de caisse créée à la main (pas d'exemple) devient une catégorie d'article
           du même nom (réutilisée si elle existe), et lui est liée.
        2. Chaque catégorie d'article reçoit sa catégorie de caisse.
        3. Les produits sans vraie catégorie prennent celle de leur catégorie de caisse ;
           puis la catégorie de caisse de chaque produit suit sa catégorie d'article.
        """
        Categ = self.sudo()
        PosCateg = self.env["pos.category"].sudo()
        sample_pos = self.env["ir.model.data"].sudo().search(
            [("model", "=", "pos.category"), ("module", "in", SAMPLE_MODULES)]).mapped("res_id")
        linked = Categ.search([("pos_category_id", "!=", False)]).pos_category_id
        # Parents d'abord (pos.category n'a pas de parent_path).
        to_merge = PosCateg.search([("id", "not in", linked.ids + sample_pos)])
        for pos_categ in to_merge.sorted(lambda c: len(c._get_hierarchy())):
            categ = Categ.search([("name", "=ilike", pos_categ.name), ("pos_category_id", "=", False)], limit=1)
            if not categ:
                parent = Categ.search([("pos_category_id", "=", pos_categ.parent_id.id)], limit=1) \
                    if pos_categ.parent_id else Categ
                categ = Categ.with_context(tpt_no_pos_sync=True).create(
                    {"name": pos_categ.name, "parent_id": parent.id or False})
            categ.pos_category_id = pos_categ

        # Catégories de base d'Odoo : noms en français (elles deviennent aussi des onglets de caisse).
        for xmlid, name in FRENCH_BASE_NAMES.items():
            base = self.env.ref(xmlid, raise_if_not_found=False)
            if base and base.name != name:
                base.sudo().name = name
        Categ.search([("pos_category_id", "=", False)])._tpt_sync_pos_category()

        generic = Categ
        for xmlid in ("product.product_category_all", "product.product_category_goods",
                      "product.product_category_services"):
            generic |= self.env.ref(xmlid, raise_if_not_found=False) or Categ
        products = self.env["product.template"].sudo().with_context(active_test=False).search([])
        for product in products:
            if (not product.categ_id or product.categ_id in generic) and product.pos_categ_ids:
                categ = Categ.search([("pos_category_id", "in", product.pos_categ_ids.ids)], limit=1)
                if categ:
                    product.categ_id = categ
        products._compute_tpt_pos_categ_ids()
        return True


class ProductTemplate(models.Model):
    _inherit = "product.template"

    # La catégorie de caisse suit la catégorie d'article (calcul stocké : ne dépend pas de create/write,
    # que le module d'audit enveloppe).
    pos_categ_ids = fields.Many2many(compute="_compute_tpt_pos_categ_ids", store=True, readonly=False)

    @api.depends("categ_id", "categ_id.pos_category_id")
    def _compute_tpt_pos_categ_ids(self):
        for product in self:
            pos_categ = product.categ_id.pos_category_id
            if pos_categ:
                product.pos_categ_ids = pos_categ
            else:
                product.pos_categ_ids = product.pos_categ_ids  # rien à suivre : on garde le choix fait
