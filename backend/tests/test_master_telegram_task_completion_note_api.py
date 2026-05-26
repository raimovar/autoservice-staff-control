from fastapi.testclient import TestClient

from app.test_support import auth_headers, build_client


def seed_master(client: TestClient, headers: dict[str, str], telegram_user_id: str = '1001') -> str:
    response = client.post(
        '/api/v1/masters',
        headers=headers,
        json={'full_name': 'Иван Петров', 'telegram_user_id': telegram_user_id, 'is_active': True},
    )
    return response.json()['id']


def issue_master_token(client: TestClient, telegram_user_id: str = '1001') -> str:
    return client.post(
        '/api/v1/master-telegram/auth',
        json={'telegram_user_id': telegram_user_id, 'bot_secret': 'telegram-bot-secret'},
    ).json()['access_token']


def test_master_can_add_completion_note_to_completed_task_and_note_is_logged_and_visible_in_context(monkeypatch):
    monkeypatch.setenv('ADMIN_LOGIN', 'admin')
    monkeypatch.setenv('ADMIN_PASSWORD', 'secret123')
    monkeypatch.setenv('AUTH_SECRET_KEY', 'super-secret-key')
    monkeypatch.setenv('MASTER_TELEGRAM_BOT_SECRET', 'telegram-bot-secret')
    client = build_client(monkeypatch, 'test_master_telegram_task_completion_note_api.db', master_telegram=True)
    headers = auth_headers(client, monkeypatch)

    master_id = seed_master(client, headers, telegram_user_id='1001')
    task = client.post(
        '/api/v1/tasks',
        headers=headers,
        json={
            'master_id': master_id,
            'title': 'Финальная сборка',
            'description': 'Проверить и выдать авто',
            'status': 'completed',
        },
    ).json()
    token = issue_master_token(client)
    master_headers = {'Authorization': f'Bearer {token}'}

    response = client.post(
        f"/api/v1/master-telegram/tasks/{task['id']}/completion-note",
        headers=master_headers,
        json={'note': 'Авто выдано клиенту, рекомендации переданы.'},
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload['task']['id'] == task['id']
    assert payload['note'] == 'Авто выдано клиенту, рекомендации переданы.'

    activity_response = client.get(
        '/api/v1/activity?source=telegram_bot&event_type=task_completion_note_added',
        headers=headers,
    )
    assert activity_response.status_code == 200
    activity_payload = activity_response.json()
    assert len(activity_payload) == 1
    assert activity_payload[0]['task_id'] == task['id']
    assert 'Итог по задаче «Финальная сборка»: Авто выдано клиенту, рекомендации переданы.' in activity_payload[0]['description']

    context_response = client.get(f"/api/v1/master-telegram/tasks/{task['id']}/context", headers=master_headers)
    assert context_response.status_code == 200
    context_payload = context_response.json()
    assert context_payload['completion_note'] == 'Авто выдано клиенту, рекомендации переданы.'


def test_completion_note_context_preserves_exact_note_when_task_title_contains_colon(monkeypatch):
    monkeypatch.setenv('ADMIN_LOGIN', 'admin')
    monkeypatch.setenv('ADMIN_PASSWORD', 'secret123')
    monkeypatch.setenv('AUTH_SECRET_KEY', 'super-secret-key')
    monkeypatch.setenv('MASTER_TELEGRAM_BOT_SECRET', 'telegram-bot-secret')
    client = build_client(monkeypatch, 'test_master_telegram_task_completion_note_api.db', master_telegram=True)
    headers = auth_headers(client, monkeypatch)

    master_id = seed_master(client, headers, telegram_user_id='1001')
    task = client.post(
        '/api/v1/tasks',
        headers=headers,
        json={
            'master_id': master_id,
            'title': 'ТО: диагностика',
            'description': 'Проверить узлы и выдать заключение',
            'status': 'completed',
        },
    ).json()
    token = issue_master_token(client)
    master_headers = {'Authorization': f'Bearer {token}'}

    response = client.post(
        f"/api/v1/master-telegram/tasks/{task['id']}/completion-note",
        headers=master_headers,
        json={'note': 'Готово полностью'},
    )

    assert response.status_code == 201
    context_response = client.get(f"/api/v1/master-telegram/tasks/{task['id']}/context", headers=master_headers)
    assert context_response.status_code == 200
    assert context_response.json()['completion_note'] == 'Готово полностью'


def test_master_cannot_add_completion_note_to_non_completed_task(monkeypatch):
    monkeypatch.setenv('ADMIN_LOGIN', 'admin')
    monkeypatch.setenv('ADMIN_PASSWORD', 'secret123')
    monkeypatch.setenv('AUTH_SECRET_KEY', 'super-secret-key')
    monkeypatch.setenv('MASTER_TELEGRAM_BOT_SECRET', 'telegram-bot-secret')
    client = build_client(monkeypatch, 'test_master_telegram_task_completion_note_api.db', master_telegram=True)
    headers = auth_headers(client, monkeypatch)

    master_id = seed_master(client, headers, telegram_user_id='1001')
    task = client.post(
        '/api/v1/tasks',
        headers=headers,
        json={
            'master_id': master_id,
            'title': 'Шиномонтаж',
            'description': 'Снять и поставить комплект',
            'status': 'in_progress',
        },
    ).json()
    token = issue_master_token(client)

    response = client.post(
        f"/api/v1/master-telegram/tasks/{task['id']}/completion-note",
        headers={'Authorization': f'Bearer {token}'},
        json={'note': 'Работа завершена.'},
    )

    assert response.status_code == 400
    assert response.json()['detail'] == 'Completion note can only be added to completed tasks'
