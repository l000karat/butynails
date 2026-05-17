"""
Middleware для внедрения db и scheduler в хендлеры.
"""

from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from database import Database
from services.scheduler import ReminderScheduler


class DatabaseMiddleware(BaseMiddleware):
    def __init__(self, db: Database) -> None:
        super().__init__()
        self.db = db

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        data["db"] = self.db
        return await handler(event, data)


class SchedulerMiddleware(BaseMiddleware):
    def __init__(self, scheduler: ReminderScheduler) -> None:
        super().__init__()
        self.scheduler = scheduler

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        data["reminder_scheduler"] = self.scheduler
        return await handler(event, data)
