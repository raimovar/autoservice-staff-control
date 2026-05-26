# Autoservice Staff Control

Стартовый репозиторий для приложения автосервиса: контроль работ сотрудников администратором, клиентская база и Telegram-бот для фиксации работ мастерами.

## Цель

Система для администратора автосервиса, которая позволит:
- контролировать текущую и историческую работу мастеров
- вести клиентскую базу и историю обслуживания автомобилей
- вручную назначать задачи сотрудникам
- принимать работы от сотрудников через Telegram-бота
- искать выполненные работы по клиенту или автомобилю
- формировать отчеты по сотрудникам

## Стартовая архитектура

- `backend/` — FastAPI API
- `frontend/` — React + Vite интерфейс администратора
- `bot-service/` — Telegram bot scaffold для кабинета мастера
- `docker/` — docker compose для локального запуска
- `docs/` — архитектурные и продуктовые заметки
- `scripts/` — вспомогательные скрипты
- `install.sh` — one-line installer для развёртывания через `curl | bash`

## Быстрый старт

### Локально через Docker Compose

```bash
cp docker/.env.example docker/.env
docker compose -f docker/docker-compose.yml up --build
```

### Миграции backend

```bash
cd backend
python -m app.db.cli upgrade
python -m app.db.cli current
```

Ожидаемый baseline revision:
- `0001_baseline`

### Установка одной командой

```bash
curl -fsSL https://raw.githubusercontent.com/raimovar/autoservice-staff-control/main/install.sh | bash
```

## Текущее состояние foundation

На текущем этапе реализовано:
- backend foundation с config layer
- подключение PostgreSQL через SQLAlchemy async engine
- migration/versioning layer с baseline revision `0001_baseline`
- health endpoint: `/health`
- readiness endpoint: `/ready`
- docker compose c PostgreSQL, backend, frontend и `bot-service`
- install script для развёртывания из GitHub
- master Telegram API:
  - `POST /api/v1/master-telegram/auth` (требует `bot_secret`)
  - `GET /api/v1/master-telegram/dashboard`
  - `GET /api/v1/master-telegram/tasks`
  - `PATCH /api/v1/master-telegram/tasks/{task_id}`
  - `GET /api/v1/master-telegram/tasks/{task_id}/context`
- `bot-service` scaffold:
  - команда/фраза `мои задачи`
  - inline-кнопки для открытия задачи
  - смена статуса кнопками из карточки задачи
  - ограничение по `TELEGRAM_WORK_CHAT_ID`
  - re-auth и базовая обработка backend ошибок
  - заглушка под voice flow для будущего profile `autoservice_telegram_master_bot`

## Ближайшие предметные сущности

- admins
- masters
- clients
- vehicles
- work_items
- work_item_events
- telegram_messages
- activity_log

## Проверка после запуска

- Frontend: `http://localhost:3000`
- Backend health: `http://localhost:8000/health`
- Backend readiness: `http://localhost:8000/ready`

## Документы проекта

- План MVP: `.hermes/plans/2026-05-19_093900-autoservice-admin-bot-mvp-plan.md`
- Архитектурный overview: `docs/architecture.md`
