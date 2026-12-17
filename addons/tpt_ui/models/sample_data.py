import logging

from odoo import api, fields, models

_logger = logging.getLogger(__name__)

# Données d'exemple d'Odoo (« Charger l'exemple » de la caisse, scénarios de boutique) :
# elles portent un identifiant interne des modules « product » ou « point_of_sale ».
SAMPLE_MODULES = ("product", "point_of_sale")

# Enregistrements techniques à garder : créés par Odoo à l'installation, la caisse et les ventes en ont besoin.
PROTECTED_XMLIDS = {
    "point_of_sale.product_product_tip_product_template",  # Pourboires
    "pos_sale.default_downpayment_product_product_template",  # Acompte
    "product.product_category_goods",
    "product.product_category_services",
    "product.product_category_expenses",
    "product.product_category_all",
    "point_of_sale.product_category_food",
}


class TptSampleData(models.TransientModel):
    _name = "tpt.sample.data.wizard"
    _description = "Supprimer les données d'exemple"

    summary = fields.Text("Ce qui sera supprimé", readonly=True, default=lambda self: self._summary_text())
    product_count = fields.Integer(readonly=True, default=lambda self: len(self._sample_records()["product.template"]))

    @api.model
    def _sample_records(self):
        """{modèle: enregistrements d'exemple}, hors enregistrements techniques et produits spéciaux de caisse."""
        Data = self.env["ir.model.data"].sudo()
        result = {}
        for model in ("product.combo", "product.template", "pos.category", "product.category"):
            if model not in self.env.registry:
                result[model] = None
                continue
            xmlids = Data.search([("model", "=", model), ("module", "in", SAMPLE_MODULES)])
            ids = [x.res_id for x in xmlids if f"{x.module}.{x.name}" not in PROTECTED_XMLIDS]
            records = self.env[model].sudo().with_context(active_test=False).browse(ids).exists()
            result[model] = records
        # Produits réservés par une caisse (pourboire, acompte, remise…) : jamais touchés.
        special = self.env["product.product"]
        for config in self.env["pos.config"].sudo().with_context(active_test=False).search([]):
            for fname, field in config._fields.items():
                if field.type == "many2one" and field.comodel_name == "product.product":
                    special |= config[fname]
        result["product.template"] -= special.product_tmpl_id
        return result

    @api.model
    def _summary_text(self):
        records = self._sample_records()
        lines = []
        labels = {
            "product.template": "Articles d'exemple",
            "product.combo": "Menus combinés d'exemple",
            "pos.category": "Catégories de caisse d'exemple",
            "product.category": "Catégories d'articles d'exemple",
        }
        for model, label in labels.items():
            recs = records.get(model)
            if recs:
                names = ", ".join(recs.mapped("display_name")[:40])
                more = f" … (+{len(recs) - 40})" if len(recs) > 40 else ""
                lines.append(f"{label} ({len(recs)}) : {names}{more}")
        if lines and self._open_sessions():
            lines.insert(0, "⚠ Une caisse est ouverte : Odoo refuse alors de supprimer les catégories de caisse. "
                            "Fermez d'abord les caisses (☰ > Fermer la caisse), puis revenez ici.")
        return "\n\n".join(lines) or "Aucune donnée d'exemple : rien à supprimer."

    def action_remove(self):
        """Supprime les données d'exemple ; un article déjà utilisé (vente, stock) est archivé à la place."""
        records = self._sample_records()
        deleted, archived, kept = 0, 0, []
        for model in ("product.combo", "product.template", "pos.category", "product.category"):
            for rec in records.get(model) or []:
                try:
                    with self.env.cr.savepoint():
                        rec.unlink()
                    deleted += 1
                except Exception:  # noqa: BLE001 - déjà utilisé : on archive si possible
                    try:
                        with self.env.cr.savepoint():
                            if "active" in rec._fields:
                                rec.write({"active": False})
                                archived += 1
                            else:
                                kept.append(rec.display_name)
                    except Exception as exc:  # noqa: BLE001
                        kept.append(rec.display_name)
                        _logger.warning("Donnée d'exemple non supprimée (%s %s) : %s", model, rec.id, exc)
        message = f"{deleted} supprimé(s)"
        if archived:
            message += f", {archived} archivé(s) car déjà utilisé(s)"
        if kept:
            message += f", {len(kept)} gardé(s) : {', '.join(kept[:10])}"
            if self._open_sessions():
                message += " (fermez les caisses ouvertes puis relancez pour les catégories)"
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": "Données d'exemple",
                "message": message + ". Dans la caisse : ☰ > « Recharger les données ».",
                "type": "success",
                "sticky": True,
                "next": {"type": "ir.actions.act_window_close"},
            },
        }

    @api.model
    def _open_sessions(self):
        return self.env["pos.session"].sudo().search_count([("state", "!=", "closed")])
