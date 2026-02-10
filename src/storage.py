# src/storage.py
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from .settings import settings


@dataclass
class CategoryRow:
    category: str
    text_msg_id: int | None
    photo_msg_id: int | None
    markup: int


def _connect() -> sqlite3.Connection:
    db_path = Path(settings.DB_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(db_path))
    con.row_factory = sqlite3.Row
    return con


def init_db() -> None:
    """
    Создаём таблицу и делаем простую миграцию (если добавлялись колонки).
    """
    with _connect() as con:
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS categories (
                category TEXT PRIMARY KEY,
                text_msg_id INTEGER,
                photo_msg_id INTEGER,
                markup INTEGER
            )
            """
        )

        # миграции: добавим колонки, если их вдруг нет
        cols = {row["name"] for row in con.execute("PRAGMA table_info(categories)")}
        if "text_msg_id" not in cols:
            con.execute("ALTER TABLE categories ADD COLUMN text_msg_id INTEGER")
        if "photo_msg_id" not in cols:
            con.execute("ALTER TABLE categories ADD COLUMN photo_msg_id INTEGER")
        if "markup" not in cols:
            con.execute("ALTER TABLE categories ADD COLUMN markup INTEGER")

        con.commit()


def ensure_category_row(category: str) -> None:
    with _connect() as con:
        row = con.execute(
            "SELECT category FROM categories WHERE category=?",
            (category,),
        ).fetchone()
        if row is None:
            con.execute(
                "INSERT INTO categories(category, text_msg_id, photo_msg_id, markup) VALUES(?, NULL, NULL, ?)",
                (category, settings.GLOBAL_MARKUP_RUB),
            )
            con.commit()


def get_category(category: str) -> CategoryRow:
    ensure_category_row(category)
    with _connect() as con:
        row = con.execute(
            "SELECT category, text_msg_id, photo_msg_id, markup FROM categories WHERE category=?",
            (category,),
        ).fetchone()
        assert row is not None
        return CategoryRow(
            category=row["category"],
            text_msg_id=row["text_msg_id"],
            photo_msg_id=row["photo_msg_id"],
            markup=row["markup"] if row["markup"] is not None else settings.GLOBAL_MARKUP_RUB,
        )


def set_message_ids(category: str, *, text_msg_id: int | None, photo_msg_id: int | None) -> None:
    ensure_category_row(category)
    with _connect() as con:
        con.execute(
            "UPDATE categories SET text_msg_id=?, photo_msg_id=? WHERE category=?",
            (text_msg_id, photo_msg_id, category),
        )
        con.commit()


def set_markup(category: str, markup: int) -> None:
    ensure_category_row(category)
    with _connect() as con:
        con.execute(
            "UPDATE categories SET markup=? WHERE category=?",
            (markup, category),
        )
        con.commit()
