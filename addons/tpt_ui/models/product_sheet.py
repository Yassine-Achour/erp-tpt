"""Fiche produit sur une seule page.

Tout ce que le gérant fait sur un produit se fait depuis la fiche, enregistrée d'un seul clic :
- le tableau des variantes (`tpt_variant_grid`, JSON) : colonnes = attributs (Couleur, Contenance…),
  une ligne par variante avec référence, prix, stock et stock minimum. À l'enregistrement, les
  attributs, valeurs et combinaisons Odoo sont créés ou retirés en conséquence, et le stock saisi
  devient un ajustement d'inventaire (visible dans l'historique) ;
- les caractéristiques techniques (`tpt.product.spec`) ;
- la publication sur les sites (repères pour le futur connecteur).

Prix par variante : `tpt_fixed_price` remplace « prix du produit + suppléments d'attributs ».
Il passe par `price_extra`, que lisent les devis, les factures, les listes de prix et la caisse.
"""
import unicodedata

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare, float_is_zero


class TptProductSpec(models.Model):
    _name = "tpt.product.spec"
    _description = "Caractéristique technique d'un produit"
    _order = "sequence, id"

    product_tmpl_id = fields.Many2one("product.template", required=True, ondelete="cascade", index=True)
    sequence = fields.Integer(default=10)
    name = fields.Char("Caractéristique", required=True)
    value = fields.Char("Valeur")


class ProductProduct(models.Model):
    _inherit = "product.product"

    tpt_fixed_price = fields.Float(
        "Prix propre à la variante", digits="Product Price",
        help="Vide (0) : prix du produit. Sinon, prix de vente de cette variante partout (devis, factures, caisse).",
    )
    tpt_min_qty = fields.Float("Stock minimum", digits="Product Unit", help="En dessous : alerte « Stock faible ».")
    tpt_price = fields.Float(
        "Prix de vente", digits="Product Price", compute="_compute_tpt_price", inverse="_inverse_tpt_price")
    tpt_qty = fields.Float(
        "Stock actuel", digits="Product Unit", compute="_compute_tpt_qty", inverse="_inverse_tpt_qty",
        help="Stock de l'entrepôt de la société sélectionnée. Le modifier crée un ajustement d'inventaire.")
    tpt_stock_state = fields.Selection(
        [("ok", "En stock"), ("low", "Stock faible"), ("out", "Rupture"), ("none", "Non suivi")],
        string="État du stock", compute="_compute_tpt_qty", search="_search_tpt_stock_state")

    # --- Prix ---------------------------------------------------------------------------------
    @api.depends("tpt_fixed_price", "product_tmpl_id.list_price")
    def _compute_product_price_extra(self):
        super()._compute_product_price_extra()
        for product in self:
            if not float_is_zero(product.tpt_fixed_price, precision_digits=6):
                product.price_extra = product.tpt_fixed_price - product.list_price

    @api.depends("lst_price")
    def _compute_tpt_price(self):
        for product in self:
            product.tpt_price = product.lst_price

    def _inverse_tpt_price(self):
        for product in self:
            product.tpt_fixed_price = (
                0.0 if float_compare(product.tpt_price, product.list_price, precision_digits=6) == 0
                else product.tpt_price
            )

    # --- Référence automatique ------------------------------------------------------------------
    @staticmethod
    def _tpt_code_part(text, words=2):
        """« Encre DTF » → « ENC-DTF » : 3 premières lettres des premiers mots, sans accents."""
        plain = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
        parts = [p for p in ("".join(c for c in w if c.isalnum())[:3].upper() for w in plain.split()) if p]
        return "-".join(parts[:words])

    def _tpt_new_code(self):
        self.ensure_one()
        base = "-".join(p for p in [
            self._tpt_code_part(self.product_tmpl_id.name, words=2),
            *[self._tpt_code_part(v.name, words=1) for v in self.product_template_attribute_value_ids
              .filtered(lambda v: v.attribute_id.create_variant != "no_variant")],
        ] if p) or "PRD"
        Product = self.with_context(active_test=False).sudo()
        code, n = base, 1
        while Product.search_count([("default_code", "=", code), ("id", "!=", self.id)], limit=1):
            n += 1
            code = f"{base}-{n}"
        return code

    def _tpt_assign_code(self):
        """Produit enregistré sans référence : on en crée une (« ENC-DTF-BLA »). Une référence saisie
        n'est jamais remplacée."""
        for product in self.filtered(lambda p: not p.default_code and p.product_tmpl_id.name):
            product.default_code = product._tpt_new_code()

    @api.model_create_multi
    def create(self, vals_list):
        products = super().create(vals_list)
        products._tpt_assign_code()
        return products

    def write(self, vals):
        res = super().write(vals)
        if "default_code" in vals and not vals["default_code"]:
            self._tpt_assign_code()
        return res

    @api.model
    def _tpt_fill_missing_codes(self):
        self.search([("default_code", "in", [False, ""])])._tpt_assign_code()

    # --- Stock --------------------------------------------------------------------------------
    @api.model
    def _tpt_warehouse(self):
        wh = self.env["stock.warehouse"].search([("company_id", "=", self.env.company.id)], limit=1)
        if not wh:
            raise UserError(_("La société %s n'a pas d'entrepôt.", self.env.company.name))
        return wh

    @api.depends_context("company", "allowed_company_ids")
    def _compute_tpt_qty(self):
        wh = self.env["stock.warehouse"].search([("company_id", "=", self.env.company.id)], limit=1)
        products = self.with_context(warehouse_id=wh.id) if wh else self
        for product, ctx_product in zip(self, products):
            qty = ctx_product.qty_available if wh else 0.0
            product.tpt_qty = qty
            if not product.is_storable:
                product.tpt_stock_state = "none"
            elif qty <= 0:
                product.tpt_stock_state = "out"
            elif product.tpt_min_qty and qty <= product.tpt_min_qty:
                product.tpt_stock_state = "low"
            else:
                product.tpt_stock_state = "ok"

    def _search_tpt_stock_state(self, operator, value):
        if operator not in ("in", "=", "not in", "!="):
            raise UserError(_("Recherche non prise en charge."))
        wanted = {value} if isinstance(value, str) else set(value)
        candidates = self.search([("is_storable", "=", True)])
        ids = [p.id for p in candidates if p.tpt_stock_state in wanted]
        return [("id", "in" if operator in ("in", "=") else "not in", ids)]

    def _inverse_tpt_qty(self):
        for product in self:
            product._tpt_set_stock(product.tpt_qty)

    def _tpt_set_stock(self, qty):
        """Met le stock de l'entrepôt de la société à `qty` par un ajustement d'inventaire."""
        self.ensure_one()
        if not self.env.user.has_group("stock.group_stock_user"):
            raise UserError(_("Vous n'avez pas le droit de modifier le stock."))
        wh = self._tpt_warehouse()
        current = self.with_context(warehouse_id=wh.id).qty_available
        if float_compare(qty, current, precision_rounding=self.uom_id.rounding) == 0:
            return
        if self.type != "consu":
            raise UserError(_("« %s » n'est pas un bien stockable : pas de stock à saisir.", self.display_name))
        if not self.is_storable:
            self.product_tmpl_id.is_storable = True
        Quant = self.env["stock.quant"].sudo().with_context(inventory_mode=True)
        loc = wh.lot_stock_id
        quant = Quant.search([("product_id", "=", self.id), ("location_id", "=", loc.id),
                              ("lot_id", "=", False), ("package_id", "=", False)], limit=1)
        target = (quant.quantity if quant else 0.0) + (qty - current)
        if quant:
            quant.inventory_quantity = target
        else:
            quant = Quant.create({"product_id": self.id, "location_id": loc.id, "inventory_quantity": target})
        quant.action_apply_inventory()
        self.env["product.product"].invalidate_model(["qty_available", "tpt_qty", "tpt_stock_state"])

    def tpt_open_sheet(self):
        self.ensure_one()
        return self.product_tmpl_id.tpt_open_sheet()

    def tpt_new_product(self):
        """Bouton « Nouveau produit » de la liste (appelé avec une sélection vide)."""
        return self.env["product.template"].tpt_new_product()

    def tpt_stock_history(self, limit=30):
        """Entrées et sorties terminées de la variante, les plus récentes d'abord."""
        self.ensure_one()
        lines = self.env["stock.move.line"].search(
            [("product_id", "=", self.id), ("state", "=", "done")], order="date desc, id desc", limit=limit)
        result = []
        for ml in lines:
            src, dst = ml.location_id.usage, ml.location_dest_id.usage
            sign = 1 if dst == "internal" and src != "internal" else -1 if src == "internal" and dst != "internal" else 0
            if ml.picking_id:
                label = ml.picking_id.picking_type_id.name or ""
                if ml.picking_id.partner_id:
                    label = f"{label} — {ml.picking_id.partner_id.display_name}"
            elif ml.move_id.is_inventory:
                label = _("Correction de stock")
            elif ml.move_id.origin:
                label = ml.move_id.origin
            else:
                label = ml.reference or ""
            result.append({
                "date": fields.Datetime.context_timestamp(self, ml.date).strftime("%d/%m/%Y"),
                "label": label,
                "document": ml.picking_id.name or ml.reference or "",
                "qty": sign * ml.quantity,
                "user": ml.create_uid.name or "",
            })
        return result


class ProductTemplate(models.Model):
    _inherit = "product.template"

    tpt_spec_ids = fields.One2many("tpt.product.spec", "product_tmpl_id", string="Caractéristiques techniques",
                                   copy=True)
    tpt_publish_pixlab = fields.Boolean("Publié sur pixlab.tn")
    tpt_publish_tptnegoce = fields.Boolean("Publié sur tptnegoce.tn")
    tpt_variant_grid = fields.Json("Variantes", compute="_compute_tpt_variant_grid",
                                   inverse="_inverse_tpt_variant_grid")
    tpt_stock_company = fields.Char(compute="_compute_tpt_stock_company")
    tpt_duplicate_ids = fields.Many2many(
        "product.template", string="Produits du même nom", compute="_compute_tpt_duplicate_ids")

    @api.depends("name")
    def _compute_tpt_duplicate_ids(self):
        """Deux fiches « Encre DTF » apparaissent deux fois dans les devis et à la caisse : on le
        signale sur la fiche, avec un bouton pour les voir (et archiver celle en trop)."""
        for tmpl in self:
            name = " ".join((tmpl.name or "").split())
            if not name:
                tmpl.tpt_duplicate_ids = False
                continue
            pattern = name.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            tmpl.tpt_duplicate_ids = self.search([
                ("name", "=ilike", pattern), ("id", "!=", tmpl._origin.id or 0)], limit=10)

    def tpt_open_duplicates(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window", "name": _("Produits « %s »", self.name),
            "res_model": "product.template", "view_mode": "list,form",
            "views": [(False, "list"), (self.env.ref("tpt_ui.view_tpt_product_sheet").id, "form")],
            "domain": [("id", "in", (self.tpt_duplicate_ids | self._origin).ids)],
        }

    @api.model_create_multi
    def create(self, vals_list):
        codes = [vals.get("default_code") for vals in vals_list]
        templates = super().create(vals_list)
        # La référence saisie à la création l'emporte sur la référence automatique de la variante.
        for tmpl, code in zip(templates, codes):
            if code and len(tmpl.product_variant_ids) == 1 and tmpl.product_variant_ids.default_code != code:
                tmpl.product_variant_ids.default_code = code
        return templates

    @api.depends_context("company")
    def _compute_tpt_stock_company(self):
        for tmpl in self:
            tmpl.tpt_stock_company = self.env.company.name

    def tpt_open_sheet(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "product.template",
            "res_id": self.id,
            "view_mode": "form",
            "views": [(self.env.ref("tpt_ui.view_tpt_product_sheet").id, "form")],
            "target": "current",
        }

    @api.model
    def tpt_new_product(self):
        return {
            "type": "ir.actions.act_window",
            "name": _("Nouveau produit"),
            "context": {"default_available_in_pos": True, "default_is_storable": True},
            "res_model": "product.template",
            "view_mode": "form",
            "views": [(self.env.ref("tpt_ui.view_tpt_product_sheet").id, "form")],
            "target": "current",
        }

    # --- Tableau des variantes ----------------------------------------------------------------
    def _tpt_attribute_lines(self):
        """Lignes d'attributs qui créent des variantes, dans l'ordre d'affichage."""
        return self.attribute_line_ids.filtered(lambda l: l.attribute_id.create_variant != "no_variant")

    @api.depends()
    @api.depends_context("company")
    def _compute_tpt_variant_grid(self):
        for tmpl in self:
            lines = tmpl._tpt_attribute_lines() if tmpl.id else self.env["product.template.attribute.line"]
            attributes = lines.attribute_id
            rows = []
            variants = tmpl.product_variant_ids if tmpl.id else self.env["product.product"]
            for variant in variants:
                ptavs = variant.product_template_attribute_value_ids
                values = []
                for attr in attributes:
                    ptav = ptavs.filtered(lambda v, a=attr: v.attribute_id == a)[:1]
                    values.append(ptav.name or "")
                rows.append({
                    "id": variant.id,
                    "values": values,
                    "code": variant.default_code or "",
                    "price": variant.lst_price,
                    "qty": variant.tpt_qty,
                    "min": variant.tpt_min_qty,
                    "state": variant.tpt_stock_state,
                    "pl": variant._tpt_pricelist_cells(),
                })
            tmpl.tpt_variant_grid = {
                "attributes": attributes.mapped("name"),
                "pricelists": [
                    [k, label, "TTC" if pricelist.tpt_tax_included else "HT"]
                    for k, pricelist, label in self.env["product.pricelist"]._tpt_pricelists()
                ],
                "rows": rows,
                "list_price": tmpl.list_price,
                "storable": tmpl.is_storable or tmpl.type == "consu",
            }

    @staticmethod
    def _tpt_clean(text):
        return " ".join(str(text or "").split())

    def _tpt_find_attribute(self, name):
        Attribute = self.env["product.attribute"]
        found = Attribute.search([("name", "=ilike", name)])
        attr = found.filtered(lambda a: a.create_variant == "always")[:1] or found.filtered(
            lambda a: a.create_variant != "no_variant")[:1]
        return attr or Attribute.create({"name": name, "create_variant": "always"})

    def _tpt_find_value(self, attribute, name):
        value = attribute.value_ids.filtered(lambda v: v.name.lower() == name.lower())[:1]
        return value or self.env["product.attribute.value"].create({"attribute_id": attribute.id, "name": name})

    def _inverse_tpt_variant_grid(self):
        for tmpl in self:
            grid = tmpl.tpt_variant_grid
            if not isinstance(grid, dict):
                continue
            tmpl._tpt_apply_variant_grid(grid)
            tmpl._tpt_archive_if_empty()

    def _tpt_apply_variant_grid(self, grid):
        self.ensure_one()
        names = [self._tpt_clean(n) for n in grid.get("attributes") or []]
        rows = grid.get("rows") or []
        # Colonnes : noms obligatoires et uniques
        if any(not n for n in names):
            raise UserError(_("Chaque colonne du tableau des variantes doit avoir un nom (ex. Couleur)."))
        if len({n.lower() for n in names}) != len(names):
            raise UserError(_("Deux colonnes du tableau des variantes ont le même nom."))
        clean_rows = []
        seen = set()
        for row in rows:
            values = [self._tpt_clean(v) for v in (row.get("values") or [])][: len(names)]
            values += [""] * (len(names) - len(values))
            if names and not any(values) and not row.get("id"):
                continue  # ligne ajoutée puis laissée vide
            if names and not all(values):
                raise UserError(_("Remplissez toutes les colonnes de chaque variante (%s).", ", ".join(names)))
            key = tuple(v.lower() for v in values)
            if key in seen:
                raise UserError(_("La variante « %s » apparaît deux fois.", " / ".join(values)))
            seen.add(key)
            clean_rows.append(dict(row, values=values))
        if names and not clean_rows:
            raise UserError(_("Ajoutez au moins une variante, ou retirez les colonnes."))

        # 1. Attributs et valeurs Odoo
        attributes = [self._tpt_find_attribute(n) for n in names]
        values_by_attr = []
        for i, attr in enumerate(attributes):
            vals = self.env["product.attribute.value"]
            for row in clean_rows:
                vals |= self._tpt_find_value(attr, row["values"][i])
            values_by_attr.append(vals)
        commands = []
        wanted_attr_ids = [a.id for a in attributes]
        for line in self._tpt_attribute_lines():
            if line.attribute_id.id not in wanted_attr_ids:
                commands.append((2, line.id))
        for attr, vals in zip(attributes, values_by_attr):
            line = self.attribute_line_ids.filtered(lambda l, a=attr: l.attribute_id == a)[:1]
            if line:
                if line.value_ids != vals:
                    commands.append((1, line.id, {"value_ids": [(6, 0, vals.ids)]}))
            else:
                commands.append((0, 0, {"attribute_id": attr.id, "value_ids": [(6, 0, vals.ids)]}))
        if commands:
            self.write({"attribute_line_ids": commands})

        # 2. Seules les combinaisons du tableau existent
        def ptav_of(attr, name):
            return self.attribute_line_ids.filtered(lambda l: l.attribute_id == attr).product_template_value_ids \
                .filtered(lambda v: v.ptav_active and v.name.lower() == name.lower())[:1]

        wanted = {
            frozenset(ptav_of(attr, row["values"][i]).id for i, attr in enumerate(attributes))
            for row in clean_rows
        }
        if len(attributes) == 2:
            self._tpt_sync_exclusions(attributes, wanted, ptav_of, values_by_attr)
        if attributes and self.has_dynamic_attributes():
            # Attribut réglé « à la demande » (dynamique) : Odoo ne crée aucune variante et efface les
            # anciennes. Le tableau est la référence : on crée nous-mêmes chaque variante saisie.
            for combo in wanted:
                self._tpt_create_variant(self.env["product.template.attribute.value"].browse(list(combo)))
        if attributes:
            for variant in self.with_context(active_test=False).product_variant_ids:
                combo = frozenset(variant.product_template_attribute_value_ids.ids)
                variant.active = combo in wanted

        # 3. Référence, prix, minimum et stock de chaque variante
        variants = self.product_variant_ids
        for row in clean_rows:
            if attributes:
                combo = frozenset(ptav_of(attr, row["values"][i]).id for i, attr in enumerate(attributes))
                variant = variants.filtered(lambda v: frozenset(v.product_template_attribute_value_ids.ids) == combo)[:1]
            else:
                variant = variants[:1]
            if not variant:
                continue
            vals = {}
            code = self._tpt_clean(row.get("code"))
            if code != (variant.default_code or ""):
                vals["default_code"] = code or False
            if "min" in row and float(row.get("min") or 0) != variant.tpt_min_qty:
                vals["tpt_min_qty"] = float(row.get("min") or 0)
            if "price" in row and row.get("price") is not None:
                price = float(row["price"])
                if attributes and float_compare(price, variant.lst_price, precision_digits=6) != 0:
                    vals["tpt_fixed_price"] = (
                        0.0 if float_compare(price, self.list_price, precision_digits=6) == 0 else price)
                elif not attributes and float_compare(price, self.list_price, precision_digits=6) != 0:
                    self.list_price = price
            if vals:
                variant.write(vals)
            if "qty" in row and row.get("qty") is not None and self.type == "consu":
                qty = float(row["qty"])
                if float_compare(qty, variant.tpt_qty, precision_rounding=variant.uom_id.rounding) != 0:
                    variant._tpt_set_stock(qty)
            for key, price in (row.get("pl_set") or {}).items():
                variant._tpt_set_manual_price(key, None if price in (None, "") else float(price))

    def _tpt_create_variant(self, ptavs):
        """Crée (ou réactive) la variante de cette combinaison, même avec un attribut dynamique."""
        self.ensure_one()
        no_variant = self.attribute_line_ids.filtered(lambda l: l.attribute_id.create_variant == "no_variant")
        extra = self.env["product.template.attribute.value"]
        for line in no_variant:
            extra |= line.product_template_value_ids._only_active()[:1]
        return self._create_product_variant(ptavs | extra)

    @api.model
    def _tpt_repair_dynamic_variants(self):
        """Produits enregistrés avec un attribut « à la demande » et restés sans variante : on recrée
        les variantes des valeurs saisies (rien n'est supprimé). Lancé à chaque mise à jour du module."""
        import itertools
        templates = self.search([("attribute_line_ids.attribute_id.create_variant", "=", "dynamic")])
        for tmpl in templates.filtered(lambda t: not t.product_variant_ids):
            lines = tmpl._tpt_attribute_lines()
            values = [line.product_template_value_ids._only_active() for line in lines]
            if not all(values) or len(list(itertools.product(*values))) > 100:
                continue
            archived = {v.product_template_attribute_value_ids: v
                        for v in tmpl.with_context(active_test=False).product_variant_ids}
            for combo in itertools.product(*values):
                ptavs = self.env["product.template.attribute.value"].concat(*combo)
                if ptavs in archived:
                    archived[ptavs].active = True
                else:
                    tmpl._tpt_create_variant(ptavs)

    def _tpt_sync_exclusions(self, attributes, wanted, ptav_of, values_by_attr):
        """Deux colonnes : les combinaisons absentes du tableau sont exclues (Odoo ne les recrée pas)."""
        Exclude = self.env["product.template.attribute.exclusion"]
        first, second = attributes
        firsts = [ptav_of(first, v.name) for v in values_by_attr[0]]
        seconds = [ptav_of(second, v.name) for v in values_by_attr[1]]
        for a in firsts:
            excluded = Exclude.search([("product_template_attribute_value_id", "=", a.id),
                                       ("product_tmpl_id", "=", self.id)])
            to_exclude = self.env["product.template.attribute.value"]
            for b in seconds:
                if frozenset((a.id, b.id)) not in wanted:
                    to_exclude |= b
            current = excluded.value_ids
            if current == to_exclude:
                continue
            excluded.unlink()
            if to_exclude:
                Exclude.create({"product_tmpl_id": self.id, "product_template_attribute_value_id": a.id,
                                "value_ids": [(6, 0, to_exclude.ids)]})
        # Valeurs de la seconde colonne : on retire les exclusions dans l'autre sens (gérées ci-dessus)
        Exclude.search([("product_tmpl_id", "=", self.id),
                        ("product_template_attribute_value_id", "in", [b.id for b in seconds])]).unlink()
