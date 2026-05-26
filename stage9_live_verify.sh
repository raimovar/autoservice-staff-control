#!/usr/bin/env bash
set -euo pipefail
sshpass -p 'kP6wQ5oM5vlF' ssh -o StrictHostKeyChecking=no root@2.26.86.28 <<'SSH'
set -euo pipefail
cd ~/autoservice-staff-control/docker
ADMIN_TOKEN=$(docker exec docker-backend-1 sh -lc "python - <<'PY'
from app.services.auth import get_auth_service
svc = get_auth_service()
admin = svc._build_admin()
print(svc.create_access_token(admin))
PY")
BOT_SECRET=$(docker exec docker-backend-1 sh -lc "python - <<'PY'
from app.core.config import get_settings
print(get_settings().master_telegram_bot_secret)
PY")

python3 - <<'PY' "$ADMIN_TOKEN" "$BOT_SECRET"
import json
import sys
import urllib.request
import urllib.error
import time
import subprocess

BASE = 'http://127.0.0.1:18000'
ADMIN_TOKEN = sys.argv[1].strip()
BOT_SECRET = sys.argv[2].strip()
ADMIN_HEADERS = {'Authorization': f'Bearer {ADMIN_TOKEN}', 'Content-Type': 'application/json'}
SUFFIX = str(int(time.time()))
MASTER_TG = '9' + SUFFIX[-5:]
PLATE = f'A{SUFFIX[-3:]}AA123'
PHONE_PLUS = f'+7 (999) 12{SUFFIX[-2]}-{SUFFIX[-2:]}-{SUFFIX[-2:]}'
PHONE_SEARCH = '7999' + f'12{SUFFIX[-2]}{SUFFIX[-2:]}{SUFFIX[-2:]}'
PHONE_TASK = '8 (999) 12' + SUFFIX[-2] + '-' + SUFFIX[-2:] + '-' + SUFFIX[-2:]


def request(method, path, headers, data=None):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(BASE + path, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = resp.read().decode()
        return resp.status, json.loads(payload) if payload else None

status, master = request('POST', '/api/v1/masters', ADMIN_HEADERS, {
    'full_name': f'Live Persistence Master {SUFFIX}',
    'telegram_user_id': MASTER_TG,
    'is_active': True,
})
master_id = master['id']
status, customer = request('POST', '/api/v1/customers', ADMIN_HEADERS, {
    'full_name': f'Live Customer {SUFFIX}',
    'phone': PHONE_PLUS,
    'notes': 'live probe',
    'vehicle': {'plate_number': PLATE, 'brand': 'Toyota', 'model': 'Camry', 'year': 2019},
})
customer_id = customer['id']
status, task = request('POST', '/api/v1/tasks', ADMIN_HEADERS, {
    'master_id': master_id,
    'title': f'Live Persist Task {SUFFIX}',
    'description': 'runtime probe',
    'status': 'completed',
    'client_name': f'live customer {SUFFIX}',
    'vehicle_plate': PLATE.lower(),
    'client_phone': PHONE_TASK,
})
task_id = task['id']
status, auth_payload = request('POST', '/api/v1/master-telegram/auth', {'Content-Type': 'application/json'}, {
    'telegram_user_id': MASTER_TG,
    'bot_secret': BOT_SECRET,
})
master_headers = {'Authorization': f"Bearer {auth_payload['access_token']}"}
_, search = request('GET', f'/api/v1/customers/search?q={PHONE_SEARCH}', ADMIN_HEADERS)
_, ch = request('GET', f'/api/v1/customers/{customer_id}/history', ADMIN_HEADERS)
_, vh = request('GET', f'/api/v1/vehicles/{PLATE}/history', ADMIN_HEADERS)
_, ctx = request('GET', f'/api/v1/master-telegram/tasks/{task_id}/context', master_headers)
print('BEFORE', json.dumps({'master_id': master_id, 'customer_id': customer_id, 'task_id': task_id, 'plate': PLATE, 'search_count': len(search), 'customer_history_tasks': len(ch.get('completed_tasks', [])), 'vehicle_history_tasks': len(vh.get('completed_tasks', [])), 'context_customer_id': ctx.get('customer', {}).get('id') if ctx.get('customer') else None, 'context_vehicle_plate': ctx.get('vehicle', {}).get('plate_number') if ctx.get('vehicle') else None}, ensure_ascii=False))
subprocess.run(['docker', 'restart', 'docker-backend-1'], check=True, stdout=subprocess.DEVNULL)
time.sleep(8)
admin_token = subprocess.check_output(['docker', 'exec', 'docker-backend-1', 'sh', '-lc', "python - <<'PY'\nfrom app.services.auth import get_auth_service\nsvc = get_auth_service()\nadmin = svc._build_admin()\nprint(svc.create_access_token(admin))\nPY"], text=True).strip()
bot_secret = subprocess.check_output(['docker', 'exec', 'docker-backend-1', 'sh', '-lc', "python - <<'PY'\nfrom app.core.config import get_settings\nprint(get_settings().master_telegram_bot_secret)\nPY"], text=True).strip()
admin_headers = {'Authorization': f'Bearer {admin_token}', 'Content-Type': 'application/json'}
_, auth_payload = request('POST', '/api/v1/master-telegram/auth', {'Content-Type': 'application/json'}, {'telegram_user_id': MASTER_TG, 'bot_secret': bot_secret})
master_headers = {'Authorization': f"Bearer {auth_payload['access_token']}"}
_, search2 = request('GET', f'/api/v1/customers/search?q={PHONE_SEARCH}', admin_headers)
_, ch2 = request('GET', f'/api/v1/customers/{customer_id}/history', admin_headers)
_, vh2 = request('GET', f'/api/v1/vehicles/{PLATE}/history', admin_headers)
_, ctx2 = request('GET', f'/api/v1/master-telegram/tasks/{task_id}/context', master_headers)
print('AFTER', json.dumps({'search_count': len(search2), 'customer_history_tasks': len(ch2.get('completed_tasks', [])), 'vehicle_history_tasks': len(vh2.get('completed_tasks', [])), 'context_customer_id': ctx2.get('customer', {}).get('id') if ctx2.get('customer') else None, 'context_vehicle_plate': ctx2.get('vehicle', {}).get('plate_number') if ctx2.get('vehicle') else None, 'checks_ok': len(search2) >= 1 and len(ch2.get('completed_tasks', [])) >= 1 and len(vh2.get('completed_tasks', [])) >= 1 and ctx2.get('customer', {}).get('id') == customer_id and ctx2.get('vehicle', {}).get('plate_number') == PLATE}, ensure_ascii=False))
PY
SSH
