import logging

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class PosConfig(models.Model):
    _inherit = "pos.config"

    # Connexion des caissiers par code PIN (module Point de Vente – RH) : activée par défaut.
    module_pos_hr = fields.Boolean(default=True)

    @api.model
    def _tpt_enable_cashier_login(self):
        """Active la connexion par code PIN sur les caisses existantes.

        Une caisse à la fois, dans sa société : pos_hr relit la société de la caisse à l'écriture.
        """
        for config in self.sudo().search([("module_pos_hr", "=", False)]):
            try:
                with self.env.cr.savepoint():
                    config.with_company(config.company_id).write({"module_pos_hr": True})
            except Exception as exc:  # une caisse récalcitrante ne doit pas bloquer la mise à jour
                _logger.warning("Connexion par PIN non activée sur la caisse %s : %s", config.name, exc)
        return True

    @api.model
    def _tpt_unlimit_categories(self):
        """Toutes les catégories visibles à la caisse.

        Les catégories de caisse suivent les catégories d'articles (models/catalog.py) : une caisse
        « limitée » (réglage posé par les scénarios d'exemple d'Odoo) cachait les nouveaux produits.
        Attention : la caisse filtre aussi sur la liste « catégories disponibles » quand la limite
        est décochée ; cette liste doit donc être vidée en même temps.
        """
        domain = ["|", ("limit_categories", "=", True), ("iface_available_categ_ids", "!=", False)]
        for config in self.sudo().search(domain):
            try:
                with self.env.cr.savepoint():
                    config.with_company(config.company_id).write({"limit_categories": False})
            except Exception as exc:  # noqa: BLE001
                _logger.warning("Caisse %s : catégories toujours limitées (%s)", config.name, exc)
        return True

    def write(self, vals):
        # Limite décochée = liste des catégories disponibles vidée (sinon la caisse filtre encore dessus).
        if vals.get("limit_categories") is False and "iface_available_categ_ids" not in vals:
            vals = dict(vals, iface_available_categ_ids=[(5, 0, 0)])
        return super().write(vals)
