#!/usr/bin/env bash
# Restaure une sauvegarde restic dans l'instance Odoo de CE serveur.
#   restore.sh [snapshot_id|latest] [--anonymize]
#
# - PROD (incident) : dépôt restic de la prod, sans --anonymize, avec CONFIRM_PROD_RESTORE=oui.
#   Réservé au gérant : voir docs/runbooks/sauvegarde-restauration.md.
# - STAGING : RESTIC_REPOSITORY pointe vers le dépôt « staging-feed », qui ne contient que des
#   copies DÉJÀ anonymisées par weekly-check.sh sur la prod (sans filestore). --anonymize
#   est obligatoire et réapplique l'anonymisation par sécurité. Staging ne détient jamais
#   les clés des sauvegardes de production.
set -euo pipefail

SNAPSHOT=${1:-latest}
ANONYMIZE=false
[ "${2:-}" = "--anonymize" ] && ANONYMIZE=true

APP_DIR=${APP_DIR:-/opt/erp-tpt}
SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
# shellcheck disable=SC1091
set -a; . "$APP_DIR/.env"; set +a
export RESTIC_REPOSITORY RESTIC_PASSWORD_FILE

if [ "${ERP_ENV:-}" = "prod" ]; then
  [ "$ANONYMIZE" = true ] && { echo "Anonymiser la base de PROD est interdit" >&2; exit 1; }
  [ "${CONFIRM_PROD_RESTORE:-}" = "oui" ] || { echo "Restauration en PROD : relancer avec CONFIRM_PROD_RESTORE=oui" >&2; exit 1; }
else
  [ "$ANONYMIZE" = true ] || { echo "Hors prod, la restauration doit être anonymisée : ajouter --anonymize" >&2; exit 1; }
fi

COMPOSE=(docker compose -f "$APP_DIR/compose.yaml" -f "$APP_DIR/compose.server.yaml" --project-directory "$APP_DIR")
WORK=$(mktemp -d /var/tmp/erp-restore.XXXXXX)
chmod 700 "$WORK"
trap 'rm -rf "$WORK"' EXIT

restic restore "$SNAPSHOT" --target "$WORK"
DUMP=$(find "$WORK" -name '*.dump' | head -1)
FILESTORE=$(find "$WORK" -name 'filestore.tar' | head -1)
[ -n "$DUMP" ] && [ -s "$DUMP" ] || { echo "Sauvegarde incomplète : dump absent" >&2; exit 1; }
if [ "$ANONYMIZE" != true ] && { [ -z "$FILESTORE" ] || [ ! -s "$FILESTORE" ]; }; then
  echo "Sauvegarde incomplète : filestore absent" >&2; exit 1
fi

DB=$ODOO_DB_NAME
"${COMPOSE[@]}" stop odoo
"${COMPOSE[@]}" exec -T db dropdb -U "$POSTGRES_USER" --if-exists "$DB"
"${COMPOSE[@]}" exec -T db createdb -U "$POSTGRES_USER" "$DB"
"${COMPOSE[@]}" exec -T db pg_restore -U "$POSTGRES_USER" -d "$DB" --no-owner --exit-on-error < "$DUMP"

if [ "$ANONYMIZE" = true ]; then
  "${COMPOSE[@]}" exec -T db psql -U "$POSTGRES_USER" -d "$DB" -v ON_ERROR_STOP=1 < "$SCRIPT_DIR/anonymize.sql"
fi

# Filestore : remplacé entièrement (prod). Sur staging, il n'y en a pas : les pièces jointes manquent.
if [ -n "$FILESTORE" ] && [ -s "$FILESTORE" ]; then
  "${COMPOSE[@]}" run --rm --no-deps -T --entrypoint bash odoo -c \
    "set -e; R=/var/lib/odoo/filestore/.restore; rm -rf \$R /var/lib/odoo/filestore/$DB; mkdir -p \$R; tar -C \$R -xf -; mv \$R/* /var/lib/odoo/filestore/$DB; rmdir \$R" \
    < "$FILESTORE"
fi

if [ "$ANONYMIZE" = true ]; then
  # Neutralisation Odoo : désactive serveurs mail, crons, etc.
  "${COMPOSE[@]}" run --rm --no-deps -T odoo odoo neutralize -d "$DB"
fi

"${COMPOSE[@]}" up -d odoo
echo "Restauration de $SNAPSHOT terminée (anonymisée : $ANONYMIZE)"
