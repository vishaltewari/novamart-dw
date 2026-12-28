-- ============================================================
-- NovaMart Operational Database Schema (OLTP - 3NF)
-- File: sql/01_oltp_schema.sql
-- ============================================================

CREATE DATABASE IF NOT EXISTS novamart_oltp;
USE novamart_oltp;

-- Drop tables in child-to-parent order for clean re-runs
DROP TABLE IF EXISTS Order_Items;
DROP TABLE IF EXISTS Orders;
DROP TABLE IF EXISTS Products;
DROP TABLE IF EXISTS Customers;
DROP TABLE IF EXISTS Stores;
DROP TABLE IF EXISTS Categories;

-- 1. Categories
CREATE TABLE Categories (
    category_id   INT AUTO_INCREMENT PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL UNIQUE,
    description   VARCHAR(255)
) ENGINE=InnoDB;

-- 2. Stores
CREATE TABLE Stores (
    store_id   INT AUTO_INCREMENT PRIMARY KEY,
    store_name VARCHAR(100) NOT NULL,
    city       VARCHAR(100) NOT NULL,
    region     VARCHAR(50)  NOT NULL,
    manager    VARCHAR(100) NOT NULL,
    store_type VARCHAR(50)  NOT NULL,
    CONSTRAINT chk_store_region CHECK (region IN ('North', 'South', 'East', 'West')),
    CONSTRAINT chk_store_type   CHECK (store_type IN ('Flagship', 'Express', 'Online'))
) ENGINE=InnoDB;

-- 3. Products
CREATE TABLE Products (
    product_id   INT AUTO_INCREMENT PRIMARY KEY,
    product_name VARCHAR(150)  NOT NULL,
    category_id  INT           NOT NULL,
    unit_price   DECIMAL(10,2) NOT NULL,
    CONSTRAINT fk_products_category
        FOREIGN KEY (category_id) REFERENCES Categories(category_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_product_price CHECK (unit_price > 0)
) ENGINE=InnoDB;

-- 4. Customers
-- Note: email allows NULL and is not UNIQUE so intentional messy anomalies
-- (NULL emails, duplicates) can be loaded and cleaned by the Phase 3 ETL.
CREATE TABLE Customers (
    customer_id  INT AUTO_INCREMENT PRIMARY KEY,
    full_name    VARCHAR(150) NOT NULL,
    email        VARCHAR(150) NULL,
    city         VARCHAR(100) NOT NULL,
    loyalty_tier VARCHAR(50)  NOT NULL DEFAULT 'Standard',
    signup_date  DATE         NOT NULL
) ENGINE=InnoDB;

-- 5. Orders
CREATE TABLE Orders (
    order_id    INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT         NOT NULL,
    store_id    INT         NOT NULL,
    order_date  DATE        NOT NULL,
    status      VARCHAR(50) NOT NULL DEFAULT 'Completed',
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES Customers(customer_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_orders_store
        FOREIGN KEY (store_id) REFERENCES Stores(store_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

-- 6. Order_Items
-- Note: discount_amount has no CHECK (>= 0) constraint here so intentional
-- negative discount anomalies can be tested and cleaned in the Phase 3 ETL.
CREATE TABLE Order_Items (
    order_item_id   INT AUTO_INCREMENT PRIMARY KEY,
    order_id        INT           NOT NULL,
    product_id      INT           NOT NULL,
    quantity        INT           NOT NULL,
    unit_price      DECIMAL(10,2) NOT NULL,
    discount_amount DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    CONSTRAINT fk_items_order
        FOREIGN KEY (order_id) REFERENCES Orders(order_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_items_product
        FOREIGN KEY (product_id) REFERENCES Products(product_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_item_qty   CHECK (quantity > 0),
    CONSTRAINT chk_item_price CHECK (unit_price > 0)
) ENGINE=InnoDB;