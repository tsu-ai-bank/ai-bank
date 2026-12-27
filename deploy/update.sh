#!/bin/sh
# автообновление: подтягивает конфиги из main, применяет миграции и обновляет контейнеры
# запускает systemd-таймером aibank-update.timer
set -eu

cd /opt/aibank
compose() {
    docker compose -f docker-compose.yml -f docker-compose.prod.yml "$@"
}

before=${AIBANK_UPDATE_BEFORE:-$(git rev-parse HEAD)}
git pull --ff-only origin main

# если обновился сам этот скрипт - дальше работаем уже новой версией
if [ -z "${AIBANK_UPDATE_BEFORE:-}" ] && ! git diff --quiet "$before" HEAD -- deploy/update.sh; then
    AIBANK_UPDATE_BEFORE=$before exec sh deploy/update.sh
fi

# сначала скачать новый образ api: миграции берём из него, а не из старого
compose pull api

alembic() {
    compose run --rm --no-deps -T api alembic "$@"
}

# база на последней миграции - alembic current пишет "(head)"
if ! alembic current 2>/dev/null | grep -q "(head)"; then
    echo "есть неприменённые миграции, делаю бэкап"
    sh deploy/backup.sh pre-migrate
    echo "применяю миграции"
    # если упадёт - скрипт остановится (set -e), api останется на старой версии
    alembic upgrade head
fi

compose up -d --remove-orphans

# nginx читает конфиг только при старте - перечитать, если он поменялся
if ! git diff --quiet "$before" HEAD -- deploy/nginx; then
    compose exec -T nginx nginx -s reload
fi

docker image prune -f
