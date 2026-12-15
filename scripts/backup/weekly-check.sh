#!/usr/bin/env bash
# PROD uniquement, chaque semaine (timer erp-weekly-check.timer), en root.
# 1. TEST DE RESTAURATION : restaure la dernière sauvegarde restic dans une base temporaire
#    « tpt_test_restore » (même serveur, n'affecte pas la base « tpt »), vérifie qu'elle est
#    utilisable, puis la supprime.
# 2. EXPORT POUR STAGING : anonymise cette base temporaire, la neutralise, la dumpe (sans filestore)
#    et l'envoie dans le dépôt restic séparé « staging-feed » (mot de passe distinct).
# Les données en clair ne quittent jamais le serveur de prod.
set -euo pipefail

APP_DIR=${APP_DIR:-/opt/erp-tpt}
SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
# shellcheck disable=SC1091
set -a; . "$APP_DIR/.env"; set +a
[ "${ERP_ENV:-}" = "prod" ] || { echo "weekly-check.sh : prod uniquement" >&2; exit 1; }
: "${STAGING_FEED_REPOSITORY:?}" "${STAGING_FEED_PASSWORD_FILE:?}"

COMPOSE=(docker compose -f "$APP_DIR/compose.yaml" -f "$APP_DIR/compose.server.yaml" --project-directory "$APP_DIR")
TMPDB=tpt_test_restore
WORK=$(mktemp -d /var/tmp/erp-weekly.XXXXXX)
chmod 700 "$WORK"
cleanup() {
  "${COMPOSE[@]}" exec -T db dropdb -U "$POSTGRES_USER" --if-exists "$TMPDB" || true
  rm -rf "$WORK"
}
trap cleanup EXIT
trap 'cleanup; [ -n "${BACKUP_ALERT_EMAIL:-}" ] && printf "Subject: [ERP prod] ÉCHEC test de restauration\n\nVoir journalctl -u erp-weekly-check\n" | msmtp "$BACKUP_ALERT_EMAIL" || true' ERR

psql_tmp() { "${COMPOSE[@]}" exec -T db psql -U "$POSTGRES_USER" -d "$TMPDB" -v ON_ERROR_STOP=1 -tAc "$1"; }

# --- 1. Test de restauration
RESTIC_REPOSITORY=$RESTIC_REPOSITORY RESTIC_PASSWORD_FILE=$RESTIC_PASSWORD_FILE \
  restic restore latest --tag erp --target "$WORK/restore"
DUMP=$(find "$WORK/restore" -name '*.dump' | head -1)
FILESTORE=$(find "$WORK/restore" -name 'filestore.tar' | head -1)
[ -s "$DUMP" ] && [ -s "$FILESTORE" ]
tar -tf "$FILESTORE" >/dev/null                      # archive lisible

"${COMPOSE[@]}" exec -T db dropdb -U "$POSTGRES_USER" --if-exists "$TMPDB"
"${COMPOSE[@]}" exec -T db createdb -U "$POSTGRES_USER" "$TMPDB"
"${COMPOSE[@]}" exec -T db pg_restore -U "$POSTGRES_USER" -d "$TMPDB" --no-owner --exit-on-error < "$DUMP"

# Contrôles : mêmes volumes que la base vivante (à quelques écritures près), sociétés présentes
COMPANIES=$(psql_tmp "SELECT count(*) FROM res_company")
LIVE_PARTNERS=$("${COMPOSE[@]}" exec -T db psql -U "$POSTGRES_USER" -d "$ODOO_DB_NAME" -tAc "SELECT count(*) FROM res_partner")
REST_PARTNERS=$(psql_tmp "SELECT count(*) FROM res_partner")
[ "$COMPANIES" -ge 2 ]
[ "$REST_PARTNERS" -ge $(( LIVE_PARTNERS * 95 / 100 )) ]
echo "Test de restauration OK : $COMPANIES sociétés, $REST_PARTNERS contacts (base vivante : $LIVE_PARTNERS)"

# --- 2. Export anonymisé pour staging
"${COMPOSE[@]}" exec -T db psql -U "$POSTGRES_USER" -d "$TMPDB" -v ON_ERROR_STOP=1 < "$SCRIPT_DIR/anonymize.sql"
"${COMPOSE[@]}" run --rm --no-deps -T odoo odoo neutralize -d "$TMPDB"
# Contrôle : plus aucun e-mail réel
LEAK=$(psql_tmp "SELECT count(*) FROM res_partner WHERE email IS NOT NULL AND email NOT LIKE '%@example.invalid' AND id NOT IN (SELECT partner_id FROM res_company)")
[ "$LEAK" -eq 0 ] || { echo "Anonymisation incomplète ($LEAK e-mails)" >&2; exit 1; }

mkdir -p "$WORK/feed"
"${COMPOSE[@]}" exec -T db pg_dump -U "$POSTGRES_USER" -Fc "$TMPDB" > "$WORK/feed/tpt_anonymized.dump"
RESTIC_REPOSITORY=$STAGING_FEED_REPOSITORY RESTIC_PASSWORD_FILE=$STAGING_FEED_PASSWORD_FILE bash -c '
  restic snapshots >/dev/null 2>&1 || restic init
  restic backup --tag staging-feed "$0"
  restic forget --tag staging-feed --keep-last 4 --prune' "$WORK/feed"
echo "Export anonymisé pour staging OK"
