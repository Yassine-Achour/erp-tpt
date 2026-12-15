#!/usr/bin/env python3
"""Rend /etc/odoo/odoo.conf à partir du gabarit et des variables d'environnement.

Les secrets ne sont jamais écrits dans l'image : seulement au démarrage du conteneur,
dans un fichier lisible par l'utilisateur odoo uniquement.
"""
import os
import re
import string
import sys
from pathlib import Path

TEMPLATE = Path("/etc/odoo/odoo.conf.tmpl")
TARGET = Path("/etc/odoo/odoo.conf")
OCA_ROOT = Path("/mnt/oca")
ADDONS = ["/usr/lib/python3/dist-packages/odoo/addons", "/mnt/tpt-addons"]

REQUIRED = ["POSTGRES_USER", "POSTGRES_PASSWORD", "ODOO_DB_NAME", "ODOO_ADMIN_PASSWD"]
DEFAULTS = {
    "DB_HOST": "db",
    "ODOO_WORKERS": "0",
    "ODOO_MAX_CRON_THREADS": "1",
    "ODOO_QUEUE_JOB_CHANNELS": "root:2",
    "ODOO_PROXY_MODE": "True",
    # Par processus Odoo. Défauts adaptés au serveur partagé de 4 Go (2 workers).
    "ODOO_LIMIT_MEMORY_SOFT": str(640 * 1024 * 1024),
    "ODOO_LIMIT_MEMORY_HARD": str(800 * 1024 * 1024),
    "SMTP_SERVER": "False",
    "SMTP_PORT": "587",
    "SMTP_USER": "False",
    "SMTP_PASSWORD": "False",
    "SMTP_SSL": "True",
    "EMAIL_FROM": "False",
}


def addons_path() -> str:
    oca = sorted(str(p) for p in OCA_ROOT.iterdir() if p.is_dir()) if OCA_ROOT.exists() else []
    return ",".join(ADDONS + oca)


def main() -> int:
    if "--print-addons-path" in sys.argv:
        print(addons_path())
        return 0
    env = {**DEFAULTS, **{k: v for k, v in os.environ.items() if v != ""}}
    missing = [k for k in REQUIRED if not env.get(k)]
    if missing:
        print(f"render_config: variables manquantes : {', '.join(missing)}", file=sys.stderr)
        return 1
    for key in ("ODOO_ADMIN_PASSWD", "POSTGRES_PASSWORD"):
        if env[key].startswith("change-me") and env.get("ERP_ENV", "dev") != "dev":
            print(f"render_config: {key} a encore sa valeur d'exemple", file=sys.stderr)
            return 1
    env["ADDONS_PATH"] = addons_path()
    # Le nom de base sert aussi de dbfilter exact : une seule base visible.
    env["DB_FILTER"] = "^" + re.escape(env["ODOO_DB_NAME"]) + "$"
    content = string.Template(TEMPLATE.read_text()).substitute(env)
    TARGET.write_text(content)
    TARGET.chmod(0o600)
    return 0


if __name__ == "__main__":
    sys.exit(main())
