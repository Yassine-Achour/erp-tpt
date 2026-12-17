# Génère les fichiers d'écran d'Odoo (CSS/JS) juste après une mise à jour, pour que le premier
# utilisateur n'attende pas leur construction. Lancé par deploy.sh via « odoo shell » (stdin).
import time

for name in ("web.assets_web", "web.assets_frontend", "point_of_sale.assets_prod"):
    start = time.time()
    try:
        bundle = env["ir.qweb"]._get_asset_bundle(name, css=True, js=True)  # noqa: F821 (env fourni par odoo shell)
        bundle.css()
        bundle.js()
        print(f"Préchauffé : {name} ({time.time() - start:.1f} s)")
    except Exception as exc:  # un échec ici ne doit pas bloquer le déploiement
        print(f"Préchauffage impossible : {name} : {exc}")
env.cr.commit()  # noqa: F821
