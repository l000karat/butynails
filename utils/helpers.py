"""
Вспомогательные функции форматирования и валидации.
"""

import re
from datetime import date
from typing import Any

MONTHS_RU = (
    "",
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
)

WEEKDAYS_RU = (
    "понедельник",
    "вторник",
    "среда",
    "четверг",
    "пятница",
    "суббота",
    "воскресенье",
)


def format_date_ru(d: date) -> str:
    """Красивое отображение даты на русском."""
    return f"{d.day} {MONTHS_RU[d.month]} {d.year} ({WEEKDAYS_RU[d.weekday()]})"


def format_schedule_message(work_date: date, slots: list[dict[str, Any]]) -> str:
    """HTML-сообщение расписания на дату для канала."""
    lines = [
        f"<b>📅 Расписание на {format_date_ru(work_date)}</b>",
        "",
    ]
    if not slots:
        lines.append("<i>Слотов нет</i>")
        return "\n".join(lines)

    for s in slots:
        if s.get("booking_id"):
            name = s.get("client_name", "—")
            phone = s.get("client_phone", "—")
            lines.append(
                f"🕐 <b>{s['time']}</b> — занято\n"
                f"   👤 {name}\n"
                f"   📞 {phone}"
            )
        elif s.get("is_available"):
            lines.append(f"🕐 <b>{s['time']}</b> — <i>свободно</i>")
        else:
            lines.append(f"🕐 <b>{s['time']}</b> — недоступно")

    return "\n".join(lines)


def is_valid_phone(phone: str) -> bool:
    """Простая проверка номера телефона."""
    cleaned = re.sub(r"[\s\-\(\)]", "", phone)
    return bool(re.fullmatch(r"\+?\d{10,15}", cleaned))
