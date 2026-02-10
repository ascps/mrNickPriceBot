# src/settings.py
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


def _to_int(name: str, default: int | None = None) -> int:
    raw = os.getenv(name)
    if raw is None:
        if default is None:
            raise RuntimeError(f"ENV {name} is required")
        return default
    try:
        return int(str(raw).strip())
    except ValueError as e:
        raise RuntimeError(f"ENV {name} must be int, got: {raw!r}") from e


@dataclass(frozen=True)
class Settings:
    BOT_TOKEN: str
    WHOLESALE_CHAT: int
    RETAIL_CHAT: int
    ADMIN_CHAT: int

    GLOBAL_MARKUP_RUB: int
    SYNC_INTERVAL_MIN: int

    DB_PATH: str


load_dotenv()


settings = Settings(
    BOT_TOKEN=os.getenv("BOT_TOKEN", "").strip(),
    WHOLESALE_CHAT=_to_int("WHOLESALE_CHAT"),
    RETAIL_CHAT=_to_int("RETAIL_CHAT"),
    ADMIN_CHAT=_to_int("ADMIN_CHAT"),
    GLOBAL_MARKUP_RUB=_to_int("GLOBAL_MARKUP_RUB", 5000),
    SYNC_INTERVAL_MIN=_to_int("SYNC_INTERVAL_MIN", 30),
    DB_PATH=os.getenv("DB_PATH", "./data/app.db").strip(),
)

if not settings.BOT_TOKEN:
    raise RuntimeError("ENV BOT_TOKEN is required")
