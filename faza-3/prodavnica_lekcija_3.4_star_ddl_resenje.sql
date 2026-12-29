-- =====================================================================
-- Lekcija 3.4 (blok 2) — RESENJE: DDL star sheme za prodavnicu
-- Pogledaj tek kad sam probas zadatak 2.
--
-- GRAIN: jedan red u fact_sales = jedna isporucena stavka porudzbine.
-- Prvo dimenzije, pa fact, jer fact ima strane kljuceve ka njima.
-- =====================================================================

DROP SCHEMA IF EXISTS dwh CASCADE;
CREATE SCHEMA dwh;

-- KADA
CREATE TABLE dwh.dim_date (
    date_key     INTEGER      PRIMARY KEY,          -- 20230101 = 1. 1. 2023.
    full_date    DATE         NOT NULL UNIQUE,
    year         INTEGER      NOT NULL,
    quarter      INTEGER      NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    month        INTEGER      NOT NULL CHECK (month BETWEEN 1 AND 12),
    month_name   VARCHAR(12)  NOT NULL,
    day_of_week  INTEGER      NOT NULL CHECK (day_of_week BETWEEN 1 AND 7),   -- 1 = ponedeljak
    is_weekend   BOOLEAN      NOT NULL
);

INSERT INTO dwh.dim_date (date_key, full_date, year, quarter, month, month_name, day_of_week, is_weekend)
SELECT to_char(d, 'YYYYMMDD')::int,
       d::date,
       EXTRACT(YEAR    FROM d),
       EXTRACT(QUARTER FROM d),
       EXTRACT(MONTH   FROM d),
       (ARRAY['januar', 'februar', 'mart', 'april', 'maj', 'jun', 'jul',
              'avgust', 'septembar', 'oktobar', 'novembar', 'decembar'])[EXTRACT(MONTH FROM d)::int],
       EXTRACT(ISODOW FROM d),
       EXTRACT(ISODOW FROM d) IN (6, 7)
FROM generate_series(TIMESTAMP '2023-01-01', TIMESTAMP '2026-12-31', INTERVAL '1 day') AS d;

-- KO
CREATE TABLE dwh.dim_customer (
    customer_key  INTEGER       GENERATED ALWAYS AS IDENTITY PRIMARY KEY,   -- surrogate
    customer_id   INTEGER       NOT NULL,                                   -- prirodni; nije UNIQUE zbog 3.5
    full_name     VARCHAR(100)  NOT NULL,
    city          VARCHAR(50)   NOT NULL
);

-- STA (products + categories spojeni u jednu tabelu: to je star)
CREATE TABLE dwh.dim_product (
    product_key    INTEGER        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id     INTEGER        NOT NULL,
    name           VARCHAR(100)   NOT NULL,
    category       VARCHAR(50)    NOT NULL,
    current_price  NUMERIC(10,2)  NOT NULL CHECK (current_price >= 0)       -- danasnja cena, NE za prihod
);

-- GDE
CREATE TABLE dwh.dim_store (
    store_key   INTEGER      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    store_id    INTEGER      NOT NULL,
    name        VARCHAR(50)  NOT NULL,
    city        VARCHAR(50)  NOT NULL,
    store_type  VARCHAR(10)  NOT NULL CHECK (store_type IN ('online', 'radnja'))
);

-- DOGADJAJ
CREATE TABLE dwh.fact_sales (
    date_key      INTEGER        NOT NULL REFERENCES dwh.dim_date     (date_key),
    customer_key  INTEGER        NOT NULL REFERENCES dwh.dim_customer (customer_key),
    product_key   INTEGER        NOT NULL REFERENCES dwh.dim_product  (product_key),
    store_key     INTEGER        NOT NULL REFERENCES dwh.dim_store    (store_key),
    order_id      INTEGER        NOT NULL,                                  -- degenerisana dimenzija, bez svoje tabele
    quantity      INTEGER        NOT NULL CHECK (quantity > 0),
    unit_price    NUMERIC(10,2)  NOT NULL CHECK (unit_price >= 0),          -- cena u trenutku prodaje
    amount        NUMERIC(12,2)  NOT NULL CHECK (amount = quantity * unit_price),
    PRIMARY KEY (order_id, product_key)                                     -- grain, zapisan kao pravilo
);
