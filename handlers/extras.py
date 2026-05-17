"""
Прайсы и портфолио (без FSM).
"""

from aiogram import Router, F
from aiogram.types import CallbackQuery

from keyboards.inline import back_to_main_kb, portfolio_kb

router = Router(name="extras")

PRICES_TEXT = (
    "<b>💅 Прайс-лист</b>\n\n"
    "Френч — <b>1000₽</b>\n"
    "Квадрат — <b>500₽</b>"
)


@router.callback_query(F.data == "prices")
async def cb_prices(callback: CallbackQuery) -> None:
    await callback.message.edit_text(
        PRICES_TEXT,
        reply_markup=back_to_main_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "portfolio")
async def cb_portfolio(callback: CallbackQuery) -> None:
    await callback.message.edit_text(
        "<b>🖼 Портфолио</b>\n\n"
        "Нажмите кнопку ниже, чтобы посмотреть работы:",
        reply_markup=portfolio_kb(),
        parse_mode="HTML",
    )
    await callback.answer()
