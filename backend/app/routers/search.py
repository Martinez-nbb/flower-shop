from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.deps import ConnectionDep, CurrentUser
from app.errors import translate_db_error
from app.serializers import serialize_rows
from app.validators import like_pattern

router = APIRouter(prefix="/api/search", tags=["Поиск"])

SCOPES: dict[str, dict[str, Any]] = {
    "products": {
        "label": "Товары",
        "description": "Поиск по названию товара, поставщику и цвету. В результатах — остаток, поставщики, цвета и акции.",
        "placeholder": "Например: роза, Пион, красный",
        "columns": [
            {"name": "product_id", "label": "Номер"},
            {"name": "name_of_product", "label": "Товар"},
            {"name": "price", "label": "Цена, ₽"},
            {"name": "quantity", "label": "Остаток"},
            {"name": "suppliers", "label": "Поставщики"},
            {"name": "colors", "label": "Цвета"},
            {"name": "promotions", "label": "Акции"},
        ],
    },
    "clients": {
        "label": "Клиенты",
        "description": "Поиск по имени клиента. В результатах — скидка, число чеков, сумма покупок и дата последнего визита.",
        "placeholder": "Например: Иванова, Соколова",
        "columns": [
            {"name": "client_id", "label": "Номер"},
            {"name": "full_name", "label": "Клиент"},
            {"name": "discount", "label": "Скидка, %"},
            {"name": "cheques_count", "label": "Чеков"},
            {"name": "total_spent", "label": "Потрачено, ₽"},
            {"name": "last_visit", "label": "Последний визит"},
        ],
    },
    "bouquets": {
        "label": "Букеты",
        "description": "Поиск по названию букета, входящим цветам и цвету. В результатах — состав и цена.",
        "placeholder": "Например: Нежность, тюльпан, белый",
        "columns": [
            {"name": "bouquet_id", "label": "Номер"},
            {"name": "bouquet_name", "label": "Букет"},
            {"name": "price", "label": "Цена, ₽"},
            {"name": "quantity", "label": "Остаток"},
            {"name": "composition", "label": "Состав"},
            {"name": "flowers_total", "label": "Всего цветов"},
        ],
    },
}

SQL: dict[str, str] = {
    "products": """
        WITH matched AS (
            SELECT product_id FROM (
                SELECT product_id
                FROM products
                WHERE ru_lower(name_of_product) LIKE ru_lower(:pattern) ESCAPE '\\'
                LIMIT 100
            ) AS by_name
            UNION
            SELECT product_id FROM (
                SELECT f.product_id
                FROM flowers f
                WHERE ru_lower(f.color) LIKE ru_lower(:pattern) ESCAPE '\\'
                LIMIT 100
            ) AS by_color
            UNION
            SELECT product_id FROM (
                SELECT pu.product_id
                FROM purchases pu
                JOIN suppliers s ON s.supplier_id = pu.supplier_id
                WHERE ru_lower(s.name_of_supplier) LIKE ru_lower(:pattern) ESCAPE '\\'
                LIMIT 100
            ) AS by_supplier
        )
        SELECT p.product_id,
               p.name_of_product,
               p.price,
               p.quantity,
               COALESCE(STRING_AGG(DISTINCT s.name_of_supplier, ', '), '—') AS suppliers,
               COALESCE(STRING_AGG(DISTINCT f.color, ', '), '—') AS colors,
               COALESCE(STRING_AGG(DISTINCT pr.discount::text || '%', ', '), '—') AS promotions
        FROM matched m
        JOIN products p ON p.product_id = m.product_id
        LEFT JOIN purchases pu ON pu.product_id = p.product_id
        LEFT JOIN suppliers s ON s.supplier_id = pu.supplier_id
        LEFT JOIN flowers f ON f.product_id = p.product_id
        LEFT JOIN product_on_sale pos ON pos.product_id = p.product_id
        LEFT JOIN promotions pr ON pr.promotion_id = pos.promotion_id
        GROUP BY p.product_id, p.name_of_product, p.price, p.quantity
        ORDER BY p.name_of_product
    """,
    "clients": """
        SELECT c.client_id,
               c.full_name,
               c.discount,
               COUNT(ch.cheque_id) AS cheques_count,
               COALESCE(SUM(ch.total_amount), 0) AS total_spent,
               MAX(ch.date_of_sale) AS last_visit
        FROM clients c
        LEFT JOIN cheques ch ON ch.client_id = c.client_id AND ch.is_cancelled = FALSE
        WHERE ru_lower(c.full_name) LIKE ru_lower(:pattern) ESCAPE '\\'
        GROUP BY c.client_id, c.full_name, c.discount
        ORDER BY c.full_name
    """,
    "bouquets": """
        SELECT b.product_id AS bouquet_id,
               p.name_of_product AS bouquet_name,
               p.price,
               p.quantity,
               COALESCE(
                   STRING_AGG(DISTINCT pf.name_of_product || ' (' || f.color || ')', ', '),
                   '—'
               ) AS composition,
               COALESCE(SUM(c.quantity_of_flowers_in_bouquet), 0) AS flowers_total
        FROM bouquets b
        JOIN products p ON p.product_id = b.product_id
        LEFT JOIN composition_of_bouquets c ON c.bouquet_id = b.product_id
        LEFT JOIN flowers f ON f.product_id = c.flower_id
        LEFT JOIN products pf ON pf.product_id = c.flower_id
        WHERE ru_lower(p.name_of_product) LIKE ru_lower(:pattern) ESCAPE '\\'
           OR ru_lower(pf.name_of_product) LIKE ru_lower(:pattern) ESCAPE '\\'
           OR ru_lower(f.color) LIKE ru_lower(:pattern) ESCAPE '\\'
        GROUP BY b.product_id, p.name_of_product, p.price, p.quantity
        ORDER BY p.name_of_product
    """,
}


@router.get("")
def search_meta(user: CurrentUser) -> list[dict[str, Any]]:
    return [{"name": name, **meta} for name, meta in SCOPES.items()]


@router.get("/{scope}")
def search(
    scope: str,
    connection: ConnectionDep,
    user: CurrentUser,
    q: Annotated[str, Query(max_length=100)] = "",
    limit: Annotated[int, Query(ge=1, le=500)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    if scope not in SCOPES:
        raise HTTPException(status_code=404, detail="Раздел поиска не найден")

    query = (q or "").strip()
    if len(query) < 2:
        return {"scope": scope, "rows": [], "total": 0, "columns": SCOPES[scope]["columns"]}

    params = {"pattern": like_pattern(query[:100]), "limit": limit, "offset": offset}
    try:
        rows = connection.execute(
            text(f"{SQL[scope]} LIMIT :limit OFFSET :offset"), params
        ).mappings().all()
        total = connection.execute(
            text(f"SELECT COUNT(*) FROM ({SQL[scope]}) AS found"), {"pattern": params["pattern"]}
        ).scalar_one()
    except SQLAlchemyError as exc:
        raise translate_db_error(exc) from exc

    return {
        "scope": scope,
        "rows": serialize_rows(rows),
        "total": total,
        "columns": SCOPES[scope]["columns"],
    }
