"""
Запись клиента: календарь, время, имя, телефон, подтверждение.
"""

from datetime import date, timedelta

from aiogram import Bot, Router, F
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext

from config import ADMIN_ID, BOOKING_DAYS_AHEAD
from database import Database
from handlers.subscription import require_subscription
from keyboards.calendar import build_calendar_kb
from keyboards.inline import confirm_booking_kb, main_menu_kb, time_slots_kb
from services.notifications import notify_admin_booking, post_schedule_to_channel
from services.scheduler import ReminderScheduler
from states import BookingStates
from utils.helpers import format_date_ru, is_valid_phone

router = Router(name="booking")


async def _show_calendar(
    callback: CallbackQuery,
    db: Database,
    state: FSMContext,
    year: int | None = None,
    month: int | None = None,
) -> None:
    today = date.today()
    end = today + timedelta(days=BOOKING_DAYS_AHEAD)
    available = await db.get_available_dates(today, end)
    available_set = set(available)

    if not available_set:
        await callback.message.edit_text(
            "<b>😔 Нет свободных дат для записи</b>\n\n"
            "Попробуйте позже или свяжитесь с мастером.",
            reply_markup=main_menu_kb(callback.from_user.id == ADMIN_ID),
            parse_mode="HTML",
        )
        return

    if year is None or month is None:
        year, month = today.year, today.month

    kb = build_calendar_kb(
        available_dates=available_set,
        year=year,
        month=month,
        prefix="cal",
        min_date=today,
        max_date=end,
    )
    await state.set_state(BookingStates.choosing_date)
    await callback.message.edit_text(
        "<b>📅 Выберите дату записи:</b>",
        reply_markup=kb,
        parse_mode="HTML",
    )


@router.callback_query(F.data == "book_start")
async def cb_book_start(callback: CallbackQuery, state: FSMContext, bot: Bot, db: Database) -> None:
    if not await require_subscription(callback, bot):
        return

    if await db.user_has_booking(callback.from_user.id):
        booking = await db.get_user_booking(callback.from_user.id)
        await callback.message.edit_text(
            f"<b>⚠️ У вас уже есть запись</b>\n\n"
            f"📅 {format_date_ru(booking['work_date'])}\n"
            f"🕐 {booking['slot_time']}\n\n"
            "Сначала отмените текущую запись.",
            reply_markup=main_menu_kb(callback.from_user.id == ADMIN_ID),
            parse_mode="HTML",
        )
        await callback.answer()
        return

    await _show_calendar(callback, db, state)
    await callback.answer()


@router.callback_query(F.data.startswith("cal:nav:"))
async def cb_cal_nav(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    if await state.get_state() != BookingStates.choosing_date:
        await callback.answer()
        return
    ym = callback.data.split(":")[-1]
    year, month = map(int, ym.split("-"))
    await _show_calendar(callback, db, state, year, month)
    await callback.answer()


@router.callback_query(F.data.startswith("cal:day:"))
async def cb_cal_day(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    if await state.get_state() != BookingStates.choosing_date:
        await callback.answer()
        return

    work_date = date.fromisoformat(callback.data.split(":")[-1])
    slots = await db.get_available_slots(work_date)

    if not slots:
        await callback.answer("Нет свободного времени на эту дату", show_alert=True)
        return

    await state.update_data(work_date=work_date.isoformat())
    await state.set_state(BookingStates.choosing_time)
    await callback.message.edit_text(
        f"<b>🕐 Выберите время на {format_date_ru(work_date)}:</b>",
        reply_markup=time_slots_kb(slots),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "book_back_date")
async def cb_back_date(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    await _show_calendar(callback, db, state)
    await callback.answer()


@router.callback_query(F.data.startswith("slot:"))
async def cb_choose_slot(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    if await state.get_state() != BookingStates.choosing_time:
        await callback.answer()
        return

    slot_id = int(callback.data.split(":")[-1])
    slot = await db.get_slot_by_id(slot_id)
    if not slot or not slot["is_available"]:
        await callback.answer("Это время уже занято", show_alert=True)
        return

    await state.update_data(slot_id=slot_id, slot_time=slot["slot_time"])
    await state.set_state(BookingStates.entering_name)
    await callback.message.edit_text(
        "<b>👤 Введите ваше имя:</b>",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(BookingStates.entering_name)
async def msg_enter_name(message: Message, state: FSMContext) -> None:
    name = (message.text or "").strip()
    if len(name) < 2:
        await message.answer("<b>❌ Имя слишком короткое. Введите ещё раз:</b>", parse_mode="HTML")
        return
    await state.update_data(client_name=name)
    await state.set_state(BookingStates.entering_phone)
    await message.answer(
        "<b>📞 Введите номер телефона:</b>\n"
        "<i>Например: +79001234567</i>",
        parse_mode="HTML",
    )


@router.message(BookingStates.entering_phone)
async def msg_enter_phone(message: Message, state: FSMContext) -> None:
    phone = (message.text or "").strip()
    if not is_valid_phone(phone):
        await message.answer(
            "<b>❌ Некорректный номер. Введите ещё раз:</b>\n"
            "<i>Например: +79001234567</i>",
            parse_mode="HTML",
        )
        return

    data = await state.get_data()
    work_date = date.fromisoformat(data["work_date"])
    await state.update_data(client_phone=phone)
    await state.set_state(BookingStates.confirming)

    await message.answer(
        "<b>📋 Проверьте данные записи:</b>\n\n"
        f"📅 <b>Дата:</b> {format_date_ru(work_date)}\n"
        f"🕐 <b>Время:</b> {data['slot_time']}\n"
        f"👤 <b>Имя:</b> {data['client_name']}\n"
        f"📞 <b>Телефон:</b> {phone}\n\n"
        "Подтвердите запись:",
        reply_markup=confirm_booking_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "book_cancel_fsm")
async def cb_cancel_fsm(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(
        "<b>❌ Запись отменена</b>",
        reply_markup=main_menu_kb(callback.from_user.id == ADMIN_ID),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "book_confirm")
async def cb_confirm_booking(
    callback: CallbackQuery,
    state: FSMContext,
    bot: Bot,
    db: Database,
    reminder_scheduler: ReminderScheduler,
) -> None:
    if await state.get_state() != BookingStates.confirming:
        await callback.answer()
        return

    data = await state.get_data()
    user = callback.from_user
    booking_id = await db.create_booking(
        user_id=user.id,
        slot_id=data["slot_id"],
        client_name=data["client_name"],
        client_phone=data["client_phone"],
        username=user.username,
    )

    if booking_id is None:
        await callback.message.edit_text(
            "<b>❌ Не удалось записаться</b>\n\n"
            "Возможно, время уже занято или у вас есть другая запись.",
            reply_markup=main_menu_kb(user.id == ADMIN_ID),
            parse_mode="HTML",
        )
        await state.clear()
        await callback.answer()
        return

    work_date = date.fromisoformat(data["work_date"])
    slot_time = data["slot_time"]

    await notify_admin_booking(
        bot,
        data["client_name"],
        data["client_phone"],
        work_date,
        slot_time,
        user.id,
        user.username,
    )
    await post_schedule_to_channel(bot, db, work_date)
    await reminder_scheduler.schedule_reminder_if_needed(
        booking_id, user.id, work_date, slot_time
    )

    await state.clear()
    await callback.message.edit_text(
        "<b>✅ Вы успешно записаны!</b>\n\n"
        f"📅 {format_date_ru(work_date)}\n"
        f"🕐 {slot_time}\n\n"
        "Ждём вас! 💅",
        reply_markup=main_menu_kb(user.id == ADMIN_ID),
        parse_mode="HTML",
    )
    await callback.answer("Запись подтверждена!")


@router.callback_query(F.data == "cancel_booking")
async def cb_cancel_user_booking(
    callback: CallbackQuery,
    db: Database,
    reminder_scheduler: ReminderScheduler,
) -> None:
    result = await db.cancel_booking(callback.from_user.id)
    if not result:
        await callback.message.edit_text(
            "<b>ℹ️ У вас нет активной записи</b>",
            reply_markup=main_menu_kb(callback.from_user.id == ADMIN_ID),
            parse_mode="HTML",
        )
    else:
        await reminder_scheduler.cancel_reminder(result["booking_id"])
        await post_schedule_to_channel(bot=callback.bot, db=db, work_date=result["work_date"])
        await callback.message.edit_text(
            "<b>✅ Запись отменена</b>\n\n"
            f"Слот {result['slot_time']} на {format_date_ru(result['work_date'])} "
            "снова доступен для записи.",
            reply_markup=main_menu_kb(callback.from_user.id == ADMIN_ID),
            parse_mode="HTML",
        )
    await callback.answer()
