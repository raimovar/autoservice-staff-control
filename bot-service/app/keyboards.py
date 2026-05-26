from telegram import InlineKeyboardButton, InlineKeyboardMarkup

STATUS_CALLBACKS = [
    ('🟡 План', 'planned'),
    ('🛠 В работе', 'in_progress'),
    ('✅ Готово', 'completed'),
]


def _status_buttons(task_id: str, available_statuses: list[str] | None) -> list[InlineKeyboardButton]:
    if available_statuses is None:
        available_statuses = [status for _, status in STATUS_CALLBACKS]
    return [
        InlineKeyboardButton(label, callback_data=f"status:{task_id}:{status}")
        for label, status in STATUS_CALLBACKS
        if status in available_statuses
    ]


def dashboard_keyboard(tasks: list[dict]) -> InlineKeyboardMarkup:
    rows = []
    for item in tasks[:8]:
        task = item['task']
        rows.append([InlineKeyboardButton(f"📋 {task['title']}", callback_data=f"task:{task['id']}")])
    return InlineKeyboardMarkup(rows)


def task_context_keyboard(task_id: str, available_statuses: list[str] | None = None) -> InlineKeyboardMarkup:
    rows = []
    status_buttons = _status_buttons(task_id, available_statuses)
    if status_buttons:
        rows.append(status_buttons)
    rows.append([InlineKeyboardButton('⬅️ К задачам', callback_data='dashboard')])
    return InlineKeyboardMarkup(rows)


def status_updated_keyboard(task_id: str, available_statuses: list[str] | None = None) -> InlineKeyboardMarkup:
    rows = []
    status_buttons = _status_buttons(task_id, available_statuses)
    if status_buttons:
        rows.append(status_buttons)
    rows.append([InlineKeyboardButton('↩️ Обновить задачу', callback_data=f"task:{task_id}"), InlineKeyboardButton('📋 К задачам', callback_data='dashboard')])
    return InlineKeyboardMarkup(rows)
