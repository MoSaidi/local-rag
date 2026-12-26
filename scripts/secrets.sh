#!/usr/bin/env bash
set -eu
umask 077
dir=".local/${SECRETS_DIR:-secrets}"
mkdir -p .local/models ".local/${CONTROL_DIR:-control}" "$dir"
chmod 755 ".local/${CONTROL_DIR:-control}"
for k in postgres rag worker session admin metrics grafana; do
  f="$dir/$k"
  if [ ! -e "$f" ]; then openssl rand -hex 32 > "$f"; fi
  test -s "$f" || exit 1
done
echo "Initial admin password file is $dir/admin"
