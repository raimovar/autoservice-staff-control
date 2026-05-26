from fastapi.testclient import TestClient

from app.test_support import auth_headers, build_client


def seed_master(client: TestClient, headers: dict[str, str], telegram_user_id: str = "1001") -> str:
    response = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Иван Петров", "telegram_user_id": telegram_user_id, "is_active": True},
    )
    return response.json()["id"]


def seed_customer(client: TestClient, headers: dict[str, str]) -> dict:
    response = client.post(
        "/api/v1/customers",
        headers=headers,
        json={
            "full_name": "Алексей Смирнов",
            "phone": "+7 (999) 000-00-00",
            "vehicle": {
                "plate_number": "A123AA123",
                "brand": "Toyota",
                "model": "Camry",
                "year": 2018,
            },
        },
    )
    return response.json()


def test_master_auth_rejects_unknown_telegram_user(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_master_telegram_api.db', master_telegram=True)

    response = client.post(
        "/api/v1/master-telegram/auth",
        json={"telegram_user_id": "9999", "bot_secret": "telegram-bot-secret"},
    )

    assert response.status_code == 404


def test_master_auth_rejects_invalid_bot_secret(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_master_telegram_api.db', master_telegram=True)
    headers = auth_headers(client, monkeypatch)
    seed_master(client, headers, telegram_user_id="1001")

    response = client.post(
        "/api/v1/master-telegram/auth",
        json={"telegram_user_id": "1001", "bot_secret": "wrong-secret"},
    )

    assert response.status_code == 404


def test_master_can_auth_and_receive_own_tasks(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_master_telegram_api.db', master_telegram=True)
    headers = auth_headers(client, monkeypatch)

    master_a = seed_master(client, headers, telegram_user_id="1001")
    master_b = seed_master(client, headers, telegram_user_id="1002")

    client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_a,
            "title": "Замена масла",
            "description": "ТО",
            "status": "planned",
        },
    )
    client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_b,
            "title": "Диагностика",
            "description": "Проверка двигателя",
            "status": "in_progress",
        },
    )

    auth_response = client.post(
        "/api/v1/master-telegram/auth",
        json={"telegram_user_id": "1001", "bot_secret": "telegram-bot-secret"},
    )

    assert auth_response.status_code == 200
    token = auth_response.json()["access_token"]

    tasks_response = client.get(
        "/api/v1/master-telegram/tasks",
        headers={"Authorization": f"Bearer {token}"},
    )
    dashboard_response = client.get(
        "/api/v1/master-telegram/dashboard",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert tasks_response.status_code == 200
    payload = tasks_response.json()
    assert len(payload) == 1
    assert payload[0]["title"] == "Замена масла"

    assert dashboard_response.status_code == 200
    dashboard = dashboard_response.json()
    assert dashboard["master"]["telegram_user_id"] == "1001"
    assert dashboard["summary"] == {"total": 1, "planned": 1, "in_progress": 0, "completed": 0}
    assert len(dashboard["tasks"]) == 1
    assert dashboard["tasks"][0]["available_statuses"] == ["in_progress", "completed"]
    assert dashboard["tasks"][0]["task"]["title"] == "Замена масла"


def test_master_can_update_only_own_task_status(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_master_telegram_api.db', master_telegram=True)
    headers = auth_headers(client, monkeypatch)

    master_a = seed_master(client, headers, telegram_user_id="1001")
    master_b = seed_master(client, headers, telegram_user_id="1002")

    own_task = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_a,
            "title": "Замена масла",
            "description": "ТО",
            "status": "planned",
        },
    ).json()
    чужая_задача = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_b,
            "title": "Диагностика",
            "description": "Проверка двигателя",
            "status": "planned",
        },
    ).json()

    token = client.post(
        "/api/v1/master-telegram/auth",
        json={"telegram_user_id": "1001", "bot_secret": "telegram-bot-secret"},
    ).json()["access_token"]
    master_headers = {"Authorization": f"Bearer {token}"}

    own_response = client.patch(
        f"/api/v1/master-telegram/tasks/{own_task['id']}",
        headers=master_headers,
        json={"status": "completed"},
    )
    forbidden_response = client.patch(
        f"/api/v1/master-telegram/tasks/{чужая_задача['id']}",
        headers=master_headers,
        json={"status": "completed"},
    )

    assert own_response.status_code == 200
    assert own_response.json()["task"]["status"] == "completed"
    assert own_response.json()["available_statuses"] == ["planned", "in_progress"]
    assert forbidden_response.status_code == 403


def test_admin_cannot_create_duplicate_master_telegram_user_id(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_master_telegram_api.db', master_telegram=True)
    headers = auth_headers(client, monkeypatch)

    first_response = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Иван Петров", "telegram_user_id": "1001", "is_active": True},
    )
    second_response = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Сергей Иванов", "telegram_user_id": "1001", "is_active": True},
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 400
    assert second_response.json()["detail"] == "Master with this telegram_user_id already exists"


def test_master_can_open_task_context_with_customer_vehicle_and_history(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_master_telegram_api.db', master_telegram=True)
    headers = auth_headers(client, monkeypatch)

    master_id = seed_master(client, headers, telegram_user_id="1001")
    customer = seed_customer(client, headers)

    client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_id,
            "title": "Предыдущая работа",
            "description": "История",
            "status": "completed",
            "client_name": "Алексей Смирнов",
            "client_phone": "+79990000000",
            "vehicle_plate": "A123AA123",
        },
    )
    target_task = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_id,
            "title": "Текущая работа",
            "description": "Сделать ТО",
            "status": "planned",
            "client_name": customer["full_name"],
            "client_phone": customer["phone"],
            "vehicle_plate": customer["vehicles"][0]["plate_number"],
        },
    ).json()

    token = client.post(
        "/api/v1/master-telegram/auth",
        json={"telegram_user_id": "1001", "bot_secret": "telegram-bot-secret"},
    ).json()["access_token"]
    response = client.get(
        f"/api/v1/master-telegram/tasks/{target_task['id']}/context",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["task"]["id"] == target_task["id"]
    assert payload["customer"]["full_name"] == "Алексей Смирнов"
    assert payload["vehicle"]["plate_number"] == "A123AA123"
    assert len(payload["customer_history"]["completed_tasks"]) == 1
    assert len(payload["vehicle_history"]["completed_tasks"]) == 1
