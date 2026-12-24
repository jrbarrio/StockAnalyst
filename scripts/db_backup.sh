#!/usr/bin/env bash
# Backs up the whole database to BACKUP_DIR. Usage: db_backup.sh [label]
set -euo pipefail
umask 077

readonly DAILY_BACKUPS_KEPT=14

fail() {
    echo "Backup failed: $1" >&2
    exit 1
}

delete_old_daily_backups() {
    # Labels have no digits, so this can't match another label that starts with "daily".
    local backups=("$backup_dir"/stockanalyst-daily-[0-9]*.dump)
    local excess=$((${#backups[@]} - DAILY_BACKUPS_KEPT))
    if ((excess > 0)); then
        rm -- "${backups[@]:0:excess}"
    fi
}

label=${1:-manual}
[[ $label =~ ^[a-z]+(-[a-z]+)*$ ]] || fail "the label can only have lowercase letters and hyphens"

backup_dir=${BACKUP_DIR:-$HOME/backups/stockanalyst}
[[ $backup_dir == /* ]] || fail "BACKUP_DIR must be an absolute path, not $backup_dir"
mkdir -p -- "$backup_dir" || fail "can't create $backup_dir"
backup=$backup_dir/stockanalyst-$label-$(date -u +%Y-%m-%dT%H%M%SZ).dump
partial=$backup.partial
[[ ! -e $backup ]] || fail "$backup already exists"

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
trap 'rm -f -- "$partial"' EXIT

# pg_dump has to give up by itself: ending this script doesn't end it in the container.
docker compose exec -T db sh -c 'pg_dump --format=custom --lock-wait-timeout=60s -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
    < /dev/null > "$partial" || fail "the database could not be dumped to $backup_dir"
docker compose exec -T db pg_restore --file=/dev/null < "$partial" || fail "the dump can't be read back"
mv -- "$partial" "$backup"
echo "Backup saved to $backup"

if [[ $label == daily ]]; then
    delete_old_daily_backups
fi
