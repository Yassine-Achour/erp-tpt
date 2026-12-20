{
    "name": "TPT - Facturation",
    "summary": "Timbre fiscal automatique, échéancier de paiement par facilité (traites, chèques, rappels)",
    "version": "19.0.1.0.0",
    "category": "Accounting",
    "author": "TPT",
    "license": "LGPL-3",
    "depends": ["tpt_ui", "point_of_sale", "sale_management", "sale_stock", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "security/rules.xml",
        "data/cron.xml",
        "views/installment_views.xml",
        "views/all_sales_views.xml",
        "views/account_move_views.xml",
        "views/res_company_views.xml",
        "views/res_partner_views.xml",
        "views/report_invoice.xml",
        "views/stock_picking_views.xml",
        "views/sale_order_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "tpt_facturation/static/src/pos/*",
        ],
    },
    "installable": True,
    "application": False,
}
