"""
Точка входа: запуск Telegram-бота для записи к мастеру по маникюру.
"""

import asyncio
import logging
import os
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from config import BOT_TOKEN, DATABASE_PATH
from database import Database
from handlers import setup_routers
from middlewares import DatabaseMiddleware, SchedulerMiddleware
from services.scheduler import ReminderScheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)


async def main() -> None:
    if BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        logger.error("Укажите BOT_TOKEN в config.py")
        sys.exit(1)

    # Создаём папку для базы данных
    os.makedirs(os.path.dirname(DATABASE_PATH) or ".", exist_ok=True)

    db = Database(DATABASE_PATH)
    await db.connect()

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    reminder_scheduler = ReminderScheduler(bot, db)
    reminder_scheduler.start()
    await reminder_scheduler.restore_reminders()

    dp.update.middleware(DatabaseMiddleware(db))
    dp.update.middleware(SchedulerMiddleware(reminder_scheduler))
    dp.include_router(setup_routers())

    logger.info("Бот запущен")
    try:
        await dp.start_polling(bot)
    finally:
        reminder_scheduler.shutdown()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
