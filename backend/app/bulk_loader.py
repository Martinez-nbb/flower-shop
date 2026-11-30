from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path

import psycopg

from app.config import settings

logger = logging.getLogger("flower_shop.bulk")

SCRIPT = Path(__file__).resolve().parent.parent.parent / "database" / "generate_bulk.py"
EXPECTED_PRODUCTS = 600_000


def _dsn() -> str:
    return settings.database_url.replace("postgresql+psycopg://", "postgresql://", 1)


def ensure_bulk_data() -> None:
    if not settings.generate_bulk:
        return

    try:
        with psycopg.connect(_dsn()) as connection:
            products = connection.execute("SELECT COUNT(*) FROM products").fetchone()[0]

        if products >= EXPECTED_PRODUCTS:
            logger.info("Большой объём данных уже загружен: %s товаров", products)
            return

        logger.info("Загрузка данных: каждая таблица до 200 000 записей, товары — 600 000…")
        env = os.environ.copy()
        env["DATABASE_URL"] = settings.database_url
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        logger.info("Генератор завершил работу: %s", result.stdout.strip()[-300:])

        with psycopg.connect(_dsn(), autocommit=True) as connection:
            connection.execute("ANALYZE;")
        logger.info("Статистика базы данных обновлена")

    except Exception as exc:
        logger.error("Не удалось загрузить большой объём данных: %s", exc)
        raise
