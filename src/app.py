# src/app.py
from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand, BotCommandScopeChat, BotCommandScopeDefault

from .admin_bot import router as admin_router
from .settings import settings
from .storage import init_db


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    init_db()
    logging.info("DB initialized")

    bot = Bot(token=settings.BOT_TOKEN)

    # Команды для всех (по умолчанию)
    await bot.set_my_commands(
        commands=[
            BotCommand(command="start", description="Админ-панель / справка"),
        ],
        scope=BotCommandScopeDefault(),
    )

    # Команды только для админ-чата
    await bot.set_my_commands(
        commands=[
            BotCommand(command="start", description="Админ-панель / справка"),
            BotCommand(command="post", description="Опубликовать прайс (Reply на прайс)"),
            BotCommand(command="markup", description="Изменить наценку по категории"),
        ],
        scope=BotCommandScopeChat(chat_id=settings.ADMIN_CHAT),
    )

    dp = Dispatcher()
    dp.include_router(admin_router)

    logging.info("Starting polling…")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
