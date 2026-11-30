#!/usr/bin/env bash
set -euo pipefail

# Optional source initialization.
# A will add sql/source/01_schema.sql and 02_seed.sql.
# On a fresh MySQL volume, this script applies them to payment_db.
# After changing source files, reset with:
#   docker compose down -v && docker compose up -d

for file in /sql-source/01_schema.sql /sql-source/02_seed.sql; do
  if [ -f "$file" ]; then
    echo "[init] Applying $file to ${MYSQL_DATABASE}"
    mysql --protocol=socket -uroot -p"${MYSQL_ROOT_PASSWORD}" "${MYSQL_DATABASE}" < "$file"
  fi
done
