from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db import transaction
from app.deps import ConnectionDep, CurrentUser
from app.errors import translate_db_error
from app.registry import TABLES, Table
from app.serializers import attach_labels, fetch_options, serialize_row, serialize_rows
from app.validators import ValidationError, like_pattern, validate_payload, validate_pk

router = APIRouter(prefix="/api/tables", tags=["Справочники"])


def get_table(name: str) -> Table:
    table = TABLES.get(name)
    if table is None:
        raise HTTPException(status_code=404, detail="Таблица не найдена")
    return table


def _check_write_access(table: Table, role: str) -> None:
    if not table.can_write(role):
        raise HTTPException(status_code=403, detail="Недостаточно прав для изменения этой таблицы")


def _order_clause(table: Table) -> str:
    parts: list[str] = []
    for token in (table.order_by or "").split(","):
        token = token.strip()
        if not token:
            continue
        bits = token.split()
        name = bits[0]
        direction = "DESC" if len(bits) > 1 and bits[1].upper() == "DESC" else "ASC"
        parts.append(f't."{name}" {direction}')
    if not parts:
        parts = [f't."{name}"' for name in table.pk]
    for name in table.pk:
        prefix = f't."{name}"'
        if not any(part.startswith(prefix) for part in parts):
            parts.append(prefix)
    return ", ".join(parts)


@router.get("")
def list_tables(user: CurrentUser) -> list[dict[str, Any]]:
    return [table.to_meta(user["role"]) for table in TABLES.values()]


@router.get("/{name}")
def list_rows(
    name: str,
    connection: ConnectionDep,
    user: CurrentUser,
    q: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    table = get_table(name)
    columns = table.visible_columns(user["role"])
    select_list = ", ".join(f't."{column.name}"' for column in columns)

    where = ""
    params: dict[str, Any] = {"limit": limit, "offset": offset}
    if q and q.strip():
        text_columns = [column for column in columns if column.kind == "text"]
        if text_columns:
            conditions = [
                f"ru_lower(t.\"{column.name}\") LIKE ru_lower(:pattern) ESCAPE '\\'"
                for column in text_columns
            ]
            where = "WHERE " + " OR ".join(conditions)
            params["pattern"] = like_pattern(q.strip())

    sql = f"""
        SELECT {select_list}
        FROM {table.name} AS t
        {where}
        ORDER BY {_order_clause(table)}
        LIMIT :limit OFFSET :offset
    """
    rows = serialize_rows(connection.execute(text(sql), params).mappings().all())
    attach_labels(connection, rows, columns)

    count_params = {"pattern": params["pattern"]} if "pattern" in params else {}
    total = connection.execute(
        text(f"SELECT COUNT(*) FROM {table.name} AS t {where}"), count_params
    ).scalar_one()

    return {"meta": table.to_meta(user["role"]), "rows": rows, "total": total}


@router.get("/{name}/options")
def table_options(
    name: str,
    connection: ConnectionDep,
    user: CurrentUser,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> list[dict[str, Any]]:
    get_table(name)
    return fetch_options(connection, name, q)


@router.post("/{name}")
def create_row(
    name: str,
    payload: dict[str, Any],
    connection: ConnectionDep,
    user: CurrentUser,
) -> dict[str, Any]:
    table = get_table(name)
    _check_write_access(table, user["role"])

    try:
        data = validate_payload(table, payload, user["role"])
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from exc

    if not data:
        raise HTTPException(status_code=422, detail="Нет данных для сохранения")

    columns = ", ".join(f'"{column}"' for column in data)
    placeholders = ", ".join(f":{column}" for column in data)

    try:
        with transaction(connection):
            row = connection.execute(
                text(f"INSERT INTO {table.name} ({columns}) VALUES ({placeholders}) RETURNING *"),
                data,
            ).mappings().first()
    except SQLAlchemyError as exc:
        raise translate_db_error(exc) from exc

    result = serialize_row(row) if row else {}
    attach_labels(connection, [result], table.visible_columns(user["role"]))
    return result


@router.put("/{name}/{pk_value}")
def update_row(
    name: str,
    pk_value: int,
    payload: dict[str, Any],
    connection: ConnectionDep,
    user: CurrentUser,
) -> dict[str, Any]:
    table = get_table(name)
    _check_write_access(table, user["role"])

    if not table.supports_update:
        raise HTTPException(
            status_code=400,
            detail="У этой таблицы составной ключ: измените запись через удаление и повторное добавление",
        )

    pk_name = table.pk[0]
    try:
        validate_pk(table, {pk_name: pk_value})
        data = validate_payload(table, payload, user["role"])
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from exc

    data.pop(pk_name, None)
    if not data:
        raise HTTPException(status_code=422, detail="Нет данных для сохранения")

    assignments = ", ".join(f'"{column}" = :{column}' for column in data)
    data[pk_name] = pk_value

    try:
        with transaction(connection):
            row = connection.execute(
                text(
                    f"UPDATE {table.name} SET {assignments} "
                    f'WHERE "{pk_name}" = :{pk_name} RETURNING *'
                ),
                data,
            ).mappings().first()
    except SQLAlchemyError as exc:
        raise translate_db_error(exc) from exc

    if row is None:
        raise HTTPException(status_code=404, detail="Запись не найдена")

    result = serialize_row(row)
    attach_labels(connection, [result], table.visible_columns(user["role"]))
    return result


@router.delete("/{name}")
def delete_row(
    name: str,
    request: Request,
    connection: ConnectionDep,
    user: CurrentUser,
) -> dict[str, str]:
    table = get_table(name)
    _check_write_access(table, user["role"])

    values = {pk_name: request.query_params.get(pk_name) for pk_name in table.pk}
    try:
        pk_values = validate_pk(table, values)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from exc

    conditions = " AND ".join(f'"{pk_name}" = :{pk_name}' for pk_name in table.pk)

    try:
        with transaction(connection):
            result = connection.execute(
                text(f"DELETE FROM {table.name} WHERE {conditions}"),
                pk_values,
            )
    except SQLAlchemyError as exc:
        raise translate_db_error(exc) from exc

    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Запись не найдена")
    return {"message": "Запись удалена"}
