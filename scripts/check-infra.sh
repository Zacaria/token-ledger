#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
terraform fmt -check -recursive infra
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export TF_PLUGIN_CACHE_DIR="${TF_PLUGIN_CACHE_DIR:-$tmp/plugins}"
mkdir -p "$TF_PLUGIN_CACHE_DIR"
for stack in bootstrap app; do
  export TF_DATA_DIR="$tmp/$stack"
  terraform -chdir="infra/$stack" init -backend=false -input=false -lockfile=readonly
  terraform -chdir="infra/$stack" validate
  if [[ "$stack" == app ]]; then terraform -chdir=infra/app test; fi
done
