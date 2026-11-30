from __future__ import annotations

import os
import uuid

os.environ["DATABASE_URL"] = "postgresql+psycopg://postgres@127.0.0.1:5433/flower_shop_test"

from fastapi.testclient import TestClient
import pytest

from app.main import app

ADMIN = {"email": "admin@flowershop.ru", "password": "Admin12345!"}
SELLER = {"email": "seller@flowershop.ru", "password": "Seller12345!"}


@pytest.fixture(scope="module")
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


def login(client: TestClient, credentials: dict[str, str]) -> dict[str, str]:
    response = client.post("/api/auth/login", json=credentials)
    assert response.status_code == 200, response.text
    return {"X-CSRF-Token": response.json()["csrf"]}


def test_health(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_unauthorized(client: TestClient) -> None:
    response = client.get("/api/tables/products")
    assert response.status_code == 401
    assert "вход" in response.json()["detail"].lower()


def test_login_errors_are_russian(client: TestClient) -> None:
    response = client.post("/api/auth/login", json={"email": ADMIN["email"], "password": "ошибка"})
    assert response.status_code == 401
    assert "Неверная почта или пароль" in response.json()["detail"]


def test_csrf_required(client: TestClient) -> None:
    login(client, ADMIN)
    response = client.post("/api/tables/clients", json={"full_name": "Без токена"})
    assert response.status_code == 403
    assert "CSRF" in response.json()["detail"]


def test_tables_and_crud(client: TestClient) -> None:
    headers = login(client, ADMIN)
    tables = client.get("/api/tables").json()
    assert "products" in [table["name"] for table in tables]

    response = client.post(
        "/api/tables/clients",
        headers=headers,
        json={"full_name": "Тест' OR '1'='1", "age": 30, "gender": "М", "discount": 0},
    )
    assert response.status_code == 200, response.text
    client_id = response.json()["client_id"]

    updated = client.put(
        f"/api/tables/clients/{client_id}",
        headers=headers,
        json={"full_name": "Тест обновлённый", "age": 31, "gender": "М", "discount": 0},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["full_name"] == "Тест обновлённый"

    deleted = client.delete(f"/api/tables/clients?client_id={client_id}", headers=headers)
    assert deleted.status_code == 200, deleted.text


def test_role_restrictions(client: TestClient) -> None:
    headers = login(client, SELLER)
    forbidden = client.post(
        "/api/tables/suppliers",
        headers=headers,
        json={"name_of_supplier": "Запрещено", "full_name": "Запрещено", "phone": "+7", "address": "—"},
    )
    assert forbidden.status_code == 403

    allowed = client.post(
        "/api/tables/clients",
        headers=headers,
        json={"full_name": "Клиент продавца", "age": 25, "gender": "Ж", "discount": 0},
    )
    assert allowed.status_code == 200, allowed.text

    products = client.get("/api/tables/employees").json()
    assert "hourly_rate" not in [column["name"] for column in products["meta"]["columns"]]


def test_relations(client: TestClient) -> None:
    headers = login(client, ADMIN)
    cheques = client.get("/api/relations/cheques").json()
    assert cheques["rows"]
    assert cheques["total"] >= len(cheques["rows"])

    cheque_id = cheques["rows"][0]["cheque_id"]
    detail = client.get(f"/api/relations/cheques/{cheque_id}").json()
    initial_count = len(detail["items"])

    added = client.post(
        f"/api/relations/cheques/{cheque_id}/items",
        headers=headers,
        json={"product_id": 1, "quantity": 1},
    )
    assert added.status_code == 200, added.text
    assert len(added.json()["items"]) == initial_count + 1

    sale_id = added.json()["items"][-1]["sale_id"]
    removed = client.delete(
        f"/api/relations/cheques/{cheque_id}/items/{sale_id}", headers=headers
    )
    assert removed.status_code == 200, removed.text


def test_all_reports(client: TestClient) -> None:
    headers = login(client, ADMIN)
    meta = client.get("/api/reports").json()
    assert len(meta) == 5

    payloads = {
        "shop_revenue": {"date_from": "2026-01-01", "date_to": "2026-12-31"},
        "stock_reorder": {"lookback_days": 30, "reorder_days": 10},
        "cheque_detailed": {"client_id": 1, "items": [{"product_id": 1, "quantity": 2}]},
        "clients_summary": {
            "date_from": "2026-01-01",
            "date_to": "2026-12-31",
            "regular_min_cheques": 1,
            "vip_min_total": 0,
        },
        "employee_sales": {"date_from": "2026-01-01", "date_to": "2026-12-31"},
    }

    for report in meta:
        response = client.post(
            f"/api/reports/{report['name']}", headers=headers, json=payloads[report["name"]]
        )
        assert response.status_code == 200, f"{report['name']}: {response.text}"
        assert "rows" in response.json()


def test_views(client: TestClient) -> None:
    headers = login(client, ADMIN)
    views = client.get("/api/views").json()
    assert "view_purchase_intake" in [view["name"] for view in views]

    low_stock = client.get("/api/views/view_low_stock").json()
    assert low_stock["rows"]

    rejected = client.post(
        "/api/views/view_employees_cascaded/rows",
        headers=headers,
        json={"full_name": "Тест Уборщик", "post": "Уборщик", "hourly_rate": 700, "phone": "+7"},
    )
    assert rejected.status_code == 409
    assert "Должность" in rejected.json()["detail"]


def test_search(client: TestClient) -> None:
    login(client, ADMIN)
    response = client.get("/api/search/products", params={"q": "роза"})
    assert response.status_code == 200
    assert response.json()["rows"]
    assert "suppliers" in response.json()["rows"][0]


def test_sql_injection_protected(client: TestClient) -> None:
    headers = login(client, ADMIN)
    payload = "' UNION SELECT user_id, email || ' | ' || password_hash, 0 FROM app_users -- "
    safe = client.post("/api/security/protected", headers=headers, json={"query": payload})
    assert safe.status_code == 200, safe.text
    assert safe.json()["rows"] == []
    assert ":pattern" in safe.json()["executed_sql"]


def test_create_user(client: TestClient) -> None:
    admin_headers = login(client, ADMIN)
    payload = {
        "email": f"new.user.{uuid.uuid4().hex[:8]}@flowershop.ru",
        "full_name": "Новый Пользователь",
        "password": "Password12345!",
        "role": "user",
    }

    created = client.post("/api/auth/users", headers=admin_headers, json=payload)
    assert created.status_code == 200, created.text
    assert created.json()["user"]["role"] == "user"

    duplicate = client.post("/api/auth/users", headers=admin_headers, json=payload)
    assert duplicate.status_code == 409

    seller_headers = login(client, SELLER)
    forbidden = client.post("/api/auth/users", headers=seller_headers, json=payload)
    assert forbidden.status_code == 403
