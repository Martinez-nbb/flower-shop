TRUNCATE TABLE app_users, inventory, product_on_sale, delivery, sale,
    cheques, composition_of_bouquets, purchases, additional_products,
    bouquets, flowers, products, promotions, clients, employees, suppliers
RESTART IDENTITY CASCADE;

INSERT INTO suppliers (supplier_id, name_of_supplier, full_name, phone, address) VALUES
(1, 'Цветочная база «Пион»', 'Иванова Марина Алексеевна', '+7 (495) 120-45-67', 'Москва, ул. Садовая, 12'),
(2, 'Флора-Опт', 'Петров Сергей Иванович', '+7 (812) 330-11-22', 'Санкт-Петербург, Цветочный проезд, 5'),
(3, 'Зелёный двор', 'Сидорова Анна Викторовна', '+7 (903) 555-77-88', 'Казань, ул. Луговая, 8');

INSERT INTO employees (employee_id, full_name, post, hourly_rate, phone) VALUES
(1, 'Смирнова Анна Викторовна', 'Флорист', 650.00, '+7 (916) 200-10-01'),
(2, 'Кузнецов Дмитрий Олегович', 'Продавец-консультант', 600.00, '+7 (916) 200-10-02'),
(3, 'Орлова Мария Сергеевна', 'Кассир', 550.00, '+7 (916) 200-10-03'),
(4, 'Волков Игорь Петрович', 'Администратор', 900.00, '+7 (916) 200-10-04'),
(5, 'Зайцева Ольга Ивановна', 'Курьер', 500.00, '+7 (916) 200-10-05'),
(6, 'Морозов Артём Николаевич', 'Уборщик', 400.00, '+7 (916) 200-10-06');

INSERT INTO clients (client_id, full_name, age, gender, amount_of_purchases, discount) VALUES
(1, 'Иванова Елена Владимировна', 34, 'Ж', 0, 5.00),
(2, 'Петров Алексей Николаевич', 41, 'М', 0, 0.00),
(3, 'Соколова Дарья Андреевна', 27, 'Ж', 0, 10.00),
(4, 'Новиков Сергей Павлович', 52, 'М', 0, 3.00),
(5, 'Лебедева Ольга Игоревна', 23, 'Ж', 0, 0.00);

INSERT INTO promotions (promotion_id, start_date, final_date, discount) VALUES
(1, DATE '2026-11-01', DATE '2026-12-31', 10.00),
(2, DATE '2026-09-01', DATE '2026-09-30', 15.00),
(3, DATE '2027-01-01', DATE '2027-01-31', 20.00);

INSERT INTO products (product_id, name_of_product, weight, price, country_of_origin, quantity) VALUES
(1, 'Роза красная 60 см', 0.050, 150.00, 'Россия', 120),
(2, 'Роза белая 60 см', 0.050, 170.00, 'Эквадор', 80),
(3, 'Тюльпан жёлтый', 0.040, 90.00, 'Нидерланды', 150),
(4, 'Хризантема кустовая', 0.080, 120.00, 'Россия', 60),
(5, 'Эустома розовая', 0.060, 220.00, 'Кения', 40),
(6, 'Плёнка упаковочная', NULL, 50.00, 'Россия', 200),
(7, 'Лента атласная', NULL, 30.00, 'Китай', 300),
(8, 'Ваза стеклянная', NULL, 450.00, 'Беларусь', 15),
(9, 'Букет «Нежность»', NULL, 2500.00, 'Россия', 12),
(10, 'Букет «Утро»', NULL, 3200.00, 'Россия', 8),
(11, 'Букет «Осень»', NULL, 2800.00, 'Россия', 5),
(12, 'Корзина «Прованс»', NULL, 4500.00, 'Россия', 3);

INSERT INTO flowers (product_id, expiration_date, color) VALUES
(1, CURRENT_DATE + 10, 'красный'),
(2, CURRENT_DATE + 8,  'белый'),
(3, CURRENT_DATE + 12, 'жёлтый'),
(4, CURRENT_DATE + 14, 'белый'),
(5, CURRENT_DATE + 7,  'розовый');

INSERT INTO bouquets (product_id) VALUES (9), (10), (11), (12);

INSERT INTO additional_products (product_id) VALUES (6), (7), (8);

INSERT INTO purchases (purchase_id, product_id, supplier_id, date_of_purchase, quantity) VALUES
(1, 1, 1, CURRENT_DATE - 20, 100),
(2, 2, 1, CURRENT_DATE - 18, 60),
(3, 3, 2, CURRENT_DATE - 15, 150),
(4, 4, 2, CURRENT_DATE - 12, 50),
(5, 5, 3, CURRENT_DATE - 10, 40),
(6, 6, 3, CURRENT_DATE - 30, 200),
(7, 7, 3, CURRENT_DATE - 30, 300),
(8, 8, 1, CURRENT_DATE - 25, 15);

INSERT INTO composition_of_bouquets (bouquet_id, flower_id, quantity_of_flowers_in_bouquet) VALUES
(9, 2, 5), (9, 5, 3),
(10, 3, 9), (10, 4, 2),
(11, 4, 5), (11, 1, 3),
(12, 2, 7), (12, 4, 3);

INSERT INTO product_on_sale (promotion_id, product_id) VALUES
(1, 1), (1, 3), (2, 9), (3, 10);

INSERT INTO cheques (cheque_id, cost_before_discount, employee_id, date_of_sale, discount_amount, total_amount, client_id) VALUES
(1, 0, 2, CURRENT_TIMESTAMP - INTERVAL '9 days', 0, 0, 1),
(2, 0, 3, CURRENT_TIMESTAMP - INTERVAL '7 days', 0, 0, 2),
(3, 0, 2, CURRENT_TIMESTAMP - INTERVAL '5 days', 0, 0, 3),
(4, 0, 3, CURRENT_TIMESTAMP - INTERVAL '3 days', 0, 0, NULL),
(5, 0, 2, CURRENT_TIMESTAMP - INTERVAL '1 day',  0, 0, 1),
(6, 0, 3, CURRENT_TIMESTAMP - INTERVAL '2 hours', 0, 0, 4);

INSERT INTO sale (sale_id, product_id, quantity, date_of_sale, cheque_id) VALUES
(1, 9, 1,  CURRENT_TIMESTAMP - INTERVAL '9 days', 1),
(2, 6, 1,  CURRENT_TIMESTAMP - INTERVAL '9 days', 1),
(3, 1, 10, CURRENT_TIMESTAMP - INTERVAL '7 days', 2),
(4, 7, 1,  CURRENT_TIMESTAMP - INTERVAL '7 days', 2),
(5, 10, 1, CURRENT_TIMESTAMP - INTERVAL '5 days', 3),
(6, 8, 1,  CURRENT_TIMESTAMP - INTERVAL '5 days', 3),
(7, 3, 15, CURRENT_TIMESTAMP - INTERVAL '3 days', 4),
(8, 11, 1, CURRENT_TIMESTAMP - INTERVAL '1 day',  5),
(9, 6, 2,  CURRENT_TIMESTAMP - INTERVAL '1 day',  5),
(10, 1, 5, CURRENT_TIMESTAMP - INTERVAL '2 hours', 6),
(11, 4, 2, CURRENT_TIMESTAMP - INTERVAL '2 hours', 6);

INSERT INTO delivery (id, cheque_id, employee_id, desired_time, actual_time, status, price, address) VALUES
(1, 1, 5, CURRENT_TIMESTAMP - INTERVAL '9 days', CURRENT_TIMESTAMP - INTERVAL '9 days' + INTERVAL '2 hours', 'доставлено', 500.00, 'Москва, ул. Тверская, 18, кв. 4'),
(2, 3, 5, CURRENT_TIMESTAMP + INTERVAL '1 day', NULL, 'ожидает', 700.00, 'Москва, Ленинский проспект, 42, кв. 15'),
(3, 5, 5, CURRENT_TIMESTAMP + INTERVAL '3 hours', NULL, 'в пути', 600.00, 'Москва, ул. Арбат, 7, кв. 2');

INSERT INTO inventory (verification_id, product_id, date_of_inventory, expected_number, actual_number, employee_id) VALUES
(1, 1, CURRENT_DATE - 2, 110, 105, 1),
(2, 3, CURRENT_DATE - 2, 140, 135, 1),
(3, 6, CURRENT_DATE - 2, 200, 197, 1);

SELECT setval(pg_get_serial_sequence('suppliers', 'supplier_id'), COALESCE(MAX(supplier_id), 1)) FROM suppliers;
SELECT setval(pg_get_serial_sequence('employees', 'employee_id'), COALESCE(MAX(employee_id), 1)) FROM employees;
SELECT setval(pg_get_serial_sequence('clients', 'client_id'), COALESCE(MAX(client_id), 1)) FROM clients;
SELECT setval(pg_get_serial_sequence('promotions', 'promotion_id'), COALESCE(MAX(promotion_id), 1)) FROM promotions;
SELECT setval(pg_get_serial_sequence('products', 'product_id'), COALESCE(MAX(product_id), 1)) FROM products;
SELECT setval(pg_get_serial_sequence('purchases', 'purchase_id'), COALESCE(MAX(purchase_id), 1)) FROM purchases;
SELECT setval(pg_get_serial_sequence('cheques', 'cheque_id'), COALESCE(MAX(cheque_id), 1)) FROM cheques;
SELECT setval(pg_get_serial_sequence('sale', 'sale_id'), COALESCE(MAX(sale_id), 1)) FROM sale;
SELECT setval(pg_get_serial_sequence('delivery', 'id'), COALESCE(MAX(id), 1)) FROM delivery;
SELECT setval(pg_get_serial_sequence('inventory', 'verification_id'), COALESCE(MAX(verification_id), 1)) FROM inventory;
