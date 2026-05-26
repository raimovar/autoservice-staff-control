from __future__ import annotations

from typing import Any

STATUS_LABELS = {
    'planned': 'Планируется',
    'in_progress': 'В работе',
    'completed': 'Выполнено',
}


def format_dashboard(payload: dict[str, Any]) -> str:
    summary = payload['summary']
    tasks = payload['tasks']
    lines = [
        f"Мастер: {payload['master']['full_name']}",
        f"Задач всего: {summary['total']} · В работе: {summary['in_progress']} · Запланировано: {summary['planned']} · Выполнено: {summary['completed']}",
    ]
    if not tasks:
        lines.append('У вас пока нет задач.')
        return '\n'.join(lines)

    lines.append('')
    lines.append('Ваши задачи:')
    for index, item in enumerate(tasks, start=1):
        task = item['task']
        status = STATUS_LABELS.get(task['status'], task['status'])
        subject = task.get('vehicle_plate') or task.get('client_name') or 'без привязки'
        lines.append(f"{index}. {task['title']} — {status} ({subject})")
    return '\n'.join(lines)


def format_task_context(payload: dict[str, Any]) -> str:
    task = payload['task']
    customer = payload.get('customer')
    vehicle = payload.get('vehicle')
    customer_history = payload.get('customer_history') or {}
    vehicle_history = payload.get('vehicle_history') or {}

    lines = [
        f"Задача: {task['title']}",
        f"Статус: {STATUS_LABELS.get(task['status'], task['status'])}",
        f"Описание: {task['description']}",
    ]
    if customer:
        lines.append(f"Клиент: {customer['full_name']} · {customer['phone']}")
    if vehicle:
        car_name = ' '.join(part for part in [vehicle.get('brand'), vehicle.get('model')] if part)
        suffix = f" ({car_name})" if car_name else ''
        lines.append(f"Авто: {vehicle['plate_number']}{suffix}")
    lines.append(
        f"История клиента: {len(customer_history.get('completed_tasks', []))} завершённых работ · История авто: {len(vehicle_history.get('completed_tasks', []))}"
    )
    if payload.get('completion_note'):
        lines.append(f"Итог: {payload['completion_note']}")
    return '\n'.join(lines)


def format_task_status_card(payload: dict[str, Any], header: str = 'Статус обновлён.') -> str:
    task = payload['task']
    lines = [
        header,
        f"Задача: {task['title']}",
        f"Статус: {STATUS_LABELS.get(task['status'], task['status'])}",
        f"Описание: {task['description']}",
    ]
    note = payload.get('completion_note') or payload.get('note')
    if note:
        lines.append(f"Итог: {note}")
    return '\n'.join(lines)


def format_status_update(payload: dict[str, Any]) -> str:
    task = payload.get('task', payload)
    return f"Задача \"{task['title']}\" переведена в статус: {STATUS_LABELS.get(task['status'], task['status'])}"
