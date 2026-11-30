from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db import transaction
from app.deps import ConnectionDep, CurrentUser
from app.errors import translate_db_error
from app.registry import TABLES
from app.serializers import serialize_row, serialize_rows
from app.validators import like_pattern

router = APIRouter(prefix="/api/relations", tags=["Связи"])


def _as_int(payload: dict[str, Any], key: str, label: str, minimum: int = 1) -> int:
    value = payload.get(key)
    if value in (None, ""):
        raise HTTPException(status_code=422, detail=f"Заполните поле «{label}»")
    try:
        number = int(str(value))
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail=f"Поле «{label}» должно быть целым числом") from None
    if number < minimum:
        raise HTTPException(status_code=422, detail=f"Поле «{label}» должно быть не меньше {minimum}")
    return number


def _fetch_page(
    connection: ConnectionDep,
    select_sql: str,
    where: str,
    group_by: str,
    params: dict[str, Any],
    order_by: str,
    limit: int,
    offset: int,
) -> tuple[list[Any], int]:
    body = f"{select_sql} {where} {group_by}"
    page_params = {**params, "limit": limit, "offset": offset}
    rows = connection.execute(
        text(f"{body} ORDER BY {order_by} LIMIT :limit OFFSET :offset"), page_params
    ).mappings().all()
    total = connection.execute(
        text(f"SELECT COUNT(*) FROM ({body}) AS page_rows"), params
    ).scalar_one()
    return rows, total


def _require_write(table_name: str, role: str) -> None:
    table = TABLES[table_name]
    if not table.can_write(role):
        raise HTTPException(status_code=403, detail="Недостаточно прав для изменения этой таблицы")





@router.get("/bouquets")
def bouquets(
    connection: ConnectionDep,
    user: CurrentUser,
    q: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    params: dict[str, Any] = {}
    where = ""
    if q and q.strip():
        where = "WHERE ru_lower(p.name_of_product) LIKE ru_lower(:pattern) ESCAPE '\\'"
        params["pattern"] = like_pattern(q.strip())

    select_sql = """
        SELECT b.product_id,
               p.name_of_product,
               p.price,
               p.quantity,
               COUNT(c.flower_id) AS flowers_count
        FROM bouquets b
        JOIN products p ON p.product_id = b.product_id
        LEFT JOIN composition_of_bouquets c ON c.bouquet_id = b.product_id
    """
    group_by = "GROUP BY b.product_id, p.name_of_product, p.price, p.quantity"
    rows, total = _fetch_page(
        connection, select_sql, where, group_by, params, "b.product_id", limit, offset
    )
    return {"rows": serialize_rows(rows), "total": total}


@router.get("/bouquets/{bouquet_id}")
def bouquet_detail(bouquet_id: int, connection: ConnectionDep, user: CurrentUser) -> dict[str, Any]:
    bouquet = connection.execute(
        text(
            """
            SELECT b.product_id, p.name_of_product, p.price, p.quantity
            FROM bouquets b
            JOIN products p ON p.product_id = b.product_id
            WHERE b.product_id = :bouquet_id
            """
        ),
        {"bouquet_id": bouquet_id},
    ).mappings().first()

    if bouquet is None:
        raise HTTPException(status_code=404, detail="Букет не найден")

    items = connection.execute(
        text(
            """
            SELECT c.flower_id,
                   p.name_of_product AS flower_name,
                   f.color,
                   c.quantity_of_flowers_in_bouquet AS quantity,
                   p.price,
                   ROUND(p.price * c.quantity_of_flowers_in_bouquet, 2) AS line_total
            FROM composition_of_bouquets c
            JOIN flowers f ON f.product_id = c.flower_id
            JOIN products p ON p.product_id = c.flower_id
            WHERE c.bouquet_id = :bouquet_id
            ORDER BY p.name_of_product
            """
        ),
        {"bouquet_id": bouquet_id},
    ).mappings().all()

    return {"bouquet": serialize_row(bouquet), "items": serialize_rows(items)}


@router.post("/bouquets/{bouquet_id}/items")
def add_bouquet_item(
    bouquet_id: int,
    payload: dict[str, Any],
    connection: ConnectionDep,
    user: CurrentUser,
) -> dict[str, Any]:
    _require_write("composition_of_bouquets", user["role"])
    flower_id = _as_int(payload, "flower_id", "Цветок")
    quantity = _as_int(payload, "quantity", "Количество")

    try:
        with transaction(connection):
            exists = connection.execute(
                text("SELECT 1 FROM bouquets WHERE product_id = :id"), {"id": bouquet_id}
            ).first()
            if exists is None:
                raise HTTPException(status_code=404, detail="Букет не найден")

            connection.execute(
                text(
                    """
                    INSERT INTO composition_of_bouquets
                        (bouquet_id, flower_id, quantity_of_flowers_in_bouquet)
                    VALUES (:bouquet_id, :flower_id, :quantity)
                    ON CONFLICT (bouquet_id, flower_id)
                    DO UPDATE SET quantity_of_flowers_in_bouquet =
                        composition_of_bouquets.quantity_of_flowers_in_bouquet + EXCLUDED.quantity_of_flowers_in_bouquet
                    """
                ),
                {"bouquet_id": bouquet_id, "flower_id": flower_id, "quantity": quantity},
            )
    except SQLAlchemyError as exc:
        raise translate_db_error(exc) from exc

    return bouquet_detail(bouquet_id, connection, user)


@router.delete("/bouquets/{bouquet_id}/items/{flower_id}")
def delete_bouquet_item(
    bouquet_id: int,
    flower_id: int,
    connection: ConnectionDep,
    user: CurrentUser,
) -> dict[str, Any]:
    _require_write("composition_of_bouquets", user["role"])

    try:
        with transaction(connection):
            result = connection.execute(
                text(
                    "DELETE FROM composition_of_bouquets "
                    "WHERE bouquet_id = :bouquet_id AND flower_id = :flower_id"
                ),
                {"bouquet_id": bouquet_id, "flower_id": flower_id},
            )
    except SQLAlchemyError as exc:
        raise translate_db_error(exc) from exc

    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Цветок не найден в составе букета")
    return bouquet_detail(bouquet_id, connection, user)





@router.get("/cheques")
def cheques(
    connection: ConnectionDep,
    user: CurrentUser,
    q: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    params: dict[str, Any] = {}
    where = ""
    if q and q.strip():
        conditions = [
            "ru_lower(e.full_name) LIKE ru_lower(:pattern) ESCAPE '\\'",
            "ru_lower(COALESCE(cl.full_name, '')) LIKE ru_lower(:pattern) ESCAPE '\\'",
        ]
        params["pattern"] = like_pattern(q.strip())

        digits = "".join(char for char in q.strip() if char.isdigit())
        if digits:
            conditions.append("c.cheque_id = :cheque_id")
            params["cheque_id"] = int(digits)

        where = "WHERE " + " OR ".join(conditions)

    select_sql = """
        SELECT c.cheque_id,
               c.date_of_sale,
               c.cost_before_discount,
               c.discount_amount,
               c.total_amount,
               c.is_cancelled,
               e.full_name AS employee_name,
               COALESCE(cl.full_name, '—') AS client_name,
               COUNT(s.sale_id) AS items_count
        FROM cheques c
        JOIN employees e ON e.employee_id = c.employee_id
        LEFT JOIN clients cl ON cl.client_id = c.client_id
        LEFT JOIN sale s ON s.cheque_id = c.cheque_id
    """
    group_by = (
        "GROUP BY c.cheque_id, c.date_of_sale, c.cost_before_discount, "
        "c.discount_amount, c.total_amount, c.is_cancelled, e.full_name, cl.full_name"
    )
    rows, total = _fetch_page(
        connection, select_sql, where, group_by, params, "c.cheque_id", limit, offset
    )
    return {"rows": serialize_rows(rows), "total": total}


@router.get("/cheques/{cheque_id}")
def cheque_detail(cheque_id: int, connection: ConnectionDep, user: CurrentUser) -> dict[str, Any]:
    cheque = connection.execute(
        text(
            """
            SELECT c.cheque_id, c.date_of_sale, c.cost_before_discount,
                   c.discount_amount, c.total_amount, c.is_cancelled,
                   c.employee_id, e.full_name AS employee_name,
                   c.client_id, COALESCE(cl.full_name, '—') AS client_name
            FROM cheques c
            JOIN employees e ON e.employee_id = c.employee_id
            LEFT JOIN clients cl ON cl.client_id = c.client_id
            WHERE c.cheque_id = :cheque_id
            """
        ),
        {"cheque_id": cheque_id},
    ).mappings().first()

    if cheque is None:
        raise HTTPException(status_code=404, detail="Чек не найден")

    items = connection.execute(
        text(
            """
            SELECT s.sale_id,
                   s.product_id,
                   p.name_of_product,
                   s.quantity,
                   p.price,
                   ROUND(p.price * s.quantity, 2) AS line_total
            FROM sale s
            JOIN products p ON p.product_id = s.product_id
            WHERE s.cheque_id = :cheque_id
            ORDER BY s.sale_id
            """
        ),
        {"cheque_id": cheque_id},
    ).mappings().all()

    return {"cheque": serialize_row(cheque), "items": serialize_rows(items)}


@router.post("/cheques/{cheque_id}/items")
def add_cheque_item(
    cheque_id: int,
    payload: dict[str, Any],
    connection: ConnectionDep,
    user: CurrentUser,
) -> dict[str, Any]:
    _require_write("sale", user["role"])
    product_id = _as_int(payload, "product_id", "Товар")
    quantity = _as_int(payload, "quantity", "Количество")

    try:
        with transaction(connection):
            exists = connection.execute(
                text("SELECT 1 FROM cheques WHERE cheque_id = :id"), {"id": cheque_id}
            ).first()
            if exists is None:
                raise HTTPException(status_code=404, detail="Чек не найден")

            connection.execute(
                text(
                    """
                    INSERT INTO sale (product_id, quantity, cheque_id)
                    VALUES (:product_id, :quantity, :cheque_id)
                    """
                ),
                {"product_id": product_id, "quantity": quantity, "cheque_id": cheque_id},
            )
    except SQLAlchemyError as exc:
        raise translate_db_error(exc) from exc

    return cheque_detail(cheque_id, connection, user)


@router.delete("/cheques/{cheque_id}/items/{sale_id}")
def delete_cheque_item(
    cheque_id: int,
    sale_id: int,
    connection: ConnectionDep,
    user: CurrentUser,
) -> dict[str, Any]:
    _require_write("sale", user["role"])

    try:
        with transaction(connection):
            result = connection.execute(
                text("DELETE FROM sale WHERE sale_id = :sale_id AND cheque_id = :cheque_id"),
                {"sale_id": sale_id, "cheque_id": cheque_id},
            )
    except SQLAlchemyError as exc:
        raise translate_db_error(exc) from exc

    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Позиция не найдена в чеке")
    return cheque_detail(cheque_id, connection, user)





@router.get("/suppliers")
def suppliers(
    connection: ConnectionDep,
    user: CurrentUser,
    q: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    params: dict[str, Any] = {}
    where = ""
    if q and q.strip():
        where = "WHERE ru_lower(s.name_of_supplier) LIKE ru_lower(:pattern) ESCAPE '\\'"
        params["pattern"] = like_pattern(q.strip())

    select_sql = """
        SELECT s.supplier_id, s.name_of_supplier, s.full_name, s.phone, s.address,
               COUNT(p.purchase_id) AS purchases_count,
               COALESCE(SUM(p.quantity), 0) AS total_quantity
        FROM suppliers s
        LEFT JOIN purchases p ON p.supplier_id = s.supplier_id
    """
    group_by = "GROUP BY s.supplier_id, s.name_of_supplier, s.full_name, s.phone, s.address"
    rows, total = _fetch_page(
        connection, select_sql, where, group_by, params, "s.name_of_supplier", limit, offset
    )
    return {"rows": serialize_rows(rows), "total": total}


@router.get("/suppliers/{supplier_id}")
def supplier_detail(supplier_id: int, connection: ConnectionDep, user: CurrentUser) -> dict[str, Any]:
    supplier = connection.execute(
        text(
            """
            SELECT supplier_id, name_of_supplier, full_name, phone, address
            FROM suppliers WHERE supplier_id = :supplier_id
            """
        ),
        {"supplier_id": supplier_id},
    ).mappings().first()

    if supplier is None:
        raise HTTPException(status_code=404, detail="Поставщик не найден")

    purchases = connection.execute(
        text(
            """
            SELECT pu.purchase_id,
                   pu.date_of_purchase,
                   pu.quantity,
                   p.product_id,
                   p.name_of_product,
                   p.price,
                   ROUND(p.price * pu.quantity, 2) AS total
            FROM purchases pu
            JOIN products p ON p.product_id = pu.product_id
            WHERE pu.supplier_id = :supplier_id
            ORDER BY pu.date_of_purchase DESC, pu.purchase_id DESC
            """
        ),
        {"supplier_id": supplier_id},
    ).mappings().all()

    return {"supplier": serialize_row(supplier), "purchases": serialize_rows(purchases)}
