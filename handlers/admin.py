"""
Админ-панель: управление расписанием и записями.
"""

import re
from datetime import date, timedelta

from aiogram import Router, F
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext

from config import ADMIN_ID, BOOKING_DAYS_AHEAD
from database import Database
from keyboards.calendar import build_calendar_kb
from keyboards.inline import admin_menu_kb, back_to_main_kb, main_menu_kb
from services.notifications import post_schedule_to_channel
from services.scheduler import ReminderScheduler
from states import AdminStates
from utils.helpers import format_date_ru, format_schedule_message

router = Router(name="admin")


def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID


@router.callback_query(F.data == "admin_panel")
async def cb_admin_panel(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён", show_alert=True)
        return
    await state.set_state(AdminStates.menu)
    await callback.message.edit_text(
        "<b>⚙️ Админ-панель</b>\n\nВыберите действие:",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


# --- Добавить рабочий день ---

@router.callback_query(F.data == "adm_add_day")
async def cb_adm_add_day(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён", show_alert=True)
        return
    today = date.today()
    end = today + timedelta(days=BOOKING_DAYS_AHEAD)
    # Для админа показываем все дни месяца как доступные для выбора
    all_days = {today + timedelta(days=i) for i in range((end - today).days + 1)}
    await state.set_state(AdminStates.adding_work_day)
    kb = build_calendar_kb(
        available_dates=all_days,
        year=today.year,
        month=today.month,
        prefix="acal_add",
        min_date=today,
        max_date=end,
    )
    await callback.message.edit_text(
        "<b>➕ Выберите дату для добавления рабочего дня:</b>",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("acal_add:day:"))
async def cb_adm_add_day_confirm(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    if not is_admin(callback.from_user.id):
        return
    work_date = date.fromisoformat(callback.data.split(":")[-1])
    added = await db.add_working_day(work_date)
    await state.set_state(AdminStates.menu)
    if added:
        text = f"<b>✅ Рабочий день добавлен:</b>\n{format_date_ru(work_date)}"
    else:
        text = f"<b>ℹ️ День уже существует:</b>\n{format_date_ru(work_date)}"
    await callback.message.edit_text(text, reply_markup=admin_menu_kb(), parse_mode="HTML")
    await callback.answer()


# --- Добавить слот ---

@router.callback_query(F.data == "adm_add_slot")
async def cb_adm_add_slot(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    if not is_admin(callback.from_user.id):
        return
    today = date.today()
    end = today + timedelta(days=BOOKING_DAYS_AHEAD)
    working = set(await db.get_working_days(include_closed=False))

    if not working:
        await callback.answer("Сначала добавьте рабочий день", show_alert=True)
        return

    await state.set_state(AdminStates.adding_slot_date)
    kb = build_calendar_kb(
        available_dates=working,
        year=today.year,
        month=today.month,
        prefix="acal_slot",
        min_date=today,
        max_date=end,
    )
    await callback.message.edit_text(
        "<b>➕ Выберите дату для добавления слота:</b>",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("acal_slot:day:"))
async def cb_adm_slot_date(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        return
    work_date = callback.data.split(":")[-1]
    await state.update_data(slot_date=work_date)
    await state.set_state(AdminStates.adding_slot_time)
    await callback.message.edit_text(
        f"<b>🕐 Введите время слота</b> (формат <code>HH:MM</code>):\n"
        f"Дата: {format_date_ru(date.fromisoformat(work_date))}",
        reply_markup=back_to_main_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdminStates.adding_slot_time)
async def msg_adm_slot_time(message: Message, state: FSMContext, db: Database) -> None:
    if not is_admin(message.from_user.id):
        return
    time_str = (message.text or "").strip()
    if not re.fullmatch(r"\d{1,2}:\d{2}", time_str):
        await message.answer(
            "<b>❌ Неверный формат.</b> Введите время как <code>10:00</code>",
            parse_mode="HTML",
        )
        return
    parts = time_str.split(":")
    h, m = int(parts[0]), int(parts[1])
    if h > 23 or m > 59:
        await message.answer("<b>❌ Некорректное время</b>", parse_mode="HTML")
        return
    time_str = f"{h:02d}:{m:02d}"

    data = await state.get_data()
    work_date = date.fromisoformat(data["slot_date"])
    added = await db.add_time_slot(work_date, time_str)
    await state.set_state(AdminStates.menu)

    if added:
        await post_schedule_to_channel(message.bot, db, work_date)
        text = f"<b>✅ Слот {time_str} добавлен на {format_date_ru(work_date)}</b>"
    else:
        text = f"<b>ℹ️ Слот {time_str} уже существует</b>"
    await message.answer(text, reply_markup=admin_menu_kb(), parse_mode="HTML")


# --- Удалить слот ---

@router.callback_query(F.data == "adm_del_slot")
async def cb_adm_del_slot(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    if not is_admin(callback.from_user.id):
        return
    today = date.today()
    end = today + timedelta(days=BOOKING_DAYS_AHEAD)
    dates_with_slots = set(await db.get_dates_with_slots())

    if not dates_with_slots:
        await callback.answer("Нет слотов для удаления", show_alert=True)
        return

    await state.set_state(AdminStates.removing_slot_choose_date)
    kb = build_calendar_kb(
        available_dates=dates_with_slots,
        year=today.year,
        month=today.month,
        prefix="acal_dels",
        min_date=today,
        max_date=end,
    )
    await callback.message.edit_text(
        "<b>➖ Выберите дату для удаления слота:</b>",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("acal_dels:day:"))
async def cb_adm_del_slot_date(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    if not is_admin(callback.from_user.id):
        return
    work_date = date.fromisoformat(callback.data.split(":")[-1])
    slots = await db.get_all_slots_for_date(work_date)
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    from aiogram.types import InlineKeyboardButton

    builder = InlineKeyboardBuilder()
    for s in slots:
        status = "свободен" if s["is_available"] and not s["booking_id"] else "занят"
        builder.row(
            InlineKeyboardButton(
                text=f"{s['time']} ({status})",
                callback_data=f"adm_delslot:{s['slot_id']}",
            )
        )
    builder.row(InlineKeyboardButton(text="◀️ Админ", callback_data="admin_panel"))
    await state.set_state(AdminStates.removing_slot_choose_slot)
    await callback.message.edit_text(
        f"<b>➖ Выберите слот для удаления</b>\n{format_date_ru(work_date)}:",
        reply_markup=builder.as_markup(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm_delslot:"))
async def cb_adm_del_slot_confirm(callback: CallbackQuery, db: Database) -> None:
    if not is_admin(callback.from_user.id):
        return
    slot_id = int(callback.data.split(":")[-1])
    slot = await db.get_slot_by_id(slot_id)
    if not slot:
        await callback.answer("Слот не найден", show_alert=True)
        return
    ok = await db.remove_time_slot(slot_id)
    if ok:
        await post_schedule_to_channel(callback.bot, db, slot["work_date"])
        text = f"<b>✅ Слот {slot['slot_time']} удалён</b>"
    else:
        text = "<b>❌ Нельзя удалить занятый слот</b>\nСначала отмените запись."
    await callback.message.edit_text(text, reply_markup=admin_menu_kb(), parse_mode="HTML")
    await callback.answer()


# --- Отменить запись клиента ---

@router.callback_query(F.data == "adm_cancel")
async def cb_adm_cancel_booking(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    if not is_admin(callback.from_user.id):
        return
    today = date.today()
    end = today + timedelta(days=BOOKING_DAYS_AHEAD)
    dates_with_bookings: set[date] = set()
    d = today
    while d <= end:
        bookings = await db.get_bookings_for_date(d)
        if bookings:
            dates_with_bookings.add(d)
        d += timedelta(days=1)

    if not dates_with_bookings:
        await callback.answer("Нет активных записей", show_alert=True)
        return

    await state.set_state(AdminStates.cancel_booking_choose_date)
    kb = build_calendar_kb(
        available_dates=dates_with_bookings,
        year=today.year,
        month=today.month,
        prefix="acal_cancel",
        min_date=today,
        max_date=end,
    )
    await callback.message.edit_text(
        "<b>🚫 Выберите дату для отмены записи:</b>",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("acal_cancel:day:"))
async def cb_adm_cancel_choose_booking(
    callback: CallbackQuery, state: FSMContext, db: Database
) -> None:
    if not is_admin(callback.from_user.id):
        return
    work_date = date.fromisoformat(callback.data.split(":")[-1])
    bookings = await db.get_bookings_for_date(work_date)
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    from aiogram.types import InlineKeyboardButton

    builder = InlineKeyboardBuilder()
    for b in bookings:
        builder.row(
            InlineKeyboardButton(
                text=f"{b['slot_time']} — {b['client_name']}",
                callback_data=f"adm_cancel_b:{b['booking_id']}",
            )
        )
    builder.row(InlineKeyboardButton(text="◀️ Админ", callback_data="admin_panel"))
    await callback.message.edit_text(
        f"<b>🚫 Выберите запись для отмены</b>\n{format_date_ru(work_date)}:",
        reply_markup=builder.as_markup(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm_cancel_b:"))
async def cb_adm_cancel_booking_confirm(
    callback: CallbackQuery,
    db: Database,
    reminder_scheduler: ReminderScheduler,
) -> None:
    if not is_admin(callback.from_user.id):
        return
    booking_id = int(callback.data.split(":")[-1])
    result = await db.admin_cancel_booking(booking_id)
    if not result:
        await callback.answer("Запись не найдена", show_alert=True)
        return
    await reminder_scheduler.cancel_reminder(booking_id)
    await post_schedule_to_channel(callback.bot, db, result["work_date"])

    # Уведомляем клиента
    try:
        await callback.bot.send_message(
            result["user_id"],
            "<b>ℹ️ Ваша запись была отменена мастером.</b>\n\n"
            f"📅 {format_date_ru(result['work_date'])}\n"
            f"🕐 {result['slot_time']}",
            parse_mode="HTML",
        )
    except Exception:
        pass

    await callback.message.edit_text(
        f"<b>✅ Запись отменена</b>\n"
        f"👤 {result['client_name']}\n"
        f"🕐 {result['slot_time']} — {format_date_ru(result['work_date'])}",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


# --- Закрыть день ---

@router.callback_query(F.data == "adm_close_day")
async def cb_adm_close_day(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    if not is_admin(callback.from_user.id):
        return
    today = date.today()
    end = today + timedelta(days=BOOKING_DAYS_AHEAD)
    working = set(await db.get_working_days())

    if not working:
        await callback.answer("Нет рабочих дней", show_alert=True)
        return

    await state.set_state(AdminStates.close_day_choose_date)
    kb = build_calendar_kb(
        available_dates=working,
        year=today.year,
        month=today.month,
        prefix="acal_close",
        min_date=today,
        max_date=end,
    )
    await callback.message.edit_text(
        "<b>🔒 Выберите день для полного закрытия:</b>",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("acal_close:day:"))
async def cb_adm_close_day_confirm(callback: CallbackQuery, db: Database) -> None:
    if not is_admin(callback.from_user.id):
        return
    work_date = date.fromisoformat(callback.data.split(":")[-1])
    await db.set_day_closed(work_date, closed=True)
    await post_schedule_to_channel(callback.bot, db, work_date)
    await callback.message.edit_text(
        f"<b>🔒 День закрыт:</b>\n{format_date_ru(work_date)}\n\n"
        "Запись на этот день недоступна.",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


# --- Просмотр расписания ---

@router.callback_query(F.data == "adm_view")
async def cb_adm_view(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    if not is_admin(callback.from_user.id):
        return
    today = date.today()
    end = today + timedelta(days=BOOKING_DAYS_AHEAD)
    working = set(await db.get_working_days())

    if not working:
        await callback.answer("Нет рабочих дней", show_alert=True)
        return

    await state.set_state(AdminStates.view_schedule_choose_date)
    kb = build_calendar_kb(
        available_dates=working,
        year=today.year,
        month=today.month,
        prefix="acal_view",
        min_date=today,
        max_date=end,
    )
    await callback.message.edit_text(
        "<b>📋 Выберите дату для просмотра расписания:</b>",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("acal_view:day:"))
async def cb_adm_view_schedule(callback: CallbackQuery, db: Database) -> None:
    if not is_admin(callback.from_user.id):
        return
    work_date = date.fromisoformat(callback.data.split(":")[-1])
    slots = await db.get_all_slots_for_date(work_date)
    text = format_schedule_message(work_date, slots)
    await callback.message.edit_text(
        text,
        reply_markup=admin_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


# Навигация календарей админа (общий обработчик nav для префиксов)
@router.callback_query(
    F.data.regexp(r"^acal_(add|slot|dels|cancel|close|view):nav:")
)
async def cb_adm_cal_nav(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    if not is_admin(callback.from_user.id):
        return
    parts = callback.data.split(":")
    prefix_part = parts[0]  # acal_add, acal_slot, ...
    action = prefix_part.replace("acal_", "")
    ym = parts[-1]
    year, month = map(int, ym.split("-"))
    today = date.today()
    end = today + timedelta(days=BOOKING_DAYS_AHEAD)

    if action == "add":
        all_days = {today + timedelta(days=i) for i in range((end - today).days + 1)}
        kb = build_calendar_kb(all_days, year, month, "acal_add", today, end)
        text = "<b>➕ Выберите дату для добавления рабочего дня:</b>"
    elif action == "slot":
        days = set(await db.get_working_days(include_closed=False))
        kb = build_calendar_kb(days, year, month, "acal_slot", today, end)
        text = "<b>➕ Выберите дату для добавления слота:</b>"
    elif action == "dels":
        days = set(await db.get_dates_with_slots())
        kb = build_calendar_kb(days, year, month, "acal_dels", today, end)
        text = "<b>➖ Выберите дату для удаления слота:</b>"
    elif action == "cancel":
        days: set[date] = set()
        d = today
        while d <= end:
            if await db.get_bookings_for_date(d):
                days.add(d)
            d += timedelta(days=1)
        kb = build_calendar_kb(days, year, month, "acal_cancel", today, end)
        text = "<b>🚫 Выберите дату для отмены записи:</b>"
    elif action == "close":
        days = set(await db.get_working_days())
        kb = build_calendar_kb(days, year, month, "acal_close", today, end)
        text = "<b>🔒 Выберите день для полного закрытия:</b>"
    else:  # view
        days = set(await db.get_working_days())
        kb = build_calendar_kb(days, year, month, "acal_view", today, end)
        text = "<b>📋 Выберите дату для просмотра расписания:</b>"

    await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()
