"""
Планировщик напоминаний за 24 часа до записи (APScheduler).
"""

from __future__ import annotations

import logging
import uuid
from datetime import date, datetime, timedelta

import pytz
from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger

from config import TIMEZONE
from database import Database

logger = logging.getLogger(__name__)

REMINDER_TEXT = (
    "Напоминаем, что вы записаны на наращивание ресниц завтра в {time}. \n"
    "Ждём вас ❤️"
)


class ReminderScheduler:
    """Управление задачами напоминаний."""

    def __init__(self, bot: Bot, db: Database) -> None:
        self.bot = bot
        self.db = db
        self.tz = pytz.timezone(TIMEZONE)
        self.scheduler = AsyncIOScheduler(timezone=self.tz)

    def start(self) -> None:
        self.scheduler.start()

    def shutdown(self) -> None:
        self.scheduler.shutdown(wait=False)

    def _appointment_datetime(self, work_date: date, slot_time: str) -> datetime:
        """Собирает datetime визита из даты и строки времени HH:MM."""
        hour, minute = map(int, slot_time.split(":"))
        naive = datetime(work_date.year, work_date.month, work_date.day, hour, minute)
        return self.tz.localize(naive)

    async def schedule_reminder_if_needed(
        self, booking_id: int, user_id: int, work_date: date, slot_time: str
    ) -> None:
        """
        Планирует напоминание за 24 часа до визита.
        Если до визита меньше 24 часов — не создаёт.
        """
        appointment = self._appointment_datetime(work_date, slot_time)
        remind_at = appointment - timedelta(hours=24)
        now = datetime.now(self.tz)

        if remind_at <= now:
            logger.info(
                "Напоминание не создано для booking_id=%s: менее 24ч до визита",
                booking_id,
            )
            return

        job_id = f"reminder_{booking_id}_{uuid.uuid4().hex[:8]}"

        self.scheduler.add_job(
            self._send_reminder,
            trigger=DateTrigger(run_date=remind_at),
            id=job_id,
            kwargs={"booking_id": booking_id, "user_id": user_id, "slot_time": slot_time},
            replace_existing=True,
        )
        await self.db.save_reminder(booking_id, job_id, remind_at)
        logger.info("Напоминание %s запланировано на %s", job_id, remind_at)

    async def cancel_reminder(self, booking_id: int) -> None:
        """Удаляет задачу напоминания при отмене записи."""
        job_id = await self.db.delete_reminder(booking_id)
        if job_id and self.scheduler.get_job(job_id):
            self.scheduler.remove_job(job_id)
            logger.info("Напоминание %s удалено", job_id)

    async def restore_reminders(self) -> None:
        """Восстанавливает задачи из БД после перезапуска бота."""
        reminders = await self.db.get_all_reminders()
        now = datetime.now(self.tz)

        for r in reminders:
            booking_id = r["booking_id"]
            job_id = r["job_id"]
            run_at = r["run_at"]
            if run_at.tzinfo is None:
                run_at = self.tz.localize(run_at)

            # Проверяем, что запись ещё существует
            booking = await self.db.get_booking_for_reminder(booking_id)
            if not booking:
                await self.db.delete_reminder(booking_id)
                continue

            if run_at <= now:
                # Пропущенное напоминание — отправить сразу или пропустить
                # Отправляем только если визит ещё в будущем
                appointment = self._appointment_datetime(
                    booking["work_date"], booking["slot_time"]
                )
                if appointment > now:
                    await self._send_reminder(
                        booking_id=booking_id,
                        user_id=booking["user_id"],
                        slot_time=booking["slot_time"],
                    )
                await self.db.delete_reminder(booking_id)
                continue

            self.scheduler.add_job(
                self._send_reminder,
                trigger=DateTrigger(run_date=run_at),
                id=job_id,
                kwargs={
                    "booking_id": booking_id,
                    "user_id": booking["user_id"],
                    "slot_time": booking["slot_time"],
                },
                replace_existing=True,
            )
            logger.info("Восстановлено напоминание %s на %s", job_id, run_at)

    async def _send_reminder(
        self, booking_id: int, user_id: int, slot_time: str
    ) -> None:
        """Отправляет напоминание пользователю."""
        booking = await self.db.get_booking_for_reminder(booking_id)
        if not booking:
            await self.db.delete_reminder(booking_id)
            return

        try:
            await self.bot.send_message(
                user_id,
                REMINDER_TEXT.format(time=slot_time),
            )
        except Exception as e:
            logger.error("Ошибка отправки напоминания user_id=%s: %s", user_id, e)
        finally:
            await self.db.delete_reminder(booking_id)
            job_id = f"reminder_{booking_id}"
            # job_id в БД полный — удаление через delete_reminder уже сделано
