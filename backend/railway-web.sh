#!/bin/sh
set -eu
schema=${RELEASE_SCHEMA:-ledger_${RAILWAY_GIT_COMMIT_SHA:?Set RELEASE_SCHEMA for a CLI upload}}
export DB_USER="${schema}_web"
export DB_PASSWORD="${RUNTIME_PASSWORD:?Set a separate web password}"
unset RUNTIME_PASSWORD
exec gunicorn ledger.wsgi:application --bind "[::]:${PORT:-8000}" --workers 2 --access-logfile -
