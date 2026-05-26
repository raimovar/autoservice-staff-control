from fastapi.testclient import TestClient

from app.test_support import auth_headers, build_client


def test_create_master_requires_auth(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_masters_tasks_api.db')

    response = client.post(
        "/api/v1/masters",
        json={"full_name": "Иван Петров", "telegram_user_id": "1001", "is_active": True},
    )

    assert response.status_code == 401


def test_admin_can_create_and_list_masters(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_masters_tasks_api.db')
    headers = auth_headers(client, monkeypatch)

    create_response = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Иван Петров", "telegram_user_id": "1001", "is_active": True},
    )

    assert create_response.status_code == 201
    payload = create_response.json()
    assert payload["id"]
    assert payload["full_name"] == "Иван Петров"
    assert payload["telegram_user_id"] == "1001"

    list_response = client.get("/api/v1/masters", headers=headers)
    assert list_response.status_code == 200
    assert len(list_response.json()) == 1


def test_admin_can_create_task_for_master(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_masters_tasks_api.db')
    headers = auth_headers(client, monkeypatch)

    master_response = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Иван Петров", "telegram_user_id": "1001", "is_active": True},
    )
    master_id = master_response.json()["id"]

    task_response = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_id,
            "title": "Замена масла",
            "description": "Провести ТО и заменить масло",
            "status": "planned",
            "client_name": "Алексей Смирнов",
            "vehicle_plate": "A123AA123",
            "client_phone": "+799****0000",
        },
    )

    assert task_response.status_code == 201
    payload = task_response.json()
    assert payload["title"] == "Замена масла"
    assert payload["status"] == "planned"
    assert payload["master"]["id"] == master_id
    assert payload["work_date"]


def test_admin_can_filter_tasks_by_master(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_masters_tasks_api.db')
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
        },
    )
    client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_b["id"],
            "title": "Диагностика",
            "description": "Проверка двигателя",
            "status": "in_progress",
        },
    )

    response = client.get(f"/api/v1/tasks?master_id={master_b['id']}", headers=headers)

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 1
    assert payload[0]["title"] == "Диагностика"


def test_admin_can_update_task_status_in_any_direction(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_masters_tasks_api.db')
    headers = auth_headers(client, monkeypatch)

    master_id = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Иван Петров", "telegram_user_id": "1001", "is_active": True},
    ).json()["id"]
    task_id = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_id,
            "title": "Замена колодок",
            "description": "Передняя ось",
            "status": "planned",
        },
    ).json()["id"]

    completed_response = client.patch(
        f"/api/v1/tasks/{task_id}",
        headers=headers,
        json={"status": "completed"},
    )

    assert completed_response.status_code == 200
    assert completed_response.json()["status"] == "completed"

    back_response = client.patch(
        f"/api/v1/tasks/{task_id}",
        headers=headers,
        json={"status": "planned"},
    )

    assert back_response.status_code == 200
    assert back_response.json()["status"] == "planned"



def test_admin_can_reassign_task_to_another_master_and_activity_is_logged(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_masters_tasks_api.db')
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
    task_id = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_a["id"],
            "title": "Замена колодок",
            "description": "Передняя ось",
            "status": "planned",
        },
    ).json()["id"]

    response = client.patch(
        f"/api/v1/tasks/{task_id}",
        headers=headers,
        json={"master_id": master_b["id"]},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["master_id"] == master_b["id"]
    assert payload["master"]["id"] == master_b["id"]
    assert payload["master"]["full_name"] == "Сергей Иванов"

    tasks_response = client.get(f"/api/v1/tasks?master_id={master_b['id']}", headers=headers)
    assert tasks_response.status_code == 200
    tasks_payload = tasks_response.json()
    assert len(tasks_payload) == 1
    assert tasks_payload[0]["id"] == task_id

    activity_response = client.get(
        "/api/v1/activity?event_type=task_master_reassigned",
        headers=headers,
    )
    assert activity_response.status_code == 200
    activity_payload = activity_response.json()
    assert len(activity_payload) == 1
    assert activity_payload[0]["task_id"] == task_id
    assert activity_payload[0]["master"]["id"] == master_b["id"]
    assert "переназначена" in activity_payload[0]["description"]
    assert "Иван Петров" in activity_payload[0]["description"]
    assert "Сергей Иванов" in activity_payload[0]["description"]

    unchanged_response = client.patch(
        f"/api/v1/tasks/{task_id}",
        headers=headers,
        json={"master_id": master_b["id"]},
    )
    assert unchanged_response.status_code == 200

    activity_again_response = client.get(
        "/api/v1/activity?event_type=task_master_reassigned",
        headers=headers,
    )
    assert activity_again_response.status_code == 200
    assert len(activity_again_response.json()) == 1


def test_admin_can_dismiss_master_from_date_and_release_future_planned_tasks(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_masters_tasks_api.db')
    headers = auth_headers(client, monkeypatch)

    master = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Иван Петров", "telegram_user_id": "1001", "is_active": True},
    ).json()
    historical_task = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master["id"],
            "title": "Историческая задача",
            "description": "До увольнения",
            "status": "completed",
            "work_date": "2026-05-20",
        },
    ).json()
    dismissal_day_task = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master["id"],
            "title": "В день увольнения",
            "description": "Должна стать unassigned",
            "status": "planned",
            "work_date": "2026-05-21",
        },
    ).json()
    future_task = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master["id"],
            "title": "Будущая задача",
            "description": "После увольнения",
            "status": "planned",
            "work_date": "2026-05-22",
        },
    ).json()
    in_progress_task = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master["id"],
            "title": "В работе на дату увольнения",
            "description": "Должна остаться за мастером",
            "status": "in_progress",
            "work_date": "2026-05-21",
        },
    ).json()
    completed_future_task = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master["id"],
            "title": "Завершена заранее",
            "description": "История должна сохраниться",
            "status": "completed",
            "work_date": "2026-05-22",
        },
    ).json()

    dismiss_response = client.patch(
        f"/api/v1/masters/{master['id']}",
        headers=headers,
        json={"dismissal_date": "2026-05-21"},
    )

    assert dismiss_response.status_code == 200
    dismissed_master = dismiss_response.json()
    assert dismissed_master["dismissal_date"] == "2026-05-21"
    assert dismissed_master["is_active"] is False

    masters_response = client.get("/api/v1/masters", headers=headers)
    assert masters_response.status_code == 200
    assert masters_response.json()[0]["dismissal_date"] == "2026-05-21"

    tasks_response = client.get("/api/v1/tasks", headers=headers)
    assert tasks_response.status_code == 200
    tasks_by_id = {task["id"]: task for task in tasks_response.json()}

    assert tasks_by_id[historical_task["id"]]["master_id"] == master["id"]
    assert tasks_by_id[historical_task["id"]]["master"]["id"] == master["id"]
    assert tasks_by_id[dismissal_day_task["id"]]["master_id"] is None
    assert tasks_by_id[dismissal_day_task["id"]]["master"] is None
    assert tasks_by_id[future_task["id"]]["master_id"] is None
    assert tasks_by_id[future_task["id"]]["master"] is None
    assert tasks_by_id[in_progress_task["id"]]["master_id"] == master["id"]
    assert tasks_by_id[in_progress_task["id"]]["master"]["id"] == master["id"]
    assert tasks_by_id[completed_future_task["id"]]["master_id"] == master["id"]
    assert tasks_by_id[completed_future_task["id"]]["master"]["id"] == master["id"]

    activity_response = client.get("/api/v1/activity", headers=headers)
    assert activity_response.status_code == 200
    payload = activity_response.json()
    assert payload[0]["event_type"] == "master_dismissed"
    assert payload[0]["master"]["id"] == master["id"]
    assert "2026-05-21" in payload[0]["description"]



def test_cannot_create_future_task_for_dismissed_master(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_masters_tasks_api.db')
    headers = auth_headers(client, monkeypatch)

    master = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Иван Петров", "telegram_user_id": "1001", "is_active": True},
    ).json()
    client.patch(
        f"/api/v1/masters/{master['id']}",
        headers=headers,
        json={"dismissal_date": "2026-05-21"},
    )

    response = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master["id"],
            "title": "Новая задача",
            "description": "После увольнения",
            "status": "planned",
            "work_date": "2026-05-22",
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Cannot assign task to dismissed master on or after dismissal date"



def test_admin_can_unassign_task_and_cannot_reassign_future_task_to_dismissed_master(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_masters_tasks_api.db')
    headers = auth_headers(client, monkeypatch)

    active_master = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Активный мастер", "telegram_user_id": "1001", "is_active": True},
    ).json()
    dismissed_master = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Уволенный мастер", "telegram_user_id": "1002", "is_active": True},
    ).json()
    client.patch(
        f"/api/v1/masters/{dismissed_master['id']}",
        headers=headers,
        json={"dismissal_date": "2026-05-21"},
    )
    task = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": active_master["id"],
            "title": "Диагностика",
            "description": "Проверить двигатель",
            "status": "planned",
            "work_date": "2026-05-22",
        },
    ).json()

    unassign_response = client.patch(
        f"/api/v1/tasks/{task['id']}",
        headers=headers,
        json={"master_id": None},
    )

    assert unassign_response.status_code == 200
    unassigned_payload = unassign_response.json()
    assert unassigned_payload["master_id"] is None
    assert unassigned_payload["master"] is None

    reassign_response = client.patch(
        f"/api/v1/tasks/{task['id']}",
        headers=headers,
        json={"master_id": dismissed_master["id"]},
    )

    assert reassign_response.status_code == 400
    assert reassign_response.json()["detail"] == "Cannot assign task to dismissed master on or after dismissal date"



def test_cannot_dismiss_master_with_invalid_date_format(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_masters_tasks_api.db')
    headers = auth_headers(client, monkeypatch)

    master = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Иван Петров", "telegram_user_id": "1001", "is_active": True},
    ).json()

    response = client.patch(
        f"/api/v1/masters/{master['id']}",
        headers=headers,
        json={"dismissal_date": "21-05-2026"},
    )

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert any(item["msg"] == "Value error, Invalid date format, expected YYYY-MM-DD" for item in detail)



def test_cannot_assign_task_to_inactive_master_without_dismissal_date(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_masters_tasks_api.db')
    headers = auth_headers(client, monkeypatch)

    inactive_master = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Неактивный мастер", "telegram_user_id": "1001", "is_active": False},
    ).json()

    response = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": inactive_master["id"],
            "title": "Новая задача",
            "description": "После деактивации",
            "status": "planned",
            "work_date": "2026-05-22",
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Cannot assign task to inactive master"



def test_cannot_dismiss_master_twice(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_masters_tasks_api.db')
    headers = auth_headers(client, monkeypatch)

    master = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Иван Петров", "telegram_user_id": "1001", "is_active": True},
    ).json()

    first_response = client.patch(
        f"/api/v1/masters/{master['id']}",
        headers=headers,
        json={"dismissal_date": "2026-05-21"},
    )
    assert first_response.status_code == 200

    second_response = client.patch(
        f"/api/v1/masters/{master['id']}",
        headers=headers,
        json={"dismissal_date": "2026-05-25"},
    )

    assert second_response.status_code == 400
    assert second_response.json()["detail"] == "Master is already dismissed"



def test_admin_can_delete_master_without_tasks(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_masters_tasks_api.db')
    headers = auth_headers(client, monkeypatch)

    master_id = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Удаляемый мастер", "telegram_user_id": "4444", "is_active": True},
    ).json()["id"]

    delete_response = client.delete(f"/api/v1/masters/{master_id}", headers=headers)
    assert delete_response.status_code == 204

    list_response = client.get("/api/v1/masters", headers=headers)
    assert list_response.status_code == 200
    assert list_response.json() == []

    activity_response = client.get("/api/v1/activity", headers=headers)
    assert activity_response.status_code == 200
    payload = activity_response.json()
    assert payload[0]["event_type"] == "master_deleted"
    assert payload[0]["master"] is None
    assert payload[1]["event_type"] == "master_created"
    assert payload[1]["master"] is None


def test_cannot_delete_master_with_tasks(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_masters_tasks_api.db')
    headers = auth_headers(client, monkeypatch)

    master_id = client.post(
        "/api/v1/masters",
        headers=headers,
        json={"full_name": "Иван Петров", "telegram_user_id": "1001", "is_active": True},
    ).json()["id"]
    client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_id,
            "title": "Замена масла",
            "description": "ТО",
            "status": "planned",
        },
    )

    delete_response = client.delete(f"/api/v1/masters/{master_id}", headers=headers)
    assert delete_response.status_code == 409
    assert delete_response.json()["detail"] == "Cannot delete master with existing tasks"


def test_dashboard_summary_groups_tasks_by_master_and_date(monkeypatch):
    monkeypatch.setenv("ADMIN_LOGIN", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "secret123")
    monkeypatch.setenv("AUTH_SECRET_KEY", "super-secret-key")
    monkeypatch.setenv("MASTER_TELEGRAM_BOT_SECRET", "telegram-bot-secret")
    client = build_client(monkeypatch, 'test_masters_tasks_api.db')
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
            "status": "in_progress",
            "work_date": "2026-05-20",
        },
    )
    client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "master_id": master_b["id"],
            "title": "Сход-развал",
            "description": "На завтра",
            "status": "planned",
            "work_date": "2026-05-21",
        },
    )

    response = client.get("/api/v1/dashboard/summary?work_date=2026-05-20", headers=headers)
    assert response.status_code == 200
    payload = response.json()
    assert payload["date"] == "2026-05-20"
    assert payload["masters_total"] == 2
    assert payload["tasks_total"] == 2
    assert payload["planned_total"] == 1
    assert payload["in_progress_total"] == 1
    assert payload["completed_total"] == 0
    assert len(payload["masters"]) == 2
    assert len(payload["masters"][0]["tasks"]) + len(payload["masters"][1]["tasks"]) == 2
