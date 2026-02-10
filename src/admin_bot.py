# src/admin_bot.py
from __future__ import annotations

from aiogram import Bot, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from .constants import CATEGORY_EMOJIS, CATEGORY_ORDER
from .retail_manager import publish_or_update
from .settings import settings
from .storage import get_category, set_markup

router = Router()


def _admin_only(message: Message) -> bool:
    return bool(message.chat and message.chat.id == settings.ADMIN_CHAT)


def _get_reply_text(message: Message) -> str | None:
    r = message.reply_to_message
    if not r:
        return None
    if r.text:
        return r.text
    if r.caption:
        return r.caption
    return None


def _menu_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="📤 Опубликовать прайс", callback_data="act:post")
    kb.button(text="💰 Наценка", callback_data="act:markup")
    kb.adjust(1)
    return kb.as_markup()


def _categories_kb(prefix: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for c in CATEGORY_ORDER:
        emoji = CATEGORY_EMOJIS.get(c, "📌")
        kb.button(text=f"{emoji} {c}", callback_data=f"{prefix}:{c}")
    kb.adjust(2)
    kb.button(text="🏠 Меню", callback_data="nav:menu")
    kb.adjust(2)
    return kb.as_markup()


def _markup_actions_kb(category: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="+1000", callback_data=f"madd:{category}:1000")
    kb.button(text="+5000", callback_data=f"madd:{category}:5000")
    kb.button(text="-1000", callback_data=f"madd:{category}:-1000")
    kb.button(text="-5000", callback_data=f"madd:{category}:-5000")
    kb.button(text="✍️ Ввести вручную", callback_data=f"mman:{category}")
    kb.button(text="⬅️ Назад к категориям", callback_data="mback")
    kb.button(text="🏠 Меню", callback_data="nav:menu")
    kb.adjust(2)
    return kb.as_markup()


def _manual_input_kb(category: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="⬅️ Назад", callback_data=f"mcat:{category}")
    kb.button(text="🏠 Меню", callback_data="nav:menu")
    kb.adjust(2)
    return kb.as_markup()


class PostState(StatesGroup):
    waiting_category = State()


class MarkupState(StatesGroup):
    waiting_category = State()
    waiting_manual_value = State()


# -------------------- START / MENU --------------------

@router.message(Command("start"))
async def cmd_start(message: Message):
    if not _admin_only(message):
        return

    text = (
        "Админ-панель\n\n"
        "Доступные команды:\n"
        "• /start — показать справку\n"
        "• /post — опубликовать/обновить прайс в рознице\n"
        "• /markup — изменить наценку по категории\n\n"
        "Мини-инструкция (как постить):\n"
        "1) В админ-чате сделай Reply на сообщение с оптовым прайсом (текст или caption).\n"
        "2) Напиши /post\n"
        "3) Выбери категорию кнопкой — бот посчитает цены и обновит пост.\n"
    )
    await message.answer(text, reply_markup=_menu_kb())


@router.callback_query(lambda c: c.data == "nav:menu")
async def nav_menu(cb: CallbackQuery):
    if not cb.message or not _admin_only(cb.message):
        return
    try:
        await cb.message.edit_text("Меню:", reply_markup=_menu_kb())
    except TelegramBadRequest:
        await cb.message.answer("Меню:", reply_markup=_menu_kb())
    await cb.answer()


@router.callback_query(lambda c: c.data == "act:post")
async def act_post(cb: CallbackQuery):
    if not cb.message or not _admin_only(cb.message):
        return
    await cb.message.answer(
        "Чтобы опубликовать прайс:\n"
        "• сделай Reply на сообщение с оптовым прайсом и отправь /post\n"
        "• затем выбери категорию кнопкой"
    )
    await cb.answer()


@router.callback_query(lambda c: c.data == "act:markup")
async def act_markup(cb: CallbackQuery, state: FSMContext):
    if not cb.message or not _admin_only(cb.message):
        return
    await state.set_state(MarkupState.waiting_category)
    try:
        await cb.message.edit_text("Выбери категорию для изменения наценки:", reply_markup=_categories_kb("mcat"))
    except TelegramBadRequest:
        await cb.message.answer("Выбери категорию для изменения наценки:", reply_markup=_categories_kb("mcat"))
    await cb.answer()


# -------------------- POST --------------------

@router.message(Command("post"))
async def cmd_post(message: Message, state: FSMContext):
    if not _admin_only(message):
        return

    src_text = _get_reply_text(message)
    if not src_text:
        # тихий режим: можем удалить команду, оставив подсказку
        warn = await message.answer(
            "Нужно сделать Reply на сообщение с прайсом (текст или caption), затем написать /post."
        )
        try:
            await message.delete()
        except TelegramBadRequest:
            pass
        return

    await state.update_data(src_text=src_text)
    await state.set_state(PostState.waiting_category)

    # Чтобы не потерять контекст после удаления /post — отвечаем на тот самый оптовый прайс
    reply_to_id = message.reply_to_message.message_id if message.reply_to_message else None
    await message.answer(
        "Выбери категорию для публикации:",
        reply_markup=_categories_kb("pcat"),
        reply_to_message_id=reply_to_id,
    )

    # ✅ тихий режим: удаляем сообщение с командой /post
    try:
        await message.delete()
    except TelegramBadRequest:
        pass


@router.callback_query(lambda c: c.data and c.data.startswith("pcat:"))
async def cb_post_category(cb: CallbackQuery, state: FSMContext, bot: Bot):
    if not cb.message or not _admin_only(cb.message):
        return

    data = await state.get_data()
    src_text = data.get("src_text")
    if not src_text:
        await cb.message.answer("Не вижу исходный прайс. Сделай Reply на прайс и снова /post.")
        await cb.answer()
        return

    category = cb.data.split(":", 1)[1]

    try:
        _text_mid, photo_mid = await publish_or_update(bot, category, src_text)
        if photo_mid:
            await cb.message.answer(f"Готово ✅\nКатегория: {category}\nПост обновлён (фото + текст).")
        else:
            await cb.message.answer(f"Готово ✅\nКатегория: {category}\nПост обновлён (текст).")
    except Exception as e:
        await cb.message.answer(f"Ошибка при публикации: {e}")
    finally:
        await state.clear()

        # ✅ чистим чат: удаляем сообщение с выбором категорий
        try:
            await cb.message.delete()
        except TelegramBadRequest:
            try:
                await cb.message.edit_reply_markup(reply_markup=None)
            except TelegramBadRequest:
                pass

    await cb.answer()


# -------------------- MARKUP --------------------

@router.message(Command("markup"))
async def cmd_markup(message: Message, state: FSMContext):
    if not _admin_only(message):
        return

    await state.set_state(MarkupState.waiting_category)

    await message.answer(
        "Выбери категорию для изменения наценки:",
        reply_markup=_categories_kb("mcat"),
    )

    # ✅ тихий режим: удаляем сообщение с командой /markup
    try:
        await message.delete()
    except TelegramBadRequest:
        pass


@router.callback_query(lambda c: c.data == "mback")
async def cb_markup_back(cb: CallbackQuery, state: FSMContext):
    if not cb.message or not _admin_only(cb.message):
        return
    await state.set_state(MarkupState.waiting_category)
    await state.update_data(category=None, markup_msg_id=cb.message.message_id)
    await cb.message.edit_text("Выбери категорию для изменения наценки:", reply_markup=_categories_kb("mcat"))
    await cb.answer()


@router.callback_query(lambda c: c.data and c.data.startswith("mcat:"))
async def cb_markup_category(cb: CallbackQuery, state: FSMContext):
    if not cb.message or not _admin_only(cb.message):
        return

    category = cb.data.split(":", 1)[1]
    await state.update_data(category=category, markup_msg_id=cb.message.message_id)
    await state.set_state(MarkupState.waiting_category)

    row = get_category(category)

    await cb.message.edit_text(
        f"Категория: {category}\nТекущая наценка: {row.markup}\n\nВыбери действие:",
        reply_markup=_markup_actions_kb(category),
    )
    await cb.answer()


@router.callback_query(lambda c: c.data and c.data.startswith("madd:"))
async def cb_markup_add(cb: CallbackQuery, state: FSMContext):
    if not cb.message or not _admin_only(cb.message):
        return

    _, category, delta_s = cb.data.split(":", 2)
    delta = int(delta_s)

    row = get_category(category)
    new_val = max(0, row.markup + delta)
    set_markup(category, new_val)

    await state.update_data(category=category, markup_msg_id=cb.message.message_id)
    await cb.message.edit_text(
        f"Категория: {category}\nНовая наценка: {new_val}\n\nМожно продолжать менять:",
        reply_markup=_markup_actions_kb(category),
    )
    await cb.answer()


@router.callback_query(lambda c: c.data and c.data.startswith("mman:"))
async def cb_markup_manual(cb: CallbackQuery, state: FSMContext):
    if not cb.message or not _admin_only(cb.message):
        return

    category = cb.data.split(":", 1)[1]
    await state.update_data(category=category, markup_msg_id=cb.message.message_id)
    await state.set_state(MarkupState.waiting_manual_value)

    await cb.message.edit_text(
        f"Категория: {category}\n\nВведи наценку числом (например: 5000)",
        reply_markup=_manual_input_kb(category),
    )
    await cb.answer()


@router.message(MarkupState.waiting_manual_value)
async def msg_markup_manual_value(message: Message, state: FSMContext, bot: Bot):
    if not _admin_only(message):
        return

    data = await state.get_data()
    category = data.get("category")
    markup_msg_id = data.get("markup_msg_id")

    if not category or not markup_msg_id:
        await message.answer("Ошибка состояния. Напиши /markup заново.")
        await state.clear()
        return

    raw = (message.text or "").strip()
    try:
        val = int(raw)
        if val < 0:
            val = 0
    except ValueError:
        await message.answer("Нужно число. Например: 5000")
        return

    set_markup(category, val)

    # ✅ удаляем сообщение админа с числом (если можно)
    try:
        await message.delete()
    except TelegramBadRequest:
        pass

    await bot.edit_message_text(
        chat_id=message.chat.id,
        message_id=markup_msg_id,
        text=f"Категория: {category}\nНовая наценка: {val}\n\nМожно продолжать менять:",
        reply_markup=_markup_actions_kb(category),
    )

    await state.set_state(MarkupState.waiting_category)
