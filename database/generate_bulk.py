from __future__ import annotations

import os
import random
from datetime import date, datetime, timedelta
from typing import Callable, Iterator

import psycopg

TARGET = 200_000
PRODUCTS_TARGET = 600_000
SEED = 20261128

DSN = os.environ.get(
    "DATABASE_URL",
    "postgresql+psycopg://postgres@127.0.0.1:5433/flower_shop",
).replace("postgresql+psycopg://", "postgresql://", 1)

USER_TRIGGERS = (
    ("sale", "trg_before_insert_sale"),
    ("sale", "trg_before_update_sale"),
    ("sale", "trg_after_sale_inventory"),
    ("cheques", "trg_before_update_cheque_discount"),
    ("cheques", "trg_after_cheque_cancel_delivery"),
    ("cheques", "trg_after_cheque_insert_bonus"),
    ("products", "trg_before_update_product_price"),
    ("employees", "trg_before_delete_employee"),
    ("suppliers", "trg_before_delete_supplier"),
)

SERIAL_SEQUENCES = (
    ("suppliers", "supplier_id"),
    ("employees", "employee_id"),
    ("clients", "client_id"),
    ("promotions", "promotion_id"),
    ("products", "product_id"),
    ("purchases", "purchase_id"),
    ("cheques", "cheque_id"),
    ("sale", "sale_id"),
    ("delivery", "id"),
    ("inventory", "verification_id"),
    ("app_users", "user_id"),
)

POSTS = (
    "Флорист",
    "Продавец-консультант",
    "Кассир",
    "Администратор",
    "Курьер",
    "Уборщик",
)
COLORS = ("красный", "белый", "жёлтый", "розовый", "синий", "зелёный", "фиолетовый")
FEMININE_COLORS = {
    "красный": "красная",
    "белый": "белая",
    "жёлтый": "жёлтая",
    "розовый": "розовая",
    "синий": "синяя",
    "зелёный": "зелёная",
    "фиолетовый": "фиолетовая",
}
COUNTRIES = ("Россия", "Эквадор", "Нидерланды", "Кения", "Китай", "Беларусь")
DELIVERY_STATUSES = ("ожидает", "в пути", "доставлено", "отменено")
SUPPLIER_NAMES = (
    "Цветочная база «Пион»",
    "Оптовая база «Роза»",
    "Тепличное хозяйство «Лилия»",
    "Салон цветов «Тюльпан»",
    "Флористический центр «Орхидея»",
    "База свежих цветов «Мимоза»",
    "Компания «Зелёный двор»",
    "Оптовая компания «Хризантема»",
)
SURNAMES_M = (
    "Иванов", "Петров", "Смирнов", "Кузнецов", "Попов", "Волков", "Морозов", "Орлов",
    "Лебедев", "Новиков", "Соколов", "Зайцев", "Егоров", "Павлов", "Семёнов", "Гаврилов",
    "Беляев", "Борисов", "Васильев", "Воробьёв", "Данилов", "Ефимов", "Жуков", "Захаров",
    "Козлов", "Константинов", "Крылов", "Куликов", "Ларионов", "Макаров", "Марков",
    "Миронов", "Михеев", "Назаров", "Никитин", "Осипов", "Панков", "Романов", "Тарасов",
    "Фёдоров", "Чернов",
)
SURNAMES_F = tuple(name + "а" for name in SURNAMES_M)
MALE_FIRST = (
    "Александр", "Дмитрий", "Сергей", "Андрей", "Алексей", "Максим",
    "Иван", "Павел", "Артём", "Николай", "Виктор", "Олег", "Михаил", "Егор",
    "Роман", "Кирилл", "Даниил", "Никита", "Юрий", "Григорий", "Анатолий",
    "Борис", "Вадим", "Владимир", "Геннадий", "Евгений", "Константин",
    "Леонид", "Станислав", "Руслан",
)
FEMALE_FIRST = (
    "Анна", "Мария", "Елена", "Дарья", "Ольга", "Екатерина",
    "Ирина", "Наталья", "Юлия", "Светлана", "Анастасия", "Людмила",
    "Александра", "Валентина", "Виктория", "Галина", "Елизавета", "Ксения",
    "Маргарита", "Милана", "Надежда", "Полина", "София", "Татьяна",
    "Вера", "Диана", "Жанна", "Зоя", "Лариса", "Майя",
)
PATRONYMIC_M = (
    "Иванович", "Петрович", "Сергеевич", "Алексеевич", "Дмитриевич",
    "Андреевич", "Николаевич", "Викторович", "Олегович", "Максимович",
    "Михайлович", "Егорович", "Романович", "Кириллович", "Данилович",
    "Никитович", "Юрьевич", "Григорьевич", "Анатольевич", "Борисович",
)
PATRONYMIC_F = tuple(name.replace("ич", "на") for name in PATRONYMIC_M)
FLOWER_NAMES = (
    "Роза красная 60 см", "Роза белая 60 см", "Роза розовая 50 см",
    "Тюльпан жёлтый", "Тюльпан красный", "Хризантема кустовая",
    "Хризантема белая", "Эустома розовая", "Орхидея белая",
    "Гвоздика красная", "Лилия розовая", "Пион белый", "Калла жёлтая",
    "Нарцисс белый", "Гербера оранжевая", "Фрезия жёлтая",
    "Альстромерия розовая", "Ранункулюс красный", "Клематис синий", "Лаванда",
)
BOUQUET_NAMES = (
    "Букет «Утро»", "Букет «Осень»", "Букет «Весна»", "Букет «Легенда»",
    "Корзина «Уют»", "Букет «Сказка»", "Букет «Вечер»", "Букет «Юбилей»",
)
ADDITIONAL_NAMES = (
    "Плёнка упаковочная", "Лента атласная", "Ваза стеклянная",
    "Коробка подарочная", "Сетка декоративная", "Крафтовая бумага",
    "Сатиновая лента", "Спринклер для цветов", "Подставка для букета",
    "Конверт подарочный", "Завязка декоративная", "Пакет с ручками",
)
CITIES = ("Москва", "Санкт-Петербург", "Казань", "Екатеринбург", "Новосибирск")
STREETS = (
    "ул. Садовая", "ул. Тверская", "Ленинский проспект", "ул. Арбат",
    "ул. Пушкина", "проспект Мира", "ул. Гагарина", "ул. Ломоносова",
    "ул. Чехова", "Цветной бульвар",
)
LATIN = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "c", "ч": "ch", "ш": "sh", "щ": "sch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def person(index: int) -> tuple[str, str]:
    male = index % 2 == 0
    pool_index = index // 2
    surnames = SURNAMES_M if male else SURNAMES_F
    firsts = MALE_FIRST if male else FEMALE_FIRST
    patrons = PATRONYMIC_M if male else PATRONYMIC_F
    surname = surnames[pool_index % len(surnames)]
    first = firsts[(pool_index // len(surnames)) % len(firsts)]
    patronymic = patrons[(pool_index // (len(surnames) * len(firsts))) % len(patrons)]
    return f"{surname} {first} {patronymic}", "М" if male else "Ж"


def latinize(text: str) -> str:
    return "".join(LATIN.get(char.lower(), char.lower()) for char in text)


def address(index: int) -> str:
    city = CITIES[index % len(CITIES)]
    street = STREETS[(index // len(CITIES)) % len(STREETS)]
    return f"{city}, {street}, {10 + index % 90}"


def daterange(rng: random.Random, days: int = 900) -> date:
    return date(2024, 1, 1) + timedelta(days=rng.randrange(days))


def timerange(rng: random.Random, days: int = 900) -> datetime:
    return datetime(2024, 1, 1) + timedelta(days=rng.randrange(days), seconds=rng.randrange(86400))


def phone(rng: random.Random) -> str:
    return f"+7 (9{rng.randrange(100):02d}) {rng.randrange(1000):03d}-{rng.randrange(100):02d}-{rng.randrange(100):02d}"


def copy_rows(cur, table: str, columns: tuple[str, ...], rows: Iterator[tuple]) -> None:
    column_list = ", ".join(columns)
    with cur.copy(f"COPY {table} ({column_list}) FROM STDIN") as copy:
        for row in rows:
            copy.write_row(row)


def count(cur, table: str) -> int:
    cur.execute(f"SELECT COUNT(*) FROM {table}")
    return cur.fetchone()[0]


def max_id(cur, table: str, column: str) -> int:
    cur.execute(f"SELECT COALESCE(MAX({column}), 0) FROM {table}")
    return cur.fetchone()[0]


def main() -> None:
    rng = random.Random(SEED)

    with psycopg.connect(DSN) as conn:
        with conn.cursor() as cur:
            for table, trigger in USER_TRIGGERS:
                cur.execute(f"ALTER TABLE {table} DISABLE TRIGGER {trigger}")
            conn.commit()

            cur.execute("SELECT password_hash FROM app_users WHERE user_id = 1")
            shared_hash = cur.fetchone()[0]

            existing_products = count(cur, "products")
            existing_flowers = count(cur, "flowers")
            existing_bouquets = count(cur, "bouquets")
            existing_additional = count(cur, "additional_products")

            new_flowers = TARGET - existing_flowers
            new_bouquets = TARGET - existing_bouquets
            new_additional = TARGET - existing_additional
            assert new_flowers + new_bouquets + new_additional + existing_products == PRODUCTS_TARGET

            product_start = max_id(cur, "products", "product_id") + 1
            flower_ids = range(product_start, product_start + new_flowers)
            bouquet_start = product_start + new_flowers
            bouquet_ids = range(bouquet_start, bouquet_start + new_bouquets)
            additional_start = bouquet_start + new_bouquets
            additional_ids = range(additional_start, additional_start + new_additional)
            all_new_product_ids = list(flower_ids) + list(bouquet_ids) + list(additional_ids)

            flower_specs: list[tuple[str, str]] = []
            for i in range(new_flowers):
                parts = FLOWER_NAMES[i % len(FLOWER_NAMES)].split()
                flower_specs.append((parts[0], parts[1] if len(parts) > 1 else COLORS[i % len(COLORS)]))

            start = max_id(cur, "app_users", "user_id") + 1
            need = TARGET - (start - 1)

            def users() -> Iterator[tuple]:
                for i in range(need):
                    uid = start + i
                    full_name, _ = person(uid)
                    surname, first, _ = full_name.split()
                    email = f"{latinize(first[0])}{latinize(surname)}{uid}@flowershop.ru"
                    yield (uid, email, full_name, shared_hash, "user", None)

            copy_rows(
                cur,
                "app_users",
                ("user_id", "email", "full_name", "password_hash", "role", "employee_id"),
                users(),
            )
            print(f"app_users: +{need}", flush=True)

            start = max_id(cur, "suppliers", "supplier_id") + 1
            need = TARGET - (start - 1)

            def suppliers() -> Iterator[tuple]:
                for i in range(need):
                    sid = start + i
                    contact, _ = person(sid * 3)
                    surname, first, patronymic = contact.split()
                    city = address(sid).split(",")[0]
                    initials = f"{first[0]}.{patronymic[0]}."
                    name = f"{SUPPLIER_NAMES[i % len(SUPPLIER_NAMES)]} ({surname} {initials}, {city}, офис {sid})"
                    yield (sid, name, contact, phone(rng), address(sid))

            copy_rows(
                cur,
                "suppliers",
                ("supplier_id", "name_of_supplier", "full_name", "phone", "address"),
                suppliers(),
            )
            print(f"suppliers: +{need}", flush=True)

            start = max_id(cur, "employees", "employee_id") + 1
            need = TARGET - (start - 1)

            def employees() -> Iterator[tuple]:
                for i in range(need):
                    eid = start + i
                    full_name, _ = person(eid)
                    yield (
                        eid,
                        full_name,
                        POSTS[i % len(POSTS)],
                        round(rng.uniform(400, 1200), 2),
                        phone(rng),
                    )

            copy_rows(
                cur,
                "employees",
                ("employee_id", "full_name", "post", "hourly_rate", "phone"),
                employees(),
            )
            print(f"employees: +{need}", flush=True)

            start = max_id(cur, "clients", "client_id") + 1
            need = TARGET - (start - 1)

            def clients() -> Iterator[tuple]:
                for i in range(need):
                    cid = start + i
                    full_name, gender = person(cid + 1)
                    yield (
                        cid,
                        full_name,
                        rng.randrange(18, 80),
                        gender,
                        0,
                        rng.choice((0, 0, 3, 5, 10)),
                    )

            copy_rows(
                cur,
                "clients",
                ("client_id", "full_name", "age", "gender", "amount_of_purchases", "discount"),
                clients(),
            )
            print(f"clients: +{need}", flush=True)

            start = max_id(cur, "promotions", "promotion_id") + 1
            need = TARGET - (start - 1)

            def promotions() -> Iterator[tuple]:
                for i in range(need):
                    first = daterange(rng)
                    yield (start + i, first, first + timedelta(days=rng.randrange(1, 60)), round(rng.uniform(1, 30), 2))

            copy_rows(
                cur,
                "promotions",
                ("promotion_id", "start_date", "final_date", "discount"),
                promotions(),
            )
            print(f"promotions: +{need}", flush=True)

            def products() -> Iterator[tuple]:
                for idx, pid in enumerate(all_new_product_ids):
                    if pid in flower_ids:
                        name = FLOWER_NAMES[idx % len(FLOWER_NAMES)]
                        weight = round(rng.uniform(0.02, 0.25), 3)
                        price = round(rng.uniform(70, 350), 2)
                    elif pid in bouquet_ids:
                        b_idx = pid - bouquet_start
                        flower_type, flower_color = flower_specs[b_idx % len(flower_specs)]
                        name = (
                            f"{BOUQUET_NAMES[b_idx % len(BOUQUET_NAMES)]} · "
                            f"{flower_color} {flower_type.lower()} №{pid}"
                        )
                        weight = None
                        price = round(rng.uniform(1500, 6000), 2)
                    else:
                        name = ADDITIONAL_NAMES[idx % len(ADDITIONAL_NAMES)]
                        weight = None
                        price = round(rng.uniform(30, 800), 2)
                    yield (pid, name, weight, price, rng.choice(COUNTRIES), 5000)

            copy_rows(
                cur,
                "products",
                ("product_id", "name_of_product", "weight", "price", "country_of_origin", "quantity"),
                products(),
            )
            print(f"products: +{len(all_new_product_ids)}", flush=True)

            copy_rows(
                cur,
                "flowers",
                ("product_id", "expiration_date", "color"),
                (
                    (pid, daterange(rng, 120), flower_specs[pid - product_start][1])
                    for pid in flower_ids
                ),
            )
            print(f"flowers: +{new_flowers}", flush=True)

            copy_rows(cur, "bouquets", ("product_id",), ((pid,) for pid in bouquet_ids))
            print(f"bouquets: +{new_bouquets}", flush=True)

            copy_rows(cur, "additional_products", ("product_id",), ((pid,) for pid in additional_ids))
            print(f"additional_products: +{new_additional}", flush=True)

            start = max_id(cur, "purchases", "purchase_id") + 1
            need = TARGET - (start - 1)

            def purchases() -> Iterator[tuple]:
                for i in range(need):
                    yield (
                        start + i,
                        rng.randrange(1, PRODUCTS_TARGET + 1),
                        rng.randrange(1, TARGET + 1),
                        daterange(rng),
                        rng.randrange(10, 100),
                    )

            copy_rows(
                cur,
                "purchases",
                ("purchase_id", "product_id", "supplier_id", "date_of_purchase", "quantity"),
                purchases(),
            )
            print(f"purchases: +{need}", flush=True)

            existing_composition = count(cur, "composition_of_bouquets")
            need = TARGET - existing_composition
            bouquet_list = list(bouquet_ids)
            flower_list = list(flower_ids)

            def composition() -> Iterator[tuple]:
                for i in range(need):
                    yield (bouquet_list[i % len(bouquet_list)], flower_list[i % len(flower_list)], rng.randrange(1, 12))

            copy_rows(
                cur,
                "composition_of_bouquets",
                ("bouquet_id", "flower_id", "quantity_of_flowers_in_bouquet"),
                composition(),
            )
            print(f"composition_of_bouquets: +{need}", flush=True)

            start = max_id(cur, "cheques", "cheque_id") + 1
            need = TARGET - (start - 1)

            def cheques() -> Iterator[tuple]:
                for i in range(need):
                    cancelled = rng.random() < 0.01
                    yield (
                        start + i,
                        0,
                        rng.randrange(1, TARGET + 1),
                        timerange(rng),
                        round(rng.uniform(0, 1000), 2),
                        0,
                        None if i % 7 == 0 else rng.randrange(1, TARGET + 1),
                        cancelled,
                    )

            copy_rows(
                cur,
                "cheques",
                (
                    "cheque_id",
                    "cost_before_discount",
                    "employee_id",
                    "date_of_sale",
                    "discount_amount",
                    "total_amount",
                    "client_id",
                    "is_cancelled",
                ),
                cheques(),
            )
            print(f"cheques: +{need}", flush=True)

            start = max_id(cur, "sale", "sale_id") + 1
            need = TARGET - (start - 1)

            def sales() -> Iterator[tuple]:
                for i in range(need):
                    yield (
                        start + i,
                        rng.randrange(1, PRODUCTS_TARGET + 1),
                        rng.randrange(1, 6),
                        timerange(rng),
                        7 + (i % (TARGET - 6)),
                    )

            copy_rows(
                cur,
                "sale",
                ("sale_id", "product_id", "quantity", "date_of_sale", "cheque_id"),
                sales(),
            )
            print(f"sale: +{need}", flush=True)

            start = max_id(cur, "delivery", "id") + 1
            need = TARGET - (start - 1)

            def deliveries() -> Iterator[tuple]:
                for i in range(need):
                    status = rng.choice(DELIVERY_STATUSES)
                    actual = timerange(rng) if status in ("доставлено", "отменено") else None
                    yield (
                        start + i,
                        rng.randrange(1, TARGET + 1),
                        rng.randrange(1, TARGET + 1),
                        timerange(rng),
                        actual,
                        status,
                        round(rng.uniform(100, 2000), 2),
                        f"{address(start + i)}, кв. {1 + i % 200}",
                    )

            copy_rows(
                cur,
                "delivery",
                ("id", "cheque_id", "employee_id", "desired_time", "actual_time", "status", "price", "address"),
                deliveries(),
            )
            print(f"delivery: +{need}", flush=True)

            existing_on_sale = count(cur, "product_on_sale")
            need = TARGET - existing_on_sale
            new_products_list = all_new_product_ids

            def on_sale() -> Iterator[tuple]:
                for i in range(need):
                    yield (rng.randrange(1, TARGET + 1), new_products_list[i % len(new_products_list)])

            copy_rows(cur, "product_on_sale", ("promotion_id", "product_id"), on_sale())
            print(f"product_on_sale: +{need}", flush=True)

            start = max_id(cur, "inventory", "verification_id") + 1
            need = TARGET - (start - 1)

            def inventory() -> Iterator[tuple]:
                for i in range(need):
                    expected = rng.randrange(0, 1000)
                    yield (
                        start + i,
                        rng.randrange(1, PRODUCTS_TARGET + 1),
                        daterange(rng),
                        expected,
                        max(0, expected + rng.randrange(-10, 11)),
                        rng.randrange(1, TARGET + 1),
                    )

            copy_rows(
                cur,
                "inventory",
                ("verification_id", "product_id", "date_of_inventory", "expected_number", "actual_number", "employee_id"),
                inventory(),
            )
            print(f"inventory: +{need}", flush=True)

            print("Пересчёт остатков, сумм чеков и счётчиков клиентов…", flush=True)

            original_stock: dict[int, int] = {}
            cur.execute("SELECT product_id, quantity FROM products WHERE product_id <= 12")
            for pid, qty in cur.fetchall():
                original_stock[pid] = qty

            cur.execute("CREATE TEMP TABLE stock_base (product_id INT PRIMARY KEY, base_qty INT) ON COMMIT DROP")
            with cur.copy("COPY stock_base (product_id, base_qty) FROM STDIN") as copy:
                for pid in range(1, PRODUCTS_TARGET + 1):
                    copy.write_row((pid, original_stock.get(pid, 5000)))

            cur.execute(
                """
                UPDATE products AS p
                SET quantity = GREATEST(
                    0,
                    b.base_qty
                    + COALESCE(pur.qty, 0)
                    - COALESCE(s.qty, 0)
                )
                FROM stock_base AS b
                LEFT JOIN (SELECT product_id, SUM(quantity) AS qty FROM purchases GROUP BY product_id) AS pur
                    ON pur.product_id = b.product_id
                LEFT JOIN (SELECT product_id, SUM(quantity) AS qty FROM sale GROUP BY product_id) AS s
                    ON s.product_id = b.product_id
                WHERE p.product_id = b.product_id
                """
            )

            cur.execute(
                """
                UPDATE cheques c
                SET cost_before_discount = COALESCE(agg.cost, 0),
                    total_amount = GREATEST(COALESCE(agg.cost, 0) - c.discount_amount, 0)
                FROM (
                    SELECT s.cheque_id, SUM(s.quantity * p.price) AS cost
                    FROM sale s
                    JOIN products p ON p.product_id = s.product_id
                    GROUP BY s.cheque_id
                ) agg
                WHERE c.cheque_id = agg.cheque_id
                """
            )

            cur.execute(
                """
                UPDATE clients cl
                SET amount_of_purchases = COALESCE(agg.cnt, 0)
                FROM (
                    SELECT client_id, COUNT(*) AS cnt
                    FROM cheques
                    WHERE client_id IS NOT NULL
                    GROUP BY client_id
                ) agg
                WHERE cl.client_id = agg.client_id
                """
            )

            for table, column in SERIAL_SEQUENCES:
                cur.execute(
                    f"SELECT setval(pg_get_serial_sequence('{table}', '{column}'), "
                    f"COALESCE(MAX({column}), 1)) FROM {table}"
                )

            for table, trigger in USER_TRIGGERS:
                cur.execute(f"ALTER TABLE {table} ENABLE TRIGGER {trigger}")

            conn.commit()

            print("\nИтоговые количество записей:")
            for table in (
                "suppliers", "employees", "clients", "promotions", "products",
                "flowers", "bouquets", "additional_products", "purchases",
                "composition_of_bouquets", "cheques", "sale", "delivery",
                "product_on_sale", "inventory", "app_users",
            ):
                print(f"  {table:25s} {count(cur, table):>7d}")

    print("\nГотово. Триггеры включены, последовательности синхронизированы.")


if __name__ == "__main__":
    main()
