# Деплой и эксплуатация

Прод — одна ВМ ТГУ (Ubuntu 24.04), проект в `/opt/aibank`, ветка `main`.
Стек поднимается через Docker Compose: `api`, `worker` и `beat` (Celery), `postgres`, `redis`, `nginx` (порты 80 и 443).
Сайт: https://industry-tasks.tsu.ru/ (HTTP редиректит на HTTPS).

Все команды ниже выполняются на сервере из `/opt/aibank`.
Пользователь не в группе `docker`, поэтому через `sudo`.
Для краткости:

```sh
cd /opt/aibank
alias dc='sudo docker compose -f docker-compose.yml -f docker-compose.prod.yml'
```

## Как выкатывается релиз

1. PR в `develop` → CI (`build`, `test`).
2. PR `develop` → `main` (merge commit).
3. GitHub Actions собирает образ `ghcr.io/tsu-ai-bank/ai-bank-backend` с тегами `latest` и `<sha коммита>`.
4. На сервере `aibank-update.timer` раз в 5 минут запускает `deploy/update.sh`:
   `git pull` ветки `main` → скачать новый образ `latest` → если есть новые миграции,
   бэкап и `alembic upgrade head` → `docker compose up -d`.
   Если миграция упала, `api` остаётся на старой версии (подробнее в разделе «Миграции базы»).

То есть через ~5–10 минут после мержа в `main` релиз сам на проде. Заходить на сервер не нужно.

Выкатить сразу, не дожидаясь таймера:

```sh
sudo systemctl start aibank-update.service
journalctl -u aibank-update.service -n 50 --no-pager
```

## Проверить, что всё живо

```sh
curl -s https://industry-tasks.tsu.ru/api/health
dc ps
```

Ожидается `{"status":"ok"}`. По `http://` теперь придёт редирект `301`.

## Логи

```sh
dc logs -f --tail 100 api            # приложение
dc logs --tail 100 nginx             # входящие запросы
journalctl -u aibank-update.service -n 50 --no-pager   # автообновление
journalctl -u aibank-backup.service -n 50 --no-pager   # бэкап
```

Логи контейнеров ротируются: 3 файла по 10 МБ на сервис.

## Фоновые задачи (Celery)

`api`, `worker` и `beat` — один и тот же образ, разная команда запуска:

- `worker` выполняет задачи (парсеры, генерация паспортов). Не больше 2 задач одновременно,
  лимит памяти контейнера 1 ГБ. Процесс воркера перезапускается после 50 задач или если
  занял больше ~400 МБ — так утечки памяти не копятся.
- `beat` по расписанию из `backend/app/src/workers/schedule.py` кладёт задачи в очередь (Redis).
  Время расписания — UTC. Должен быть **ровно один** `beat`, иначе задачи задвоятся.

Очередь хранится в Redis, поэтому задачи, поставленные во время перезапуска воркера, не теряются.
При остановке воркеру даётся 60 секунд, чтобы доделать текущие задачи.

```sh
dc ps worker beat                        # оба Up, у worker статус (healthy)
dc logs -f --tail 100 worker             # что выполняется, ошибки задач
dc logs --tail 50 beat                   # что и когда поставлено в очередь
```

Проверить, что воркер отвечает и чем занят:

```sh
dc exec worker celery -A src.workers.celery_app:celery_app inspect ping
dc exec worker celery -A src.workers.celery_app:celery_app inspect active     # выполняются сейчас
dc exec worker celery -A src.workers.celery_app:celery_app inspect scheduled  # отложенные
```

Запустить задачу вручную, не дожидаясь расписания (имя задачи — из `tasks.py`):

```sh
dc exec worker celery -A src.workers.celery_app:celery_app call workers.ping
```

Перезапустить (например, если воркер завис):

```sh
dc restart worker
dc restart beat
```

Очистить очередь от накопившихся задач (удаляет **все** ждущие задачи):

```sh
dc exec worker celery -A src.workers.celery_app:celery_app purge
```

## Откат на предыдущую версию

1. Остановить автообновление, иначе через 5 минут оно вернёт `latest`:

   ```sh
   sudo systemctl stop aibank-update.timer
   ```

2. Взять полный sha рабочего коммита в `main` (GitHub → Commits) и поднять его образ:

   ```sh
   sudo IMAGE_TAG=<полный sha> docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
   ```

3. Починить в коде, смержить фикс в `main`, вернуть автообновление:

   ```sh
   sudo systemctl start aibank-update.timer
   ```

## Бэкапы базы

- `aibank-backup.timer` каждую ночь в 03:00 (Томск) запускает `deploy/backup.sh`.
- Дампы (`pg_dump -Fc`) лежат в `/var/backups/aibank/`:
  `daily/` — последние 7, `weekly/` — 4 воскресных,
  `pre-migrate/` — последние 7, сделанные автообновлением перед миграциями.
- Каждый дамп проверяется `pg_restore --list` перед сохранением.

Сделать бэкап прямо сейчас (например, перед миграцией):

```sh
sudo systemctl start aibank-backup.service
ls -lh /var/backups/aibank/daily/
```

### Восстановление

> ⚠️ Процедура ещё не проверена на реальных данных — проверим после появления моделей (#13).
> Восстановление **перезаписывает** текущую базу. Сначала сделай свежий бэкап.

```sh
dc stop api
dc exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' \
  < /var/backups/aibank/daily/<файл>.dump
dc start api
curl -s https://industry-tasks.tsu.ru/api/health
```

## Миграции базы

Схема БД меняется только миграциями Alembic (`backend/app/src/db/migrations/versions/`).
На проде их применяет `deploy/update.sh`:

1. Скачивает новый образ `api` — миграции берутся из него.
2. Спрашивает `alembic current`. Если база не на последней миграции (нет `(head)`):
   - делает бэкап в `/var/backups/aibank/pre-migrate/`;
   - запускает `alembic upgrade head` в одноразовом контейнере из нового образа.
3. Только после успешной миграции делает `docker compose up -d` — стартует новый `api`.

Если миграция упала, скрипт останавливается: старый `api` продолжает работать,
`aibank-update.service` помечается как failed, текст ошибки — в журнале.
Через 5 минут таймер попробует ещё раз (и снова сделает бэкап), так что ошибку нужно чинить.

```sh
systemctl status aibank-update.service --no-pager      # failed или нет
journalctl -u aibank-update.service -n 100 --no-pager  # текст ошибки alembic
```

### Вручную

```sh
dc run --rm --no-deps api alembic current     # на какой миграции база
dc run --rm --no-deps api alembic history     # список миграций
sudo systemctl start aibank-backup.service    # бэкап перед ручными действиями
dc run --rm --no-deps api alembic upgrade head
```

### Откат миграции

Сначала остановить автообновление, иначе через 5 минут оно снова накатит миграцию:

```sh
sudo systemctl stop aibank-update.timer
sudo systemctl start aibank-backup.service    # свежий бэкап
dc run --rm --no-deps api alembic downgrade -1   # на одну миграцию назад
```

Дальше вернуть `api` на версию, которая работает со старой схемой
(см. «Откат на предыдущую версию»), починить миграцию в коде через PR и включить таймер.

`downgrade` может удалить данные (например, удаляет колонку вместе с содержимым).
Если данные важнее, вместо `downgrade` восстановить дамп из `pre-migrate/`
(раздел «Восстановление»).

CI на каждом PR прогоняет `upgrade head` → `downgrade base` → `upgrade head` на чистой базе,
так что сломанный `downgrade` будет виден ещё до мержа.

## HTTPS-сертификат

Сертификат Let's Encrypt выпускает `certbot` на хосте (способ webroot): кладёт проверочный файл
в `/var/www/certbot`, nginx отдаёт его по `/.well-known/acme-challenge/`.
Сертификат лежит в `/etc/letsencrypt/live/industry-tasks.tsu.ru/`, nginx монтирует `/etc/letsencrypt` только на чтение.

Продление автоматическое: `certbot.timer` дважды в день, продлевает за 30 дней до конца срока.
После продления хук `deploy/certbot-reload-nginx.sh` делает `nginx -s reload`.
Хук подключён симлинком:

```sh
sudo ln -s /opt/aibank/deploy/certbot-reload-nginx.sh /etc/letsencrypt/renewal-hooks/deploy/reload-nginx.sh
```

Проверить:

```sh
sudo certbot certificates                 # срок действия
systemctl list-timers certbot.timer       # когда следующая проверка
sudo certbot renew --dry-run              # продление вхолостую
```

Письма о проблемах с продлением приходят на почту аккаунта Let's Encrypt
(сменить: `sudo certbot update_account --email <адрес>`).

## Известные проблемы

### Сайт не открывается снаружи, а на сервере `curl localhost` работает

Скорее всего, применение правил фаервола на сервере стёрло правила Docker в цепочке `FORWARD`.
Признак: `sudo iptables -L FORWARD -n` — политика `DROP`, нет строк `DOCKER-USER` / `DOCKER-FORWARD`.

Решение — Docker пересоздаст свои правила:

```sh
sudo systemctl restart docker
```

Контейнеры поднимутся сами (`restart: unless-stopped`). После — проверить `/api/health` снаружи.

## Чего не делать

- Не ставить `ufw` и не трогать `iptables` — фаерволом управляют админы ТГУ.
- Не перезагружать сервер без согласования с админами.
- Не делать `do-release-upgrade`.
- Не коммитить `.env` — секреты только на сервере.