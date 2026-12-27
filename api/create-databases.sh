#!/bin/sh
# Creates the app's own user and databases beside Temporal's, the first time. For development only:
# the password is not a secret. The tests empty their databases, so they never use learning_app.
set -eu

ask() { psql --no-psqlrc --quiet --tuples-only --no-align --set ON_ERROR_STOP=1 --dbname postgres --command "$1"; }

if [ -z "$(ask "SELECT 1 FROM pg_roles WHERE rolname = 'learning'")" ]; then
  ask "CREATE ROLE learning LOGIN PASSWORD 'learning'"
fi
for name in learning_app learning_app_test learning_app_browser; do
  if [ -z "$(ask "SELECT 1 FROM pg_database WHERE datname = '$name'")" ]; then
    ask "CREATE DATABASE $name OWNER learning"
  fi
done
