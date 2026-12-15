#!/bin/bash
# Rend la configuration à partir de l'environnement, puis passe la main
# à l'entrypoint officiel d'Odoo (attente de PostgreSQL, etc.).
set -euo pipefail
python3 /usr/local/bin/render_config.py
# L'entrypoint officiel ajoute --db_host/--db_user/--db_password depuis HOST/USER/PASSWORD :
export HOST="${DB_HOST:-db}" USER="${POSTGRES_USER}" PASSWORD="${POSTGRES_PASSWORD}"
exec /entrypoint.sh "$@"
