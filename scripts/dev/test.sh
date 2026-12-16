#!/usr/bin/env bash
# Lance les tests des modules maison dans une base jetable (local ou CI).
#   scripts/dev/test.sh [modules]      (défaut : tpt_base,tpt_ui,tpt_facturation)
set -euo pipefail
# Git Bash (Windows) convertit les arguments « /xxx » en chemins Windows : désactivé ici.
export MSYS_NO_PATHCONV=1
cd "$(dirname "$0")/../.."

MODULES=${1:-tpt_base,tpt_ui,tpt_facturation}
TESTDB=tpt_test_ci
[ -f .env ] || cp .env.example .env
COMPOSE=(docker compose -f compose.yaml -f compose.dev.yaml)
LOG=$(mktemp)
trap 'rm -f "$LOG"; "${COMPOSE[@]}" exec -T db dropdb -U "${POSTGRES_USER:-odoo}" --if-exists "$TESTDB" >/dev/null 2>&1 || true' EXIT

"${COMPOSE[@]}" build odoo
"${COMPOSE[@]}" up -d --wait db
# Base jetable toujours repartie de zéro (une exécution interrompue peut en laisser une).
"${COMPOSE[@]}" exec -T db dropdb -U "${POSTGRES_USER:-odoo}" --if-exists "$TESTDB"

TAGS=$(echo "$MODULES" | sed 's/\([^,]*\)/\/\1/g')
set +e
"${COMPOSE[@]}" run --rm -T odoo odoo -d "$TESTDB" -i "$MODULES" \
  --test-enable --test-tags "$TAGS" --stop-after-init --log-level=test 2>&1 | tee "$LOG"
RC=${PIPESTATUS[0]}
set -e

# Odoo peut sortir en 0 malgré une erreur de chargement : on vérifie aussi le journal.
if [ "$RC" -ne 0 ] || grep -qE " (ERROR|CRITICAL) |FAIL:|Traceback" "$LOG"; then
  echo "ÉCHEC des tests (code $RC)" >&2
  exit 1
fi
# Aucun test exécuté = échec (module non réinstallé, mauvais tag...).
if grep -qE " 0 failed, 0 error\(s\) of 0 tests" "$LOG"; then
  echo "ÉCHEC : aucun test exécuté" >&2
  exit 1
fi
grep -E "tests? (when loading|ran|in)|[0-9]+ post-tests" "$LOG" | tail -3 || true
echo "Tests OK"
