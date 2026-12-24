#!/usr/bin/env bash
# Replaces the contents of a database with a backup. Usage: db_restore.sh <file> [database]
# The database is the app's by default. Another one must exist, and isn't backed up first.
set -euo pipefail

fail() {
    echo "Nothing was restored: $1" >&2
    exit 1
}

[[ $# -ge 1 && $# -le 2 && -n $1 ]] || fail "usage: db_restore.sh <file> [database]"
[[ -f $1 && -r $1 ]] || fail "can't read the file $1"
# pg_restore also accepts connection strings, which could name the app's database without being recognized below.
[[ -z ${2:-} || $2 =~ ^[A-Za-z0-9_-]+$ ]] || fail "$2 isn't a plain database name"
backup=$(realpath -- "$1")

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
app_database=$(docker compose exec -T db printenv POSTGRES_DB < /dev/null) || fail "the database isn't available"
database=${2:-$app_database}

docker compose exec -T db pg_restore --file=/dev/null < "$backup" || fail "$backup isn't a complete backup"

echo "Backup:   $backup"
echo "Database: $database"
printf 'This REPLACES the data in that database. Continue? [y/N] '
read -r answer || true
[[ $answer == y ]] || fail "not confirmed"

if [[ $database == "$app_database" ]]; then
    scripts/db_backup.sh before-restore || fail "the current data could not be backed up"
fi

docker compose exec -T db sh -c 'pg_restore --clean --if-exists --no-owner --single-transaction --exit-on-error \
    -U "$POSTGRES_USER" -d "$1"' sh "$database" < "$backup" || fail "the database is as it was"
echo "Restored $backup into $database"
