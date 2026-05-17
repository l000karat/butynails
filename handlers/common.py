"""
Общие обработчики: /start, главное меню.
"""

from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext

from config import ADMIN_ID
from keyboards.inline import main_menu_kb

router = Router(name="common")


def _welcome_text(first_name: str | None) -> str:
    name = first_name or "гость"
    return (
        f"<b>💅 Добро пожаловать, {name}!</b>\n\n"
        "Я бот для записи к мастеру по маникюру.\n\n"
        "Выберите действие в меню ниже 👇"
    )


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    is_admin = message.from_user.id == ADMIN_ID
    await message.answer(
        _welcome_text(message.from_user.first_name),
        reply_markup=main_menu_kb(is_admin),
        parse_mode="HTML",
    )


@router.callback_query(F.data.endswith(":ignore"))
async def cb_ignore(callback: CallbackQuery) -> None:
    """Пустые ячейки календаря."""
    await callback.answer()


@router.callback_query(F.data == "main_menu")
async def cb_main_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    is_admin = callback.from_user.id == ADMIN_ID
    await callback.message.edit_text(
        _welcome_text(callback.from_user.first_name),
        reply_markup=main_menu_kb(is_admin),
        parse_mode="HTML",
    )
    await callback.answer()
