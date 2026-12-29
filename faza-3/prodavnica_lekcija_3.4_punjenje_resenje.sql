-- =====================================================================
-- Lekcija 3.4 (blok 3) — RESENJE: punjenje star sheme iz oltp u dwh
-- Pokrece se posle: prodavnica_lekcija_3.2.sql,
--                   prodavnica_lekcija_3.4_prodavnice.sql,
--                   prodavnica_lekcija_3.4_star_ddl_resenje.sql (pravi tabele i puni dim_date)
-- Sme da se pokrene vise puta: prvo isprazni tabele, pa ih napuni ispocetka.
-- Traje oko 15 sekundi.
-- =====================================================================

TRUNCATE dwh.fact_sales, dwh.dim_customer, dwh.dim_product, dwh.dim_store RESTART IDENTITY;

-- 1. DIMENZIJE (pre fact tabele, jer ona koristi njihove kljuceve)
INSERT INTO dwh.dim_customer (customer_id, full_name, city)
SELECT customer_id, full_name, city
FROM oltp.customers
ORDER BY customer_id;

INSERT INTO dwh.dim_product (product_id, name, category, current_price)
SELECT p.product_id, p.name, c.name, p.price
FROM oltp.products   AS p
JOIN oltp.categories AS c ON c.category_id = p.category_id
ORDER BY p.product_id;

INSERT INTO dwh.dim_store (store_id, name, city, store_type)
SELECT store_id, name, city, store_type
FROM oltp.stores
ORDER BY store_id;

-- 2. FACT: svaki ID iz aplikacije prevodi se u kljuc iz warehouse-a (key lookup)
INSERT INTO dwh.fact_sales (date_key, customer_key, product_key, store_key, order_id, quantity, unit_price, amount)
SELECT to_char(o.order_date, 'YYYYMMDD')::int,
       dc.customer_key,
       dp.product_key,
       ds.store_key,
       o.order_id,
       oi.quantity,
       oi.unit_price,
       oi.quantity * oi.unit_price
FROM oltp.order_items AS oi
JOIN oltp.orders      AS o  ON o.order_id     = oi.order_id
JOIN dwh.dim_customer AS dc ON dc.customer_id = o.customer_id
JOIN dwh.dim_product  AS dp ON dp.product_id  = oi.product_id
JOIN dwh.dim_store    AS ds ON ds.store_id    = o.store_id
WHERE o.status = 'delivered';

-- 3. PROVERA: oba reda moraju da budu ista (712606 redova, prihod 22080023380.00)
SELECT 'oltp' AS izvor, COUNT(*) AS redova, SUM(oi.quantity * oi.unit_price) AS prihod
FROM oltp.order_items AS oi
JOIN oltp.orders      AS o ON o.order_id = oi.order_id
WHERE o.status = 'delivered'
UNION ALL
SELECT 'dwh', COUNT(*), SUM(amount)
FROM dwh.fact_sales;
