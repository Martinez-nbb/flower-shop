from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import settings
from app.db import engine
from app.deps import ConnectionDep, CurrentUser, ensure_default_users
from app.routers import auth, relations, reports, search, security_demo, tables, views
from app.security import CSRF_COOKIE, CSRF_HEADER, csrf_tokens_match
from app.serializers import serialize_row

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("flower_shop")

STATE_CHANGING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        with engine.connect() as connection:
            ensure_default_users(connection)

        if settings.generate_bulk:
            from app.bulk_loader import ensure_bulk_data

            ensure_bulk_data()

        logger.info("Подключение к базе данных установлено, учётные записи готовы")
    except Exception as exc:
        logger.error("Не удалось подготовить базу данных: %s", exc)
        logger.error("Проверьте DATABASE_URL и выполните database/01_schema.sql, 02_programmability.sql, 03_seed.sql")
    yield
    engine.dispose()


app = FastAPI(
    title="Цветочный магазин",
    description="Учёт заказов, склада и продаж цветочного магазина",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", CSRF_HEADER],
)


@app.middleware("http")
async def security_middleware(request: Request, call_next):
    if (
        request.method in STATE_CHANGING_METHODS
        and request.url.path.startswith("/api/")
        and request.url.path != "/api/auth/login"
    ):
        if not csrf_tokens_match(request.cookies.get(CSRF_COOKIE), request.headers.get(CSRF_HEADER)):
            return JSONResponse(
                status_code=403,
                content={"detail": "Запрос отклонён: неверный или отсутствующий CSRF-токен"},
            )

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    if request.url.path in {"/api/docs", "/api/openapi.json"}:
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data: https://cdn.jsdelivr.net https://fastapi.tiangolo.com; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "font-src 'self' data: https://cdn.jsdelivr.net; connect-src 'self'"
        )
    else:
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; font-src 'self' data:; connect-src 'self'"
        )
    return response


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    detail = exc.detail
    if not isinstance(detail, str) or not detail:
        detail = {
            400: "Некорректный запрос",
            401: "Требуется вход в систему",
            403: "Недостаточно прав",
            404: "Страница или запись не найдена",
            405: "Действие не поддерживается",
            409: "Конфликт данных",
            422: "Проверьте правильность заполнения полей",
            429: "Слишком много запросов, попробуйте позже",
            500: "Внутренняя ошибка сервера",
        }.get(exc.status_code, "Ошибка запроса")
    return JSONResponse(status_code=exc.status_code, content={"detail": detail})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"detail": "Проверьте правильность заполнения полей"},
    )


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    logger.exception("Необработанная ошибка базы данных")
    return JSONResponse(
        status_code=500,
        content={"detail": "Ошибка базы данных. Попробуйте повторить действие позже."},
    )


@app.get("/api/health", tags=["Служебные"])
def health() -> Any:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"status": "error", "message": "Нет связи с базой данных"},
        )
    return {"status": "ok", "message": "Сервер и база данных работают"}


@app.get("/api/summary", tags=["Служебные"])
def summary(user: CurrentUser, connection: ConnectionDep) -> dict[str, Any]:
    row = connection.execute(
        text(
            """
            SELECT
                (SELECT COUNT(*) FROM products) AS products_count,
                (SELECT COUNT(*) FROM clients) AS clients_count,
                (SELECT COUNT(*) FROM employees) AS employees_count,
                (SELECT COUNT(*) FROM cheques
                  WHERE date_of_sale >= CURRENT_DATE AND is_cancelled = FALSE) AS cheques_today,
                (SELECT COALESCE(SUM(total_amount), 0) FROM cheques
                  WHERE date_of_sale >= CURRENT_DATE AND is_cancelled = FALSE) AS revenue_today,
                (SELECT COUNT(*) FROM products WHERE quantity < 10) AS low_stock_count,
                (SELECT COUNT(*) FROM delivery
                  WHERE status IN ('ожидает', 'в пути')) AS active_deliveries
            """
        )
    ).mappings().first()
    return serialize_row(row) if row else {}


app.include_router(auth.router)
app.include_router(tables.router)
app.include_router(relations.router)
app.include_router(views.router)
app.include_router(reports.router)
app.include_router(search.router)
app.include_router(security_demo.router)


def _mount_frontend(application: FastAPI) -> None:
    dist = settings.frontend_dist
    if not dist.exists():
        logger.info("Собранный фронтенд не найден: %s. Запустите npm run build во frontend.", dist)
        return

    assets = dist / "assets"
    if assets.exists():
        application.mount("/assets", StaticFiles(directory=assets), name="assets")

    index_file = dist / "index.html"
    dist_root = dist.resolve()

    @application.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Страница не найдена")
        candidate = (dist / full_path).resolve()
        if candidate.is_file() and dist_root in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(index_file)


_mount_frontend(app)
