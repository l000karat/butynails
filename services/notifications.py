"""
Уведомления администратору и в канал расписания.
"""

from datetime import date

from aiogram import Bot

from config import ADMIN_ID, SCHEDULE_CHANNEL_ID
from database import Database
from utils.helpers import format_date_ru, format_schedule_message


async def notify_admin_booking(
    bot: Bot,
    client_name: str,
    client_phone: str,
    work_date: date,
    slot_time: str,
    user_id: int,
    username: str | None,
) -> None:
    """Отправляет админу информацию о новой записи."""
    uname = f"@{username}" if username else "—"
    text = (
        "<b>🆕 Новая запись!</b>\n\n"
        f"👤 <b>Имя:</b> {client_name}\n"
        f"📞 <b>Телефон:</b> {client_phone}\n"
        f"📅 <b>Дата:</b> {format_date_ru(work_date)}\n"
        f"🕐 <b>Время:</b> {slot_time}\n"
        f"🆔 <b>Telegram ID:</b> <code>{user_id}</code>\n"
        f"🔗 <b>Username:</b> {uname}"
    )
    await bot.send_message(ADMIN_ID, text, parse_mode="HTML")


async def post_schedule_to_channel(bot: Bot, db: Database, work_date: date) -> None:
    """Публикует актуальное расписание на дату в канал."""
    slots = await db.get_all_slots_for_date(work_date)
    text = format_schedule_message(work_date, slots)
    await bot.send_message(SCHEDULE_CHANNEL_ID, text, parse_mode="HTML")
