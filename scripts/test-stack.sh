#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
./scripts/test-release.sh
export RELEASE_SCHEMA=ledger_local
project="ledger-ci-$(date +%s)-$$"
dc=(docker compose -p "$project" -f compose.yaml -f compose.ci.yaml)
trap '"${dc[@]}" down -v --rmi local --remove-orphans' EXIT
"${dc[@]}" build
"${dc[@]}" up -d --wait app || { "${dc[@]}" logs --tail=80; exit 1; }
"${dc[@]}" run --rm backend-test sh -ec '
  ruff check --no-cache .
  ruff format --check --no-cache .
  python manage.py makemigrations --check --dry-run
  python -m unittest discover -s tests -v
'
"${dc[@]}" run --rm --no-deps browser-test sh -ec 'npx --no-install prettier --check src tests && npm test -- --testTimeout=20000'
"${dc[@]}" run --rm --no-deps browser-test npm run e2e

if [[ -n "${VERIFIED_IMAGE_TAG:-}" ]]; then
  [[ "$VERIFIED_IMAGE_TAG" =~ ^[0-9a-f]{40}$ ]]
  image=$(docker inspect --format '{{.Image}}' "$("${dc[@]}" ps -q app)")
  docker tag "$image" "token-ledger-ci-app:$VERIFIED_IMAGE_TAG"
fi
