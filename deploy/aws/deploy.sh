#!/usr/bin/env bash
# Fetch the latest code from GitHub, build and (re)start the API. Run after every push. Safe to run again.
#   ./deploy.sh            # pull + deploy
#   ./deploy.sh --no-pull  # deploy what is already on the server
set -euo pipefail
cd "$(dirname "$0")"
[[ -f .env.production ]] || { echo "Missing .env.production: run ./configure.sh first."; exit 1; }
DC="docker compose --env-file .env.production"
API_DOMAIN="$(grep -E '^API_DOMAIN=' .env.production | cut -d= -f2-)"

if [[ "${1:-}" != "--no-pull" ]]; then
  echo "== Latest code from GitHub"
  git -C ../.. pull --ff-only
fi

echo "== Building the image (first time takes 5 to 15 minutes)"
$DC build

echo "== Database"
$DC up -d postgres redis
$DC run --rm api python manage.py migrate --noinput

if [[ -f import/store-data.json ]]; then
  echo "== Catalogue import (skipped automatically if the shop already has products)"
  $DC run --rm api python manage.py import_store /import || echo "   (not imported: see the message above)"
fi

echo "== Starting everything"
$DC up -d --remove-orphans

echo "== Waiting for the API"
for i in $(seq 1 60); do
  if $DC exec -T api curl -fsS http://127.0.0.1:8000/api/v1/health/ >/dev/null 2>&1; then echo "   API healthy"; break; fi
  sleep 3
  [[ $i -eq 60 ]] && { echo "API did not become healthy. Logs: $DC logs --tail=80 api"; exit 1; }
done
$DC exec -T api python manage.py shell -c "from apps.cms.revalidation import request_storefront_revalidation as r; r()" >/dev/null 2>&1 || true
docker image prune -f >/dev/null 2>&1 || true

echo
echo "API live at https://${API_DOMAIN}/api/v1/health/  (the HTTPS certificate can take a minute on first start)"
echo "Logs:   $DC logs -f --tail=50 api worker"
