{
    "name": "TPT - Interface simplifiée",
    "summary": "Menu latéral par rôle et tableau de bord en dinars",
    "version": "19.0.1.0.0",
    "category": "Hidden",
    "author": "TPT",
    "license": "LGPL-3",
    "depends": ["tpt_base"],
    "data": [
        "views/dashboard.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "tpt_ui/static/src/**/*",
        ],
    },
    "post_init_hook": "_post_init_hook",
    "installable": True,
    "application": False,
}
