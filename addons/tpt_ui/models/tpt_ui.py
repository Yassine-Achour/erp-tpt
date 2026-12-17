from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

from .help_content import ALWAYS, GUIDES, TOPICS

# Menu latéral : (rubrique, [(clé, libellé, icône, [menus Odoo candidats])]).
# Un élément n'apparaît que si l'utilisateur voit le menu Odoo correspondant :
# les droits restent ceux des rôles (tpt_base/security/roles.xml), rien n'est contourné.
SIDEBAR = [
    (None, [
        ("dashboard", "Tableau de bord", "fa-th-large", ["tpt_ui.menu_dashboard"]),
    ]),
    ("Ventes", [
        ("customers", "Clients", "fa-users", ["account.menu_account_customer", "contacts.res_partner_menu_contacts"]),
        ("quotes", "Devis", "fa-file-text-o", ["sale.menu_sale_quotations"]),
        ("all_sales", "Toutes les ventes", "fa-list-alt", ["tpt_facturation.menu_all_sales"]),
        ("orders", "Commandes", "fa-shopping-cart", ["sale.menu_sale_order"]),
        ("pos", "Caisse magasin", "fa-calculator", ["point_of_sale.menu_pos_dashboard"]),
        ("pos_orders", "Tickets de caisse", "fa-ticket", ["point_of_sale.menu_point_ofsale"]),
        ("pos_sessions", "Sessions de caisse", "fa-clock-o", ["point_of_sale.menu_pos_session_all"]),
    ]),
    ("Facturation", [
        ("invoices", "Factures clients", "fa-file-o", ["account.menu_action_move_out_invoice_type"]),
        ("refunds", "Avoirs", "fa-undo", ["account.menu_action_move_out_refund_type"]),
        ("payments", "Paiements", "fa-money", ["account.menu_action_account_payments_receivable"]),
        ("installments", "Échéances clients", "fa-calendar-check-o", ["tpt_facturation.menu_installments"]),
    ]),
    ("Achats", [
        ("vendors", "Fournisseurs", "fa-building-o",
         ["purchase.menu_procurement_management_supplier_name", "account.menu_account_supplier"]),
        ("purchases", "Commandes fournisseurs", "fa-truck", ["purchase.menu_purchase_form_action"]),
        ("bills", "Factures fournisseurs", "fa-file-text", ["account.menu_action_move_in_invoice_type"]),
    ]),
    ("Stock", [
        ("products", "Produits", "fa-cube",
         ["stock.menu_product_variant_config_stock", "sale.menu_product_template_action"]),
        ("product_categories", "Catégories d'articles", "fa-sitemap", ["tpt_ui.menu_tpt_product_categories"]),
        ("pos_categories", "Catégories (caisse)", "fa-tags", ["point_of_sale.menu_products_pos_category"]),
        ("deliveries", "Livraisons", "fa-sign-out", ["stock.out_picking"]),
        ("receipts", "Réceptions", "fa-sign-in", ["stock.in_picking"]),
        ("inventory", "Inventaire", "fa-check-square-o", ["stock.menu_action_inventory_tree"]),
        ("stock_moves", "Mouvements de stock", "fa-exchange", ["stock.stock_move_line_menu"]),
    ]),
    ("Gestion", [
        ("sales_report", "Analyse des ventes", "fa-bar-chart", ["sale.menu_reporting_sales"]),
        ("invoice_report", "Analyse des factures", "fa-line-chart", ["account.menu_action_account_invoice_report_all"]),
        ("employees", "Employés (caisse)", "fa-id-badge", ["hr.menu_hr_employee_payroll"]),
        ("sample_data", "Supprimer l'exemple", "fa-eraser", ["tpt_ui.menu_sample_data"]),
        ("users", "Utilisateurs", "fa-user-plus", ["base.menu_action_res_users"]),
        ("settings", "Paramètres", "fa-cog", ["base.menu_administration"]),
    ]),
    ("Aide", [
        ("help", "Guides d'utilisation", "fa-life-ring", ["tpt_ui.menu_help"]),
    ]),
]

OPEN_STATES = ("not_paid", "partial")


class TptUi(models.AbstractModel):
    _name = "tpt.ui"
    _description = "Interface simplifiée TPT"

    # ------------------------------------------------------------------ menu
    def _chain_visible(self, menu, visible):
        """Visible seulement si le menu ET tous ses parents le sont (comme dans le client web)."""
        while menu:
            if menu.id not in visible:
                return False
            menu = menu.parent_id
        return True

    def _visible_entries(self):
        """{clé du menu latéral: menu Odoo} pour les entrées que l'utilisateur voit."""
        visible = self.env["ir.ui.menu"]._visible_menu_ids()
        found = {}
        for _title, items in SIDEBAR:
            for key, _label, _icon, xmlids in items:
                for xmlid in xmlids:
                    menu = self.env.ref(xmlid, raise_if_not_found=False)
                    # Un menu racine (application) n'a pas d'action : le client web ouvre son premier sous-menu.
                    if menu and (menu.action or not menu.parent_id) and self._chain_visible(menu, visible):
                        found[key] = menu
                        break
        return found

    @api.model
    def get_sidebar(self):
        found = self._visible_entries()
        sections = []
        for title, items in SIDEBAR:
            entries = [
                {"key": key, "label": label, "icon": icon, "menu_id": found[key].id}
                for key, label, icon, _xmlids in items if key in found
            ]
            if entries:
                sections.append({"title": title, "items": entries})
        return sections

    # ------------------------------------------------------------------ aide
    @api.model
    def get_help(self):
        """Fiches d'aide des écrans accessibles + guides des métiers de l'utilisateur.

        by_action / by_model permettent au bouton « ? » d'ouvrir la fiche de l'écran affiché.
        """
        found = self._visible_entries()
        keys = [k for k in TOPICS if k in ALWAYS or k in found]
        topics = {
            k: {
                "key": k,
                "title": t["title"],
                "purpose": t["purpose"],
                "steps": t["steps"],
                "tips": t.get("tips", []),
                "warnings": t.get("warnings", []),
            }
            for k, t in TOPICS.items() if k in keys
        }
        by_action = {}
        for key, menu in found.items():
            if key in topics and menu.action:
                by_action[str(menu.action.id)] = key
        by_model = {}
        for key in keys:
            for model in TOPICS[key].get("models", []):
                by_model.setdefault(model, key)
        user = self.env.user
        everything = user.has_group("tpt_base.group_role_director") or user.has_group("base.group_system")
        guides = []
        for gkey, title, group, intro, lessons in GUIDES:
            # Le gérant voit les guides de tous les postes ; le guide Administrateur reste aux administrateurs.
            if user.has_group(group) or (everything and group.startswith("tpt_base.")):
                lessons = [k for k in lessons if k in topics]
                if lessons:
                    guides.append({"key": gkey, "title": title, "intro": intro, "lessons": lessons})
        return {"topics": topics, "guides": guides, "by_action": by_action, "by_model": by_model}

    # ------------------------------------------------------- tableau de bord
    def _act(self, name, model, domain, views=("list", "form")):
        return {
            "type": "ir.actions.act_window",
            "name": name,
            "res_model": model,
            "domain": domain,
            "views": [[False, v] for v in views],
            "target": "current",
        }

    @api.model
    def get_dashboard(self):
        """Chiffres clés, calculés avec les droits de l'utilisateur et les sociétés sélectionnées."""
        companies = self.env.companies
        today = fields.Date.context_today(self)
        month_start = today.replace(day=1)
        res = {
            "companies": companies.mapped("name"),
            "currency_id": self.env.company.currency_id.id,
            "month_label": fields.Date.to_string(month_start),
        }
        cdom = [("company_id", "in", companies.ids)]

        Move = self.env["account.move"]
        if Move.has_access("read"):
            sales = cdom + [("move_type", "in", ("out_invoice", "out_refund")), ("state", "=", "posted")]
            month = sales + [("invoice_date", ">=", fields.Date.to_string(month_start))]
            res["sales_month"] = {
                "amount": sum(v for (v,) in Move._read_group(month, [], ["amount_untaxed_signed:sum"])) or 0.0,
                "action": self._act("Ventes du mois", "account.move", month),
            }
            res["sales_by_company"] = [
                {"name": company.name, "amount": amount or 0.0}
                for company, amount in Move._read_group(month, ["company_id"], ["amount_untaxed_signed:sum"])
            ]
            start = month_start - relativedelta(months=5)
            by_month = dict(Move._read_group(
                sales + [("invoice_date", ">=", fields.Date.to_string(start))],
                ["invoice_date:month"], ["amount_untaxed_signed:sum"],
            ))
            res["sales_6_months"] = []
            for i in range(6):
                m = start + relativedelta(months=i)
                amount = next((v for k, v in by_month.items() if k and (k.year, k.month) == (m.year, m.month)), 0.0)
                res["sales_6_months"].append({"month": fields.Date.to_string(m), "amount": amount or 0.0})

            open_dom = cdom + [("move_type", "=", "out_invoice"), ("state", "=", "posted"),
                               ("payment_state", "in", OPEN_STATES)]
            late_dom = open_dom + [("invoice_date_due", "<", fields.Date.to_string(today))]
            late = Move.search(late_dom, order="amount_residual_signed desc", limit=5)
            res["receivable"] = {
                "amount": sum(v for (v,) in Move._read_group(open_dom, [], ["amount_residual_signed:sum"])) or 0.0,
                "late_count": Move.search_count(late_dom),
                "action": self._act("Factures à encaisser", "account.move", open_dom),
                "late_action": self._act("Factures en retard", "account.move", late_dom),
            }
            res["late_invoices"] = [{
                "id": m.id,
                "partner": m.partner_id.display_name or m.name,
                "amount": m.amount_residual_signed,
                "due": fields.Date.to_string(m.invoice_date_due),
            } for m in late]

        Picking = self.env["stock.picking"]
        if Picking.has_access("read"):
            dom = cdom + [("picking_type_code", "=", "outgoing"),
                          ("state", "in", ("confirmed", "waiting", "assigned"))]
            res["to_deliver"] = {
                "count": Picking.search_count(dom),
                "action": self._act("Livraisons à préparer", "stock.picking", dom),
            }

        Order = self.env["sale.order"]
        if Order.has_access("read"):
            dom = cdom + [("state", "in", ("draft", "sent"))]
            res["open_quotes"] = {
                "count": Order.search_count(dom),
                "action": self._act("Devis en cours", "sale.order", dom),
            }

        Product = self.env["product.product"]
        if Product.has_access("read") and self.env["stock.quant"].has_access("read"):
            dom = [("is_storable", "=", True), ("qty_available", "<=", 0)]
            res["out_of_stock"] = {
                "count": Product.search_count(dom),
                "action": self._act("Ruptures de stock", "product.product", dom),
            }
        return res


# Libellés d'Odoo trompeurs, renommés à l'installation / mise à jour de tpt_ui.
RENAMED_ACTIONS = {
    # La liste « Commandes » du Point de Vente contient les tickets de caisse, pas les commandes clients.
    "point_of_sale.action_pos_pos_form": {"en_US": "Till tickets", "fr_FR": "Tickets de caisse"},
}


class TptUiLabels(models.AbstractModel):
    _inherit = "tpt.ui"

    @api.model
    def _tpt_rename_labels(self):
        for xmlid, names in RENAMED_ACTIONS.items():
            action = self.env.ref(xmlid, raise_if_not_found=False)
            if action:
                action.sudo().update_field_translations("name", names)
        return True
