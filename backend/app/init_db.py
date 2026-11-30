from __future__ import annotations

from pathlib import Path

import psycopg

from app.config import settings

DATABASE_DIR = Path(__file__).resolve().parent.parent.parent / "database"
FILES = ("01_schema.sql", "02_programmability.sql", "03_seed.sql")


def main() -> None:
    dsn = settings.database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    with psycopg.connect(dsn, autocommit=True) as connection:
        for name in FILES:
            path = DATABASE_DIR / name
            if not path.exists():
                raise SystemExit(f"Не найден файл {path}")
            print(f"Выполняется {name}…")
            connection.execute(path.read_text(encoding="utf-8"))
    print("База данных готова. Учётные записи создаются при запуске сервера.")


if __name__ == "__main__":
    main()
