# Autoservice Staff Control

Стартовый репозиторий для приложения автосервиса: контроль работ сотрудников администратором.

## Цель

Система для администратора автосервиса, которая позволит:
- фиксировать сотрудников и роли
- вести заказы-наряды и этапы работ
- назначать исполнителей
- контролировать статус, сроки и загрузку
- видеть историю действий и производительность

## Стартовая архитектура

- `backend/` — FastAPI API
- `frontend/` — React + Vite интерфейс администратора
- `docker/` — docker compose для локального запуска
- `docs/` — архитектурные и продуктовые заметки
- `scripts/` — вспомогательные скрипты

## Быстрый старт

```bash
cp docker/.env.example docker/.env
docker compose -f docker/docker-compose.yml up --build
```

## Ближайшие предметные сущности

- employees
- work_orders
- work_items
- assignments
- time_entries
- activity_log
