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


def test_master_can_move_own_task_from_planned_to_in_progress_and_activity_is_logged(monkeypatch):
    monkeypatch.setenv('ADMIN_LOGIN', 'admin')
    monkeypatch.setenv('ADMIN_PASSWORD', 'secret123')
    monkeypatch.setenv('AUTH_SECRET_KEY', 'super-secret-key')
    monkeypatch.setenv('MASTER_TELEGRAM_BOT_SECRET', 'telegram-bot-secret')
    client = build_client(monkeypatch, 'test_master_telegram_task_status_api.db', master_telegram=True)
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
    token = issue_master_token(client)

    response = client.patch(
        f"/api/v1/master-telegram/tasks/{task['id']}",
        headers={'Authorization': f'Bearer {token}'},
        json={'status': 'in_progress'},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload['task']['id'] == task['id']
    assert payload['task']['status'] == 'in_progress'
    assert payload['available_statuses'] == ['planned', 'completed']

    activity_response = client.get(
        '/api/v1/activity?source=telegram_bot&event_type=task_status_updated',
        headers=headers,
    )
    assert activity_response.status_code == 200
    activity_payload = activity_response.json()
    assert len(activity_payload) == 1
    assert activity_payload[0]['task_id'] == task['id']
    assert 'изменён с planned на in_progress' in activity_payload[0]['description']


def test_master_can_move_own_task_directly_from_planned_to_completed(monkeypatch):
    monkeypatch.setenv('ADMIN_LOGIN', 'admin')
    monkeypatch.setenv('ADMIN_PASSWORD', 'secret123')
    monkeypatch.setenv('AUTH_SECRET_KEY', 'super-secret-key')
    monkeypatch.setenv('MASTER_TELEGRAM_BOT_SECRET', 'telegram-bot-secret')
    client = build_client(monkeypatch, 'test_master_telegram_task_status_api.db', master_telegram=True)
    headers = auth_headers(client, monkeypatch)

    master_id = seed_master(client, headers, telegram_user_id='1001')
    task = client.post(
        '/api/v1/tasks',
        headers=headers,
        json={
            'master_id': master_id,
            'title': 'Диагностика',
            'description': 'Проверка двигателя',
            'status': 'planned',
        },
    ).json()
    token = issue_master_token(client)

    response = client.patch(
        f"/api/v1/master-telegram/tasks/{task['id']}",
        headers={'Authorization': f'Bearer {token}'},
        json={'status': 'completed'},
    )

    assert response.status_code == 200
    assert response.json()['task']['status'] == 'completed'

    task_response = client.get(
        '/api/v1/master-telegram/tasks',
        headers={'Authorization': f'Bearer {token}'},
    )
    assert task_response.status_code == 200
    assert task_response.json()[0]['status'] == 'completed'


def test_dashboard_and_context_expose_only_next_available_statuses(monkeypatch):
    monkeypatch.setenv('ADMIN_LOGIN', 'admin')
    monkeypatch.setenv('ADMIN_PASSWORD', 'secret123')
    monkeypatch.setenv('AUTH_SECRET_KEY', 'super-secret-key')
    monkeypatch.setenv('MASTER_TELEGRAM_BOT_SECRET', 'telegram-bot-secret')
    client = build_client(monkeypatch, 'test_master_telegram_task_status_api.db', master_telegram=True)
    headers = auth_headers(client, monkeypatch)

    master_id = seed_master(client, headers, telegram_user_id='1001')
    task = client.post(
        '/api/v1/tasks',
        headers=headers,
        json={
            'master_id': master_id,
            'title': 'Финишная мойка',
            'description': 'Подготовить авто',
            'status': 'in_progress',
        },
    ).json()
    token = issue_master_token(client)
    master_headers = {'Authorization': f'Bearer {token}'}

    dashboard_response = client.get('/api/v1/master-telegram/dashboard', headers=master_headers)
    context_response = client.get(f"/api/v1/master-telegram/tasks/{task['id']}/context", headers=master_headers)

    assert dashboard_response.status_code == 200
    dashboard_payload = dashboard_response.json()
    assert dashboard_payload['tasks'][0]['available_statuses'] == ['planned', 'completed']

    assert context_response.status_code == 200
    context_payload = context_response.json()
    assert context_payload['task']['status'] == 'in_progress'
    assert context_payload['available_statuses'] == ['planned', 'completed']
