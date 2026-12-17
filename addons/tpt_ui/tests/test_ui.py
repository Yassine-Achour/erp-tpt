from datetime import timedelta

from odoo import fields
from odoo.tests import TransactionCase, tagged

from ..models.help_content import GUIDES, TOPICS
from ..models.tpt_ui import SIDEBAR


@tagged("post_install", "-at_install", "tpt")
class TestTptUi(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tpt = cls.env.ref("base.main_company")
        cls.negoce = cls.env.ref("tpt_base.company_tpt_negoce")
        cls.both = cls.tpt | cls.negoce

    def _user(self, login, role_xmlid, companies):
        return self.env["res.users"].with_context(no_reset_password=True).create({
            "name": login,
            "login": login,
            "email": f"{login}@example.invalid",
            "company_id": companies[0].id,
            "company_ids": [(6, 0, companies.ids)],
            "group_ids": [(4, self.env.ref(role_xmlid).id)],
        })

    def _keys(self, user):
        sections = self.env["tpt.ui"].with_user(user).get_sidebar()
        return {item["key"] for s in sections for item in s["items"]}

    # --- Menu latéral --------------------------------------------------
    def test_every_sidebar_entry_exists(self):
        """Chaque entrée pointe vers au moins un menu Odoo existant (détecte les erreurs d'identifiant)."""
        for _title, items in SIDEBAR:
            for key, _label, _icon, xmlids in items:
                found = [x for x in xmlids if self.env.ref(x, raise_if_not_found=False)]
                self.assertTrue(found, f"Aucun menu Odoo pour l'entrée « {key} »")

    def test_director_sees_business_menus(self):
        director = self._user("gerant.ui", "tpt_base.group_role_director", self.both)
        keys = self._keys(director)
        for key in ("dashboard", "customers", "quotes", "orders", "pos", "invoices", "refunds", "payments",
                    "vendors", "purchases", "bills", "products", "deliveries", "receipts", "inventory"):
            self.assertIn(key, keys)
        # Le gérant n'est pas administrateur technique (voir tpt_base)
        self.assertNotIn("settings", keys)

    def test_admin_sees_reports_and_settings(self):
        keys = self._keys(self.env.ref("base.user_admin"))
        for key in ("sales_report", "invoice_report", "settings"):
            self.assertIn(key, keys)

    def test_sidebar_follows_roles(self):
        sales = self._user("vente.ui", "tpt_base.group_role_sales", self.tpt)
        keys = self._keys(sales)
        self.assertIn("quotes", keys)
        self.assertIn("invoices", keys)
        self.assertNotIn("purchases", keys)
        self.assertNotIn("settings", keys)

    def test_dashboard_is_home_page(self):
        action = self.env.ref("tpt_ui.action_dashboard")
        self.assertEqual(self.env.ref("base.user_admin").action_id.id, action.id)
        user = self._user("nouveau.ui", "tpt_base.group_role_sales", self.tpt)
        self.assertEqual(user.action_id.id, action.id)

    # --- Tableau de bord -----------------------------------------------
    def _invoice(self, company, amount, due=None):
        partner = self.env["res.partner"].create({"name": f"Client {company.name}"})
        today = fields.Date.context_today(self.env["res.partner"])
        move = self.env["account.move"].with_company(company).create({
            "move_type": "out_invoice",
            "partner_id": partner.id,
            "invoice_date": today,
            "invoice_date_due": due or today,
            "invoice_line_ids": [(0, 0, {
                "name": "Article test", "quantity": 1, "price_unit": amount, "tax_ids": [(6, 0, [])],
            })],
        })
        move.action_post()
        return move

    def test_dashboard_amounts_by_company(self):
        before = self.env["tpt.ui"].with_context(allowed_company_ids=self.tpt.ids).get_dashboard()
        self._invoice(self.tpt, 100.0)
        self._invoice(self.negoce, 40.0)
        tpt_only = self.env["tpt.ui"].with_context(allowed_company_ids=self.tpt.ids).get_dashboard()
        self.assertAlmostEqual(tpt_only["sales_month"]["amount"] - before["sales_month"]["amount"], 100.0)
        self.assertEqual(tpt_only["companies"], ["TPT"])
        both = self.env["tpt.ui"].with_context(allowed_company_ids=self.both.ids).get_dashboard()
        names = {row["name"] for row in both["sales_by_company"]}
        self.assertEqual(names, {"TPT", "TPT Négoce"})
        self.assertEqual(len(both["sales_6_months"]), 6)
        self.assertEqual(both["currency_id"], self.env.ref("base.TND").id)

    def test_dashboard_late_invoices(self):
        today = fields.Date.context_today(self.env["res.partner"])
        move = self._invoice(self.tpt, 250.0, due=today - timedelta(days=10))
        data = self.env["tpt.ui"].with_context(allowed_company_ids=self.tpt.ids).get_dashboard()
        self.assertIn(move.id, [row["id"] for row in data["late_invoices"]])
        self.assertGreaterEqual(data["receivable"]["late_count"], 1)

    def test_dashboard_respects_rights(self):
        """Un utilisateur sans accès comptable ne reçoit aucun chiffre de facturation."""
        stock = self._user("stock.ui", "tpt_base.group_role_stock", self.tpt)
        data = self.env["tpt.ui"].with_user(stock).get_dashboard()
        if not self.env["account.move"].with_user(stock).has_access("read"):
            self.assertNotIn("sales_month", data)
            self.assertNotIn("late_invoices", data)
        self.assertIn("to_deliver", data)

    # --- Fiche client ----------------------------------------------------
    def test_partner_form_tunisian_labels(self):
        arch = self.env["res.partner"].get_view(self.env.ref("base.view_partner_form").id, "form")["arch"]
        self.assertIn("Matricule fiscal", arch)
        self.assertNotIn("Lumber", arch)

    def test_quotes_list_shows_everyone(self):
        for xmlid in ("sale.action_quotations_with_onboarding", "sale.action_quotations"):
            self.assertNotIn("my_quotation", self.env.ref(xmlid).context or "")

    # --- Aide intégrée -------------------------------------------------
    def test_help_covers_every_screen(self):
        """Chaque écran du menu latéral a sa fiche ; chaque guide ne cite que des fiches existantes."""
        for _title, items in SIDEBAR:
            for key, *_rest in items:
                if key != "help":
                    self.assertIn(key, TOPICS, f"Pas de fiche d'aide pour « {key} »")
        for gkey, _title, group, _intro, lessons in GUIDES:
            self.assertTrue(self.env.ref(group, raise_if_not_found=False), gkey)
            for k in lessons:
                self.assertIn(k, TOPICS, f"Guide {gkey} : fiche « {k} » inconnue")
        for k, t in TOPICS.items():
            self.assertTrue(t["title"] and t["purpose"] and t["steps"], k)

    def test_help_follows_roles(self):
        sales = self._user("vente.aide", "tpt_base.group_role_sales", self.tpt)
        help_ = self.env["tpt.ui"].with_user(sales).get_help()
        self.assertIn("quotes", help_["topics"])
        self.assertIn("start", help_["topics"])
        self.assertNotIn("purchases", help_["topics"])
        self.assertNotIn("settings", help_["topics"])
        guides = {g["key"] for g in help_["guides"]}
        self.assertIn("vente", guides)
        self.assertNotIn("finance", guides)
        # Le bouton « ? » retrouve la fiche à partir de l'écran affiché
        quotes_action = self.env.ref("sale.menu_sale_quotations").action
        self.assertEqual(help_["by_action"][str(quotes_action.id)], "quotes")
        self.assertEqual(help_["by_model"]["res.partner"], "customers")

    def test_director_gets_every_guide(self):
        director = self._user("gerant.aide", "tpt_base.group_role_director", self.both)
        guides = {g["key"] for g in self.env["tpt.ui"].with_user(director).get_help()["guides"]}
        self.assertEqual(guides, {g[0] for g in GUIDES if g[2].startswith("tpt_base.")})
        self.assertNotIn("admin", guides)
        keys = self._keys(director)
        self.assertIn("help", keys)

    def test_admin_help_and_new_screens(self):
        admin = self.env.ref("base.user_admin")
        help_ = self.env["tpt.ui"].get_help()  # admin (environnement de test)
        self.assertIn("admin", {g["key"] for g in help_["guides"]})
        for key in ("users", "pos_orders", "pos_sessions", "stock_moves"):
            self.assertIn(key, help_["topics"])
        keys = self._keys(admin)
        for key in ("users", "pos_orders", "pos_sessions", "stock_moves"):
            self.assertIn(key, keys)

    def test_role_field_first_on_user_form(self):
        """« Rôle TPT » est en tête de l'onglet Droits d'accès (rubrique « Poste dans l'entreprise »)."""
        privilege = self.env.ref("tpt_base.privilege_tpt_role")
        category = privilege.category_id
        self.assertEqual(category, self.env.ref("tpt_base.module_category_tpt_role"))
        first = self.env["ir.module.category"].search([("privilege_ids.group_ids", "!=", False)], limit=1)
        self.assertEqual(first, category)

    def test_cash_moves_button(self):
        """Les « Cash entrant/sortant » d'une session sont listés avec leur motif, sans la ligne de clôture."""
        journal = self.env["account.journal"].create({"name": "Espèces test", "type": "cash", "code": "TCSH"})
        cash = self.env["pos.payment.method"].create({"name": "Espèces test", "journal_id": journal.id})
        config = self.env["pos.config"].create({"name": "Caisse test", "payment_method_ids": [(6, 0, cash.ids)]})
        self.assertTrue(config.cash_control)
        config.open_ui()
        session = config.current_session_id
        session.try_cash_in_out("out", 20.0, "Fournitures", False, {"translatedType": "out"})
        session.try_cash_in_out("in", 5.0, "Monnaie", False, {"translatedType": "in"})
        action = session.action_tpt_cash_moves()
        lines = self.env["account.bank.statement.line"].search(action["domain"])
        self.assertEqual(sorted(lines.mapped("amount")), [-20.0, 5.0])
        self.assertIn(session.name + "-out-Fournitures", lines.mapped("payment_ref"))

    def test_invoice_stamp(self):
        """Le cachet n'est jamais mis d'office : il faut le choisir à l'impression ou à l'envoi."""
        png = (
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
        )
        self.env.company.tpt_stamp = png
        partner = self.env["res.partner"].create({"name": "Client cachet"})
        move = self.env["account.move"].create({
            "move_type": "out_invoice",
            "partner_id": partner.id,
            "invoice_line_ids": [(0, 0, {"name": "Article", "quantity": 1, "price_unit": 100, "tax_ids": [(6, 0, [])]})],
        })
        report = self.env["ir.actions.report"]

        def stamped():
            return 'id="tpt_stamp"' in str(report._render_qweb_html("account.report_invoice", move.ids)[0])

        move.tpt_set_stamp(True)
        self.assertFalse(stamped(), "jamais sur un brouillon")
        move.action_post()
        move.tpt_set_stamp(False)
        self.assertFalse(stamped(), "pas de cachet sans le choisir")
        # « Imprimer » demande d'abord le choix.
        action = move.action_print_pdf()
        self.assertEqual(action["res_model"], "tpt.invoice.print.wizard")
        wizard = self.env["tpt.invoice.print.wizard"].create({"move_id": move.id, "tpt_stamp": True})
        wizard.action_print()
        self.assertTrue(move.tpt_stamp)
        self.assertTrue(stamped())
        # Un PDF déjà gardé avec l'autre choix est détaché pour être refait.
        pdf = self.env["ir.attachment"].create({
            "name": "f.pdf", "raw": b"%PDF-1.4", "res_model": "account.move", "res_id": move.id,
            "res_field": "invoice_pdf_report_file",
        })
        move.invalidate_recordset()
        self.assertEqual(move.invoice_pdf_report_id, pdf)
        move.tpt_set_stamp(False)
        move.invalidate_recordset()
        self.assertFalse(move.invoice_pdf_report_id)
        self.assertFalse(stamped())

    def test_stamp_and_signature_choice(self):
        """Cachet seulement ou cachet + signature (caisse et impression)."""
        png = (
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
        )
        self.env.company.write({"tpt_stamp": png, "tpt_signature": png})
        partner = self.env["res.partner"].create({"name": "Client signature"})
        move = self.env["account.move"].create({
            "move_type": "out_invoice",
            "partner_id": partner.id,
            "invoice_line_ids": [(0, 0, {"name": "Article", "quantity": 1, "price_unit": 100, "tax_ids": [(6, 0, [])]})],
        })
        move.action_post()
        self.assertTrue(move.tpt_company_has_signature)
        move.tpt_set_stamp("stamp_signature")
        self.assertTrue(move.tpt_stamp and move.tpt_signature)
        html = str(self.env["ir.actions.report"]._render_qweb_html("account.report_invoice", move.ids)[0])
        self.assertIn('alt="Signature"', html)
        self.assertIn("Cachet et signature", html)
        move.tpt_set_stamp("stamp")
        self.assertTrue(move.tpt_stamp)
        self.assertFalse(move.tpt_signature)
        html = str(self.env["ir.actions.report"]._render_qweb_html("account.report_invoice", move.ids)[0])
        self.assertNotIn('alt="Signature"', html)
        move.tpt_set_stamp("none")
        self.assertFalse(move.tpt_stamp or move.tpt_signature)

    def test_pos_orders_renamed(self):
        action = self.env.ref("point_of_sale.action_pos_pos_form")
        self.assertEqual(action.with_context(lang="fr_FR").name, "Tickets de caisse")

    def test_cashier_pin_login_enabled(self):
        """Connexion des caissiers par code PIN : module installé et activé sur les caisses."""
        self.assertEqual(self.env["ir.module.module"].search([("name", "=", "pos_hr")]).state, "installed")
        config = self.env["pos.config"].create({"name": "Caisse PIN"})
        self.assertTrue(config.module_pos_hr)
        self.env["pos.config"].search([]).write({"module_pos_hr": False})
        self.env["pos.config"]._tpt_enable_cashier_login()
        self.assertTrue(all(self.env["pos.config"].search([]).mapped("module_pos_hr")))

    def test_sample_data_cleanup(self):
        """Seules les données d'exemple d'Odoo sont supprimées ; articles techniques et réels gardés."""
        Data = self.env["ir.model.data"]
        sample = self.env["product.template"].create({"name": "Chaise d'exemple", "available_in_pos": True})
        Data.create({"module": "point_of_sale", "name": "tpt_test_sample_chair", "model": "product.template",
                     "res_id": sample.id})
        categ = self.env["pos.category"].create({"name": "Desks exemple"})
        Data.create({"module": "point_of_sale", "name": "tpt_test_sample_categ", "model": "pos.category",
                     "res_id": categ.id})
        mine = self.env["product.template"].create({"name": "Imprimante DTF", "available_in_pos": True})
        tip = self.env.ref("point_of_sale.product_product_tip_product_template", raise_if_not_found=False)

        wizard = self.env["tpt.sample.data.wizard"].create({})
        self.assertIn("Chaise d'exemple", wizard.summary)
        self.assertNotIn("Imprimante DTF", wizard.summary)
        wizard.action_remove()
        self.assertFalse(sample.exists())
        self.assertFalse(categ.exists())
        self.assertTrue(mine.exists())
        if tip:
            self.assertTrue(tip.exists())

    def test_pos_category_on_product_form(self):
        view = self.env.ref("product.product_template_only_form_view")
        arch = self.env["product.template"].get_view(view.id, "form")["arch"]
        self.assertIn('name="pos_categ_ids"', arch)

    def test_product_categories_page(self):
        """Page des catégories d'articles : liste modifiable, dans le menu latéral du magasinier."""
        action = self.env.ref("tpt_ui.action_tpt_product_categories")
        view = self.env.ref("tpt_ui.view_tpt_product_category_list")
        self.assertIn('editable="bottom"', view.arch_db)
        self.assertEqual(action.res_model, "product.category")
        self.assertIn("product_categories", self._keys(self.env.ref("base.user_admin")))

    def test_single_categories(self):
        """Une catégorie d'article = un onglet de caisse ; la caisse du produit suit sa catégorie."""
        machines = self.env["product.category"].create({"name": "Machines"})
        self.assertEqual(machines.pos_category_id.name, "Machines")
        filaments = self.env["product.category"].create({"name": "Filaments", "parent_id": machines.id})
        self.assertEqual(filaments.pos_category_id.parent_id, machines.pos_category_id)
        machines.name = "Machines DTF"
        self.assertEqual(machines.pos_category_id.name, "Machines DTF")

        product = self.env["product.template"].create({"name": "Imprimante", "categ_id": machines.id,
                                                       "available_in_pos": True})
        self.assertEqual(product.pos_categ_ids, machines.pos_category_id)
        product.categ_id = filaments
        self.assertEqual(product.pos_categ_ids, filaments.pos_category_id)

        # Fusion : une catégorie de caisse créée à la main devient une catégorie d'article.
        old_pos = self.env["pos.category"].create({"name": "Consommables"})
        goods = self.env.ref("product.product_category_goods")
        old_product = self.env["product.template"].create({"name": "Encre", "categ_id": goods.id,
                                                           "available_in_pos": True})
        old_product.pos_categ_ids = old_pos
        self.env["product.category"]._tpt_merge_categories()
        merged = self.env["product.category"].search([("pos_category_id", "=", old_pos.id)])
        self.assertEqual(merged.name, "Consommables")
        self.assertEqual(old_product.categ_id, merged)
        self.assertEqual(goods.name, "Divers")

        pos_categ = filaments.pos_category_id
        filaments.unlink()
        self.assertFalse(pos_categ.exists())
