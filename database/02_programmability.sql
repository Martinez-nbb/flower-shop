DROP VIEW IF EXISTS view_employees_cascaded CASCADE;
DROP VIEW IF EXISTS view_employees_local CASCADE;
DROP VIEW IF EXISTS view_employees_base CASCADE;
DROP VIEW IF EXISTS view_bouquet_composition CASCADE;
DROP VIEW IF EXISTS view_employee_revenue CASCADE;
DROP VIEW IF EXISTS view_low_stock CASCADE;
DROP VIEW IF EXISTS view_delivery_status CASCADE;
DROP VIEW IF EXISTS view_client_deletion CASCADE;
DROP VIEW IF EXISTS view_purchase_intake CASCADE;

DROP TYPE IF EXISTS cheque_calculation_result CASCADE;
DROP TYPE IF EXISTS sale_item CASCADE;

DROP FUNCTION IF EXISTS calculate_shop_revenue(TIMESTAMP, TIMESTAMP) CASCADE;
DROP FUNCTION IF EXISTS get_stock_reorder_report(INTEGER, INTEGER) CASCADE;
DROP FUNCTION IF EXISTS get_clients_summary(TIMESTAMP, TIMESTAMP, INTEGER, NUMERIC) CASCADE;
DROP FUNCTION IF EXISTS get_employee_sales_report(TIMESTAMP, TIMESTAMP) CASCADE;
DROP FUNCTION IF EXISTS recalc_cheque_totals(INTEGER) CASCADE;
DROP FUNCTION IF EXISTS recalc_cheque_after_discount() CASCADE;
DROP FUNCTION IF EXISTS check_stock_before_sale() CASCADE;
DROP FUNCTION IF EXISTS check_sale_update_stock() CASCADE;
DROP FUNCTION IF EXISTS update_inventory_on_sale() CASCADE;
DROP FUNCTION IF EXISTS check_price_update_during_promo() CASCADE;
DROP FUNCTION IF EXISTS check_employee_deletion() CASCADE;
DROP FUNCTION IF EXISTS check_supplier_deletion() CASCADE;
DROP FUNCTION IF EXISTS cancel_delivery_on_cheque_cancel() CASCADE;
DROP FUNCTION IF EXISTS accrue_client_bonuses() CASCADE;
DROP FUNCTION IF EXISTS fn_instead_insert_purchase_intake() CASCADE;
DROP FUNCTION IF EXISTS fn_instead_update_delivery_status() CASCADE;
DROP FUNCTION IF EXISTS fn_instead_delete_client() CASCADE;

CREATE OR REPLACE FUNCTION check_stock_before_sale()
RETURNS TRIGGER AS $$
DECLARE
    v_stock INTEGER;
BEGIN
    SELECT quantity INTO v_stock
    FROM products
    WHERE product_id = NEW.product_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Товар с номером % не найден в каталоге', NEW.product_id
            USING ERRCODE = 'foreign_key_violation';
    END IF;

    IF v_stock < NEW.quantity THEN
        RAISE EXCEPTION 'Недостаточно товара на складе. Доступно: %, запрошено: %',
            v_stock, NEW.quantity
            USING ERRCODE = 'check_violation';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_before_insert_sale
BEFORE INSERT ON sale
FOR EACH ROW EXECUTE FUNCTION check_stock_before_sale();

CREATE OR REPLACE FUNCTION check_sale_update_stock()
RETURNS TRIGGER AS $$
DECLARE
    v_stock INTEGER;
BEGIN
    IF NEW.product_id <> OLD.product_id OR NEW.quantity > OLD.quantity THEN
        SELECT quantity INTO v_stock
        FROM products
        WHERE product_id = NEW.product_id
        FOR UPDATE;

        IF NEW.product_id = OLD.product_id
           AND v_stock < (NEW.quantity - OLD.quantity) THEN
            RAISE EXCEPTION 'Нельзя увеличить продажу: на складе только % единиц', v_stock
                USING ERRCODE = 'check_violation';
        END IF;

        IF NEW.product_id <> OLD.product_id AND v_stock < NEW.quantity THEN
            RAISE EXCEPTION 'Недостаточно товара на складе. Доступно: %, запрошено: %',
                v_stock, NEW.quantity
                USING ERRCODE = 'check_violation';
        END IF;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_before_update_sale
BEFORE UPDATE ON sale
FOR EACH ROW EXECUTE FUNCTION check_sale_update_stock();

CREATE OR REPLACE FUNCTION recalc_cheque_totals(p_cheque_id INTEGER)
RETURNS VOID AS $$
DECLARE
    v_cost NUMERIC(12, 2);
BEGIN
    SELECT COALESCE(SUM(s.quantity * p.price), 0)
    INTO v_cost
    FROM sale s
    JOIN products p ON p.product_id = s.product_id
    WHERE s.cheque_id = p_cheque_id;

    UPDATE cheques
    SET cost_before_discount = v_cost,
        total_amount = GREATEST(v_cost - discount_amount, 0)
    WHERE cheque_id = p_cheque_id;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION update_inventory_on_sale()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        UPDATE products
        SET quantity = quantity - NEW.quantity
        WHERE product_id = NEW.product_id;

        PERFORM recalc_cheque_totals(NEW.cheque_id);
        RETURN NEW;

    ELSIF TG_OP = 'DELETE' THEN
        UPDATE products
        SET quantity = quantity + OLD.quantity
        WHERE product_id = OLD.product_id;

        PERFORM recalc_cheque_totals(OLD.cheque_id);
        RETURN OLD;

    ELSE
        UPDATE products
        SET quantity = quantity + OLD.quantity
        WHERE product_id = OLD.product_id;

        UPDATE products
        SET quantity = quantity - NEW.quantity
        WHERE product_id = NEW.product_id;

        PERFORM recalc_cheque_totals(OLD.cheque_id);
        IF NEW.cheque_id <> OLD.cheque_id THEN
            PERFORM recalc_cheque_totals(NEW.cheque_id);
        END IF;
        RETURN NEW;
    END IF;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_after_sale_inventory
AFTER INSERT OR UPDATE OR DELETE ON sale
FOR EACH ROW EXECUTE FUNCTION update_inventory_on_sale();

CREATE OR REPLACE FUNCTION recalc_cheque_after_discount()
RETURNS TRIGGER AS $$
BEGIN
    NEW.total_amount := GREATEST(NEW.cost_before_discount - NEW.discount_amount, 0);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_before_update_cheque_discount
BEFORE UPDATE OF discount_amount ON cheques
FOR EACH ROW EXECUTE FUNCTION recalc_cheque_after_discount();

CREATE OR REPLACE FUNCTION check_price_update_during_promo()
RETURNS TRIGGER AS $$
BEGIN
    IF OLD.price IS DISTINCT FROM NEW.price AND EXISTS (
        SELECT 1
        FROM product_on_sale pos
        JOIN promotions p ON pos.promotion_id = p.promotion_id
        WHERE pos.product_id = NEW.product_id
          AND CURRENT_DATE BETWEEN p.start_date AND p.final_date
    ) THEN
        RAISE EXCEPTION 'Нельзя изменить цену товара «%»: он участвует в активной акции',
            NEW.name_of_product
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_before_update_product_price
BEFORE UPDATE ON products
FOR EACH ROW EXECUTE FUNCTION check_price_update_during_promo();

CREATE OR REPLACE FUNCTION check_employee_deletion()
RETURNS TRIGGER AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM delivery
        WHERE employee_id = OLD.employee_id
          AND status IN ('ожидает', 'в пути')
    ) THEN
        RAISE EXCEPTION 'Невозможно удалить сотрудника: у него есть незавершённые доставки'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN OLD;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_before_delete_employee
BEFORE DELETE ON employees
FOR EACH ROW EXECUTE FUNCTION check_employee_deletion();

CREATE OR REPLACE FUNCTION check_supplier_deletion()
RETURNS TRIGGER AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM purchases
        WHERE supplier_id = OLD.supplier_id
          AND date_of_purchase >= CURRENT_DATE
    ) THEN
        RAISE EXCEPTION 'Нельзя удалить поставщика: есть закупки на будущие даты'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN OLD;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_before_delete_supplier
BEFORE DELETE ON suppliers
FOR EACH ROW EXECUTE FUNCTION check_supplier_deletion();

CREATE OR REPLACE FUNCTION cancel_delivery_on_cheque_cancel()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.is_cancelled = TRUE AND OLD.is_cancelled = FALSE THEN
        UPDATE delivery
        SET status = 'отменено'
        WHERE cheque_id = NEW.cheque_id
          AND status IN ('ожидает', 'в пути');
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_after_cheque_cancel_delivery
AFTER UPDATE OF is_cancelled ON cheques
FOR EACH ROW EXECUTE FUNCTION cancel_delivery_on_cheque_cancel();

CREATE OR REPLACE FUNCTION accrue_client_bonuses()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.client_id IS NOT NULL THEN
        UPDATE clients
        SET amount_of_purchases = amount_of_purchases + 1
        WHERE client_id = NEW.client_id;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_after_cheque_insert_bonus
AFTER INSERT ON cheques
FOR EACH ROW EXECUTE FUNCTION accrue_client_bonuses();

CREATE OR REPLACE VIEW view_low_stock AS
SELECT product_id, name_of_product, price, quantity
FROM products
WHERE quantity < 10;

CREATE OR REPLACE VIEW view_employee_revenue AS
SELECT e.employee_id,
       e.full_name,
       e.post,
       COUNT(c.cheque_id)                AS cheques_count,
       COALESCE(SUM(c.total_amount), 0)  AS total_revenue
FROM employees e
LEFT JOIN cheques c
       ON c.employee_id = e.employee_id
      AND c.is_cancelled = FALSE
WHERE e.post IN ('Продавец-консультант', 'Кассир', 'Администратор')
GROUP BY e.employee_id, e.full_name, e.post;

CREATE OR REPLACE VIEW view_bouquet_composition AS
SELECT b.product_id                AS bouquet_id,
       p_b.name_of_product         AS bouquet_name,
       f.product_id                AS flower_id,
       p_f.name_of_product         AS flower_name,
       f.color,
       c.quantity_of_flowers_in_bouquet
FROM bouquets b
JOIN products p_b ON p_b.product_id = b.product_id
JOIN composition_of_bouquets c ON c.bouquet_id = b.product_id
JOIN flowers f ON f.product_id = c.flower_id
JOIN products p_f ON p_f.product_id = f.product_id;

CREATE OR REPLACE VIEW view_purchase_intake AS
SELECT p.supplier_id,
       pr.name_of_product,
       pr.price,
       p.quantity,
       p.date_of_purchase
FROM purchases p
JOIN products pr ON pr.product_id = p.product_id;

CREATE OR REPLACE FUNCTION fn_instead_insert_purchase_intake()
RETURNS TRIGGER AS $$
DECLARE
    v_product_id INTEGER;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM suppliers WHERE supplier_id = NEW.supplier_id) THEN
        RAISE EXCEPTION 'Поставщик с номером % не найден', NEW.supplier_id
            USING ERRCODE = 'foreign_key_violation';
    END IF;

    SELECT product_id INTO v_product_id
    FROM products
    WHERE name_of_product = NEW.name_of_product
    LIMIT 1;

    IF v_product_id IS NULL THEN
        INSERT INTO products (name_of_product, price, quantity)
        VALUES (NEW.name_of_product, NEW.price, 0)
        RETURNING product_id INTO v_product_id;
    ELSE
        IF EXISTS (
            SELECT 1 FROM products
            WHERE product_id = v_product_id
              AND price <> NEW.price
        ) THEN
            RAISE EXCEPTION 'Цена товара «%» уже установлена и отличается от указанной', NEW.name_of_product
                USING ERRCODE = 'check_violation';
        END IF;
    END IF;

    INSERT INTO purchases (product_id, supplier_id, date_of_purchase, quantity)
    VALUES (v_product_id, NEW.supplier_id, NEW.date_of_purchase, NEW.quantity);

    UPDATE products
    SET quantity = quantity + NEW.quantity
    WHERE product_id = v_product_id;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_instead_insert_purchase_intake
INSTEAD OF INSERT ON view_purchase_intake
FOR EACH ROW EXECUTE FUNCTION fn_instead_insert_purchase_intake();

CREATE OR REPLACE VIEW view_client_deletion AS
SELECT client_id, full_name FROM clients;

CREATE OR REPLACE FUNCTION fn_instead_delete_client()
RETURNS TRIGGER AS $$
BEGIN
    UPDATE clients
    SET full_name = 'Удалённый клиент',
        discount = 0
    WHERE client_id = OLD.client_id;
    RETURN OLD;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_instead_delete_client
INSTEAD OF DELETE ON view_client_deletion
FOR EACH ROW EXECUTE FUNCTION fn_instead_delete_client();

CREATE OR REPLACE VIEW view_delivery_status AS
SELECT id, status, actual_time FROM delivery;

CREATE OR REPLACE FUNCTION fn_instead_update_delivery_status()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.status = 'доставлено' AND OLD.status <> 'доставлено' THEN
        UPDATE delivery
        SET status = NEW.status,
            actual_time = CURRENT_TIMESTAMP
        WHERE id = NEW.id;
    ELSE
        UPDATE delivery
        SET status = NEW.status
        WHERE id = NEW.id;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_instead_update_delivery
INSTEAD OF UPDATE ON view_delivery_status
FOR EACH ROW EXECUTE FUNCTION fn_instead_update_delivery_status();

CREATE OR REPLACE VIEW view_employees_base AS
SELECT employee_id, full_name, post, hourly_rate, phone
FROM employees
WHERE post IN ('Продавец-консультант', 'Кассир', 'Администратор');

CREATE OR REPLACE VIEW view_employees_local AS
SELECT * FROM view_employees_base
WHERE hourly_rate >= 500
WITH LOCAL CHECK OPTION;

CREATE OR REPLACE VIEW view_employees_cascaded AS
SELECT * FROM view_employees_base
WHERE hourly_rate >= 500
WITH CASCADED CHECK OPTION;

CREATE OR REPLACE FUNCTION calculate_shop_revenue(
    p_date_from TIMESTAMP,
    p_date_to   TIMESTAMP
)
RETURNS TABLE (
    sale_date     DATE,
    total_revenue NUMERIC(14, 2),
    total_cheques BIGINT,
    avg_cheque    NUMERIC(14, 2)
)
LANGUAGE plpgsql STABLE
SET search_path = public, pg_temp
AS $$
BEGIN
    IF p_date_from IS NULL OR p_date_to IS NULL THEN
        RAISE EXCEPTION 'Параметры дат не могут быть пустыми'
            USING ERRCODE = 'null_value_not_allowed';
    END IF;

    IF p_date_from >= p_date_to THEN
        RAISE EXCEPTION 'Дата начала должна быть меньше даты окончания'
            USING ERRCODE = 'invalid_parameter_value';
    END IF;

    RETURN QUERY
    SELECT c.date_of_sale::DATE,
           COALESCE(SUM(c.total_amount), 0)::NUMERIC(14, 2),
           COUNT(c.cheque_id),
           COALESCE(ROUND(AVG(c.total_amount), 2), 0)::NUMERIC(14, 2)
    FROM cheques c
    WHERE c.date_of_sale >= p_date_from
      AND c.date_of_sale <  p_date_to
      AND c.is_cancelled = FALSE
    GROUP BY c.date_of_sale::DATE
    ORDER BY c.date_of_sale::DATE;
END;
$$;

CREATE OR REPLACE FUNCTION get_stock_reorder_report(
    p_lookback_days INTEGER DEFAULT 14,
    p_reorder_days  INTEGER DEFAULT 7
)
RETURNS TABLE (
    product_id            INTEGER,
    name_of_product       VARCHAR(50),
    current_quantity      INTEGER,
    avg_daily_consumption NUMERIC(10, 3),
    days_until_stockout   NUMERIC(10, 2),
    needs_reorder         BOOLEAN
)
LANGUAGE plpgsql STABLE
SET search_path = public, pg_temp
AS $$
BEGIN
    IF p_lookback_days <= 0 OR p_reorder_days <= 0 THEN
        RAISE EXCEPTION 'Параметры должны быть положительными'
            USING ERRCODE = 'invalid_parameter_value';
    END IF;

    RETURN QUERY
    WITH consumed AS (
        SELECT s.product_id, SUM(s.quantity) AS qty
        FROM sale s
        WHERE s.date_of_sale >= CURRENT_DATE - p_lookback_days
        GROUP BY s.product_id
    )
    SELECT p.product_id,
           p.name_of_product,
           p.quantity,
           ROUND(COALESCE(c.qty, 0)::NUMERIC / p_lookback_days, 3),
           CASE
               WHEN COALESCE(c.qty, 0) = 0 THEN NULL
               ELSE ROUND(
                   p.quantity::NUMERIC
                   / (COALESCE(c.qty, 0)::NUMERIC / p_lookback_days), 2
               )
           END,
           COALESCE(c.qty, 0) > 0
           AND p.quantity::NUMERIC / (COALESCE(c.qty, 0)::NUMERIC / p_lookback_days)
               < p_reorder_days
    FROM products p
    LEFT JOIN consumed c ON c.product_id = p.product_id
    ORDER BY p.product_id;
END;
$$;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'sale_item') THEN
        CREATE TYPE sale_item AS (product_id INTEGER, quantity INTEGER);
    END IF;
END
$$;

CREATE TYPE cheque_calculation_result AS (
    base_total      NUMERIC(14, 2),
    client_discount NUMERIC(14, 2),
    promo_discount  NUMERIC(14, 2),
    sum_discount    NUMERIC(14, 2),
    final_total     NUMERIC(14, 2),
    items_count     INTEGER
);

CREATE OR REPLACE FUNCTION calculate_cheque_detailed(
    p_client_id INTEGER,
    p_items     sale_item[]
)
RETURNS cheque_calculation_result
LANGUAGE plpgsql STABLE
SET search_path = public, pg_temp
AS $$
DECLARE
    v_res        cheque_calculation_result;
    v_base       NUMERIC(14, 2) := 0;
    v_client_disc NUMERIC(14, 2) := 0;
    v_promo_disc NUMERIC(14, 2) := 0;
    v_sum_disc   NUMERIC(14, 2) := 0;
    v_item       sale_item;
    v_price      NUMERIC(12, 2);
    v_count      INTEGER := 0;
    v_missing    TEXT := '';
    v_promo_pct  NUMERIC(5, 2);
    v_item_total NUMERIC(14, 2);
BEGIN
    IF p_items IS NULL OR array_length(p_items, 1) IS NULL THEN
        RAISE EXCEPTION 'Корзина пуста'
            USING ERRCODE = 'invalid_parameter_value';
    END IF;

    FOREACH v_item IN ARRAY p_items LOOP
        IF v_item.product_id IS NULL OR v_item.quantity IS NULL THEN
            RAISE EXCEPTION 'Позиция содержит пустые значения'
                USING ERRCODE = 'null_value_not_allowed';
        END IF;

        IF v_item.quantity <= 0 THEN
            RAISE EXCEPTION 'Количество товара % должно быть больше нуля', v_item.product_id
                USING ERRCODE = 'numeric_value_out_of_range';
        END IF;

        SELECT price INTO v_price
        FROM products
        WHERE product_id = v_item.product_id;

        IF NOT FOUND THEN
            v_missing := v_missing || format(' %s;', v_item.product_id);
            CONTINUE;
        END IF;

        v_item_total := v_price * v_item.quantity;
        v_base := v_base + v_item_total;
        v_count := v_count + 1;

        SELECT MAX(p.discount) INTO v_promo_pct
        FROM product_on_sale pos
        JOIN promotions p ON p.promotion_id = pos.promotion_id
        WHERE pos.product_id = v_item.product_id
          AND CURRENT_DATE BETWEEN p.start_date AND p.final_date;

        IF v_promo_pct IS NOT NULL AND v_promo_pct > 0 THEN
            v_promo_disc := v_promo_disc + ROUND(v_item_total * (v_promo_pct / 100.0), 2);
        END IF;
    END LOOP;

    IF v_missing <> '' THEN
        RAISE EXCEPTION 'Товары не найдены:%', v_missing
            USING ERRCODE = 'foreign_key_violation';
    END IF;

    v_base := ROUND(v_base, 2);

    IF p_client_id IS NOT NULL THEN
        PERFORM 1 FROM clients WHERE client_id = p_client_id;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Клиент с номером % не найден', p_client_id
                USING ERRCODE = 'foreign_key_violation';
        END IF;

        SELECT ROUND(LEAST(GREATEST(COALESCE(discount, 0), 0), 100) / 100.0 * v_base, 2)
        INTO v_client_disc
        FROM clients
        WHERE client_id = p_client_id;

        v_client_disc := COALESCE(v_client_disc, 0);
    END IF;

    v_sum_disc := ROUND(v_client_disc + v_promo_disc, 2);

    IF v_sum_disc > v_base THEN
        IF v_sum_disc > 0 THEN
            v_client_disc := ROUND(v_client_disc * v_base / v_sum_disc, 2);
            v_promo_disc  := ROUND(v_promo_disc  * v_base / v_sum_disc, 2);
        END IF;
        v_sum_disc := v_base;

        IF v_client_disc + v_promo_disc <> v_sum_disc THEN
            v_promo_disc := v_sum_disc - v_client_disc;
        END IF;
    END IF;

    v_res.base_total      := v_base;
    v_res.client_discount := v_client_disc;
    v_res.promo_discount  := v_promo_disc;
    v_res.sum_discount    := v_sum_disc;
    v_res.final_total     := ROUND(GREATEST(v_base - v_sum_disc, 0), 2);
    v_res.items_count     := v_count;

    RETURN v_res;
END;
$$;

CREATE OR REPLACE FUNCTION get_clients_summary(
    p_date_from          TIMESTAMP,
    p_date_to            TIMESTAMP,
    p_regular_min_cheques INTEGER DEFAULT 3,
    p_vip_min_total      NUMERIC DEFAULT 10000
)
RETURNS TABLE (
    client_id    INTEGER,
    client_name  TEXT,
    cheques_count BIGINT,
    total_spent  NUMERIC(14, 2),
    avg_cheque   NUMERIC(14, 2),
    segment      TEXT
)
LANGUAGE plpgsql STABLE
SET search_path = public, pg_temp
AS $$
BEGIN
    IF p_date_from >= p_date_to THEN
        RAISE EXCEPTION 'Дата начала должна быть меньше даты окончания'
            USING ERRCODE = 'invalid_parameter_value';
    END IF;

    RETURN QUERY
    SELECT c.client_id,
           c.full_name::TEXT,
           COUNT(ch.cheque_id),
           COALESCE(SUM(ch.total_amount), 0)::NUMERIC(14, 2),
           COALESCE(ROUND(AVG(ch.total_amount), 2), 0)::NUMERIC(14, 2),
           CASE
               WHEN COALESCE(SUM(ch.total_amount), 0) >= p_vip_min_total THEN 'Ценный клиент'
               WHEN COUNT(ch.cheque_id) >= p_regular_min_cheques THEN 'Обычный клиент'
               ELSE 'Редкий клиент'
           END
    FROM clients c
    LEFT JOIN cheques ch
           ON ch.client_id = c.client_id
          AND ch.date_of_sale >= p_date_from
          AND ch.date_of_sale <  p_date_to
          AND ch.is_cancelled = FALSE
    GROUP BY c.client_id, c.full_name
    ORDER BY 4 DESC;
END;
$$;

CREATE OR REPLACE FUNCTION get_employee_sales_report(
    p_date_from TIMESTAMP,
    p_date_to   TIMESTAMP
)
RETURNS TABLE (
    employee_id   INTEGER,
    employee_name VARCHAR(100),
    total_cheques BIGINT,
    total_revenue NUMERIC(14, 2),
    avg_cheque    NUMERIC(14, 2)
)
LANGUAGE plpgsql STABLE
SET search_path = public, pg_temp
AS $$
BEGIN
    IF p_date_from >= p_date_to THEN
        RAISE EXCEPTION 'Дата начала должна быть меньше даты окончания'
            USING ERRCODE = 'invalid_parameter_value';
    END IF;

    RETURN QUERY
    SELECT e.employee_id,
           e.full_name::VARCHAR(100),
           COUNT(ch.cheque_id),
           COALESCE(SUM(ch.total_amount), 0)::NUMERIC(14, 2),
           COALESCE(ROUND(AVG(ch.total_amount), 2), 0)::NUMERIC(14, 2)
    FROM employees e
    LEFT JOIN cheques ch
           ON ch.employee_id = e.employee_id
          AND ch.date_of_sale >= p_date_from
          AND ch.date_of_sale <  p_date_to
          AND ch.is_cancelled = FALSE
    GROUP BY e.employee_id, e.full_name
    ORDER BY 4 DESC, e.full_name;
END;
$$;
