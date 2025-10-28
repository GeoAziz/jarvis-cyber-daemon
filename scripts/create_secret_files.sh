#!/usr/bin/env bash
set -eo pipefail

# Create secret files from variables in .env for local testing.
# Usage: cp .env.example .env && edit .env && ./scripts/create_secret_files.sh

ENV_FILE=.env
OUT_DIR=./secrets
mkdir -p "$OUT_DIR"

if [ ! -f "$ENV_FILE" ]; then
  echo "${ENV_FILE} not found. Copy .env.example to .env and edit it first." >&2
  exit 1
fi

echo "Creating secret files in $OUT_DIR from $ENV_FILE"

get_var() {
  local key="$1"
  # shellcheck disable=SC2016
  awk -F= -v k="$key" '$1==k {print substr($0, index($0,$2))}' "$ENV_FILE" | sed 's/^\s*//;s/\s*$//'
}

write_secret() {
  local key="$1"; local out="$2"
  val=$(get_var "$key" || true)
  if [ -n "$val" ]; then
    echo -n "$val" > "$out"
    chmod 600 "$out"
    echo "Wrote $out"
  else
    echo "Warning: $key not set in $ENV_FILE; skipping $out"
  fi
}

write_secret "REDIS_PASSWORD" "$OUT_DIR/redis_password.txt"
write_secret "MINIO_ROOT_PASSWORD" "$OUT_DIR/minio_root_password.txt"

echo "Done. Use docker-compose.secrets.yml with a secrets-capable runtime to consume these files." 
