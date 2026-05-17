"""
Конфигурация бота.
Значения берутся из переменных окружения (хостинг) или из значений по умолчанию ниже.
"""

import os

# Токен бота от @BotFather
BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")

# Telegram ID администратора (мастера)
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

# Канал для публикации расписания (ID вида -100xxxxxxxxxx)
SCHEDULE_CHANNEL_ID = int(os.getenv("SCHEDULE_CHANNEL_ID", "0"))

# Канал для обязательной подписки
CHANNEL_ID = int(os.getenv("CHANNEL_ID", "0"))
CHANNEL_LINK = os.getenv("CHANNEL_LINK", "https://t.me/your_channel")

# Путь к базе данных SQLite
DATABASE_PATH = os.getenv("DATABASE_PATH", "data/bot.db")

# Часовой пояс для расписания и напоминаний
TIMEZONE = os.getenv("TIMEZONE", "Europe/Moscow")

# Сколько дней вперёд показывать календарь записи
BOOKING_DAYS_AHEAD = int(os.getenv("BOOKING_DAYS_AHEAD", "30"))
