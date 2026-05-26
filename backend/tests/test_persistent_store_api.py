from pathlib import Path

from app.test_support import auth_headers, build_client


def test_master_and_task_survive_store_cache_reset(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    db_path = Path('test_persistent_store.db')
    if db_path.exists():
        db_path.unlink()
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///./test_persistent_store.db")

    client = build_client(monkeypatch, 'test_persistent_store.db')
    headers = auth_headers(client, monkeypatch)

    master_response = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Иван Петров", "telegram_user_id": "1001", "is_active": True},
    )
    assert master_response.status_code == 201
    master_id = master_response.json()["id"]

    task_response = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_id,
            "title": "Замена масла",
            "description": "Провести ТО",
            "status": "planned",
            "work_date": "2026-05-21",
        },
    )
    assert task_response.status_code == 201
    task_id = task_response.json()["id"]

    from app.services.master_task_store import get_store

    get_store.cache_clear()

    list_masters_response = client.get("/api/v1/masters", headers=headers)
    assert list_masters_response.status_code == 200
    masters = list_masters_response.json()
    assert [master["id"] for master in masters] == [master_id]

    list_tasks_response = client.get("/api/v1/tasks", headers=headers)
    assert list_tasks_response.status_code == 200
    tasks = list_tasks_response.json()
    assert [task["id"] for task in tasks] == [task_id]


def test_telegram_ingest_survives_store_cache_reset(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    db_path = Path('test_persistent_store_telegram.db')
    if db_path.exists():
        db_path.unlink()
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///./test_persistent_store_telegram.db")

    client = build_client(monkeypatch, 'test_persistent_store_telegram.db', master_telegram=True)
    headers = auth_headers(client, monkeypatch)

    master_response = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Иван Петров", "telegram_user_id": "1001", "is_active": True},
    )
    assert master_response.status_code == 201

    ingest_response = client.post(
        "/api/v1/master-telegram/messages",
        json={
            "telegram_user_id": "1001",
            "bot_secret": "telegram-bot-secret",
            "text": "Клиент +79991112233, авто A123AA123, замена масла",
        },
    )
    assert ingest_response.status_code == 201
    task_id = ingest_response.json()["task"]["id"]

    from app.services.master_task_store import get_store
    from app.services.master_telegram_auth import get_master_telegram_auth_service

    get_store.cache_clear()
    get_master_telegram_auth_service.cache_clear()

    activity_response = client.get("/api/v1/activity?source=telegram_bot", headers=headers)
    assert activity_response.status_code == 200
    activity = activity_response.json()
    assert len(activity) == 1
    assert activity[0]["task_id"] == task_id

    dashboard_response = client.post(
        "/api/v1/master-telegram/auth",
        json={"telegram_user_id": "1001", "bot_secret": "telegram-bot-secret"},
    )
    assert dashboard_response.status_code == 200
    access_token = dashboard_response.json()["access_token"]

    my_tasks_response = client.get(
        "/api/v1/master-telegram/tasks",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert my_tasks_response.status_code == 200
    tasks = my_tasks_response.json()
    assert len(tasks) == 1
    assert tasks[0]["id"] == task_id


def test_customer_vehicle_and_history_survive_store_cache_reset(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    db_path = Path('test_persistent_store_customers.db')
    if db_path.exists():
        db_path.unlink()
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///./test_persistent_store_customers.db")

    client = build_client(monkeypatch, 'test_persistent_store_customers.db')
    headers = auth_headers(client, monkeypatch)

    master_response = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Иван Петров", "telegram_user_id": "1001", "is_active": True},
    )
    assert master_response.status_code == 201
    master_id = master_response.json()["id"]

    customer_response = client.post(
        "/api/v1/customers",
        headers=headers,
        json={
            "full_name": "Алексей Смирнов",
            "phone": "+7 (999) 000-00-00",
            "notes": "Постоянный клиент",
            "vehicle": {
                "plate_number": "A123AA123",
                "brand": "Toyota",
                "model": "Camry",
                "year": 2018,
            },
        },
    )
    assert customer_response.status_code == 201
    customer = customer_response.json()

    task_response = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_id,
            "title": "Замена масла",
            "description": "Провести ТО",
            "status": "completed",
            "client_name": "алексей   смирнов",
            "vehicle_plate": "a123aa123",
            "client_phone": "8 (999) 000-00-00",
        },
    )
    assert task_response.status_code == 201

    from app.services.master_task_store import get_store

    get_store.cache_clear()

    search_response = client.get("/api/v1/customers/search?q=89990000000", headers=headers)
    assert search_response.status_code == 200
    search_payload = search_response.json()
    assert len(search_payload) == 1
    assert search_payload[0]["id"] == customer["id"]
    assert search_payload[0]["vehicles"][0]["plate_number"] == "A123AA123"

    customer_history_response = client.get(f"/api/v1/customers/{customer['id']}/history", headers=headers)
    assert customer_history_response.status_code == 200
    customer_history = customer_history_response.json()
    assert customer_history["customer"]["id"] == customer["id"]
    assert len(customer_history["completed_tasks"]) == 1
    assert customer_history["completed_tasks"][0]["title"] == "Замена масла"

    vehicle_history_response = client.get("/api/v1/vehicles/A123AA123/history", headers=headers)
    assert vehicle_history_response.status_code == 200
    vehicle_history = vehicle_history_response.json()
    assert vehicle_history["vehicle"]["plate_number"] == "A123AA123"
    assert vehicle_history["customer"]["id"] == customer["id"]
    assert len(vehicle_history["completed_tasks"]) == 1
