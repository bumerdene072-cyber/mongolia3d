#!/usr/bin/env bash
# Run locally on a trusted host. Never upload unencrypted visitor information to GitHub.
set -euo pipefail
: "${PGDATABASE:?Set PGDATABASE to your approved PostgreSQL connection target}"
: "${BACKUP_DIR:?Set BACKUP_DIR to a protected local directory}"
: "${AGE_RECIPIENT:?Set your age public encryption key}"
umask 077
mkdir -p "$BACKUP_DIR"
out="$BACKUP_DIR/mongolia3d-$(date -u +%Y%m%dT%H%M%SZ).dump.age"
trap 'rm -f "$out.partial"' EXIT
pg_dump --format=custom --no-owner --no-acl --schema=public | age -r "$AGE_RECIPIENT" -o "$out.partial"
mv "$out.partial" "$out"
sha256sum "$out" > "$out.sha256"
printf 'Encrypted backup: %s\n' "$out"
