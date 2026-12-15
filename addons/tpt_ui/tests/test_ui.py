from datetime import timedelta

from odoo import fields
from odoo.tests import TransactionCase, tagged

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
