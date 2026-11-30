from __future__ import annotations

import logging
import re

from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger("flower_shop.errors")

_CYRILLIC = re.compile(r"[А-Яа-яЁё]")

_CHECK_OPTION_HINTS = {
    "view_employees_local": (
        "Запись не прошла проверку представления: ставка должна быть не меньше 500 ₽/час, "
        "а должность — из списка представления."
    ),
    "view_employees_cascaded": (
        "Запись не прошла проверку представления: должность должна входить в список "
        "«Продавец-консультант», «Кассир», «Администратор», а ставка — быть не меньше 500 ₽/час."
    ),
    "view_employees_base": (
        "Должность должна быть одной из: «Продавец-консультант», «Кассир», «Администратор»."
    ),
}

_GENERIC_MESSAGES = {
    "23505": "Такая запись уже существует. Проверьте уникальные поля.",
    "23503": "Связанная запись не найдена или ещё используется в других таблицах.",
    "23502": "Не заполнено обязательное поле.",
    "23514": "Данные не соответствуют ограничениям базы данных.",
    "22P02": "Некорректный формат значения.",
    "22007": "Некорректная дата или время.",
    "22008": "Дата или время выходит за допустимые границы.",
    "22003": "Число выходит за допустимые границы.",
    "40001": "Запись изменена другим пользователем. Обновите страницу и повторите.",
}


def translate_db_error(exc: SQLAlchemyError) -> HTTPException:
    orig = getattr(exc, "orig", None)
    diag = getattr(orig, "diag", None)
    sqlstate = getattr(orig, "sqlstate", None)
    primary = (getattr(diag, "message_primary", None) or str(orig or exc)).strip()

    logger.warning("Ошибка базы данных (sqlstate=%s): %s", sqlstate, primary)

    if sqlstate == "44000" or "check option" in primary:
        table_name = getattr(diag, "table_name", None) or ""
        for view_name, hint in _CHECK_OPTION_HINTS.items():
            if view_name in primary or view_name == table_name:
                return HTTPException(status_code=409, detail=hint)
        return HTTPException(status_code=409, detail="Значение не проходит проверку представления.")

    if sqlstate == "P0001" or _CYRILLIC.search(primary):
        return HTTPException(status_code=409, detail=primary)

    detail = _GENERIC_MESSAGES.get(sqlstate or "", "Не удалось сохранить данные. Проверьте введённые значения.")
    return HTTPException(status_code=409, detail=detail)
