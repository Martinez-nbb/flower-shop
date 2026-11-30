from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Mapping

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.registry import TABLES, Column
from app.validators import like_pattern


def serialize_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def serialize_row(row: Mapping[str, Any]) -> dict[str, Any]:
    return {key: serialize_value(value) for key, value in row.items()}


def serialize_rows(rows: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    return [serialize_row(row) for row in rows]


def attach_labels(
    connection: Connection,
    rows: list[dict[str, Any]],
    columns: tuple[Column, ...],
) -> None:
    for column in columns:
        if column.kind != "ref" or not column.ref_table:
            continue
        ref_table = TABLES.get(column.ref_table)
        if ref_table is None:
            continue

        ids = {row.get(column.name) for row in rows if row.get(column.name) is not None}
        if not ids:
            continue

        options = connection.execute(
            text(f"SELECT * FROM ({ref_table.options_sql}) AS opts WHERE opts.id = ANY(:ids)"),
            {"ids": list(ids)},
        ).mappings().all()
        labels = {item["id"]: item["label"] for item in options}

        for row in rows:
            value = row.get(column.name)
            row[f"{column.name}__label"] = labels.get(value, str(value) if value is not None else "—")


def fetch_options(connection: Connection, table_name: str, query: str | None = None) -> list[dict[str, Any]]:
    table = TABLES[table_name]
    raw_query = query.strip() if query else ""
    pattern = like_pattern(raw_query) if raw_query else None
    params: dict[str, Any] = {"pattern": pattern, "limit": 300 if pattern else 500}

    where = ""
    if pattern:
        conditions = ["ru_lower(opts.label) LIKE ru_lower(:pattern) ESCAPE '\\'"]
        if raw_query.isdigit():
            conditions.append("opts.id = :option_id")
            params["option_id"] = int(raw_query)
        where = "WHERE " + " OR ".join(conditions)

    rows = connection.execute(
        text(
            f"""
            SELECT opts.id, opts.label
            FROM ({table.options_sql}) AS opts
            {where}
            ORDER BY opts.id
            LIMIT :limit
            """
        ),
        params,
    ).mappings().all()
    return [{"id": row["id"], "label": row["label"]} for row in rows]
