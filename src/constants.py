# src/constants.py

# Порядок категорий в админ-кнопках и в розничных постах
CATEGORY_ORDER = [
    "iPhone",
    "iPad",
    "MacBook",
    "Apple Watch",
    "AirPods",
    "Оригинальные аксессуары Apple",
    "Samsung",
    "Video Game Consoles",
]

# Эмодзи для отображения категорий (если где-то используешь)
# Если не нужно — можно игнорировать.
CATEGORY_EMOJIS: dict[str, str] = {
    "iPhone": "📱",
    "iPad": "📲",
    "MacBook": "💻",
    "Apple Watch": "⌚",
    "AirPods": "🎧",
    "Оригинальные аксессуары Apple": "🔌",
    "Samsung": "📱",
    "Video Game Consoles": "🎮",
}

# ТВОИ ФАЙЛЫ ФОТО (лежат в src/img)
# Важно: имена должны совпадать 1-в-1 (регистр, пробелы, .jpg)
CATEGORY_PHOTOS: dict[str, str] = {
    "iPhone": "iPhone.jpg",
    "Apple Watch": "Apple Watch.jpg",
    "iPad": "iPad.jpg",
    "MacBook": "MacBook.jpg",
    "Video Game Consoles": "PlayStation.jpg",
    "Samsung": "Samsung.jpg",
    "AirPods": "AirPods.jpg",
    "Оригинальные аксессуары Apple": "Оригинальные аксессуары Apple.jpg",
}

# Эти тексты будут показаны вверху/внизу поста как цитата (<blockquote>)
HEADER_TEXT = (
    "Гарантия лучшей цены, нашли цену ниже, сделаем еще ниже!\n"
    "{category}"
)

FOOTER_TEXT = (
    "Цена указана с учетом скидки за наличный расчет\n"
    "Есть рассрочка, кредиты и \n"
    "оплата через юр. лицо\n"
    "\n"
    "Оставить заявку на рассрочку\n"
    "https://group.mrnick.ru/instalment\n"
    "\n"
    "😄 Каждый день с 10:00 до 22:00\n"
    "🍎 Год гарантии на всю технику\n"
    "🚕 Доставка по городу.\n"
    "\n"
    "💸Купить/заказать \n"
    "🧍‍♂@MrNickManager\n"
    "📲 +79064530399\n"
    "🗺Пушкинская, 231\n"
    "\n"
    "📍Вернуться к навигации📍\n"
    "https://t.me/mrnickstore/1339"
)
