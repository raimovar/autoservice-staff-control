from app.test_support import auth_headers, build_client


def test_master_report_aggregates_tasks_for_selected_period(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_master_reports_api.db')
    headers = auth_headers(client, monkeypatch)

    master = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Иван Петров", "telegram_user_id": "1001", "is_active": True},
    ).json()

    for payload in [
        {
            "master_id": master["id"],
            "title": "Замена масла",
            "description": "ТО",
            "status": "planned",
            "work_date": "2026-05-20",
        },
        {
            "master_id": master["id"],
            "title": "Диагностика",
            "description": "Проверка двигателя",
            "status": "completed",
            "work_date": "2026-05-21",
        },
        {
            "master_id": master["id"],
            "title": "Сход-развал",
            "description": "На следующий день",
            "status": "in_progress",
            "work_date": "2026-05-22",
        },
    ]:
        response = client.post("/api/v1/tasks", headers=headers, json=payload)
        assert response.status_code == 201

    report_response = client.get(
        f"/api/v1/reports/masters/{master['id']}?date_from=2026-05-20&date_to=2026-05-21",
        headers=headers,
    )

    assert report_response.status_code == 200
    payload = report_response.json()
    assert payload["master"]["id"] == master["id"]
    assert payload["period"] == {"date_from": "2026-05-20", "date_to": "2026-05-21"}
    assert payload["summary"] == {
        "total": 2,
        "planned": 1,
        "in_progress": 0,
        "completed": 1,
    }
    assert [task["title"] for task in payload["tasks"]] == ["Замена масла", "Диагностика"]


def test_master_report_returns_empty_summary_for_period_without_tasks(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_master_reports_api.db')
    headers = auth_headers(client, monkeypatch)

    master = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Сергей Иванов", "telegram_user_id": "1002", "is_active": True},
    ).json()

    report_response = client.get(
        f"/api/v1/reports/masters/{master['id']}?date_from=2026-05-20&date_to=2026-05-21",
        headers=headers,
    )

    assert report_response.status_code == 200
    payload = report_response.json()
    assert payload["summary"] == {
        "total": 0,
        "planned": 0,
        "in_progress": 0,
        "completed": 0,
    }
    assert payload["tasks"] == []


def test_master_report_returns_not_found_for_unknown_master(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_master_reports_api.db')
    headers = auth_headers(client, monkeypatch)

    report_response = client.get(
        "/api/v1/reports/masters/missing-master?date_from=2026-05-20&date_to=2026-05-21",
        headers=headers,
    )

    assert report_response.status_code == 404
    assert report_response.json()["detail"] == "Master not found"


def test_master_report_rejects_invalid_period(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_master_reports_api.db')
    headers = auth_headers(client, monkeypatch)

    master = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Сергей Иванов", "telegram_user_id": "1002", "is_active": True},
    ).json()

    report_response = client.get(
        f"/api/v1/reports/masters/{master['id']}?date_from=2026-05-22&date_to=2026-05-21",
        headers=headers,
    )

    assert report_response.status_code == 400
    assert report_response.json()["detail"] == "date_from must be less than or equal to date_to"
