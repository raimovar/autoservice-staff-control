from fastapi.testclient import TestClient

from app.test_support import auth_headers, build_client


def seed_master(client: TestClient, headers: dict[str, str]) -> str:
    response = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Иван Петров", "telegram_user_id": "1001", "is_active": True},
    )
    return response.json()["id"]


def test_admin_can_create_customer_with_vehicle(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_customer_history_api.db')
    headers = auth_headers(client, monkeypatch)

    response = client.post(
        "/api/v1/customers",
        headers=headers,
        json={
            "full_name": "Алексей Смирнов",
            "phone": "+79990000000",
            "notes": "Постоянный клиент",
            "vehicle": {
                "plate_number": "A123AA123",
                "brand": "Toyota",
                "model": "Camry",
                "year": 2018,
            },
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["full_name"] == "Алексей Смирнов"
    assert payload["vehicles"][0]["plate_number"] == "A123AA123"


def test_cannot_create_duplicate_vehicle_plate_for_another_customer(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_customer_history_api.db')
    headers = auth_headers(client, monkeypatch)

    first = client.post(
        "/api/v1/customers",
        headers=headers,
        json={
            "full_name": "Алексей Смирнов",
            "phone": "+79990000000",
            "vehicle": {
                "plate_number": "A123AA123",
                "brand": "Toyota",
                "model": "Camry",
                "year": 2018,
            },
        },
    )
    assert first.status_code == 201

    second = client.post(
        "/api/v1/customers",
        headers=headers,
        json={
            "full_name": "Сергей Иванов",
            "phone": "+79991111111",
            "vehicle": {
                "plate_number": "a123aa123",
                "brand": "Honda",
                "model": "Civic",
                "year": 2020,
            },
        },
    )

    assert second.status_code == 409


def test_admin_can_search_customer_by_phone_and_vehicle(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_customer_history_api.db')
    headers = auth_headers(client, monkeypatch)

    client.post(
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

    by_phone_partial = client.get("/api/v1/customers/search?q=0000", headers=headers)
    assert by_phone_partial.status_code == 200
    assert len(by_phone_partial.json()) == 1

    by_phone_digits = client.get("/api/v1/customers/search?q=79990000000", headers=headers)
    assert by_phone_digits.status_code == 200
    assert len(by_phone_digits.json()) == 1

    by_phone_eight = client.get("/api/v1/customers/search?q=89990000000", headers=headers)
    assert by_phone_eight.status_code == 200
    assert len(by_phone_eight.json()) == 1

    by_vehicle = client.get("/api/v1/customers/search?q=a123aa123", headers=headers)
    assert by_vehicle.status_code == 200
    assert len(by_vehicle.json()) == 1


def test_history_does_not_match_by_ambiguous_name_only(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_customer_history_api.db')
    headers = auth_headers(client, monkeypatch)
    master_id = seed_master(client, headers)

    customer_a = client.post(
        "/api/v1/customers",
        headers=headers,
        json={"full_name": "Алексей Смирнов", "phone": "+79990000000"},
    ).json()
    customer_b = client.post(
        "/api/v1/customers",
        headers=headers,
        json={"full_name": "Алексей Смирнов", "phone": "+79991111111"},
    ).json()

    client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_id,
            "title": "Проверка кондиционера",
            "description": "Без телефона и авто",
            "status": "completed",
            "client_name": "алексей смирнов",
        },
    )

    history_a = client.get(f"/api/v1/customers/{customer_a['id']}/history", headers=headers)
    history_b = client.get(f"/api/v1/customers/{customer_b['id']}/history", headers=headers)

    assert history_a.status_code == 200
    assert history_b.status_code == 200
    assert history_a.json()["completed_tasks"] == []
    assert history_b.json()["completed_tasks"] == []


def test_whitespace_search_returns_bad_request(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_customer_history_api.db')
    headers = auth_headers(client, monkeypatch)

    response = client.get("/api/v1/customers/search?q=%20%20%20", headers=headers)

    assert response.status_code == 400


def test_history_returns_completed_tasks_for_customer_with_normalized_vehicle_plate(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_customer_history_api.db')
    headers = auth_headers(client, monkeypatch)
    master_id = seed_master(client, headers)

    customer = client.post(
        "/api/v1/customers",
        headers=headers,
        json={
            "full_name": "Алексей Смирнов",
            "phone": "+79990000000",
            "vehicle": {
                "plate_number": "A123AA123",
                "brand": "Toyota",
                "model": "Camry",
                "year": 2018,
            },
        },
    ).json()

    client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_id,
            "title": "Замена масла",
            "description": "Провести ТО",
            "status": "completed",
            "client_name": "  алексей   смирнов ",
            "vehicle_plate": "a123aa123",
            "client_phone": "+7 (999) 000-00-00",
        },
    )

    response = client.get(f"/api/v1/customers/{customer['id']}/history", headers=headers)

    assert response.status_code == 200
    payload = response.json()
    assert payload["customer"]["id"] == customer["id"]
    assert len(payload["completed_tasks"]) == 1
    assert payload["completed_tasks"][0]["title"] == "Замена масла"


def test_history_matches_customer_by_normalized_name_and_phone_without_vehicle(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_customer_history_api.db')
    headers = auth_headers(client, monkeypatch)
    master_id = seed_master(client, headers)

    customer = client.post(
        "/api/v1/customers",
        headers=headers,
        json={
            "full_name": "Алексей Смирнов",
            "phone": "+79990000000",
            "notes": "Без авто",
        },
    ).json()

    client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_id,
            "title": "Компьютерная диагностика",
            "description": "Проверка без привязки авто",
            "status": "completed",
            "client_name": "алексей   смирнов",
            "client_phone": "8 (999) 000-00-00",
        },
    )

    response = client.get(f"/api/v1/customers/{customer['id']}/history", headers=headers)

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["completed_tasks"]) == 1
    assert payload["completed_tasks"][0]["title"] == "Компьютерная диагностика"


def test_vehicle_history_can_be_opened_by_plate_case_insensitively(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_customer_history_api.db')
    headers = auth_headers(client, monkeypatch)
    master_id = seed_master(client, headers)

    client.post(
        "/api/v1/customers",
        headers=headers,
        json={
            "full_name": "Алексей Смирнов",
            "phone": "+79990000000",
            "vehicle": {
                "plate_number": "A123AA123",
                "brand": "Toyota",
                "model": "Camry",
                "year": 2018,
            },
        },
    )

    client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_id,
            "title": "Диагностика подвески",
            "description": "Проверка перед дальней поездкой",
            "status": "completed",
            "vehicle_plate": "a123aa123",
            "client_phone": "+79990000000",
        },
    )

    response = client.get("/api/v1/vehicles/A123AA123/history", headers=headers)

    assert response.status_code == 200
    payload = response.json()
    assert payload["vehicle"]["plate_number"] == "A123AA123"
    assert payload["completed_tasks"][0]["title"] == "Диагностика подвески"
