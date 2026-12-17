#!/usr/bin/env bash
# Copie quotidienne sur le serveur : base (pg_dump) + filestore (logos, pièces jointes, PDF).
# Sans dépôt externe : c'est la sauvegarde automatique du serveur (Hetzner Backups, 7 jours)
# qui emporte chaque jour ces fichiers hors de la machine. Un dump est toujours cohérent,
# contrairement à une image disque prise pendant que PostgreSQL écrit.
# Lancé par erp-local-backup.timer (root). Rétention : KEEP_DAYS (7 par défaut).
set -euo pipefail

APP_DIR=${APP_DIR:-/opt/erp-tpt}
DEST=${BACKUP_DIR:-/var/backups/erp-tpt}
KEEP_DAYS=${KEEP_DAYS:-7}
# shellcheck disable=SC1091
set -a; . "$APP_DIR/.env"; set +a
: "${ODOO_DB_NAME:?}" "${POSTGRES_USER:?}"

COMPOSE=(docker compose -f "$APP_DIR/compose.yaml" -f "$APP_DIR/compose.server.yaml" --project-directory "$APP_DIR")
umask 077
mkdir -p "$DEST"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
TMP="$DEST/.en-cours-$STAMP"
mkdir "$TMP"
trap 'rm -rf "$TMP"' EXIT

# 1. Base : dump cohérent sans arrêter Odoo, puis contrôle de lisibilité
"${COMPOSE[@]}" exec -T db pg_dump -U "$POSTGRES_USER" -Fc "$ODOO_DB_NAME" > "$TMP/$ODOO_DB_NAME.dump"
[ -s "$TMP/$ODOO_DB_NAME.dump" ] || { echo "dump vide" >&2; exit 1; }
"${COMPOSE[@]}" exec -T db pg_restore --list < "$TMP/$ODOO_DB_NAME.dump" > /dev/null

# 2. Filestore
"${COMPOSE[@]}" exec -T odoo tar -C /var/lib/odoo/filestore -czf - "$ODOO_DB_NAME" > "$TMP/filestore.tar.gz"
gzip -t "$TMP/filestore.tar.gz"

mv "$TMP" "$DEST/$STAMP"
trap - EXIT

# 3. Rétention
find "$DEST" -mindepth 1 -maxdepth 1 -type d -name '20*' -mtime +"$KEEP_DAYS" -exec rm -rf {} +
echo "Sauvegarde $DEST/$STAMP OK ($(du -sh "$DEST/$STAMP" | cut -f1))"
