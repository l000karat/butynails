"""
Работа с SQLite: рабочие дни, слоты, записи, напоминания.
"""

from __future__ import annotations

import aiosqlite
from datetime import date, datetime, timedelta
from typing import Any


class Database:
    """Асинхронная обёртка над SQLite."""

    def __init__(self, path: str) -> None:
        self.path = path

    async def connect(self) -> None:
        """Создаёт таблицы при первом запуске."""
        async with aiosqlite.connect(self.path) as db:
            await db.executescript(
                """
                CREATE TABLE IF NOT EXISTS working_days (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    work_date TEXT NOT NULL UNIQUE,
                    is_closed INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS time_slots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    work_date TEXT NOT NULL,
                    slot_time TEXT NOT NULL,
                    is_available INTEGER NOT NULL DEFAULT 1,
                    UNIQUE(work_date, slot_time)
                );

                CREATE TABLE IF NOT EXISTS bookings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL UNIQUE,
                    slot_id INTEGER NOT NULL UNIQUE,
                    client_name TEXT NOT NULL,
                    client_phone TEXT NOT NULL,
                    username TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (slot_id) REFERENCES time_slots(id)
                );

                CREATE TABLE IF NOT EXISTS reminders (
                    booking_id INTEGER PRIMARY KEY,
                    job_id TEXT NOT NULL,
                    run_at TEXT NOT NULL,
                    FOREIGN KEY (booking_id) REFERENCES bookings(id) ON DELETE CASCADE
                );
                """
            )
            await db.commit()

    # --- Рабочие дни ---

    async def add_working_day(self, work_date: date) -> bool:
        """Добавляет рабочий день. Возвращает False, если день уже есть."""
        ds = work_date.isoformat()
        async with aiosqlite.connect(self.path) as db:
            try:
                await db.execute(
                    "INSERT INTO working_days (work_date, is_closed) VALUES (?, 0)",
                    (ds,),
                )
                await db.commit()
                return True
            except aiosqlite.IntegrityError:
                return False

    async def set_day_closed(self, work_date: date, closed: bool = True) -> None:
        ds = work_date.isoformat()
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE working_days SET is_closed = ? WHERE work_date = ?",
                (1 if closed else 0, ds),
            )
            await db.commit()

    async def is_day_available(self, work_date: date) -> bool:
        """День открыт для записи и не закрыт админом."""
        ds = work_date.isoformat()
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                "SELECT is_closed FROM working_days WHERE work_date = ?",
                (ds,),
            ) as cur:
                row = await cur.fetchone()
                return row is not None and row[0] == 0

    async def get_working_days(self, include_closed: bool = True) -> list[date]:
        """Список рабочих дней из БД."""
        query = "SELECT work_date FROM working_days"
        if not include_closed:
            query += " WHERE is_closed = 0"
        query += " ORDER BY work_date"
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(query) as cur:
                rows = await cur.fetchall()
        return [date.fromisoformat(r[0]) for r in rows]

    async def get_dates_with_slots(self) -> list[date]:
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                "SELECT DISTINCT work_date FROM time_slots ORDER BY work_date"
            ) as cur:
                rows = await cur.fetchall()
        return [date.fromisoformat(r[0]) for r in rows]

    async def get_available_dates(
        self, start: date, end: date
    ) -> list[date]:
        """Даты с хотя бы одним свободным слотом."""
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                """
                SELECT DISTINCT wd.work_date
                FROM working_days wd
                JOIN time_slots ts ON ts.work_date = wd.work_date
                WHERE wd.is_closed = 0
                  AND ts.is_available = 1
                  AND wd.work_date BETWEEN ? AND ?
                ORDER BY wd.work_date
                """,
                (start.isoformat(), end.isoformat()),
            ) as cur:
                rows = await cur.fetchall()
        return [date.fromisoformat(r[0]) for r in rows]

    # --- Слоты ---

    async def add_time_slot(self, work_date: date, slot_time: str) -> bool:
        ds = work_date.isoformat()
        async with aiosqlite.connect(self.path) as db:
            try:
                await db.execute(
                    "INSERT INTO time_slots (work_date, slot_time, is_available) VALUES (?, ?, 1)",
                    (ds, slot_time),
                )
                await db.commit()
                return True
            except aiosqlite.IntegrityError:
                return False

    async def remove_time_slot(self, slot_id: int) -> bool:
        """Удаляет слот, если на него нет активной записи."""
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                "SELECT id FROM bookings WHERE slot_id = ?", (slot_id,)
            ) as cur:
                if await cur.fetchone():
                    return False
            await db.execute("DELETE FROM time_slots WHERE id = ?", (slot_id,))
            await db.commit()
            return True

    async def get_available_slots(self, work_date: date) -> list[dict[str, Any]]:
        ds = work_date.isoformat()
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                """
                SELECT id, slot_time FROM time_slots
                WHERE work_date = ? AND is_available = 1
                ORDER BY slot_time
                """,
                (ds,),
            ) as cur:
                rows = await cur.fetchall()
        return [{"id": r[0], "time": r[1]} for r in rows]

    async def get_all_slots_for_date(self, work_date: date) -> list[dict[str, Any]]:
        """Все слоты на дату (для админ-просмотра)."""
        ds = work_date.isoformat()
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                """
                SELECT ts.id, ts.slot_time, ts.is_available,
                       b.id AS booking_id, b.client_name, b.client_phone, b.user_id
                FROM time_slots ts
                LEFT JOIN bookings b ON b.slot_id = ts.id
                WHERE ts.work_date = ?
                ORDER BY ts.slot_time
                """,
                (ds,),
            ) as cur:
                rows = await cur.fetchall()
        result = []
        for r in rows:
            result.append(
                {
                    "slot_id": r[0],
                    "time": r[1],
                    "is_available": bool(r[2]),
                    "booking_id": r[3],
                    "client_name": r[4],
                    "client_phone": r[5],
                    "user_id": r[6],
                }
            )
        return result

    async def get_slot_by_id(self, slot_id: int) -> dict[str, Any] | None:
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                "SELECT id, work_date, slot_time, is_available FROM time_slots WHERE id = ?",
                (slot_id,),
            ) as cur:
                row = await cur.fetchone()
        if not row:
            return None
        return {
            "id": row[0],
            "work_date": date.fromisoformat(row[1]),
            "slot_time": row[2],
            "is_available": bool(row[3]),
        }

    # --- Записи ---

    async def user_has_booking(self, user_id: int) -> bool:
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                "SELECT 1 FROM bookings WHERE user_id = ?", (user_id,)
            ) as cur:
                return await cur.fetchone() is not None

    async def get_user_booking(self, user_id: int) -> dict[str, Any] | None:
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                """
                SELECT b.id, b.client_name, b.client_phone, b.created_at,
                       ts.id, ts.work_date, ts.slot_time
                FROM bookings b
                JOIN time_slots ts ON ts.id = b.slot_id
                WHERE b.user_id = ?
                """,
                (user_id,),
            ) as cur:
                row = await cur.fetchone()
        if not row:
            return None
        return {
            "booking_id": row[0],
            "client_name": row[1],
            "client_phone": row[2],
            "created_at": row[3],
            "slot_id": row[4],
            "work_date": date.fromisoformat(row[5]),
            "slot_time": row[6],
        }

    async def create_booking(
        self,
        user_id: int,
        slot_id: int,
        client_name: str,
        client_phone: str,
        username: str | None,
    ) -> int | None:
        """Создаёт запись. None при ошибке (слот занят / уже есть запись)."""
        now = datetime.now().isoformat()
        async with aiosqlite.connect(self.path) as db:
            await db.execute("BEGIN")
            try:
                async with db.execute(
                    "SELECT is_available FROM time_slots WHERE id = ?", (slot_id,)
                ) as cur:
                    slot = await cur.fetchone()
                if not slot or not slot[0]:
                    await db.execute("ROLLBACK")
                    return None

                async with db.execute(
                    "SELECT 1 FROM bookings WHERE user_id = ?", (user_id,)
                ) as cur:
                    if await cur.fetchone():
                        await db.execute("ROLLBACK")
                        return None

                await db.execute(
                    "UPDATE time_slots SET is_available = 0 WHERE id = ?",
                    (slot_id,),
                )
                cursor = await db.execute(
                    """
                    INSERT INTO bookings (user_id, slot_id, client_name, client_phone, username, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (user_id, slot_id, client_name, client_phone, username, now),
                )
                booking_id = cursor.lastrowid
                await db.commit()
                return booking_id
            except aiosqlite.IntegrityError:
                await db.execute("ROLLBACK")
                return None

    async def cancel_booking(self, user_id: int) -> dict[str, Any] | None:
        """Отмена пользователем. Освобождает слот."""
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                """
                SELECT b.id, b.slot_id, ts.work_date, ts.slot_time
                FROM bookings b
                JOIN time_slots ts ON ts.id = b.slot_id
                WHERE b.user_id = ?
                """,
                (user_id,),
            ) as cur:
                row = await cur.fetchone()
            if not row:
                return None
            booking_id, slot_id, work_date, slot_time = row
            await db.execute("DELETE FROM reminders WHERE booking_id = ?", (booking_id,))
            await db.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
            await db.execute(
                "UPDATE time_slots SET is_available = 1 WHERE id = ?", (slot_id,)
            )
            await db.commit()
            return {
                "booking_id": booking_id,
                "slot_id": slot_id,
                "work_date": date.fromisoformat(work_date),
                "slot_time": slot_time,
            }

    async def admin_cancel_booking(self, booking_id: int) -> dict[str, Any] | None:
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                """
                SELECT b.user_id, b.slot_id, b.client_name, ts.work_date, ts.slot_time
                FROM bookings b
                JOIN time_slots ts ON ts.id = b.slot_id
                WHERE b.id = ?
                """,
                (booking_id,),
            ) as cur:
                row = await cur.fetchone()
            if not row:
                return None
            user_id, slot_id, client_name, work_date, slot_time = row
            await db.execute("DELETE FROM reminders WHERE booking_id = ?", (booking_id,))
            await db.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
            await db.execute(
                "UPDATE time_slots SET is_available = 1 WHERE id = ?", (slot_id,)
            )
            await db.commit()
            return {
                "booking_id": booking_id,
                "user_id": user_id,
                "slot_id": slot_id,
                "client_name": client_name,
                "work_date": date.fromisoformat(work_date),
                "slot_time": slot_time,
            }

    async def get_bookings_for_date(self, work_date: date) -> list[dict[str, Any]]:
        ds = work_date.isoformat()
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                """
                SELECT b.id, b.user_id, b.client_name, b.client_phone,
                       ts.slot_time, b.username
                FROM bookings b
                JOIN time_slots ts ON ts.id = b.slot_id
                WHERE ts.work_date = ?
                ORDER BY ts.slot_time
                """,
                (ds,),
            ) as cur:
                rows = await cur.fetchall()
        return [
            {
                "booking_id": r[0],
                "user_id": r[1],
                "client_name": r[2],
                "client_phone": r[3],
                "slot_time": r[4],
                "username": r[5],
            }
            for r in rows
        ]

    # --- Напоминания ---

    async def save_reminder(self, booking_id: int, job_id: str, run_at: datetime) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "INSERT OR REPLACE INTO reminders (booking_id, job_id, run_at) VALUES (?, ?, ?)",
                (booking_id, job_id, run_at.isoformat()),
            )
            await db.commit()

    async def delete_reminder(self, booking_id: int) -> str | None:
        """Удаляет запись о напоминании, возвращает job_id."""
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                "SELECT job_id FROM reminders WHERE booking_id = ?", (booking_id,)
            ) as cur:
                row = await cur.fetchone()
            if row:
                await db.execute(
                    "DELETE FROM reminders WHERE booking_id = ?", (booking_id,)
                )
                await db.commit()
                return row[0]
        return None

    async def get_all_reminders(self) -> list[dict[str, Any]]:
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                """
                SELECT r.booking_id, r.job_id, r.run_at, b.user_id,
                       ts.work_date, ts.slot_time
                FROM reminders r
                JOIN bookings b ON b.id = r.booking_id
                JOIN time_slots ts ON ts.id = b.slot_id
                """
            ) as cur:
                rows = await cur.fetchall()
        return [
            {
                "booking_id": r[0],
                "job_id": r[1],
                "run_at": datetime.fromisoformat(r[2]),
                "user_id": r[3],
                "work_date": date.fromisoformat(r[4]),
                "slot_time": r[5],
            }
            for r in rows
        ]

    async def get_booking_for_reminder(self, booking_id: int) -> dict[str, Any] | None:
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                """
                SELECT b.user_id, ts.work_date, ts.slot_time
                FROM bookings b
                JOIN time_slots ts ON ts.id = b.slot_id
                WHERE b.id = ?
                """,
                (booking_id,),
            ) as cur:
                row = await cur.fetchone()
        if not row:
            return None
        return {
            "user_id": row[0],
            "work_date": date.fromisoformat(row[1]),
            "slot_time": row[2],
        }
