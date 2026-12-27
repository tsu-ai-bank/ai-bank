#!/bin/sh
# бэкап Postgres: pg_dump из контейнера в BACKUP_DIR
# хранит по 7 копий каждого вида и 4 еженедельных (воскресных)
# вид - первый аргумент:
#   daily       ночной, запускает systemd-таймер aibank-backup.timer (по умолчанию)
#   pre-migrate перед применением миграций, запускает deploy/update.sh
set -eu

BACKUP_DIR=/var/backups/aibank
KIND=${1:-daily}
KEEP=7
KEEP_WEEKLY=4

case "$KIND" in
    daily | pre-migrate) ;;
    *) echo "неизвестный вид бэкапа: $KIND" >&2; exit 1 ;;
esac

umask 077

cd /opt/aibank
compose() {
    docker compose -f docker-compose.yml -f docker-compose.prod.yml "$@"
}

mkdir -p "$BACKUP_DIR/$KIND" "$BACKUP_DIR/weekly"

file="$BACKUP_DIR/$KIND/aibank_$(date +%Y-%m-%d_%H%M).dump"
tmp="$file.tmp"
trap 'rm -f "$tmp"' EXIT

compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$tmp"
compose exec -T postgres pg_restore --list < "$tmp" > /dev/null

mv "$tmp" "$file"
echo "бэкап готов: $file ($(du -h "$file" | cut -f1))"

# воскресный ночной бэкап дополнительно уходит в weekly
if [ "$KIND" = daily ] && [ "$(date +%u)" = 7 ]; then
    ln -f "$file" "$BACKUP_DIR/weekly/"
fi

prune() {
    ls -1t "$1"/*.dump 2>/dev/null | tail -n +"$(($2 + 1))" | xargs -r rm -f --
}
prune "$BACKUP_DIR/$KIND" "$KEEP"
prune "$BACKUP_DIR/weekly" "$KEEP_WEEKLY"