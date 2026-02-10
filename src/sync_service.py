from __future__ import annotations

import re
from html import escape
from typing import List

from .constants import CATEGORY_EMOJIS, FOOTER_TEXT, HEADER_TEXT
from .settings import settings

# Ищем цены в конце строк: поддержка "92 000", "92,000", "100000"
# Берём ПОСЛЕДНЕЕ подходящее число в строке (чтобы 256/512 не считались ценой).
_PRICE_FRAGMENT_RE = re.compile(
    r"(?<!\d)((?:\d{1,3}(?:[ \u00A0\u202F]\d{3})+(?!,))|(?:\d{1,3}(?:,\d{3})+)|(?:\d{4,}))(?!\d)"
)

# Маркеры в начале строки (буллиты/эмодзи). Включаем 📱, чтобы он не оставался у товарных строк.
# (⌚ и часть “простых” символов-эмодзи могут не попадать в диапазоны эмодзи, поэтому
# ниже есть отдельная логика дедупликации marker.)
_LEADING_MARKERS_RE = re.compile(
    r'^[\s\-\+\*\.,✅✔️☑️🔹🔸⭐🔥👉📌🚀🟢🟣🔴🟡🟠⬇️⬆️▶️◀️💥🛒📦💰💵💸🧾🔻🔺⚡🎯📱]+'
)

# Убираем любые “настоящие” эмодзи из тела прайса (🚗🚚🥤 и т.п.)
_EMOJI_RE = re.compile(
    "["  # основные emoji-блоки
    "\U0001F1E6-\U0001F1FF"  # флаги
    "\U0001F300-\U0001F5FF"
    "\U0001F600-\U0001F64F"
    "\U0001F680-\U0001F6FF"
    "\U0001F700-\U0001F77F"
    "\U0001F780-\U0001F7FF"
    "\U0001F800-\U0001F8FF"
    "\U0001F900-\U0001F9FF"
    "\U0001FA00-\U0001FAFF"
    "\u2600-\u26FF"
    "\u2700-\u27BF"
    "]",
    flags=re.UNICODE,
)


def _strip_emojis(text: str) -> str:
    if not text:
        return text
    text = _EMOJI_RE.sub("", text)
    # VS16 / ZWJ иногда остаются отдельно
    text = text.replace("️", "").replace("‍", "")
    # нормализуем пробелы
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def _strip_leading_marker_duplicates(text: str, marker: str) -> str:
    """
    Убирает повторяющиеся marker в начале строки:
    "⌚ ⌚ Apple Watch" -> "Apple Watch"
    "📲📲 iPad" -> "iPad"
    """
    t = (text or "").lstrip()
    if not marker:
        return t
    while t.startswith(marker):
        t = t[len(marker):].lstrip()
    return t


def _find_last_price(text: str):
    matches = list(_PRICE_FRAGMENT_RE.finditer(text))
    if not matches:
        return None
    m = matches[-1]
    raw = m.group(1)
    normalized = raw.replace(" ", "").replace("\u00A0", "").replace("\u202F", "").replace(",", "")
    try:
        value = int(normalized)
    except ValueError:
        return None
    return value, raw, m.start(1), m.end(1)


def _format_price(value: int) -> str:
    # "97990" -> "97 990"
    return f"{value:,}".replace(",", " ")


def _calc_new_price(wholesale: int, markup: int) -> int:
    raw = wholesale + markup
    if raw <= 0:
        return wholesale
    # округляем до ...990
    return (raw // 1000) * 1000 + 990


def _html_blockquote(text: str) -> str:
    return f"<blockquote>{escape(text)}</blockquote>"


def render_message_for_category(category: str, src_text: str, markup: int | None = None) -> str:
    """
    Формирует красивый розничный текст (HTML):

    - header/footer показываем как цитату (<blockquote>)
    - в теле:
        * вычищаем любые эмодзи (в т.ч. 🚗🚚🥤 и т.п.)
        * сохраняем структуру: подкатегории/категории -> пустая строка после каждой подкатегории
        * пересчитываем цену: опт + наценка, округление до ...990
    - маркер подкатегорий берём из CATEGORY_EMOJIS по категории
    - если опт уже содержит marker в начале подкатегории (например ⌚), не дублируем
    """
    if markup is None:
        markup = settings.GLOBAL_MARKUP_RUB

    marker = CATEGORY_EMOJIS.get(category, "📌")

    lines = src_text.splitlines()
    body_lines: List[str] = []

    for idx, raw_line in enumerate(lines):
        line = raw_line.strip()

        # пустые строки — сохраняем один отступ
        if not line:
            if body_lines and body_lines[-1] != "":
                body_lines.append("")
            continue

        lower = line.lower()

        # служебные строки
        if "вернуться к меню навигации" in lower:
            continue
        if "low cost" in lower:
            continue
        if line == "]":
            continue

        # спец-случай: первая строка вида "[📱 iPhone (SIM+eSIM)" -> подкатегория из скобок
        if idx == 0:
            m = re.search(r"\(([^()]+)\)", line)
            if m:
                sub = _strip_emojis(m.group(1))
                sub = _strip_leading_marker_duplicates(sub, marker)
                if sub:
                    body_lines.append(f"{marker} {sub}")
                    body_lines.append("")
                continue

        # чистим эмодзи в строке
        line = _strip_emojis(line)
        if not line:
            continue

        # убираем маркеры в начале, чтобы корректно искать цену
        line_for_price = _LEADING_MARKERS_RE.sub("", line).strip()
        price_info = _find_last_price(line_for_price)

        if price_info is None:
            # подкатегория/заголовок (без цены)
            sub_text = _LEADING_MARKERS_RE.sub("", line).strip()
            sub_text = sub_text.lstrip("[").strip()
            sub_text = _strip_emojis(sub_text)
            sub_text = _strip_leading_marker_duplicates(sub_text, marker)
            if not sub_text:
                continue

            # пустая строка перед новой подкатегорией
            if body_lines and body_lines[-1] != "":
                body_lines.append("")
            body_lines.append(f"{marker} {sub_text}")
            body_lines.append("")  # пустая строка ПОСЛЕ подкатегории
            continue

        # строка с ценой
        wholesale_price, _raw_fragment, start, end = price_info

        new_price_value = _calc_new_price(wholesale_price, markup)
        new_price_str = _format_price(new_price_value)

        # заменяем найденную "последнюю цену"
        line_with_markup = line_for_price[:start] + new_price_str + line_for_price[end:]
        body_lines.append(line_with_markup)

    # HTML (экранируем тело)
    escaped_body = [escape(l) for l in body_lines]

    parts: List[str] = []
    parts.append(_html_blockquote(HEADER_TEXT.format(category=category)))
    parts.append("")
    parts.extend(escaped_body)
    parts.append("")
    parts.append(_html_blockquote(FOOTER_TEXT))

    return "\n".join(parts)
