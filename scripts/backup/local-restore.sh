#!/usr/bin/env bash
# Restaure une copie faite par local-backup.sh (base + filestore) dans l'ERP de CE serveur.
#   local-restore.sh            -> liste les copies disponibles
#   CONFIRM_RESTORE=oui local-restore.sh 20261218T030000Z
# Avant d'écraser quoi que ce soit, l'état actuel est lui-même sauvegardé (copie « avant-restauration »).
set -euo pipefail

APP_DIR=${APP_DIR:-/opt/erp-tpt}
DEST=${BACKUP_DIR:-/var/backups/erp-tpt}
SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
# shellcheck disable=SC1091
set -a; . "$APP_DIR/.env"; set +a
DB=${ODOO_DB_NAME:?}

  echo "Copies disponibles :"
  found=0
  for d in "$DEST"/20*/; do [ -d "$d" ] && { basename "$d"; found=1; }; done
  [ "$found" -eq 1 ] || echo "(aucune)"
  exit 0
  echo "Copies disponibles :"; ls -1 "$DEST" | grep '^20' || echo "(aucune)"; exit 0
fi
SRC="$DEST/$1"
[ -s "$SRC/$DB.dump" ] && [ -s "$SRC/filestore.tar.gz" ] || { echo "Copie incomplète ou introuvable : $SRC" >&2; exit 1; }
[ "${CONFIRM_RESTORE:-}" = "oui" ] || { echo "Cela remplace TOUTES les données actuelles de l'ERP par celles du $1. Relancer avec CONFIRM_RESTORE=oui" >&2; exit 1; }

# Filet de sécurité : copie de l'état actuel
BACKUP_DIR="$DEST/avant-restauration" KEEP_DAYS=30 "$SCRIPT_DIR/local-backup.sh"

COMPOSE=(docker compose -f "$APP_DIR/compose.yaml" -f "$APP_DIR/compose.server.yaml" --project-directory "$APP_DIR")
"${COMPOSE[@]}" stop odoo
"${COMPOSE[@]}" exec -T db dropdb -U "$POSTGRES_USER" --if-exists "$DB"
"${COMPOSE[@]}" exec -T db createdb -U "$POSTGRES_USER" "$DB"
"${COMPOSE[@]}" exec -T db pg_restore -U "$POSTGRES_USER" -d "$DB" --no-owner --exit-on-error < "$SRC/$DB.dump"
"${COMPOSE[@]}" run --rm --no-deps -T --entrypoint bash odoo -c \
  "set -e; R=/var/lib/odoo/filestore/.restore; rm -rf \$R; mkdir -p \$R; tar -C \$R -xzf -; rm -rf /var/lib/odoo/filestore/$DB; mv \$R/$DB /var/lib/odoo/filestore/$DB; rmdir \$R" \
  < "$SRC/filestore.tar.gz"
"${COMPOSE[@]}" up -d odoo
echo "Restauration du $1 terminée"
