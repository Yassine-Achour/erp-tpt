import logging

from odoo import api, models

_logger = logging.getLogger(__name__)

# Entrepôt de chaque société : (nom, code court utilisé dans les références WH/OUT/…)
WAREHOUSES = {
    "base.main_company": ("TPT", "WH"),
    "tpt_base.company_tpt_negoce": ("TPT Négoce", "TPTN"),
}


class ResCompany(models.Model):
    _inherit = "res.company"

    @api.model
    def _tpt_ensure_warehouses(self):
        """Chaque société a son entrepôt (sans lui : « Vous devez définir un entrepôt » sur les commandes).

        Odoo ne crée l'entrepôt que pour la première société de la base. Appelé à chaque
        installation / mise à jour de tpt_base : ne crée que ce qui manque, renomme « My Company ».
        """
        Warehouse = self.env["stock.warehouse"].sudo()
        for xmlid, (name, code) in WAREHOUSES.items():
            company = self.env.ref(xmlid, raise_if_not_found=False)
            if not company:
                continue
            existing = Warehouse.with_context(active_test=False).search([("company_id", "=", company.id)])
            if not existing:
                Warehouse.with_company(company).create({
                    "name": name,
                    "code": code,
                    "company_id": company.id,
                    "partner_id": company.partner_id.id,
                })
            else:
                # Renommage cosmétique (« My Company » -> nom de la société) : ne doit jamais bloquer.
                for wh in existing.filtered(lambda w: w.name == "My Company"):
                    try:
                        with self.env.cr.savepoint():
                            wh.write({"name": name})
                    except Exception as exc:  # noqa: BLE001
                        _logger.warning("Entrepôt %s non renommé : %s", wh.id, exc)
            # Devis déjà créés sans entrepôt (avant ce correctif) : on leur donne celui de leur société.
            warehouse = Warehouse.search([("company_id", "=", company.id)], limit=1)
            orders = self.env["sale.order"].sudo().search([
                ("company_id", "=", company.id),
                ("warehouse_id", "=", False),
                ("state", "in", ("draft", "sent")),
            ])
            if warehouse and orders:
                orders.write({"warehouse_id": warehouse.id})
        return True
