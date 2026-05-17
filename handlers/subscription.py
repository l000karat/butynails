"""
Проверка подписки на канал перед записью.
"""

from aiogram import Bot, Router, F
from aiogram.enums import ChatMemberStatus
from aiogram.types import CallbackQuery

from config import CHANNEL_ID
from keyboards.inline import subscription_kb

router = Router(name="subscription")

SUBSCRIBE_MSG = (
    "<b>📢 Для записи необходимо подписаться на канал</b>\n\n"
    "Подпишитесь и нажмите «Проверить подписку»."
)


async def is_user_subscribed(bot: Bot, user_id: int) -> bool:
    """Проверяет подписку через getChatMember."""
    try:
        member = await bot.get_chat_member(CHANNEL_ID, user_id)
        return member.status in (
            ChatMemberStatus.MEMBER,
            ChatMemberStatus.ADMINISTRATOR,
            ChatMemberStatus.CREATOR,
        )
    except Exception:
        return False


async def require_subscription(callback: CallbackQuery, bot: Bot) -> bool:
    """
    Если не подписан — показывает сообщение и возвращает False.
    Если подписан — True.
    """
    if await is_user_subscribed(bot, callback.from_user.id):
        return True
    await callback.message.edit_text(
        SUBSCRIBE_MSG,
        reply_markup=subscription_kb(),
        parse_mode="HTML",
    )
    await callback.answer("Сначала подпишитесь на канал", show_alert=True)
    return False


@router.callback_query(F.data == "check_sub")
async def cb_check_subscription(callback: CallbackQuery, bot: Bot) -> None:
    if await is_user_subscribed(bot, callback.from_user.id):
        from keyboards.inline import main_menu_kb
        from config import ADMIN_ID

        is_admin = callback.from_user.id == ADMIN_ID
        await callback.message.edit_text(
            "<b>✅ Подписка подтверждена!</b>\n\nТеперь вы можете записаться.",
            reply_markup=main_menu_kb(is_admin),
            parse_mode="HTML",
        )
        await callback.answer("Подписка подтверждена!")
    else:
        await callback.message.edit_text(
            SUBSCRIBE_MSG,
            reply_markup=subscription_kb(),
            parse_mode="HTML",
        )
        await callback.answer("Вы ещё не подписаны", show_alert=True)
