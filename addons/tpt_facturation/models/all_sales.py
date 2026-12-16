from odoo import fields, models, tools

SOURCES = [
    ("order", "Commande (devis confirmé)"),
    ("pos", "Ticket de caisse"),
    ("invoice", "Facture directe"),
]


class TptAllSales(models.Model):
    """Toutes les ventes en une liste : commandes confirmées, tickets de caisse et factures directes.

    Vue SQL en lecture seule. Chaque vente n'apparaît qu'une fois : une facture issue d'une commande
    ou d'un ticket est comptée avec sa commande / son ticket, pas une seconde fois.
    « Payé » et « Reste dû » viennent des factures validées (ou du ticket s'il n'est pas facturé).
    """

    _name = "tpt.all.sales"
    _description = "Toutes les ventes"
    _auto = False
    _order = "date desc, id desc"
    _rec_name = "reference"

    date = fields.Datetime("Date", readonly=True)
    reference = fields.Char("Référence", readonly=True)
    source = fields.Selection(SOURCES, "Origine", readonly=True)
    partner_id = fields.Many2one("res.partner", "Client", readonly=True)
    user_id = fields.Many2one("res.users", "Vendeur", readonly=True)
    company_id = fields.Many2one("res.company", "Société", readonly=True)
    currency_id = fields.Many2one("res.currency", "Devise", readonly=True)
    amount_total = fields.Monetary("Total", readonly=True)
    amount_paid = fields.Monetary("Payé", readonly=True)
    amount_due = fields.Monetary("Reste dû", readonly=True)
    invoiced = fields.Boolean("Facturée", readonly=True)
    res_model = fields.Char(readonly=True)
    res_id = fields.Integer(readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute(f"""
            CREATE OR REPLACE VIEW {self._table} AS (
                -- 1. Commandes clients confirmées
                SELECT
                    so.id * 10 + 1 AS id,
                    so.date_order AS date,
                    so.name AS reference,
                    'order' AS source,
                    so.partner_id,
                    so.user_id,
                    so.company_id,
                    so.currency_id,
                    -- Total : celui de la commande, ou celui des factures s'il est plus grand (timbre fiscal).
                    GREATEST(so.amount_total, COALESCE(inv.invoiced, 0)) AS amount_total,
                    COALESCE(inv.paid, 0) AS amount_paid,
                    GREATEST(so.amount_total, COALESCE(inv.invoiced, 0)) - COALESCE(inv.paid, 0) AS amount_due,
                    inv.paid IS NOT NULL AS invoiced,
                    'sale.order' AS res_model,
                    so.id AS res_id
                FROM sale_order so
                LEFT JOIN LATERAL (
                    SELECT SUM(m.amount_total - m.amount_residual) AS paid, SUM(m.amount_total) AS invoiced
                    FROM account_move m
                    WHERE m.state = 'posted' AND m.move_type = 'out_invoice' AND m.id IN (
                        SELECT aml.move_id
                        FROM sale_order_line sol
                        JOIN sale_order_line_invoice_rel rel ON rel.order_line_id = sol.id
                        JOIN account_move_line aml ON aml.id = rel.invoice_line_id
                        WHERE sol.order_id = so.id
                    )
                ) inv ON TRUE
                WHERE so.state = 'sale'

                UNION ALL

                -- 2. Tickets de caisse (payés, facturés ou non)
                SELECT
                    po.id * 10 + 2,
                    po.date_order,
                    COALESCE(po.pos_reference, po.name),
                    'pos',
                    po.partner_id,
                    po.user_id,
                    po.company_id,
                    rc.currency_id,
                    po.amount_total,
                    CASE WHEN m.id IS NOT NULL THEN m.amount_total - m.amount_residual ELSE po.amount_paid END,
                    CASE WHEN m.id IS NOT NULL THEN m.amount_residual ELSE po.amount_total - po.amount_paid END,
                    m.id IS NOT NULL,
                    'pos.order',
                    po.id
                FROM pos_order po
                JOIN res_company rc ON rc.id = po.company_id
                LEFT JOIN account_move m ON m.id = po.account_move AND m.state = 'posted'
                WHERE po.state IN ('paid', 'done', 'invoiced') AND po.amount_total > 0

                UNION ALL

                -- 3. Factures créées directement (ni commande, ni ticket)
                SELECT
                    m.id * 10 + 3,
                    COALESCE(m.invoice_date, m.date)::timestamp,
                    m.name,
                    'invoice',
                    m.commercial_partner_id,
                    m.invoice_user_id,
                    m.company_id,
                    m.currency_id,
                    m.amount_total,
                    m.amount_total - m.amount_residual,
                    m.amount_residual,
                    TRUE,
                    'account.move',
                    m.id
                FROM account_move m
                WHERE m.move_type = 'out_invoice' AND m.state = 'posted'
                  AND NOT EXISTS (SELECT 1 FROM pos_order po WHERE po.account_move = m.id)
                  AND NOT EXISTS (
                      SELECT 1 FROM account_move_line aml
                      JOIN sale_order_line_invoice_rel rel ON rel.invoice_line_id = aml.id
                      WHERE aml.move_id = m.id
                  )
            )
        """)

    def action_open_source(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": self.res_model,
            "res_id": self.res_id,
            "view_mode": "form",
            "views": [(False, "form")],
        }
