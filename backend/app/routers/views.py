from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db import transaction
from app.deps import ConnectionDep, CurrentUser
from app.errors import translate_db_error
from app.registry import VIEWS, ViewAction, ViewMeta
from app.serializers import serialize_rows
from app.validators import ValidationError, validate_columns

router = APIRouter(prefix="/api/views", tags=["Представления"])


def get_view(name: str) -> ViewMeta:
    view = VIEWS.get(name)
    if view is None:
        raise HTTPException(status_code=404, detail="Представление не найдено")
    return view


def _view_meta(view: ViewMeta) -> dict[str, Any]:
    return {
        "name": view.name,
        "label": view.label,
        "description": view.description,
        "columns": [{"name": name, "label": label} for name, label in view.columns],
        "actions": [
            {
                "kind": action.kind,
                "label": action.label,
                "pk": action.pk,
                "fields": [column.to_meta() for column in action.fields],
            }
            for action in view.actions
        ],
    }


def _find_action(view: ViewMeta, kind: str) -> ViewAction:
    for action in view.actions:
        if action.kind == kind:
            return action
    raise HTTPException(status_code=400, detail="Для этого представления действие недоступно")


@router.get("")
def list_views(user: CurrentUser) -> list[dict[str, Any]]:
    return [
        _view_meta(view)
        for view in VIEWS.values()
        if user["role"] == "admin" or not view.admin_only
    ]


@router.get("/{name}")
def view_rows(
    name: str,
    connection: ConnectionDep,
    user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=500)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    view = get_view(name)
    if view.admin_only and user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Представление доступно только администратору")

    rows = connection.execute(
        text(f'SELECT * FROM "{view.name}" LIMIT :limit OFFSET :offset'),
        {"limit": limit, "offset": offset},
    ).mappings().all()
    total = connection.execute(text(f'SELECT COUNT(*) FROM "{view.name}"')).scalar_one()
    return {"meta": _view_meta(view), "rows": serialize_rows(rows), "total": total}


@router.post("/{name}/rows")
def insert_through_view(
    name: str,
    payload: dict[str, Any],
    connection: ConnectionDep,
    user: CurrentUser,
) -> dict[str, str]:
    view = get_view(name)
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Ввод через представления доступен администратору")

    action = _find_action(view, "insert")
    try:
        data = validate_columns(action.fields, payload)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from exc

    columns = ", ".join(f'"{column}"' for column in data)
    placeholders = ", ".join(f":{column}" for column in data)

    try:
        with transaction(connection):
            connection.execute(
                text(f'INSERT INTO "{view.name}" ({columns}) VALUES ({placeholders})'),
                data,
            )
    except SQLAlchemyError as exc:
        raise translate_db_error(exc) from exc

    return {"message": "Данные добавлены через представление"}


@router.post("/{name}/{row_id}")
def update_through_view(
    name: str,
    row_id: int,
    payload: dict[str, Any],
    connection: ConnectionDep,
    user: CurrentUser,
) -> dict[str, str]:
    view = get_view(name)
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Изменение через представления доступно администратору")

    action = _find_action(view, "update")
    try:
        data = validate_columns(action.fields, payload)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from exc

    pk = action.pk or "id"
    assignments = ", ".join(f'"{column}" = :{column}' for column in data)
    data[pk] = row_id

    try:
        with transaction(connection):
            result = connection.execute(
                text(f'UPDATE "{view.name}" SET {assignments} WHERE "{pk}" = :{pk}'),
                data,
            )
    except SQLAlchemyError as exc:
        raise translate_db_error(exc) from exc

    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Запись не найдена")
    return {"message": "Статус обновлён через представление"}


@router.delete("/{name}/{row_id}")
def delete_through_view(
    name: str,
    row_id: int,
    connection: ConnectionDep,
    user: CurrentUser,
) -> dict[str, str]:
    view = get_view(name)
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Удаление через представления доступно администратору")

    action = _find_action(view, "delete")
    pk = action.pk or "id"

    try:
        with transaction(connection):
            result = connection.execute(
                text(f'DELETE FROM "{view.name}" WHERE "{pk}" = :row_id'),
                {"row_id": row_id},
            )
    except SQLAlchemyError as exc:
        raise translate_db_error(exc) from exc

    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Запись не найдена")
    return {"message": "Клиент удалён через представление"}
