from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "tpt")
class TestProductSheet(TransactionCase):
    """Fiche produit sur une page : variantes, prix, stock et minimum depuis le tableau."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tmpl = cls.env["product.template"].create({
            "name": "Encre test", "type": "consu", "is_storable": True, "list_price": 95.0,
        })

    def _grid(self, attributes, rows):
        self.tmpl.write({"tpt_variant_grid": {"attributes": attributes, "rows": rows}})
        self.tmpl.invalidate_recordset()
        return self.tmpl.product_variant_ids

    def _variant(self, *values):
        wanted = {v.lower() for v in values}
        return self.tmpl.product_variant_ids.filtered(
            lambda p: {v.name.lower() for v in p.product_template_attribute_value_ids} == wanted)

    def test_simple_product_row(self):
        self._grid([], [{"id": False, "values": [], "code": "ENC-T", "price": 99.0, "qty": 7, "min": 3}])
        variant = self.tmpl.product_variant_ids
        self.assertEqual(len(variant), 1)
        self.assertEqual(variant.default_code, "ENC-T")
        self.assertEqual(self.tmpl.list_price, 99.0)
        self.assertEqual(variant.tpt_qty, 7)
        self.assertEqual(variant.tpt_stock_state, "ok")
        variant.tpt_qty = 2
        self.assertEqual(variant.tpt_stock_state, "low")

    def test_two_columns_only_listed_combinations(self):
        rows = [
            {"values": ["Blanc", "1 L"], "code": "B1", "price": 95, "qty": 12, "min": 5},
            {"values": ["Cyan", "1 L"], "code": "C1", "price": 95, "qty": 3, "min": 5},
            {"values": ["Blanc", "5 L"], "code": "B5", "price": 420, "qty": 2, "min": 1},
        ]
        variants = self._grid(["Couleur", "Contenance"], rows)
        self.assertEqual(len(variants), 3, "Cyan 5 L n'est pas dans le tableau : pas de variante")
        b5 = self._variant("Blanc", "5 L")
        self.assertEqual(b5.default_code, "B5")
        self.assertEqual(b5.lst_price, 420.0)
        self.assertEqual(b5._price_compute("list_price")[b5.id], 420.0, "même prix dans les devis et factures")
        self.assertEqual(self._variant("Blanc", "1 L").lst_price, 95.0)
        self.assertEqual(self._variant("Cyan", "1 L").tpt_qty, 3)
        self.assertEqual(self._variant("Cyan", "1 L").tpt_stock_state, "low")
        low = self.env["product.product"].search([("tpt_stock_state", "in", ["low", "out"]),
                                                  ("product_tmpl_id", "=", self.tmpl.id)])
        self.assertEqual(low, self._variant("Cyan", "1 L"))

        # Grille relue telle qu'enregistrée, puis une ligne retirée et une ajoutée
        grid = self.tmpl.tpt_variant_grid
        self.assertEqual(grid["attributes"], ["Couleur", "Contenance"])
        self.assertEqual(len(grid["rows"]), 3)
        rows = [r for r in grid["rows"] if r["values"] != ["Cyan", "1 L"]]
        rows.append({"id": False, "values": ["Magenta", "1 L"], "code": "M1", "price": 97, "qty": 4, "min": 2})
        variants = self._grid(grid["attributes"], rows)
        self.assertEqual(len(variants), 3)
        self.assertFalse(self._variant("Cyan", "1 L"))
        self.assertEqual(self._variant("Magenta", "1 L").lst_price, 97.0)

    def test_stock_history(self):
        variants = self._grid(["Couleur"], [{"values": ["Noir"], "qty": 10, "min": 0}])
        variants.tpt_qty = 8
        history = variants.tpt_stock_history()
        self.assertEqual([h["qty"] for h in history], [-2, 10])

    def test_bad_grids(self):
        with self.assertRaises(UserError):
            self._grid(["Couleur", "couleur"], [{"values": ["Blanc", "Noir"]}])
        with self.assertRaises(UserError):
            self._grid(["Couleur"], [{"values": ["Blanc"]}, {"values": ["blanc"]}])
        with self.assertRaises(UserError):
            self._grid(["Couleur", "Taille"], [{"values": ["Blanc", ""]}])

    def test_specs_and_publish(self):
        self.tmpl.write({
            "tpt_spec_ids": [(0, 0, {"name": "Compatibilité", "value": "Epson i3200"})],
            "tpt_publish_tptnegoce": True,
        })
        self.assertEqual(self.tmpl.tpt_spec_ids.value, "Epson i3200")
        found = self.env["product.product"].search([("tpt_publish_tptnegoce", "=", True)])
        self.assertIn(self.tmpl.product_variant_ids, found)

    def test_sheet_is_default_form(self):
        view = self.env["product.template"].get_view(view_type="form")
        self.assertEqual(view["id"], self.env.ref("tpt_ui.view_tpt_product_sheet").id)

    def test_new_pos_category_reaches_limited_till(self):
        config = self.env["pos.config"].search([], limit=1)
        if not config:
            return
        config.limit_categories = True
        categ = self.env["product.category"].create({"name": "Encres UV test"})
        self.assertIn(categ.pos_category_id, config.iface_available_categ_ids)
        self.env["pos.config"]._tpt_unlimit_categories()
        self.assertFalse(config.limit_categories)
        self.assertFalse(config.iface_available_categ_ids)

    def test_pricelists_rule_and_manual_price(self):
        Pricelist = self.env["product.pricelist"]
        lists = {k: p for k, p, _l in Pricelist._tpt_pricelists()}
        self.assertEqual(set(lists), {"comptant", "revendeur", "interne", "passager"})
        product = self.env["product.product"].create({"name": "Papier test", "list_price": 100.0, "standard_price": 50.0})
        cells = product._tpt_pricelist_cells()
        self.assertAlmostEqual(cells["comptant"]["price"], 95.0)
        self.assertAlmostEqual(cells["revendeur"]["price"], 85.0)
        self.assertAlmostEqual(cells["interne"]["price"], 55.0)
        self.assertFalse(cells["comptant"]["manual"])
        product._tpt_set_manual_price("revendeur", 80.0)
        cells = product._tpt_pricelist_cells()
        self.assertTrue(cells["revendeur"]["manual"])
        self.assertAlmostEqual(cells["revendeur"]["price"], 80.0)
        product._tpt_set_manual_price("revendeur", None)
        self.assertAlmostEqual(product._tpt_pricelist_cells()["revendeur"]["price"], 85.0)

    def test_dynamic_attribute_keeps_variants(self):
        """Attribut réglé « à la demande » : les variantes du tableau sont quand même créées."""
        self.env["product.attribute"].create({"name": "Teinte TPT", "create_variant": "dynamic"})
        rows = [{"values": [c], "code": f"T-{c[0]}", "price": 100, "qty": 0, "min": 0}
                for c in ("Blanc", "Magenta", "Cyan")]
        variants = self._grid(["Teinte TPT"], rows)
        self.assertEqual(len(variants), 3)
        self.assertEqual(len(self.tmpl.tpt_variant_grid["rows"]), 3, "le tableau montre les 3 variantes")
        self.assertEqual(self._variant("Magenta").default_code, "T-M")
        # Produit déjà cassé (aucune variante) : réparé à la mise à jour du module
        variants.write({"active": False})
        self.tmpl.invalidate_recordset()
        self.assertFalse(self.tmpl.product_variant_ids)
        self.env["product.template"]._tpt_repair_dynamic_variants()
        self.tmpl.invalidate_recordset()
        self.assertEqual(len(self.tmpl.product_variant_ids), 3)

    def test_automatic_reference(self):
        """Sans référence saisie : « ENC-TES » ; par variante : « ENC-TES-BLA » ; jamais en double ;
        une référence saisie reste."""
        self.assertEqual(self.tmpl.product_variant_ids.default_code, "ENC-TES")
        twin = self.env["product.template"].create({"name": "Encre  tést", "type": "consu"})
        self.assertEqual(twin.product_variant_ids.default_code, "ENC-TES-2")
        self._grid(["Couleur"], [
            {"values": ["Blanc"], "code": "", "price": 95, "qty": 0, "min": 0},
            {"values": ["Cyan"], "code": "MON-CODE", "price": 95, "qty": 0, "min": 0},
        ])
        self.assertEqual(self._variant("Blanc").default_code, "ENC-TES-BLA")
        self.assertEqual(self._variant("Cyan").default_code, "MON-CODE")
        self._variant("Cyan").default_code = False
        self.assertEqual(self._variant("Cyan").default_code, "ENC-TES-CYA")
        # (À la création d'une fiche avec référence, `product.template.create` la remet sur la variante ;
        #  auditlog masque cette surcharge dans le processus de test : vérifié ici par l'écriture.)
        typed = self.env["product.template"].create({"name": "Papier DTF"})
        self.assertEqual(typed.product_variant_ids.default_code, "PAP-DTF")
        typed.default_code = "PAP-1"
        self.assertEqual(typed.product_variant_ids.default_code, "PAP-1")
        variant = self.env["product.product"].create({"name": "Papier A4", "default_code": "A4-80"})
        self.assertEqual(variant.default_code, "A4-80")

    def test_duplicate_name_warning(self):
        twin = self.env["product.template"].create({"name": "encre TEST", "type": "consu"})
        self.assertEqual(twin.tpt_duplicate_ids, self.tmpl)
        self.assertIn(twin, self.tmpl.tpt_duplicate_ids)
        twin.action_archive()
        self.tmpl.invalidate_recordset(["tpt_duplicate_ids"])
        self.assertFalse(self.tmpl.tpt_duplicate_ids)

    def test_delete_products(self):
        """« Supprimer » : produit jamais utilisé supprimé (et sa fiche), produit vendu archivé ;
        une fiche sans variante active est archivée (elle ne reste pas dans la recherche des devis)."""
        unused = self.env["product.template"].create({"name": "Jamais vendu", "type": "consu"})
        sold = self.env["product.template"].create({"name": "Déjà vendu", "type": "consu", "list_price": 10})
        partner = self.env["res.partner"].create({"name": "Client suppression"})
        self.env["sale.order"].create({"partner_id": partner.id, "order_line": [
            (0, 0, {"product_id": sold.product_variant_id.id, "product_uom_qty": 1})]})
        sold_variant = sold.product_variant_id
        variants = unused.product_variant_ids | sold_variant
        action = variants.tpt_action_delete()
        wizard = self.env["tpt.product.delete"].with_context(action["context"]).create({})
        self.assertEqual(wizard.count, 2)
        wizard.action_delete()
        self.assertFalse(unused.exists())
        self.assertTrue(sold_variant.exists())
        self.assertFalse(sold_variant.active)
        self.assertFalse(sold.active)
        ghost = self.env["product.template"].create({"name": "Fiche vide", "type": "consu"})
        ghost.product_variant_ids.write({"active": False})
        self.assertTrue(ghost.active)
        self.env["product.template"]._tpt_archive_empty_templates()
        self.assertFalse(ghost.active)

    def test_price_precision_millimes(self):
        """Prix unitaires au millime : un prix tapé TTC (caisse) retombe juste."""
        price = self.env.ref("product.decimal_price")
        self.assertEqual(price.digits, 3)
        price.digits = 4
        self.env["decimal.precision"]._tpt_price_millimes()
        self.assertEqual(price.digits, 4, "On n'arrondit jamais une précision plus fine.")
