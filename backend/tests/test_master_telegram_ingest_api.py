from fastapi.testclient import TestClient

from app.test_support import auth_headers, build_client


def seed_master(client: TestClient, headers: dict[str, str], telegram_user_id: str = '1001') -> dict:
    response = client.post(
        '/api/v1/masters',
        headers=headers,
        json={'full_name': 'Иван Петров', 'telegram_user_id': telegram_user_id, 'is_active': True},
    )
    return response.json()


def test_telegram_ingest_creates_task_with_telegram_source_and_activity(monkeypatch):
    monkeypatch.setenv('ADMIN_LOGIN', 'admin')
    monkeypatch.setenv('ADMIN_PASSWORD', 'secret123')
    monkeypatch.setenv('AUTH_SECRET_KEY', 'super-secret-key')
    monkeypatch.setenv('MASTER_TELEGRAM_BOT_SECRET', 'telegram-bot-secret')
    client = build_client(monkeypatch, 'test_master_telegram_ingest_api.db', master_telegram=True)
    headers = auth_headers(client, monkeypatch)
    master = seed_master(client, headers)

    response = client.post(
        '/api/v1/master-telegram/messages',
        json={
            'telegram_user_id': '1001',
            'bot_secret': 'telegram-bot-secret',
            'text': 'Клиент +79990000000, авто A123AA123, замена масла и фильтра',
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload['task']['master_id'] == master['id']
    assert payload['task']['status'] == 'completed'
    assert payload['task']['client_phone'] == '+79990000000'
    assert payload['task']['vehicle_plate'] == 'A123AA123'
    assert payload['task']['description'] == 'Клиент +79990000000, авто A123AA123, замена масла и фильтра'
    assert payload['message'] == 'Работа зафиксирована.'

    activity_response = client.get('/api/v1/activity?source=telegram_bot', headers=headers)
    assert activity_response.status_code == 200
    activity_payload = activity_response.json()
    assert len(activity_payload) == 1
    assert activity_payload[0]['source'] == 'telegram_bot'
    assert activity_payload[0]['event_type'] == 'task_created'
    assert activity_payload[0]['task_id'] == payload['task']['id']


def test_telegram_ingest_rejects_unknown_master(monkeypatch):
    monkeypatch.setenv('ADMIN_LOGIN', 'admin')
    monkeypatch.setenv('ADMIN_PASSWORD', 'secret123')
    monkeypatch.setenv('AUTH_SECRET_KEY', 'super-secret-key')
    monkeypatch.setenv('MASTER_TELEGRAM_BOT_SECRET', 'telegram-bot-secret')
    client = build_client(monkeypatch, 'test_master_telegram_ingest_api.db', master_telegram=True)

    response = client.post(
        '/api/v1/master-telegram/messages',
        json={
            'telegram_user_id': '9999',
            'bot_secret': 'telegram-bot-secret',
            'text': 'Замена колодок',
        },
    )

    assert response.status_code == 404
    assert response.json()['detail'] == 'Master not found'


def test_telegram_ingest_rejects_invalid_secret(monkeypatch):
    monkeypatch.setenv('ADMIN_LOGIN', 'admin')
    monkeypatch.setenv('ADMIN_PASSWORD', 'secret123')
    monkeypatch.setenv('AUTH_SECRET_KEY', 'super-secret-key')
    monkeypatch.setenv('MASTER_TELEGRAM_BOT_SECRET', 'telegram-bot-secret')
    client = build_client(monkeypatch, 'test_master_telegram_ingest_api.db', master_telegram=True)
    headers = auth_headers(client, monkeypatch)
    seed_master(client, headers)

    response = client.post(
        '/api/v1/master-telegram/messages',
        json={
            'telegram_user_id': '1001',
            'bot_secret': 'wrong-secret',
            'text': 'Замена колодок',
        },
    )

    assert response.status_code == 404
    assert response.json()['detail'] == 'Master not found'
