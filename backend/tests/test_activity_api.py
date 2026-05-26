from app.test_support import auth_headers, build_client


def test_activity_feed_records_master_and_task_events(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_activity_api.db')
    headers = auth_headers(client, monkeypatch)

    master = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Иван Петров", "telegram_user_id": "1001", "is_active": True},
    ).json()
    task = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master["id"],
            "title": "Замена масла",
            "description": "ТО",
            "status": "planned",
            "work_date": "2026-05-21",
        },
    ).json()
    client.patch(
        f"/api/v1/tasks/{task['id']}",
        headers=headers,
        json={"status": "completed"},
    )

    response = client.get("/api/v1/activity", headers=headers)

    assert response.status_code == 200
    payload = response.json()
    assert [event["event_type"] for event in payload[:3]] == [
        "task_status_updated",
        "task_created",
        "master_created",
    ]
    assert payload[0]["source"] == "admin_ui"
    assert payload[0]["master"]["id"] == master["id"]
    assert payload[0]["task_id"] == task["id"]
    assert payload[0]["description"] == "Статус задачи «Замена масла» изменён с planned на completed"


def test_activity_feed_filters_by_master_and_date(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_activity_api.db')
    headers = auth_headers(client, monkeypatch)

    master_a = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Иван Петров", "telegram_user_id": "1001", "is_active": True},
    ).json()
    master_b = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Сергей Иванов", "telegram_user_id": "1002", "is_active": True},
    ).json()

    client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_a["id"],
            "title": "Замена масла",
            "description": "ТО",
            "status": "planned",
            "work_date": "2026-05-20",
        },
    )
    client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_b["id"],
            "title": "Диагностика",
            "description": "Проверка двигателя",
            "status": "planned",
            "work_date": "2026-05-21",
        },
    )

    response = client.get(
        f"/api/v1/activity?master_id={master_b['id']}&date_from=2026-05-21&date_to=2026-05-21&event_type=task_created",
        headers=headers,
    )

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 1
    assert payload[0]["master"]["id"] == master_b["id"]
    assert payload[0]["event_type"] == "task_created"


def test_activity_feed_rejects_invalid_period(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_activity_api.db')
    headers = auth_headers(client, monkeypatch)

    response = client.get(
        "/api/v1/activity?date_from=2026-05-22&date_to=2026-05-21",
        headers=headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "date_from must be less than or equal to date_to"
