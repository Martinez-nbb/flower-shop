DROP TABLE IF EXISTS app_users CASCADE;
DROP TABLE IF EXISTS inventory CASCADE;
DROP TABLE IF EXISTS product_on_sale CASCADE;
DROP TABLE IF EXISTS delivery CASCADE;
DROP TABLE IF EXISTS sale CASCADE;
DROP TABLE IF EXISTS cheques CASCADE;
DROP TABLE IF EXISTS composition_of_bouquets CASCADE;
DROP TABLE IF EXISTS purchases CASCADE;
DROP TABLE IF EXISTS additional_products CASCADE;
DROP TABLE IF EXISTS bouquets CASCADE;
DROP TABLE IF EXISTS flowers CASCADE;
DROP TABLE IF EXISTS products CASCADE;
DROP TABLE IF EXISTS promotions CASCADE;
DROP TABLE IF EXISTS clients CASCADE;
DROP TABLE IF EXISTS employees CASCADE;
DROP TABLE IF EXISTS suppliers CASCADE;

DO $$
BEGIN
    CREATE EXTENSION IF NOT EXISTS pg_trgm;
EXCEPTION
    WHEN OTHERS THEN
        RAISE NOTICE 'Расширение pg_trgm недоступно: поиск будет работать без GIN-индексов';
END
$$;

CREATE TABLE suppliers (
    supplier_id      SERIAL,
    name_of_supplier VARCHAR(100) NOT NULL,
    full_name        VARCHAR(50)  NOT NULL,
    phone            VARCHAR(20)  NOT NULL,
    address          VARCHAR(200) NOT NULL,
    PRIMARY KEY (supplier_id)
);

CREATE TABLE employees (
    employee_id SERIAL,
    full_name   VARCHAR(50)  NOT NULL,
    post        VARCHAR(100) NOT NULL,
    hourly_rate NUMERIC(10, 2) NOT NULL,
    phone       VARCHAR(20)  NOT NULL,
    PRIMARY KEY (employee_id),
    CONSTRAINT employees_hourly_rate_check CHECK (hourly_rate >= 0)
);

CREATE TABLE clients (
    client_id           SERIAL,
    full_name           VARCHAR(50) NOT NULL,
    age                 INTEGER,
    gender              CHAR(1),
    amount_of_purchases INTEGER NOT NULL DEFAULT 0,
    discount            NUMERIC(5, 2) NOT NULL DEFAULT 0,
    PRIMARY KEY (client_id),
    CONSTRAINT clients_age_check CHECK (age BETWEEN 0 AND 150),
    CONSTRAINT clients_gender_check CHECK (gender IN ('М', 'Ж')),
    CONSTRAINT clients_amount_check CHECK (amount_of_purchases >= 0),
    CONSTRAINT clients_discount_check CHECK (discount BETWEEN 0 AND 100)
);

CREATE TABLE promotions (
    promotion_id SERIAL,
    start_date   DATE NOT NULL,
    final_date   DATE NOT NULL,
    discount     NUMERIC(5, 2) NOT NULL,
    PRIMARY KEY (promotion_id),
    CONSTRAINT promotions_discount_check CHECK (discount BETWEEN 0 AND 100),
    CONSTRAINT promotions_dates_check CHECK (final_date >= start_date)
);

CREATE TABLE products (
    product_id       SERIAL,
    name_of_product  VARCHAR(50) NOT NULL,
    weight           NUMERIC(10, 3),
    price            NUMERIC(12, 2) NOT NULL,
    country_of_origin VARCHAR(100),
    quantity         INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (product_id),
    CONSTRAINT products_weight_check CHECK (weight >= 0),
    CONSTRAINT products_price_check CHECK (price >= 0),
    CONSTRAINT products_quantity_check CHECK (quantity >= 0)
);

CREATE TABLE flowers (
    product_id      INTEGER,
    expiration_date DATE NOT NULL,
    color           VARCHAR(50) NOT NULL,
    PRIMARY KEY (product_id),
    FOREIGN KEY (product_id) REFERENCES products (product_id) ON DELETE CASCADE
);

CREATE TABLE bouquets (
    product_id INTEGER,
    PRIMARY KEY (product_id),
    FOREIGN KEY (product_id) REFERENCES products (product_id) ON DELETE CASCADE
);

CREATE TABLE additional_products (
    product_id INTEGER,
    PRIMARY KEY (product_id),
    FOREIGN KEY (product_id) REFERENCES products (product_id) ON DELETE CASCADE
);

CREATE TABLE purchases (
    purchase_id      SERIAL,
    product_id       INTEGER NOT NULL,
    supplier_id      INTEGER NOT NULL,
    date_of_purchase DATE NOT NULL,
    quantity         INTEGER NOT NULL,
    PRIMARY KEY (purchase_id),
    FOREIGN KEY (product_id) REFERENCES products (product_id),
    FOREIGN KEY (supplier_id) REFERENCES suppliers (supplier_id),
    CONSTRAINT purchases_quantity_check CHECK (quantity > 0)
);

CREATE TABLE composition_of_bouquets (
    bouquet_id INTEGER NOT NULL,
    flower_id  INTEGER NOT NULL,
    quantity_of_flowers_in_bouquet INTEGER NOT NULL,
    PRIMARY KEY (bouquet_id, flower_id),
    FOREIGN KEY (bouquet_id) REFERENCES bouquets (product_id) ON DELETE CASCADE,
    FOREIGN KEY (flower_id) REFERENCES flowers (product_id) ON DELETE CASCADE,
    CONSTRAINT composition_quantity_check CHECK (quantity_of_flowers_in_bouquet > 0)
);

CREATE TABLE cheques (
    cheque_id           SERIAL,
    cost_before_discount NUMERIC(12, 2) NOT NULL DEFAULT 0,
    employee_id         INTEGER NOT NULL,
    date_of_sale        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    discount_amount     NUMERIC(12, 2) NOT NULL DEFAULT 0,
    total_amount        NUMERIC(12, 2) NOT NULL DEFAULT 0,
    client_id           INTEGER,
    is_cancelled        BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (cheque_id),
    FOREIGN KEY (employee_id) REFERENCES employees (employee_id),
    FOREIGN KEY (client_id) REFERENCES clients (client_id),
    CONSTRAINT cheques_cost_check CHECK (cost_before_discount >= 0),
    CONSTRAINT cheques_discount_check CHECK (discount_amount >= 0),
    CONSTRAINT cheques_total_check CHECK (total_amount >= 0)
);

CREATE TABLE sale (
    sale_id      SERIAL,
    product_id   INTEGER NOT NULL,
    quantity     INTEGER NOT NULL,
    date_of_sale TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    cheque_id    INTEGER NOT NULL,
    PRIMARY KEY (sale_id),
    FOREIGN KEY (product_id) REFERENCES products (product_id),
    FOREIGN KEY (cheque_id) REFERENCES cheques (cheque_id) ON DELETE CASCADE,
    CONSTRAINT sale_quantity_check CHECK (quantity > 0)
);

CREATE TABLE delivery (
    id           SERIAL,
    cheque_id    INTEGER NOT NULL,
    employee_id  INTEGER NOT NULL,
    desired_time TIMESTAMP NOT NULL,
    actual_time  TIMESTAMP,
    status       VARCHAR(20) NOT NULL,
    price        NUMERIC(12, 2) NOT NULL,
    address      VARCHAR(200) NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY (cheque_id) REFERENCES cheques (cheque_id) ON DELETE CASCADE,
    FOREIGN KEY (employee_id) REFERENCES employees (employee_id),
    CONSTRAINT delivery_status_check CHECK (status IN ('ожидает', 'в пути', 'доставлено', 'отменено')),
    CONSTRAINT delivery_price_check CHECK (price >= 0)
);

CREATE TABLE product_on_sale (
    promotion_id INTEGER NOT NULL,
    product_id   INTEGER NOT NULL,
    PRIMARY KEY (promotion_id, product_id),
    FOREIGN KEY (promotion_id) REFERENCES promotions (promotion_id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products (product_id) ON DELETE CASCADE
);

CREATE TABLE inventory (
    verification_id SERIAL,
    product_id      INTEGER NOT NULL,
    date_of_inventory DATE NOT NULL,
    expected_number INTEGER NOT NULL,
    actual_number   INTEGER NOT NULL,
    employee_id     INTEGER NOT NULL,
    difference      INTEGER GENERATED ALWAYS AS (actual_number - expected_number) STORED,
    PRIMARY KEY (verification_id),
    FOREIGN KEY (product_id) REFERENCES products (product_id),
    FOREIGN KEY (employee_id) REFERENCES employees (employee_id),
    CONSTRAINT inventory_expected_check CHECK (expected_number >= 0),
    CONSTRAINT inventory_actual_check CHECK (actual_number >= 0)
);

CREATE TABLE app_users (
    user_id       SERIAL,
    email         VARCHAR(120) NOT NULL,
    full_name     VARCHAR(100) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role          VARCHAR(10) NOT NULL,
    employee_id   INTEGER,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id),
    FOREIGN KEY (employee_id) REFERENCES employees (employee_id) ON DELETE SET NULL,
    CONSTRAINT app_users_role_check CHECK (role IN ('admin', 'user'))
);

CREATE OR REPLACE FUNCTION ru_lower(p_text TEXT)
RETURNS TEXT
LANGUAGE sql IMMUTABLE PARALLEL SAFE
AS $$
    SELECT translate(
        lower(p_text),
        'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ',
        'абвгдеёжзийклмнопрстуфхцчшщъыьэюя'
    )
$$;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm') THEN
        CREATE INDEX idx_products_name_trgm ON products USING gin (ru_lower(name_of_product) gin_trgm_ops);
        CREATE INDEX idx_clients_name_trgm ON clients USING gin (ru_lower(full_name) gin_trgm_ops);
        CREATE INDEX idx_employees_name_trgm ON employees USING gin (ru_lower(full_name) gin_trgm_ops);
        CREATE INDEX idx_suppliers_name_trgm ON suppliers USING gin (ru_lower(name_of_supplier) gin_trgm_ops);
        CREATE INDEX idx_flowers_color_trgm ON flowers USING gin (ru_lower(color) gin_trgm_ops);
    END IF;
END
$$;

CREATE INDEX idx_purchases_product ON purchases (product_id);
CREATE INDEX idx_purchases_supplier ON purchases (supplier_id);
CREATE INDEX idx_purchases_date ON purchases (date_of_purchase);

CREATE INDEX idx_cheques_employee ON cheques (employee_id);
CREATE INDEX idx_cheques_client ON cheques (client_id);
CREATE INDEX idx_cheques_date ON cheques (date_of_sale);
CREATE INDEX idx_cheques_active ON cheques (cheque_id) WHERE is_cancelled = FALSE;

CREATE INDEX idx_sale_cheque ON sale (cheque_id);
CREATE INDEX idx_sale_product ON sale (product_id);
CREATE INDEX idx_sale_date ON sale (date_of_sale);

CREATE INDEX idx_delivery_cheque ON delivery (cheque_id);
CREATE INDEX idx_delivery_employee ON delivery (employee_id);
CREATE INDEX idx_delivery_status ON delivery (status);

CREATE INDEX idx_composition_flower ON composition_of_bouquets (flower_id);
CREATE INDEX idx_product_on_sale_product ON product_on_sale (product_id);

CREATE INDEX idx_inventory_product ON inventory (product_id);
CREATE INDEX idx_inventory_employee ON inventory (employee_id);
CREATE INDEX idx_inventory_date ON inventory (date_of_inventory);

CREATE INDEX idx_employees_post ON employees (post);
CREATE INDEX idx_flowers_color ON flowers (color);
CREATE INDEX idx_flowers_expiration ON flowers (expiration_date);
CREATE INDEX idx_products_price ON products (price);
CREATE INDEX idx_products_quantity ON products (quantity);
CREATE INDEX idx_promotions_dates ON promotions (start_date, final_date);
CREATE INDEX idx_clients_discount ON clients (discount);

CREATE UNIQUE INDEX idx_app_users_email ON app_users (lower(email));
