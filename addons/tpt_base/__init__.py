COMPANY_XMLIDS = ("base.main_company", "tpt_base.company_tpt_negoce")


def _load_tn_chart(env):
    """Charge le plan comptable tunisien officiel (l10n_tn) sur les deux sociétés.

    Son contenu (comptes, taxes) est revu et complété en phase 2 avec l'expert-comptable.
    try_loading règle aussi la monnaie (TND) et le pays fiscal (Tunisie).
    """
    for xmlid in COMPANY_XMLIDS:
        company = env.ref(xmlid)
        if not company.chart_template:
            env["account.chart.template"].try_loading("tn", company)


def _post_init_hook(env):
    """À l'installation : monnaie TND et plan comptable tunisien.

    Pourquoi ici : lorsque le module « account » s'installe, la société principale n'a
    pas encore de pays. Odoo programme alors le plan générique (en USD) pour la fin du
    chargement, après nos données (constaté en Odoo 19, account/models/ir_module.py).
    On remplace cette programmation par le plan tunisien pour les deux sociétés.
    """
    tnd = env.ref("base.TND")
    tnd.active = True
    companies = env.ref(COMPANY_XMLIDS[0]) | env.ref(COMPANY_XMLIDS[1])
    companies.filtered(lambda c: c.currency_id != tnd).write({"currency_id": tnd.id})

    if hasattr(env.registry, "_auto_install_template"):
        # Le plan sera chargé en fin de chargement du registre (registre complet).
        env.registry._auto_install_template = _load_tn_chart
    else:
        _load_tn_chart(env)
