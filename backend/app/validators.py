from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from app.registry import (
    KIND_BOOL,
    KIND_DATE,
    KIND_DATETIME,
    KIND_DECIMAL,
    KIND_INT,
    KIND_REF,
    KIND_SELECT,
    KIND_TEXT,
    Column,
    Table,
)

MISSING = object()


class ValidationError(Exception):
    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.field = field


def like_pattern(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _to_int(column: Column, raw: Any) -> int:
    if isinstance(raw, bool):
        raise ValidationError(f"Поле «{column.label}» должно быть целым числом", column.name)
    try:
        value = int(str(raw).strip())
    except (TypeError, ValueError):
        raise ValidationError(f"Поле «{column.label}» должно быть целым числом", column.name) from None
    _check_range(column, Decimal(value))
    return value


def _to_decimal(column: Column, raw: Any) -> Decimal:
    if isinstance(raw, bool):
        raise ValidationError(f"Поле «{column.label}» должно быть числом", column.name)
    try:
        value = Decimal(str(raw).strip().replace(",", "."))
    except (InvalidOperation, ValueError):
        raise ValidationError(f"Поле «{column.label}» должно быть числом", column.name) from None
    if not value.is_finite():
        raise ValidationError(f"Поле «{column.label}» должно быть числом", column.name)
    _check_range(column, value)
    return value


def _check_range(column: Column, value: Decimal) -> None:
    if column.min_value is not None and value < column.min_value:
        raise ValidationError(
            f"Поле «{column.label}» не может быть меньше {column.min_value}", column.name
        )
    if column.max_value is not None and value > column.max_value:
        raise ValidationError(
            f"Поле «{column.label}» не может быть больше {column.max_value}", column.name
        )


def _to_date(column: Column, raw: Any) -> date:
    try:
        return date.fromisoformat(str(raw).strip()[:10])
    except ValueError:
        raise ValidationError(f"Укажите корректную дату в поле «{column.label}»", column.name) from None


def _to_datetime(column: Column, raw: Any) -> datetime:
    text = str(raw).strip().replace("Z", "+00:00")
    try:
        value = datetime.fromisoformat(text)
    except ValueError:
        raise ValidationError(f"Укажите корректные дату и время в поле «{column.label}»", column.name) from None
    return value


def _to_bool(column: Column, raw: Any) -> bool:
    if isinstance(raw, bool):
        return raw
    text = str(raw).strip().lower()
    if text in {"true", "1", "да", "yes"}:
        return True
    if text in {"false", "0", "нет", "no"}:
        return False
    raise ValidationError(f"Поле «{column.label}» должно быть логическим", column.name)


def coerce_value(column: Column, raw: Any) -> Any:
    if column.kind == KIND_TEXT:
        value = str(raw).strip()
        if column.min_length is not None and len(value) < column.min_length:
            raise ValidationError(
                f"Поле «{column.label}» должно содержать не меньше {column.min_length} символов",
                column.name,
            )
        if column.max_length is not None and len(value) > column.max_length:
            raise ValidationError(
                f"Поле «{column.label}» должно содержать не больше {column.max_length} символов",
                column.name,
            )
        return value
    if column.kind == KIND_INT:
        return _to_int(column, raw)
    if column.kind == KIND_DECIMAL:
        return _to_decimal(column, raw)
    if column.kind == KIND_DATE:
        return _to_date(column, raw)
    if column.kind == KIND_DATETIME:
        return _to_datetime(column, raw)
    if column.kind == KIND_SELECT:
        value = str(raw).strip()
        if value not in column.choices:
            raise ValidationError(
                f"Поле «{column.label}» должно быть одним из: {', '.join(column.choices)}",
                column.name,
            )
        return value
    if column.kind == KIND_REF:
        return _to_int(column, raw)
    if column.kind == KIND_BOOL:
        return _to_bool(column, raw)
    raise ValidationError(f"Неизвестный тип поля «{column.label}»", column.name)


def validate_columns(columns: tuple[Column, ...], payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValidationError("Тело запроса должно быть объектом")

    result: dict[str, Any] = {}
    for column in columns:
        value = payload.get(column.name, MISSING)
        is_empty = value is MISSING or value is None or (isinstance(value, str) and not value.strip())

        if is_empty:
            if column.required:
                if column.default is not None:
                    result[column.name] = column.default
                    continue
                raise ValidationError(f"Заполните поле «{column.label}»", column.name)
            if value is not MISSING and not column.server_default and column.default is None:
                result[column.name] = None
            continue

        result[column.name] = coerce_value(column, value)

    return result


def validate_payload(table: Table, payload: Any, role: str) -> dict[str, Any]:
    return validate_columns(table.writable_columns(role), payload)


def validate_pk(table: Table, values: dict[str, Any]) -> dict[str, int]:
    result: dict[str, int] = {}
    for name in table.pk:
        column = table.column(name)
        raw = values.get(name)
        if raw in (None, ""):
            raise ValidationError(f"Не указан идентификатор «{column.label}»", name)
        result[name] = _to_int(column, raw)
    return result
