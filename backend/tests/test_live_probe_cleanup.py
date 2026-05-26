from pathlib import Path

from app.test_support import auth_headers, build_client


def test_cleanup_live_probe_entities_removes_only_targeted_records(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    db_path = Path("test_live_probe_cleanup.db")
    if db_path.exists():
        db_path.unlink()
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///./test_live_probe_cleanup.db")

    client = build_client(monkeypatch, "test_live_probe_cleanup.db")
    headers = auth_headers(client, monkeypatch)

    probe_master = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Live Persistence Master", "telegram_user_id": "900001", "is_active": True},
    )
    assert probe_master.status_code == 201
    probe_master_id = probe_master.json()["id"]

    survivor_master = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Regular Master", "telegram_user_id": "900002", "is_active": True},
    )
    assert survivor_master.status_code == 201
    survivor_master_id = survivor_master.json()["id"]

    probe_customer = client.post(
        "/api/v1/customers",
        headers=headers,
        json={
            "full_name": "Live Customer",
            "phone": "+7 (999) 123-45-67",
            "vehicle": {"plate_number": "A555AA123", "brand": "Lada", "model": "Vesta", "year": 2020},
        },
    )
    assert probe_customer.status_code == 201
    probe_customer_id = probe_customer.json()["id"]
    probe_vehicle_id = probe_customer.json()["vehicles"][0]["id"]

    survivor_customer = client.post(
        "/api/v1/customers",
        headers=headers,
        json={
            "full_name": "Regular Customer",
            "phone": "+7 (999) 222-33-44",
            "vehicle": {"plate_number": "B777BB123", "brand": "Kia", "model": "Rio", "year": 2021},
        },
    )
    assert survivor_customer.status_code == 201
    survivor_customer_id = survivor_customer.json()["id"]

    probe_task = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": probe_master_id,
            "title": "Live Persist Task",
            "description": "Probe task",
            "status": "completed",
            "client_name": "Live Customer",
            "vehicle_plate": "A555AA123",
            "client_phone": "8 (999) 123-45-67",
        },
    )
    assert probe_task.status_code == 201
    probe_task_id = probe_task.json()["id"]

    survivor_task = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": survivor_master_id,
            "title": "Regular Task",
            "description": "Keep me",
            "status": "completed",
            "client_name": "Regular Customer",
            "vehicle_plate": "B777BB123",
            "client_phone": "8 (999) 222-33-44",
        },
    )
    assert survivor_task.status_code == 201
    survivor_task_id = survivor_task.json()["id"]

    from app.services.live_probe_cleanup import LiveProbeCleanupPlan, cleanup_live_probe_entities

    summary = cleanup_live_probe_entities(
        LiveProbeCleanupPlan(
            master_ids=[probe_master_id],
            customer_ids=[probe_customer_id],
            vehicle_ids=[probe_vehicle_id],
            task_ids=[probe_task_id],
        )
    )

    assert summary.deleted_activity_events == 2
    assert summary.deleted_tasks == 1
    assert summary.deleted_vehicles == 1
    assert summary.deleted_customers == 1
    assert summary.deleted_masters == 1

    masters_response = client.get("/api/v1/masters", headers=headers)
    assert masters_response.status_code == 200
    assert [item["id"] for item in masters_response.json()] == [survivor_master_id]

    tasks_response = client.get("/api/v1/tasks", headers=headers)
    assert tasks_response.status_code == 200
    assert [item["id"] for item in tasks_response.json()] == [survivor_task_id]

    search_response = client.get("/api/v1/customers/search?q=89992223344", headers=headers)
    assert search_response.status_code == 200
    payload = search_response.json()
    assert [item["id"] for item in payload] == [survivor_customer_id]

    history_response = client.get(f"/api/v1/customers/{survivor_customer_id}/history", headers=headers)
    assert history_response.status_code == 200
    history_payload = history_response.json()
    assert history_payload["customer"]["id"] == survivor_customer_id
    assert [item["id"] for item in history_payload["completed_tasks"]] == [survivor_task_id]
