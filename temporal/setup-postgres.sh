#!/bin/sh
# Creates Temporal's two databases the first time, and updates their tables after an upgrade.
set -eu

for name in temporal temporal_visibility; do
  tool() {
    temporal-sql-tool --plugin postgres12 --ep postgres -p 5432 -u temporal --pw "$SQL_PASSWORD" --db "$name" "$@"
  }
  folder=temporal
  [ "$name" = temporal_visibility ] && folder=visibility
  # Fails if the database is already there. Then only the update is needed.
  if tool create && tool setup-schema -v 0.0; then echo "Created $name"; fi
  tool update-schema -d "/etc/temporal/schema/postgresql/v12/$folder/versioned"
done
