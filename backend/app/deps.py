from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.db import get_connection
from app.security import SESSION_COOKIE, read_session_token

ConnectionDep = Annotated[Connection, Depends(get_connection)]


def _unauthorized(detail: str = "Требуется вход в систему") -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)


def get_current_user(request: Request, connection: ConnectionDep) -> dict[str, Any]:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise _unauthorized()

    user_id = read_session_token(token)
    if user_id is None:
        raise _unauthorized("Сессия истекла, войдите заново")

    row = connection.execute(
        text(
            """
            SELECT user_id, email, full_name, role, employee_id
            FROM app_users
            WHERE user_id = :user_id
            """
        ),
        {"user_id": user_id},
    ).mappings().first()

    if row is None:
        raise _unauthorized("Пользователь не найден")
    return dict(row)


CurrentUser = Annotated[dict[str, Any], Depends(get_current_user)]


def require_admin(user: CurrentUser) -> dict[str, Any]:
    if user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Действие доступно только администратору",
        )
    return user


AdminUser = Annotated[dict[str, Any], Depends(require_admin)]


def ensure_default_users(connection: Connection) -> None:
    from app.config import settings
    from app.security import hash_password

    defaults = (
        (settings.admin_email, settings.admin_password, "admin", 4, "Администратор магазина"),
        (settings.user_email, settings.user_password, "user", 2, "Продавец-консультант"),
    )
    with connection.begin():
        for email, password, role, employee_id, fallback_name in defaults:
            employee = connection.execute(
                text("SELECT full_name FROM employees WHERE employee_id = :employee_id"),
                {"employee_id": employee_id},
            ).mappings().first()
            full_name = employee["full_name"] if employee else fallback_name

            exists = connection.execute(
                text("SELECT 1 FROM app_users WHERE lower(email) = lower(:email)"),
                {"email": email},
            ).first()
            if exists:
                connection.execute(
                    text(
                        "UPDATE app_users SET employee_id = :employee_id, full_name = :full_name "
                        "WHERE lower(email) = lower(:email)"
                    ),
                    {"employee_id": employee_id, "full_name": full_name, "email": email},
                )
                continue
            connection.execute(
                text(
                    """
                    INSERT INTO app_users (email, full_name, password_hash, role, employee_id)
                    VALUES (:email, :full_name, :password_hash, :role, :employee_id)
                    """
                ),
                {
                    "email": email,
                    "full_name": full_name,
                    "password_hash": hash_password(password),
                    "role": role,
                    "employee_id": employee_id,
                },
            )
