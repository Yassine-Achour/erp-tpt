{
    "name": "TPT - Interface simplifiée",
    "summary": "Menu latéral par rôle et tableau de bord en dinars",
    "version": "19.0.1.0.0",
    "category": "Hidden",
    "author": "TPT",
    "license": "LGPL-3",
    "depends": ["tpt_base"],
    "data": [
        "security/ir.model.access.csv",
        "views/dashboard.xml",
        "views/partner.xml",
        "views/actions.xml",
        "views/help.xml",
        "views/pos_session.xml",
        "views/company_stamp.xml",
        "views/product_sheet.xml",
        "views/catalog.xml",
    ],
    "assets": {
        "web._assets_primary_variables": [
            ("prepend", "tpt_ui/static/src/variables/primary_variables.scss"),
        ],
        "web.assets_backend": [
            "tpt_ui/static/src/sidebar/*",
            "tpt_ui/static/src/dashboard/*",
            "tpt_ui/static/src/theme/*",
            "tpt_ui/static/src/help/*",
            "tpt_ui/static/src/report/*",
            "tpt_ui/static/src/product_sheet/*",
        ],
        "point_of_sale._assets_pos": [
            "tpt_ui/static/src/pos/*",
        ],
    },
    "post_init_hook": "_post_init_hook",
    "installable": True,
    "application": False,
}
