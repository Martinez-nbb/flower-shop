from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any

KIND_TEXT = "text"
KIND_INT = "int"
KIND_DECIMAL = "decimal"
KIND_DATE = "date"
KIND_DATETIME = "datetime"
KIND_SELECT = "select"
KIND_REF = "ref"
KIND_BOOL = "bool"


@dataclass(frozen=True)
class Column:
    name: str
    label: str
    kind: str = KIND_TEXT
    required: bool = False
    readonly: bool = False
    admin_only: bool = False
    min_length: int | None = None
    max_length: int | None = None
    min_value: Decimal | None = None
    max_value: Decimal | None = None
    choices: tuple[str, ...] = ()
    ref_table: str | None = None
    default: Any = None
    server_default: bool = False

    def to_meta(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "label": self.label,
            "kind": self.kind,
            "required": self.required,
            "readonly": self.readonly,
            "min_length": self.min_length,
            "max_length": self.max_length,
            "min_value": None if self.min_value is None else str(self.min_value),
            "max_value": None if self.max_value is None else str(self.max_value),
            "choices": list(self.choices),
            "ref_table": self.ref_table,
            "default": _json_default(self.default),
            "server_default": self.server_default,
        }


@dataclass(frozen=True)
class Table:
    name: str
    label: str
    pk: tuple[str, ...]
    columns: tuple[Column, ...]
    options_sql: str
    description: str = ""
    user_visible: tuple[str, ...] | None = None
    user_can_write: bool = False
    order_by: str | None = None

    def column(self, name: str) -> Column:
        for item in self.columns:
            if item.name == name:
                return item
        raise KeyError(name)

    @property
    def supports_update(self) -> bool:
        return len(self.pk) == 1

    def visible_columns(self, role: str) -> tuple[Column, ...]:
        if role == "admin":
            return self.columns
        if self.user_visible is None:
            return tuple(column for column in self.columns if not column.admin_only)
        allowed = set(self.user_visible)
        return tuple(column for column in self.columns if column.name in allowed)

    def writable_columns(self, role: str) -> tuple[Column, ...]:
        return tuple(column for column in self.visible_columns(role) if not column.readonly)

    def can_write(self, role: str) -> bool:
        return role == "admin" or self.user_can_write

    def to_meta(self, role: str) -> dict[str, Any]:
        return {
            "name": self.name,
            "label": self.label,
            "description": self.description,
            "pk": list(self.pk),
            "columns": [column.to_meta() for column in self.visible_columns(role)],
            "can_write": self.can_write(role),
            "supports_update": self.supports_update,
        }


def _json_default(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


OPTIONS_SQL: dict[str, str] = {
    "products": (
        "SELECT product_id AS id, "
        "name_of_product || ' — ' || price::text || ' ₽' AS label "
        "FROM products ORDER BY name_of_product"
    ),
    "employees": "SELECT employee_id AS id, full_name AS label FROM employees ORDER BY full_name",
    "clients": (
        "SELECT client_id AS id, '№' || client_id || ' · ' || full_name AS label "
        "FROM clients ORDER BY full_name"
    ),
    "suppliers": "SELECT supplier_id AS id, name_of_supplier AS label FROM suppliers ORDER BY name_of_supplier",
    "promotions": (
        "SELECT promotion_id AS id, "
        "'Акция №' || promotion_id || ' · скидка ' || discount::text || '%' AS label "
        "FROM promotions ORDER BY promotion_id DESC"
    ),
    "cheques": (
        "SELECT cheque_id AS id, "
        "'Чек №' || cheque_id || ' от ' || to_char(date_of_sale, 'DD.MM.YYYY HH24:MI') AS label "
        "FROM cheques ORDER BY cheque_id DESC"
    ),
    "flowers": (
        "SELECT f.product_id AS id, p.name_of_product || ' — ' || f.color AS label "
        "FROM flowers f JOIN products p ON p.product_id = f.product_id ORDER BY label"
    ),
    "bouquets": (
        "SELECT b.product_id AS id, p.name_of_product AS label "
        "FROM bouquets b JOIN products p ON p.product_id = b.product_id ORDER BY label"
    ),
    "additional_products": (
        "SELECT a.product_id AS id, p.name_of_product AS label "
        "FROM additional_products a JOIN products p ON p.product_id = a.product_id ORDER BY label"
    ),
}


TABLES: dict[str, Table] = {
    "suppliers": Table(
        name="suppliers",
        label="Поставщики",
        pk=("supplier_id",),
        description="Цветочные базы и оптовые поставщики.",
        columns=(
            Column("supplier_id", "Номер", KIND_INT, readonly=True),
            Column("name_of_supplier", "Название поставщика", required=True, max_length=100),
            Column("full_name", "Контактное лицо", required=True, max_length=50),
            Column("phone", "Телефон", required=True, max_length=20),
            Column("address", "Адрес", required=True, max_length=200),
        ),
        options_sql=OPTIONS_SQL["suppliers"],
        order_by="name_of_supplier",
    ),
    "employees": Table(
        name="employees",
        label="Сотрудники",
        pk=("employee_id",),
        description="Штат магазина: флористы, продавцы, кассиры, курьеры.",
        user_visible=("employee_id", "full_name", "post", "phone"),
        columns=(
            Column("employee_id", "Номер", KIND_INT, readonly=True),
            Column("full_name", "ФИО", required=True, max_length=50),
            Column("post", "Должность", required=True, max_length=100),
            Column("hourly_rate", "Ставка, ₽/час", KIND_DECIMAL, required=True, min_value=Decimal("0"), max_value=Decimal("100000"), admin_only=True),
            Column("phone", "Телефон", required=True, max_length=20),
        ),
        options_sql=OPTIONS_SQL["employees"],
        order_by="full_name",
    ),
    "clients": Table(
        name="clients",
        label="Клиенты",
        pk=("client_id",),
        description="Постоянные покупатели и накопительные скидки.",
        user_can_write=True,
        columns=(
            Column("client_id", "Номер", KIND_INT, readonly=True),
            Column("full_name", "ФИО", required=True, max_length=50),
            Column("age", "Возраст", KIND_INT, min_value=Decimal("0"), max_value=Decimal("150")),
            Column("gender", "Пол", KIND_SELECT, choices=("М", "Ж")),
            Column("amount_of_purchases", "Покупок", KIND_INT, readonly=True),
            Column("discount", "Скидка, %", KIND_DECIMAL, min_value=Decimal("0"), max_value=Decimal("100"), default=Decimal("0")),
        ),
        options_sql=OPTIONS_SQL["clients"],
        order_by="full_name",
    ),
    "promotions": Table(
        name="promotions",
        label="Акции",
        pk=("promotion_id",),
        description="Периоды действия скидок и привязанные к ним товары.",
        columns=(
            Column("promotion_id", "Номер", KIND_INT, readonly=True),
            Column("start_date", "Дата начала", KIND_DATE, required=True),
            Column("final_date", "Дата окончания", KIND_DATE, required=True),
            Column("discount", "Скидка, %", KIND_DECIMAL, required=True, min_value=Decimal("0"), max_value=Decimal("100")),
        ),
        options_sql=OPTIONS_SQL["promotions"],
        order_by="promotion_id DESC",
    ),
    "products": Table(
        name="products",
        label="Товары",
        pk=("product_id",),
        description="Общий каталог: цветы, букеты и сопутствующие товары.",
        columns=(
            Column("product_id", "Номер", KIND_INT, readonly=True),
            Column("name_of_product", "Название", required=True, max_length=50),
            Column("weight", "Вес, кг", KIND_DECIMAL, min_value=Decimal("0"), max_value=Decimal("10000")),
            Column("price", "Цена, ₽", KIND_DECIMAL, required=True, min_value=Decimal("0")),
            Column("country_of_origin", "Страна происхождения", max_length=100),
            Column("quantity", "Остаток", KIND_INT, required=True, min_value=Decimal("0"), default=0),
        ),
        options_sql=OPTIONS_SQL["products"],
        order_by="product_id",
    ),
    "flowers": Table(
        name="flowers",
        label="Цветы",
        pk=("product_id",),
        description="Подтип товара: срезанные цветы со сроком годности и цветом.",
        columns=(
            Column("product_id", "Товар", KIND_REF, required=True, ref_table="products"),
            Column("expiration_date", "Годен до", KIND_DATE, required=True),
            Column("color", "Цвет", required=True, max_length=50),
        ),
        options_sql=OPTIONS_SQL["flowers"],
        order_by="product_id",
    ),
    "bouquets": Table(
        name="bouquets",
        label="Букеты",
        pk=("product_id",),
        description="Подтип товара: готовые букеты, состоящие из цветов.",
        columns=(
            Column("product_id", "Товар", KIND_REF, required=True, ref_table="products"),
        ),
        options_sql=OPTIONS_SQL["bouquets"],
        order_by="product_id",
    ),
    "additional_products": Table(
        name="additional_products",
        label="Сопутствующие товары",
        pk=("product_id",),
        description="Упаковка, ленты, вазы и другие товары.",
        columns=(
            Column("product_id", "Товар", KIND_REF, required=True, ref_table="products"),
        ),
        options_sql=OPTIONS_SQL["additional_products"],
        order_by="product_id",
    ),
    "purchases": Table(
        name="purchases",
        label="Закупки",
        pk=("purchase_id",),
        description="История поступлений товара от поставщиков.",
        columns=(
            Column("purchase_id", "Номер", KIND_INT, readonly=True),
            Column("product_id", "Товар", KIND_REF, required=True, ref_table="products"),
            Column("supplier_id", "Поставщик", KIND_REF, required=True, ref_table="suppliers"),
            Column("date_of_purchase", "Дата закупки", KIND_DATE, required=True),
            Column("quantity", "Количество", KIND_INT, required=True, min_value=Decimal("1")),
        ),
        options_sql="SELECT purchase_id AS id, 'Закупка №' || purchase_id AS label FROM purchases ORDER BY purchase_id DESC",
        order_by="purchase_id DESC",
    ),
    "composition_of_bouquets": Table(
        name="composition_of_bouquets",
        label="Состав букетов",
        pk=("bouquet_id", "flower_id"),
        description="Связь «букет — цветок» с количеством цветов.",
        columns=(
            Column("bouquet_id", "Букет", KIND_REF, required=True, ref_table="bouquets"),
            Column("flower_id", "Цветок", KIND_REF, required=True, ref_table="flowers"),
            Column("quantity_of_flowers_in_bouquet", "Количество", KIND_INT, required=True, min_value=Decimal("1")),
        ),
        options_sql="SELECT bouquet_id AS id, bouquet_id::text AS label FROM composition_of_bouquets ORDER BY bouquet_id",
        order_by="bouquet_id",
    ),
    "cheques": Table(
        name="cheques",
        label="Чеки",
        pk=("cheque_id",),
        description="Продажи: чек объединяет несколько позиций и итоговую сумму.",
        user_can_write=True,
        columns=(
            Column("cheque_id", "Номер", KIND_INT, readonly=True),
            Column("cost_before_discount", "Сумма без скидки, ₽", KIND_DECIMAL, readonly=True),
            Column("employee_id", "Сотрудник", KIND_REF, required=True, ref_table="employees"),
            Column("date_of_sale", "Дата продажи", KIND_DATETIME, server_default=True),
            Column("discount_amount", "Скидка, ₽", KIND_DECIMAL, min_value=Decimal("0"), default=Decimal("0")),
            Column("total_amount", "Итого, ₽", KIND_DECIMAL, readonly=True),
            Column("client_id", "Клиент", KIND_REF, ref_table="clients"),
            Column("is_cancelled", "Отменён", KIND_BOOL, admin_only=True, default=False),
        ),
        options_sql=OPTIONS_SQL["cheques"],
        order_by="cheque_id",
    ),
    "sale": Table(
        name="sale",
        label="Продажи",
        pk=("sale_id",),
        description="Позиции чеков. Остаток товара уменьшается автоматически.",
        user_can_write=True,
        columns=(
            Column("sale_id", "Номер", KIND_INT, readonly=True),
            Column("product_id", "Товар", KIND_REF, required=True, ref_table="products"),
            Column("quantity", "Количество", KIND_INT, required=True, min_value=Decimal("1")),
            Column("date_of_sale", "Дата", KIND_DATETIME, server_default=True),
            Column("cheque_id", "Чек", KIND_REF, required=True, ref_table="cheques"),
        ),
        options_sql="SELECT sale_id AS id, 'Позиция №' || sale_id AS label FROM sale ORDER BY sale_id DESC",
        order_by="sale_id DESC",
    ),
    "delivery": Table(
        name="delivery",
        label="Доставки",
        pk=("id",),
        description="Доставка букетов: статус, время и адрес.",
        user_can_write=True,
        columns=(
            Column("id", "Номер", KIND_INT, readonly=True),
            Column("cheque_id", "Чек", KIND_REF, required=True, ref_table="cheques"),
            Column("employee_id", "Курьер", KIND_REF, required=True, ref_table="employees"),
            Column("desired_time", "Желаемое время", KIND_DATETIME, required=True),
            Column("actual_time", "Фактическое время", KIND_DATETIME, readonly=True),
            Column("status", "Статус", KIND_SELECT, required=True, choices=("ожидает", "в пути", "доставлено", "отменено"), default="ожидает"),
            Column("price", "Стоимость, ₽", KIND_DECIMAL, required=True, min_value=Decimal("0")),
            Column("address", "Адрес", required=True, max_length=200),
        ),
        options_sql="SELECT id AS id, 'Доставка №' || id AS label FROM delivery ORDER BY id DESC",
        order_by="id DESC",
    ),
    "product_on_sale": Table(
        name="product_on_sale",
        label="Товары на акции",
        pk=("promotion_id", "product_id"),
        description="Связь «акция — товар».",
        columns=(
            Column("promotion_id", "Акция", KIND_REF, required=True, ref_table="promotions"),
            Column("product_id", "Товар", KIND_REF, required=True, ref_table="products"),
        ),
        options_sql="SELECT promotion_id AS id, promotion_id::text AS label FROM product_on_sale ORDER BY promotion_id",
        order_by="promotion_id",
    ),
    "inventory": Table(
        name="inventory",
        label="Инвентаризация",
        pk=("verification_id",),
        description="Пересчёт остатков. Разница рассчитывается базой данных.",
        columns=(
            Column("verification_id", "Номер", KIND_INT, readonly=True),
            Column("product_id", "Товар", KIND_REF, required=True, ref_table="products"),
            Column("date_of_inventory", "Дата проверки", KIND_DATE, required=True),
            Column("expected_number", "По учёту", KIND_INT, required=True, min_value=Decimal("0")),
            Column("actual_number", "Фактически", KIND_INT, required=True, min_value=Decimal("0")),
            Column("employee_id", "Сотрудник", KIND_REF, required=True, ref_table="employees"),
            Column("difference", "Разница", KIND_INT, readonly=True),
        ),
        options_sql="SELECT verification_id AS id, 'Проверка №' || verification_id AS label FROM inventory ORDER BY verification_id DESC",
        order_by="verification_id DESC",
    ),
}


@dataclass(frozen=True)
class ViewAction:
    kind: str
    label: str
    table: str | None = None
    fields: tuple[Column, ...] = field(default_factory=tuple)
    pk: str | None = None


@dataclass(frozen=True)
class ViewMeta:
    name: str
    label: str
    description: str
    columns: tuple[tuple[str, str], ...]
    actions: tuple[ViewAction, ...] = ()
    admin_only: bool = False


VIEWS: dict[str, ViewMeta] = {
    "view_low_stock": ViewMeta(
        name="view_low_stock",
        label="Товары с низким остатком",
        description="Позиции, которых на складе меньше десяти единиц.",
        columns=(("product_id", "Номер"), ("name_of_product", "Название"), ("price", "Цена, ₽"), ("quantity", "Остаток")),
    ),
    "view_employee_revenue": ViewMeta(
        name="view_employee_revenue",
        label="Выручка сотрудников",
        description="Сумма продаж по продавцам, кассирам и администраторам. Сотрудники других должностей не включаются.",
        columns=(("employee_id", "Номер"), ("full_name", "Сотрудник"), ("post", "Должность"), ("cheques_count", "Чеков"), ("total_revenue", "Выручка, ₽")),
    ),
    "view_bouquet_composition": ViewMeta(
        name="view_bouquet_composition",
        label="Состав букетов",
        description="Цветы, из которых собраны готовые букеты.",
        columns=(("bouquet_id", "Букет"), ("bouquet_name", "Название букета"), ("flower_id", "Цветок"), ("flower_name", "Название цветка"), ("color", "Цвет"), ("quantity_of_flowers_in_bouquet", "Количество")),
    ),
    "view_purchase_intake": ViewMeta(
        name="view_purchase_intake",
        label="Поступление товара",
        description="Ввод закупки через представление: товар создаётся или пополняется автоматически.",
        columns=(("supplier_id", "Поставщик"), ("name_of_product", "Товар"), ("price", "Цена, ₽"), ("quantity", "Количество"), ("date_of_purchase", "Дата")),
        actions=(
            ViewAction(
                kind="insert",
                label="Оформить поступление",
                fields=(
                    Column("supplier_id", "Поставщик", KIND_REF, required=True, ref_table="suppliers"),
                    Column("name_of_product", "Название товара", required=True, max_length=50),
                    Column("price", "Цена, ₽", KIND_DECIMAL, required=True, min_value=Decimal("0")),
                    Column("quantity", "Количество", KIND_INT, required=True, min_value=Decimal("1")),
                    Column("date_of_purchase", "Дата поступления", KIND_DATE, required=True),
                ),
            ),
        ),
    ),
    "view_client_deletion": ViewMeta(
        name="view_client_deletion",
        label="Удаление клиентов",
        description="Мягкое удаление: клиент остаётся в базе, но обезличивается.",
        columns=(("client_id", "Номер"), ("full_name", "Клиент")),
        actions=(ViewAction(kind="delete", label="Удалить клиента", pk="client_id"),),
    ),
    "view_delivery_status": ViewMeta(
        name="view_delivery_status",
        label="Статусы доставок",
        description="Изменение статуса через представление. Время доставки проставляется автоматически.",
        columns=(("id", "Номер"), ("status", "Статус"), ("actual_time", "Фактическое время")),
        actions=(
            ViewAction(
                kind="update",
                label="Изменить статус",
                pk="id",
                fields=(
                    Column("status", "Статус", KIND_SELECT, required=True, choices=("ожидает", "в пути", "доставлено", "отменено")),
                ),
            ),
        ),
    ),
    "view_employees_base": ViewMeta(
        name="view_employees_base",
        label="Сотрудники (базовое представление)",
        description="Ввод сотрудника через представление без проверки ставки.",
        admin_only=True,
        columns=(("employee_id", "Номер"), ("full_name", "Сотрудник"), ("post", "Должность"), ("hourly_rate", "Ставка, ₽/час"), ("phone", "Телефон")),
        actions=(
            ViewAction(
                kind="insert",
                label="Добавить сотрудника",
                fields=(
                    Column("full_name", "ФИО", required=True, max_length=50),
                    Column("post", "Должность", required=True, max_length=100),
                    Column("hourly_rate", "Ставка, ₽/час", KIND_DECIMAL, required=True, min_value=Decimal("0")),
                    Column("phone", "Телефон", required=True, max_length=20),
                ),
            ),
        ),
    ),
    "view_employees_local": ViewMeta(
        name="view_employees_local",
        label="Сотрудники (локальная проверка)",
        description="Локальная проверка контролирует только ставку — не ниже 500 ₽/час. Сотрудник с другой должностью добавится в таблицу, но не появится в этом списке.",
        admin_only=True,
        columns=(("employee_id", "Номер"), ("full_name", "Сотрудник"), ("post", "Должность"), ("hourly_rate", "Ставка, ₽/час"), ("phone", "Телефон")),
        actions=(
            ViewAction(
                kind="insert",
                label="Добавить сотрудника",
                fields=(
                    Column("full_name", "ФИО", required=True, max_length=50),
                    Column("post", "Должность", required=True, max_length=100),
                    Column("hourly_rate", "Ставка, ₽/час", KIND_DECIMAL, required=True, min_value=Decimal("0")),
                    Column("phone", "Телефон", required=True, max_length=20),
                ),
            ),
        ),
    ),
    "view_employees_cascaded": ViewMeta(
        name="view_employees_cascaded",
        label="Сотрудники (каскадная проверка)",
        description="Каскадная проверка контролирует и ставку, и должность базового представления. Попробуйте добавить «Уборщика» — база не разрешит.",
        admin_only=True,
        columns=(("employee_id", "Номер"), ("full_name", "Сотрудник"), ("post", "Должность"), ("hourly_rate", "Ставка, ₽/час"), ("phone", "Телефон")),
        actions=(
            ViewAction(
                kind="insert",
                label="Добавить сотрудника",
                fields=(
                    Column("full_name", "ФИО", required=True, max_length=50),
                    Column("post", "Должность", required=True, max_length=100),
                    Column("hourly_rate", "Ставка, ₽/час", KIND_DECIMAL, required=True, min_value=Decimal("0")),
                    Column("phone", "Телефон", required=True, max_length=20),
                ),
            ),
        ),
    ),
}
