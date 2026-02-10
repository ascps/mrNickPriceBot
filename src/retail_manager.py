# src/retail_manager.py
from __future__ import annotations

from pathlib import Path
from typing import Tuple

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import FSInputFile

from .constants import CATEGORY_PHOTOS
from .settings import settings
from .storage import get_category, set_message_ids
from .sync_service import render_message_for_category

IMG_DIR = Path(__file__).resolve().parent / "img"


def _is_missing_message_error(e: Exception) -> bool:
    msg = str(e).lower()
    return (
        "message to edit not found" in msg
        or "message_id_invalid" in msg
        or "message identifier is not specified" in msg
        or "bad request: message not found" in msg
    )


async def publish_or_update(bot: Bot, category: str, src_text: str) -> Tuple[int, int | None]:
    """
    Если пост существует — редактируем текст.
    Если поста нет/удалён — создаём заново: сначала фото (если есть), затем текст.

    Возвращает (text_msg_id, photo_msg_id)
    """
    chat_id = settings.RETAIL_CHAT
    row = get_category(category)
    markup = row.markup

    html_text = render_message_for_category(category, src_text, markup)

    # 1) гарантируем фото-сообщение (если есть файл)
    photo_msg_id = await _ensure_photo_post(bot, chat_id, category, existing_photo_id=row.photo_msg_id)

    # 2) текст
    text_msg_id = await _ensure_text_post(
        bot,
        chat_id,
        category,
        html_text,
        existing_text_id=row.text_msg_id,
        photo_msg_id=photo_msg_id,
    )

    return text_msg_id, photo_msg_id


async def _ensure_photo_post(bot: Bot, chat_id: int, category: str, existing_photo_id: int | None) -> int | None:
    """
    ВАЖНОЕ ИСПРАВЛЕНИЕ:
    Раньше, если photo_msg_id уже был сохранён в БД, бот НЕ проверял, удалено ли сообщение.
    Из-за этого после ручного удаления постов в розничном чате фото не пересоздавались.

    Теперь:
    - если existing_photo_id есть, пробуем "потрогать" сообщение (edit_message_reply_markup),
      и если Telegram говорит что сообщения нет — создаём фото заново.
    """
    filename = CATEGORY_PHOTOS.get(category)
    if not filename:
        return existing_photo_id

    path = IMG_DIR / filename
    if not path.exists():
        return existing_photo_id

    # Если фото уже было — проверим, что сообщение реально существует
    if existing_photo_id is not None:
        try:
            # Ничего не меняем, просто проверяем, что message_id живой
            await bot.edit_message_reply_markup(chat_id=chat_id, message_id=existing_photo_id, reply_markup=None)
            return existing_photo_id
        except TelegramBadRequest as e:
            # "message is not modified" тоже значит, что сообщение существует
            if "message is not modified" in str(e).lower():
                return existing_photo_id
            if not _is_missing_message_error(e):
                raise
            # Если сообщение удалено — пересоздаём
            existing_photo_id = None

    msg = await bot.send_photo(
        chat_id=chat_id,
        photo=FSInputFile(str(path)),
    )

    # сохраняем photo_msg_id, НЕ затирая text_msg_id на всякий случай
    row = get_category(category)
    set_message_ids(category, text_msg_id=row.text_msg_id, photo_msg_id=msg.message_id)
    return msg.message_id


async def _ensure_text_post(
    bot: Bot,
    chat_id: int,
    category: str,
    html_text: str,
    existing_text_id: int | None,
    photo_msg_id: int | None,
) -> int:
    if existing_text_id is not None:
        try:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=existing_text_id,
                text=html_text,
                parse_mode="HTML",
                disable_web_page_preview=True,
            )
            return existing_text_id
        except TelegramBadRequest as e:
            msg = str(e).lower()
            if "message is not modified" in msg:
                return existing_text_id
            if _is_missing_message_error(e):
                existing_text_id = None
            else:
                raise

    sent = await bot.send_message(
        chat_id=chat_id,
        text=html_text,
        parse_mode="HTML",
        disable_web_page_preview=True,
    )

    set_message_ids(category, text_msg_id=sent.message_id, photo_msg_id=photo_msg_id)
    return sent.message_id
