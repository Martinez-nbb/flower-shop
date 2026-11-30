from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.db import transaction
from app.deps import AdminUser, ConnectionDep, CurrentUser
from app.errors import translate_db_error
from app.security import (
    CSRF_COOKIE,
    SESSION_COOKIE,
    create_session_token,
    generate_csrf_token,
    hash_password,
    login_limiter,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Вход"])


class LoginRequest(BaseModel):
    email: str = ""
    password: str = ""


class PasswordChangeRequest(BaseModel):
    current_password: str = ""
    new_password: str = ""


class UserCreateRequest(BaseModel):
    email: str = ""
    full_name: str = ""
    password: str = ""
    role: str = "user"


def _public_user(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "user_id": row["user_id"],
        "email": row["email"],
        "full_name": row["full_name"],
        "role": row["role"],
        "employee_id": row["employee_id"],
    }


def _set_auth_cookies(response: Response, user_id: int) -> str:
    token = create_session_token(user_id)
    csrf = generate_csrf_token()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=settings.session_max_age,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )
    response.set_cookie(
        CSRF_COOKIE,
        csrf,
        max_age=settings.session_max_age,
        httponly=False,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )
    return csrf


@router.post("/login")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    connection: ConnectionDep,
) -> dict[str, Any]:
    email = payload.email.strip().lower()
    password = payload.password
    client_ip = request.client.host if request.client else "неизвестно"

    if not email or "@" not in email or not password:
        raise HTTPException(status_code=422, detail="Укажите почту и пароль")

    if login_limiter.is_blocked(client_ip, email):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Слишком много попыток входа. Попробуйте через 15 минут.",
        )

    row = connection.execute(
        text(
            """
            SELECT user_id, email, full_name, role, employee_id, password_hash
            FROM app_users
            WHERE lower(email) = :email
            """
        ),
        {"email": email},
    ).mappings().first()

    if row is None or not verify_password(password, row["password_hash"]):
        login_limiter.register_failure(client_ip, email)
        raise HTTPException(status_code=401, detail="Неверная почта или пароль")

    login_limiter.reset(client_ip, email)
    csrf = _set_auth_cookies(response, row["user_id"])
    return {"user": _public_user(dict(row)), "csrf": csrf}


@router.post("/logout")
def logout(response: Response) -> dict[str, str]:
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return {"message": "Вы вышли из системы"}


@router.get("/me")
def me(request: Request, response: Response, user: CurrentUser) -> dict[str, Any]:
    csrf = request.cookies.get(CSRF_COOKIE)
    if not csrf:
        csrf = generate_csrf_token()
        response.set_cookie(
            CSRF_COOKIE,
            csrf,
            max_age=settings.session_max_age,
            httponly=False,
            samesite="lax",
            secure=settings.cookie_secure,
            path="/",
        )
    return {"user": _public_user(user), "csrf": csrf}


@router.post("/password")
def change_password(
    payload: PasswordChangeRequest,
    user: CurrentUser,
    connection: ConnectionDep,
) -> dict[str, str]:
    if len(payload.new_password) < 8:
        raise HTTPException(status_code=422, detail="Новый пароль должен содержать не меньше 8 символов")

    row = connection.execute(
        text("SELECT password_hash FROM app_users WHERE user_id = :user_id"),
        {"user_id": user["user_id"]},
    ).mappings().first()

    if row is None or not verify_password(payload.current_password, row["password_hash"]):
        raise HTTPException(status_code=400, detail="Текущий пароль указан неверно")

    try:
        with transaction(connection):
            connection.execute(
                text("UPDATE app_users SET password_hash = :hash WHERE user_id = :user_id"),
                {"hash": hash_password(payload.new_password), "user_id": user["user_id"]},
            )
    except SQLAlchemyError as exc:
        raise translate_db_error(exc) from exc

    return {"message": "Пароль изменён"}


@router.post("/users")
def create_user(
    payload: UserCreateRequest,
    connection: ConnectionDep,
    admin: AdminUser,
) -> dict[str, Any]:
    email = payload.email.strip().lower()
    full_name = payload.full_name.strip()
    role = payload.role

    if "@" not in email or len(email) > 120:
        raise HTTPException(status_code=422, detail="Укажите корректную почту")
    if len(full_name) < 2 or len(full_name) > 100:
        raise HTTPException(status_code=422, detail="Укажите имя пользователя")
    if len(payload.password) < 8:
        raise HTTPException(status_code=422, detail="Пароль должен содержать не меньше 8 символов")
    if role not in ("admin", "user"):
        raise HTTPException(status_code=422, detail="Выберите роль пользователя")

    exists = connection.execute(
        text("SELECT 1 FROM app_users WHERE lower(email) = :email"), {"email": email}
    ).first()
    if exists:
        raise HTTPException(status_code=409, detail="Пользователь с такой почтой уже существует")

    try:
        with transaction(connection):
            row = connection.execute(
                text(
                    """
                    INSERT INTO app_users (email, full_name, password_hash, role)
                    VALUES (:email, :full_name, :password_hash, :role)
                    RETURNING user_id, email, full_name, role, employee_id
                    """
                ),
                {
                    "email": email,
                    "full_name": full_name,
                    "password_hash": hash_password(payload.password),
                    "role": role,
                },
            ).mappings().first()
    except SQLAlchemyError as exc:
        raise translate_db_error(exc) from exc

    return {"user": _public_user(dict(row)), "message": "Пользователь создан"}
