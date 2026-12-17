#!/usr/bin/env bash
# Déploie le commit <sha> sur CE serveur (staging ou prod). Appelé par le runner GitHub
# (utilisateur « deploy ») depuis .github/workflows/deploy.yml. Jamais à la main en prod.
set -euo pipefail

SHA=${1:?commit requis}
APP_DIR=${APP_DIR:-/opt/erp-tpt}
cd "$APP_DIR"

# 1. Fichiers du dépôt (compose, scripts, Caddyfile) au commit déployé
git fetch --quiet origin "$SHA"
git checkout --quiet --force "$SHA"

# 2. Image correspondante (.env chargé AVANT de fixer ERP_IMAGE, sinon il l'écraserait)
# shellcheck disable=SC1091
set -a; . ./.env; set +a
REPO=$(git config --get remote.origin.url | sed -E 's#.*github.com[:/](.+)\.git$#\1#; s#.*github.com[:/](.+)$#\1#' | tr 'A-Z' 'a-z')
export ERP_IMAGE="ghcr.io/$REPO:$SHA"
# Image publique : la connexion à ghcr.io n'est faite que si un jeton est fourni (runner GitHub).
if [ -n "${GHCR_TOKEN:-}" ]; then
  echo "$GHCR_TOKEN" | docker login ghcr.io -u deploy --password-stdin >/dev/null
fi
COMPOSE=(docker compose -f compose.yaml -f compose.server.yaml)
"${COMPOSE[@]}" pull odoo

# 3. Mise à jour des modules (Odoo arrêté pendant l'opération)
"${COMPOSE[@]}" stop odoo
# Modules maison : installés s'ils sont nouveaux (-i), mis à jour sinon (-u).
MODULES="tpt_base tpt_ui tpt_facturation"
INSTALL=""; UPDATE=""
for m in $MODULES; do
  STATE=$("${COMPOSE[@]}" exec -T db psql -U "$POSTGRES_USER" -d "$ODOO_DB_NAME" -tAc \
    "SELECT state FROM ir_module_module WHERE name = '$m'" 2>/dev/null || true)
  if [ "$STATE" = "installed" ]; then UPDATE="$UPDATE,$m"; else INSTALL="$INSTALL,$m"; fi
done
ARGS=()
[ -n "$INSTALL" ] && ARGS+=(-i "${INSTALL#,}")
[ -n "$UPDATE" ] && ARGS+=(-u "${UPDATE#,}")
"${COMPOSE[@]}" run --rm -T odoo odoo -d "$ODOO_DB_NAME" "${ARGS[@]}" --stop-after-init --no-http

# 3 bis. Fichiers d'écran (CSS/JS) générés tout de suite : pas d'attente pour le premier utilisateur.
"${COMPOSE[@]}" run --rm -T odoo odoo shell -d "$ODOO_DB_NAME" --no-http --log-level=warn < scripts/server/warm_assets.py || true

# 4. Redémarrage et contrôle de santé
"${COMPOSE[@]}" up -d --remove-orphans
for _ in $(seq 1 30); do
  if curl -fsS "https://$ERP_DOMAIN/web/health" >/dev/null; then
    sed -i "s#^ERP_IMAGE=.*#ERP_IMAGE=$ERP_IMAGE#" .env
    echo "Déployé : $SHA"; exit 0
  fi
  sleep 5
done
echo "Odoo ne répond pas après déploiement de $SHA" >&2
exit 1
