"""
Inline-календарь для выбора даты.
"""

from datetime import date, timedelta

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from utils.helpers import MONTHS_RU


def build_calendar_kb(
    available_dates: set[date],
    year: int,
    month: int,
    prefix: str = "cal",
    min_date: date | None = None,
    max_date: date | None = None,
) -> InlineKeyboardMarkup:
    """
    Строит календарь на месяц.
    prefix — префикс callback_data (cal / acal для админа).
    """
    builder = InlineKeyboardBuilder()

    # Заголовок месяца
    builder.row(
        InlineKeyboardButton(
            text=f"📅 {MONTHS_RU[month].capitalize()} {year}",
            callback_data=f"{prefix}:ignore",
        )
    )

    # Дни недели
    weekdays = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    builder.row(
        *[InlineKeyboardButton(text=d, callback_data=f"{prefix}:ignore") for d in weekdays]
    )

    first_day = date(year, month, 1)
    # Смещение: понедельник = 0
    start_offset = first_day.weekday()

    if month == 12:
        next_month = date(year + 1, 1, 1)
    else:
        next_month = date(year, month + 1, 1)
    days_in_month = (next_month - timedelta(days=1)).day

    row_buttons: list[InlineKeyboardButton] = []

    # Пустые ячейки до первого дня
    for _ in range(start_offset):
        row_buttons.append(
            InlineKeyboardButton(text=" ", callback_data=f"{prefix}:ignore")
        )

    for day in range(1, days_in_month + 1):
        current = date(year, month, day)
        if min_date and current < min_date:
            row_buttons.append(
                InlineKeyboardButton(text=" ", callback_data=f"{prefix}:ignore")
            )
        elif max_date and current > max_date:
            row_buttons.append(
                InlineKeyboardButton(text=" ", callback_data=f"{prefix}:ignore")
            )
        elif current in available_dates:
            row_buttons.append(
                InlineKeyboardButton(
                    text=str(day),
                    callback_data=f"{prefix}:day:{current.isoformat()}",
                )
            )
        else:
            row_buttons.append(
                InlineKeyboardButton(text="·", callback_data=f"{prefix}:ignore")
            )

        if len(row_buttons) == 7:
            builder.row(*row_buttons)
            row_buttons = []

    if row_buttons:
        while len(row_buttons) < 7:
            row_buttons.append(
                InlineKeyboardButton(text=" ", callback_data=f"{prefix}:ignore")
            )
        builder.row(*row_buttons)

    # Навигация по месяцам
    prev_month = month - 1
    prev_year = year
    if prev_month < 1:
        prev_month = 12
        prev_year -= 1

    next_m = month + 1
    next_y = year
    if next_m > 12:
        next_m = 1
        next_y += 1

    nav_buttons = []
    if not min_date or date(prev_year, prev_month, 1) >= date(min_date.year, min_date.month, 1):
        nav_buttons.append(
            InlineKeyboardButton(
                text="◀️",
                callback_data=f"{prefix}:nav:{prev_year}-{prev_month:02d}",
            )
        )
    nav_buttons.append(
        InlineKeyboardButton(text="🏠 Меню", callback_data="main_menu")
    )
    if not max_date or date(next_y, next_m, 1) <= date(max_date.year, max_date.month, 1):
        nav_buttons.append(
            InlineKeyboardButton(
                text="▶️",
                callback_data=f"{prefix}:nav:{next_y}-{next_m:02d}",
            )
        )
    builder.row(*nav_buttons)

    return builder.as_markup()
