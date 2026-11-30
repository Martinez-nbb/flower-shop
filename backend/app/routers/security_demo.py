from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db import transaction
from app.deps import AdminUser, ConnectionDep
from app.serializers import serialize_rows
from app.validators import like_pattern

router = APIRouter(prefix="/api/security", tags=["Безопасность"])

COLUMNS = [
    {"name": "product_id", "label": "Номер"},
    {"name": "name_of_product", "label": "Товар"},
    {"name": "price", "label": "Цена, ₽"},
]

EXAMPLES = [
    {
        "title": "Обход условия и вывод всех строк",
        "payload": "' OR '1'='1",
        "effect": "В реализации с конкатенацией условие WHERE стало бы всегда истинным и вывело бы все товары. В нашем приложении это просто текст поиска.",
    },
    {
        "title": "Чтение чужой таблицы через UNION",
        "payload": "' UNION SELECT user_id, email || ' | ' || password_hash, 0 FROM app_users -- ",
        "effect": "В уязвимой реализации через UNION можно было бы получить логины и хеши паролей из app_users. Здесь запрос с параметром такого эффекта не даёт.",
    },
    {
        "title": "Попытка удалить таблицу",
        "payload": "'; DROP TABLE products; -- ",
        "effect": "В уязвимом приложении без параметризации таблица была бы удалена. Здесь ввод не меняет SQL, а поиск дополнительно работает только на чтение.",
    },
]


def _read_only_select(connection: ConnectionDep, sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    try:
        with transaction(connection):
            connection.execute(text("SET TRANSACTION READ ONLY"))
            rows = connection.execute(text(sql), params or {}).mappings().all()
    except SQLAlchemyError as exc:
        message = str(getattr(exc, "orig", exc))
        if "read-only transaction" in message or "только для чтения" in message:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Запрос попытался изменить данные. Поиск работает только на чтение, "
                    "поэтому изменение отклонено."
                ),
            ) from exc
        raise HTTPException(
            status_code=400,
            detail="Запрос завершился ошибкой базы данных. Проверьте синтаксис введённого фрагмента.",
        ) from exc
    return serialize_rows(rows)


@router.get("/info")
def security_info(user: AdminUser) -> dict[str, Any]:
    return {
        "title": "Защита запроса к базе данных",
        "summary": (
            "Поиск товаров выполняется только с безопасной передачей данных: текст запроса "
            "отделен от значений, которые вводит пользователь. Введённый текст не изменяет "
            "запрос и не может повлиять на другие таблицы."
        ),
        "examples": [],
        "defense": [
            "Только параметризованные запросы: значения передаются отдельно от текста запроса.",
            "Имена таблиц и колонок берутся из белого списка в коде, а не из запроса пользователя.",
            "Проверка типов и допустимых значений до обращения к базе.",
            "Ограничение длины ввода и экранирование служебных символов шаблона поиска.",
            "Поиск выполняется в транзакции «только чтение» и доступен администратору.",
            "Для реальной эксплуатации — отдельная учётная запись базы с минимальными правами.",
        ],
        "columns": COLUMNS,
    }


@router.post("/protected")
def protected_search(payload: dict[str, Any], connection: ConnectionDep, user: AdminUser) -> dict[str, Any]:
    query = str(payload.get("query", ""))[:100]
    sql = (
        "SELECT product_id, name_of_product, price FROM products "
        "WHERE ru_lower(name_of_product) LIKE ru_lower(:pattern) ESCAPE '\\' LIMIT 20"
    )
    rows = _read_only_select(connection, sql, {"pattern": like_pattern(query)})
    return {
        "rows": rows,
        "columns": COLUMNS,
        "executed_sql": sql,
        "parameters": {"pattern": like_pattern(query)},
    }
