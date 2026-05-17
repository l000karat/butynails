"""
Inline-клавиатуры бота.
"""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import CHANNEL_LINK


def main_menu_kb(is_admin: bool = False) -> InlineKeyboardMarkup:
    """Главное меню пользователя."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="📅 Записаться", callback_data="book_start"),
    )
    builder.row(
        InlineKeyboardButton(text="💅 Прайсы", callback_data="prices"),
        InlineKeyboardButton(text="🖼 Портфолио", callback_data="portfolio"),
    )
    builder.row(
        InlineKeyboardButton(text="❌ Отменить запись", callback_data="cancel_booking"),
    )
    if is_admin:
        builder.row(
            InlineKeyboardButton(text="⚙️ Админ-панель", callback_data="admin_panel"),
        )
    return builder.as_markup()


def subscription_kb() -> InlineKeyboardMarkup:
    """Кнопки подписки на канал."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="📢 Подписаться", url=CHANNEL_LINK),
    )
    builder.row(
        InlineKeyboardButton(text="✅ Проверить подписку", callback_data="check_sub"),
    )
    return builder.as_markup()


def portfolio_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="Смотреть портфолио",
            url="https://ru.pinterest.com/crystalwithluv/_created/",
        )
    )
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu"),
    )
    return builder.as_markup()


def time_slots_kb(slots: list[dict], prefix: str = "slot") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for slot in slots:
        builder.row(
            InlineKeyboardButton(
                text=f"🕐 {slot['time']}",
                callback_data=f"{prefix}:{slot['id']}",
            )
        )
    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="book_back_date"))
    return builder.as_markup()


def confirm_booking_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Подтвердить", callback_data="book_confirm"),
        InlineKeyboardButton(text="❌ Отмена", callback_data="book_cancel_fsm"),
    )
    return builder.as_markup()


def back_to_main_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu"))
    return builder.as_markup()


def admin_menu_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="➕ Добавить рабочий день", callback_data="adm_add_day"),
    )
    builder.row(
        InlineKeyboardButton(text="➕ Добавить слот", callback_data="adm_add_slot"),
        InlineKeyboardButton(text="➖ Удалить слот", callback_data="adm_del_slot"),
    )
    builder.row(
        InlineKeyboardButton(text="🚫 Отменить запись клиента", callback_data="adm_cancel"),
    )
    builder.row(
        InlineKeyboardButton(text="🔒 Закрыть день", callback_data="adm_close_day"),
    )
    builder.row(
        InlineKeyboardButton(text="📋 Расписание на дату", callback_data="adm_view"),
    )
    builder.row(
        InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu"),
    )
    return builder.as_markup()
