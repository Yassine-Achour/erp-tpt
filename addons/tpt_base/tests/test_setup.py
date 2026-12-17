from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "tpt")
class TestTptSetup(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tpt = cls.env.ref("base.main_company")
        cls.negoce = cls.env.ref("tpt_base.company_tpt_negoce")
        cls.tnd = cls.env.ref("base.TND")

    # --- Multi-société -------------------------------------------------
    def test_two_companies_in_tnd(self):
        self.assertEqual(self.tpt.name, "TPT")
        self.assertEqual(self.negoce.name, "TPT Négoce")
        for company in (self.tpt, self.negoce):
            self.assertEqual(company.currency_id, self.tnd)
            self.assertEqual(company.country_id, self.env.ref("base.tn"))
            # Plan comptable tunisien officiel (et non le plan générique en USD)
            self.assertEqual(company.chart_template, "tn")
            self.assertEqual(company.account_fiscal_country_id, self.env.ref("base.tn"))

    def test_french_by_default(self):
        """Interface en français, fuseau Tunis, montants en dinars à 3 décimales."""
        self.assertTrue(self.env["res.lang"]._lang_get("fr_FR").active)
        self.assertEqual(self.env.ref("base.user_admin").lang, "fr_FR")
        self.assertEqual(self.env.ref("base.user_admin").tz, "Africa/Tunis")
        self.assertEqual(self.env["ir.default"]._get("res.partner", "lang"), "fr_FR")
        self.assertEqual(self.env["ir.default"]._get("res.partner", "country_id"), self.env.ref("base.tn").id)
        partner = self.env["res.partner"].create({"name": "Nouveau client"})
        self.assertEqual((partner.lang, partner.country_id.code), ("fr_FR", "TN"))
        self.assertEqual(self.tnd.decimal_places, 3)

    def test_quotes_in_tnd(self):
        """Les listes de prix (et donc les devis) sont en dinars, pas dans la devise d'installation."""
        pricelists = self.env["product.pricelist"].with_context(active_test=False).search([])
        self.assertTrue(pricelists)
        self.assertEqual(set(pricelists.currency_id.mapped("name")), {"TND"})
        partner = self.env["res.partner"].create({"name": "Client devis"})
        order = self.env["sale.order"].create({"partner_id": partner.id})
        self.assertEqual(order.currency_id, self.tnd)

    def test_company_isolation(self):
        """Un utilisateur limité à TPT ne lit pas les contacts propres à TPT Négoce."""
        partner = self.env["res.partner"].create({"name": "Client Négoce", "company_id": self.negoce.id})
        user = self._user("vente.tpt", "tpt_base.group_role_sales", self.tpt, self.tpt)
        found = self.env["res.partner"].with_user(user).search([("id", "=", partner.id)])
        self.assertFalse(found)

    # --- Sécurité ------------------------------------------------------
    def test_2fa_enforced_for_all(self):
        icp = self.env["ir.config_parameter"].sudo()
        self.assertEqual(icp.get_param("auth_totp.policy"), "all_required")
        user = self._user("finance.test", "tpt_base.group_role_finance", self.tpt, self.tpt | self.negoce)
        self.assertEqual(user._mfa_type(), "totp_mail")
        # Avec la 2FA imposée, l'API refuse les mots de passe : clés API uniquement.
        self.assertTrue(user._rpc_api_keys_only())

    def test_password_min_length(self):
        icp = self.env["ir.config_parameter"].sudo()
        self.assertGreaterEqual(int(icp.get_param("auth_password_policy.minlength")), 12)

    # --- Rôles ---------------------------------------------------------
    def test_roles_rights(self):
        sales = self._user("vente.test", "tpt_base.group_role_sales", self.tpt, self.tpt)
        finance = self._user("fin.test", "tpt_base.group_role_finance", self.tpt, self.tpt)
        director = self._user("gerant.test", "tpt_base.group_role_director", self.tpt, self.tpt | self.negoce)

        self.assertTrue(sales.has_group("sales_team.group_sale_manager"))
        self.assertFalse(sales.has_group("account.group_account_manager"))
        self.assertTrue(finance.has_group("account.group_account_manager"))
        self.assertFalse(finance.has_group("sales_team.group_sale_manager"))
        for group in ("sales_team.group_sale_manager", "account.group_account_manager",
                      "stock.group_stock_manager", "point_of_sale.group_pos_manager"):
            self.assertTrue(director.has_group(group), group)
        # Le gérant n'est pas administrateur technique
        self.assertFalse(director.has_group("base.group_system"))

    def test_sales_cannot_edit_taxes(self):
        sales = self._user("vente2.test", "tpt_base.group_role_sales", self.tpt, self.tpt)
        tax = self.env["account.tax"].create({"name": "Test", "amount": 1, "company_id": self.tpt.id})
        with self.assertRaises(AccessError):
            tax.with_user(sales).write({"amount": 2})

    def test_integration_group_has_no_rights(self):
        group = self.env.ref("tpt_base.group_integration")
        self.assertFalse(group.implied_ids)
        self.assertFalse(group.model_access)

    # --- Journal d'audit ----------------------------------------------
    def test_audit_rules_active(self):
        rules = self.env["auditlog.rule"].search([("state", "=", "confirmed")])
        models = set(rules.mapped("model_id.model"))
        for model in ("res.users", "res.groups", "res.company", "ir.config_parameter",
                      "res.partner", "product.template", "account.tax", "account.move"):
            self.assertIn(model, models)

    def test_audit_logs_company_change(self):
        self.negoce.write({"phone": "+216 00 000 000"})
        logs = self.env["auditlog.log"].search([
            ("model_id.model", "=", "res.company"), ("res_id", "=", self.negoce.id), ("method", "=", "write"),
        ])
        self.assertTrue(logs)

    def test_audit_never_stores_config_values(self):
        icp = self.env["ir.config_parameter"].sudo()
        icp.set_param("tpt.test_secret", "valeur-secrete-xyz")
        lines = self.env["auditlog.log.line"].search([("log_id.model_id.model", "=", "ir.config_parameter")])
        self.assertFalse(lines.filtered(lambda l: "valeur-secrete-xyz" in (l.new_value or "")))

    # --- Outils ---------------------------------------------------------
    def _user(self, login, role_xmlid, company, companies):
        return self.env["res.users"].with_context(no_reset_password=True).create({
            "name": login,
            "login": login,
            "email": f"{login}@example.invalid",
            "company_id": company.id,
            "company_ids": [(6, 0, companies.ids)],
            "group_ids": [(4, self.env.ref(role_xmlid).id)],
        })

    def test_report_url_internal(self):
        """Les PDF lisent leurs styles à l'adresse interne du conteneur (sinon : PDF sans mise en page)."""
        self.assertEqual(self.env["ir.config_parameter"].sudo().get_param("report.url"), "http://127.0.0.1:8069")

    def test_each_company_has_a_warehouse(self):
        """Sans entrepôt, une commande de la société ne peut pas être confirmée."""
        for xmlid in ("base.main_company", "tpt_base.company_tpt_negoce"):
            company = self.env.ref(xmlid)
            self.assertTrue(self.env["stock.warehouse"].search([("company_id", "=", company.id)]), company.name)
        self.assertFalse(self.env["stock.warehouse"].search([("name", "=", "My Company")]))
        # Devis de TPT Négoce : entrepôt de TPT Négoce, et confirmation possible
        negoce = self.env.ref("tpt_base.company_tpt_negoce")
        partner = self.env["res.partner"].create({"name": "Client Négoce"})
        product = self.env["product.product"].create({"name": "Machine", "type": "consu", "list_price": 100})
        order = self.env["sale.order"].with_company(negoce).create({
            "partner_id": partner.id,
            "company_id": negoce.id,
            "order_line": [(0, 0, {"product_id": product.id, "product_uom_qty": 1})],
        })
        self.assertEqual(order.warehouse_id.company_id, negoce)
        order.action_confirm()
        self.assertEqual(order.state, "sale")
