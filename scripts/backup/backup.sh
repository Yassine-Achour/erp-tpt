#!/usr/bin/env bash
# Sauvegarde quotidienne : base PostgreSQL (pg_dump format custom) + filestore Odoo,
# chiffrées par restic et envoyées sur la Storage Box Hetzner (autre datacenter).
# Lancé par le timer systemd erp-backup.timer (root). Rien n'est gardé en clair hors du serveur.
set -euo pipefail

APP_DIR=${APP_DIR:-/opt/erp-tpt}
# shellcheck disable=SC1091
set -a; . "$APP_DIR/.env"; set +a
: "${RESTIC_REPOSITORY:?}" "${RESTIC_PASSWORD_FILE:?}" "${ODOO_DB_NAME:?}" "${POSTGRES_USER:?}"
export RESTIC_REPOSITORY RESTIC_PASSWORD_FILE

COMPOSE=(docker compose -f "$APP_DIR/compose.yaml" -f "$APP_DIR/compose.server.yaml" --project-directory "$APP_DIR")
WORK=$(mktemp -d /var/tmp/erp-backup.XXXXXX)
chmod 700 "$WORK"
trap 'rm -rf "$WORK"' EXIT

notify_failure() {
  [ -n "${BACKUP_ALERT_EMAIL:-}" ] && printf 'Subject: [ERP %s] ÉCHEC sauvegarde\n\nVoir journalctl -u erp-backup sur %s\n' \
    "${ERP_ENV:-?}" "$(hostname)" | msmtp "$BACKUP_ALERT_EMAIL" || true
}
trap 'notify_failure; rm -rf "$WORK"' ERR

STAMP=$(date -u +%Y%m%dT%H%M%SZ)

# 1. Base : dump cohérent sans arrêter Odoo
"${COMPOSE[@]}" exec -T db pg_dump -U "$POSTGRES_USER" -Fc "$ODOO_DB_NAME" > "$WORK/$ODOO_DB_NAME.dump"
[ -s "$WORK/$ODOO_DB_NAME.dump" ] || { echo "dump vide" >&2; exit 1; }

# 2. Filestore (pièces jointes, PDF)
"${COMPOSE[@]}" exec -T odoo tar -C /var/lib/odoo/filestore -cf - "$ODOO_DB_NAME" > "$WORK/filestore.tar"

# 3. Envoi chiffré (restic chiffre côté client avec RESTIC_PASSWORD_FILE)
restic snapshots >/dev/null 2>&1 || restic init
restic backup --tag erp --tag "${ERP_ENV:-prod}" --host "$(hostname)" "$WORK"

# 4. Rétention : 7 quotidiennes, 4 hebdomadaires, 12 mensuelles
restic forget --tag erp --keep-daily 7 --keep-weekly 4 --keep-monthly 12 --prune

# 5. Vérification d'intégrité partielle (5 % des données lues chaque jour)
restic check --read-data-subset=5%

echo "Sauvegarde $STAMP OK"
