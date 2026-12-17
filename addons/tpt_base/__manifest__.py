{
    "name": "TPT — Socle",
    "summary": "Sociétés TPT / TPT Négoce, rôles, 2FA obligatoire, journal d'audit",
    "version": "19.0.1.0.0",
    "category": "Hidden",
    "author": "TPT",
    "license": "LGPL-3",
    "depends": [
        "base_setup",
        "contacts",
        "sale_management",
        "purchase",
        "stock",
        "account",
        "l10n_tn",
        "point_of_sale",
        "hr",  # employés : connexion des caissiers par code PIN (pos_hr s'installe seul)
        "auth_totp_mail",
        "auth_password_policy",
        # OCA
        "queue_job",
        "auditlog",
    ],
    "data": [
        "data/companies.xml",
        "data/config_parameters.xml",
        "security/roles.xml",
        "data/auditlog_rules.xml",
    ],
    "post_init_hook": "_post_init_hook",
    "installable": True,
    "application": False,
}
