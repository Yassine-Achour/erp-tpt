from . import models


def _post_init_hook(env):
    """Tableau de bord TPT comme page d'accueil de tous les utilisateurs internes."""
    action = env.ref("tpt_ui.action_dashboard")
    env["ir.default"].set("res.users", "action_id", action.id)
    users = env["res.users"].with_context(active_test=False).search([("share", "=", False)])
    users.filtered(lambda u: not u.action_id).write({"action_id": action.id})
