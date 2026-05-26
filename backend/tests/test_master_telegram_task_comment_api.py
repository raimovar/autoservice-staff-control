from fastapi.testclient import TestClient

from app.test_support import auth_headers, build_client


def seed_master(client: TestClient, headers: dict[str, str], telegram_user_id: str = '1001') -> str:
    response = client.post(
        '/api/v1/masters',
        headers=headers,
        json={'full_name': 'Иван Петров', 'telegram_user_id': telegram_user_id, 'is_active': True},
    )
    return response.json()['id']


def test_master_can_add_comment_to_own_task_and_comment_is_saved_in_activity(monkeypatch):
    monkeypatch.setenv('ADMIN_LOGIN', 'admin')
    monkeypatch.setenv('ADMIN_PASSWORD', 'secret123')
    monkeypatch.setenv('AUTH_SECRET_KEY', 'super-secret-key')
    monkeypatch.setenv('MASTER_TELEGRAM_BOT_SECRET', 'telegram-bot-secret')
    client = build_client(monkeypatch, 'test_master_telegram_task_comment_api.db', master_telegram=True)
    headers = auth_headers(client, monkeypatch)

    master_id = seed_master(client, headers, telegram_user_id='1001')
    task = client.post(
        '/api/v1/tasks',
        headers=headers,
        json={
            'master_id': master_id,
            'title': 'Замена масла',
            'description': 'ТО',
            'status': 'planned',
        },
    ).json()

    token = client.post(
        '/api/v1/master-telegram/auth',
        json={'telegram_user_id': '1001', 'bot_secret': 'telegram-bot-secret'},
    ).json()['access_token']

    response = client.post(
        f"/api/v1/master-telegram/tasks/{task['id']}/comments",
        headers={'Authorization': f'Bearer {token}'},
        json={'comment': 'Начал работу, жду фильтр со склада'},
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload['task']['id'] == task['id']
    assert payload['comment'] == 'Начал работу, жду фильтр со склада'

    activity_response = client.get(
        '/api/v1/activity?source=telegram_bot&event_type=task_comment_added',
        headers=headers,
    )
    assert activity_response.status_code == 200
    activity_payload = activity_response.json()
    assert len(activity_payload) == 1
    assert activity_payload[0]['task_id'] == task['id']
    assert 'Начал работу, жду фильтр со склада' in activity_payload[0]['description']


def test_master_cannot_add_comment_to_foreign_task(monkeypatch):
    monkeypatch.setenv('ADMIN_LOGIN', 'admin')
    monkeypatch.setenv('ADMIN_PASSWORD', 'secret123')
    monkeypatch.setenv('AUTH_SECRET_KEY', 'super-secret-key')
    monkeypatch.setenv('MASTER_TELEGRAM_BOT_SECRET', 'telegram-bot-secret')
    client = build_client(monkeypatch, 'test_master_telegram_task_comment_api.db', master_telegram=True)
    headers = auth_headers(client, monkeypatch)

    master_a = seed_master(client, headers, telegram_user_id='1001')
    master_b = seed_master(client, headers, telegram_user_id='1002')
    foreign_task = client.post(
        '/api/v1/tasks',
        headers=headers,
        json={
            'master_id': master_b,
            'title': 'Диагностика',
            'description': 'Проверка двигателя',
            'status': 'planned',
        },
    ).json()

    token = client.post(
        '/api/v1/master-telegram/auth',
        json={'telegram_user_id': '1001', 'bot_secret': 'telegram-bot-secret'},
    ).json()['access_token']

    response = client.post(
        f"/api/v1/master-telegram/tasks/{foreign_task['id']}/comments",
        headers={'Authorization': f'Bearer {token}'},
        json={'comment': 'Это не моя задача'},
    )

    assert response.status_code == 403
