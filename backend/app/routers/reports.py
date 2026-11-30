from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, Callable

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.deps import ConnectionDep, CurrentUser
from app.errors import translate_db_error
from app.serializers import serialize_row, serialize_rows

router = APIRouter(prefix="/api/reports", tags=["Отчёты"])

RESULT_COLUMNS: dict[str, list[tuple[str, str]]] = {
    "shop_revenue": [
        ("sale_date", "Дата"),
        ("total_revenue", "Выручка, ₽"),
        ("total_cheques", "Чеков"),
        ("avg_cheque", "Средний чек, ₽"),
    ],
    "stock_reorder": [
        ("product_id", "Номер"),
        ("name_of_product", "Товар"),
        ("current_quantity", "Остаток"),
        ("avg_daily_consumption", "Расход в день"),
        ("days_until_stockout", "Хватит на, дней"),
        ("needs_reorder", "Нужно пополнить"),
    ],
    "cheque_detailed": [
        ("base_total", "Сумма без скидок, ₽"),
        ("client_discount", "Скидка клиента, ₽"),
        ("promo_discount", "Скидка по акции, ₽"),
        ("sum_discount", "Всего скидок, ₽"),
        ("final_total", "К оплате, ₽"),
        ("items_count", "Позиций"),
    ],
    "clients_summary": [
        ("client_id", "Номер"),
        ("client_name", "Клиент"),
        ("cheques_count", "Чеков"),
        ("total_spent", "Потрачено, ₽"),
        ("avg_cheque", "Средний чек, ₽"),
        ("segment", "Сегмент"),
    ],
    "employee_sales": [
        ("employee_id", "Номер"),
        ("employee_name", "Сотрудник"),
        ("total_cheques", "Чеков"),
        ("total_revenue", "Выручка, ₽"),
        ("avg_cheque", "Средний чек, ₽"),
    ],
}


def _reports_meta() -> list[dict[str, Any]]:
    today = date.today()
    month_ago = today - timedelta(days=30)
    return [
        {
            "name": "shop_revenue",
            "label": "Выручка магазина по дням",
            "description": "Расчёт выручки: выручка, число чеков и средний чек за каждый день периода.",
            "params": [
                {"name": "date_from", "label": "Дата с", "kind": "date", "required": True, "default": month_ago.isoformat()},
                {"name": "date_to", "label": "Дата по", "kind": "date", "required": True, "default": today.isoformat()},
            ],
            "columns": [{"name": key, "label": label} for key, label in RESULT_COLUMNS["shop_revenue"]],
        },
        {
            "name": "stock_reorder",
            "label": "Пополнение склада",
            "description": "Расчёт пополнения склада: средний расход, запас в днях и необходимость закупки.",
            "params": [
                {"name": "lookback_days", "label": "Период анализа, дней", "kind": "int", "required": True, "default": 30, "min": 1, "max": 365},
                {"name": "reorder_days", "label": "Порог пополнения, дней", "kind": "int", "required": True, "default": 10, "min": 1, "max": 365},
            ],
            "columns": [{"name": key, "label": label} for key, label in RESULT_COLUMNS["stock_reorder"]],
        },
        {
            "name": "cheque_detailed",
            "label": "Подробный расчёт чека",
            "description": "Подробный расчёт чека: скидка клиента, скидка по акции и итоговая сумма для набора товаров.",
            "params": [
                {"name": "client_id", "label": "Клиент", "kind": "ref", "required": False, "ref_table": "clients"},
            ],
            "items": True,
            "columns": [{"name": key, "label": label} for key, label in RESULT_COLUMNS["cheque_detailed"]],
        },
        {
            "name": "clients_summary",
            "label": "Сводка по клиентам",
            "description": "Сводка по клиентам: сегменты клиентов по числу чеков и сумме покупок.",
            "params": [
                {"name": "date_from", "label": "Дата с", "kind": "date", "required": True, "default": month_ago.isoformat()},
                {"name": "date_to", "label": "Дата по", "kind": "date", "required": True, "default": today.isoformat()},
                {"name": "regular_min_cheques", "label": "Чеков для обычного клиента", "kind": "int", "required": True, "default": 3, "min": 1, "max": 1000},
                {"name": "vip_min_total", "label": "Сумма для ценного клиента, ₽", "kind": "decimal", "required": True, "default": 10000, "min": 0},
            ],
            "columns": [{"name": key, "label": label} for key, label in RESULT_COLUMNS["clients_summary"]],
        },
        {
            "name": "employee_sales",
            "label": "Продажи сотрудников",
            "description": "Продажи сотрудников: количество чеков, выручка и средний чек по каждому сотруднику.",
            "params": [
                {"name": "date_from", "label": "Дата с", "kind": "date", "required": True, "default": month_ago.isoformat()},
                {"name": "date_to", "label": "Дата по", "kind": "date", "required": True, "default": today.isoformat()},
            ],
            "columns": [{"name": key, "label": label} for key, label in RESULT_COLUMNS["employee_sales"]],
        },
    ]


def _parse_date(value: Any, label: str) -> date:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Укажите корректную дату в поле «{label}»") from None


def _parse_int(value: Any, label: str, minimum: int = 1, maximum: int = 1_000_000) -> int:
    try:
        number = int(str(value))
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail=f"Поле «{label}» должно быть целым числом") from None
    if not minimum <= number <= maximum:
        raise HTTPException(
            status_code=422,
            detail=f"Поле «{label}» должно быть от {minimum} до {maximum}",
        )
    return number


def _parse_decimal(value: Any, label: str, minimum: float = 0) -> Decimal:
    try:
        number = Decimal(str(value).replace(",", "."))
    except (InvalidOperation, ValueError):
        raise HTTPException(status_code=422, detail=f"Поле «{label}» должно быть числом") from None
    if not number.is_finite() or number < Decimal(str(minimum)):
        raise HTTPException(status_code=422, detail=f"Поле «{label}» должно быть не меньше {minimum}")
    return number


def _period(payload: dict[str, Any]) -> tuple[datetime, datetime]:
    start = _parse_date(payload.get("date_from"), "Дата с")
    end = _parse_date(payload.get("date_to"), "Дата по")
    if start > end:
        raise HTTPException(status_code=422, detail="Дата начала не может быть позже даты окончания")
    return (
        datetime.combine(start, time.min),
        datetime.combine(end + timedelta(days=1), time.min),
    )


def _run(connection: ConnectionDep, sql: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    try:
        rows = connection.execute(text(sql), params).mappings().all()
    except SQLAlchemyError as exc:
        raise translate_db_error(exc) from exc
    return serialize_rows(rows)


def _report_shop_revenue(connection: ConnectionDep, payload: dict[str, Any]) -> list[dict[str, Any]]:
    date_from, date_to = _period(payload)
    return _run(
        connection,
        "SELECT * FROM calculate_shop_revenue(:date_from, :date_to)",
        {"date_from": date_from, "date_to": date_to},
    )


def _report_stock_reorder(connection: ConnectionDep, payload: dict[str, Any]) -> list[dict[str, Any]]:
    lookback = _parse_int(payload.get("lookback_days"), "Период анализа, дней", 1, 365)
    reorder = _parse_int(payload.get("reorder_days"), "Порог пополнения, дней", 1, 365)
    return _run(
        connection,
        "SELECT * FROM get_stock_reorder_report(:lookback, :reorder)",
        {"lookback": lookback, "reorder": reorder},
    )


def _report_cheque_detailed(connection: ConnectionDep, payload: dict[str, Any]) -> list[dict[str, Any]]:
    client_raw = payload.get("client_id")
    client_id = _parse_int(client_raw, "Клиент", 1) if client_raw not in (None, "") else None

    items = payload.get("items")
    if not isinstance(items, list) or not items:
        raise HTTPException(status_code=422, detail="Добавьте хотя бы один товар в корзину")
    if len(items) > 50:
        raise HTTPException(status_code=422, detail="В одном расчёте может быть не больше 50 позиций")

    placeholders: list[str] = []
    params: dict[str, Any] = {"client_id": client_id}
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise HTTPException(status_code=422, detail="Некорректная позиция корзины")
        product_id = _parse_int(item.get("product_id"), "Товар", 1)
        quantity = _parse_int(item.get("quantity"), "Количество", 1, 100000)
        params[f"product_{index}"] = product_id
        params[f"quantity_{index}"] = quantity
        placeholders.append(f"ROW(:product_{index}, :quantity_{index})")

    sql = (
        "SELECT (calculate_cheque_detailed("
        ":client_id, "
        f"ARRAY[{', '.join(placeholders)}]::sale_item[]"
        ")).*"
    )
    return _run(connection, sql, params)


def _report_clients_summary(connection: ConnectionDep, payload: dict[str, Any]) -> list[dict[str, Any]]:
    date_from, date_to = _period(payload)
    regular = _parse_int(payload.get("regular_min_cheques"), "Чеков для обычного клиента", 1, 1000)
    vip = _parse_decimal(payload.get("vip_min_total"), "Сумма для ценного клиента", 0)
    return _run(
        connection,
        "SELECT * FROM get_clients_summary(:date_from, :date_to, :regular, :vip)",
        {"date_from": date_from, "date_to": date_to, "regular": regular, "vip": vip},
    )


def _report_employee_sales(connection: ConnectionDep, payload: dict[str, Any]) -> list[dict[str, Any]]:
    date_from, date_to = _period(payload)
    return _run(
        connection,
        "SELECT * FROM get_employee_sales_report(:date_from, :date_to)",
        {"date_from": date_from, "date_to": date_to},
    )


HANDLERS: dict[str, Callable[[ConnectionDep, dict[str, Any]], list[dict[str, Any]]]] = {
    "shop_revenue": _report_shop_revenue,
    "stock_reorder": _report_stock_reorder,
    "cheque_detailed": _report_cheque_detailed,
    "clients_summary": _report_clients_summary,
    "employee_sales": _report_employee_sales,
}


@router.get("")
def reports_meta(user: CurrentUser) -> list[dict[str, Any]]:
    return _reports_meta()


@router.post("/{name}")
def run_report(
    name: str,
    payload: dict[str, Any],
    connection: ConnectionDep,
    user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=5000)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    handler = HANDLERS.get(name)
    if handler is None:
        raise HTTPException(status_code=404, detail="Отчёт не найден")

    meta = next(item for item in _reports_meta() if item["name"] == name)
    rows = handler(connection, payload)
    return {
        "report": meta,
        "rows": rows[offset : offset + limit],
        "total_rows": len(rows),
        "limit": limit,
        "offset": offset,
    }
