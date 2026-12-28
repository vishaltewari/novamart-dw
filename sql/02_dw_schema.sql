-- ============================================================
-- NovaMart Data Warehouse Schema (OLAP - Star Schema)
-- File: sql/02_dw_schema.sql
-- ============================================================

CREATE DATABASE IF NOT EXISTS novamart_dw;
USE novamart_dw;

-- Drop Fact table first to satisfy foreign key constraints
DROP TABLE IF EXISTS Fact_Sales;
DROP TABLE IF EXISTS Dim_Date;
DROP TABLE IF EXISTS Dim_Customer;
DROP TABLE IF EXISTS Dim_Product;
DROP TABLE IF EXISTS Dim_Store;

-- 1. Dim_Date (Calendar Dimension)
CREATE TABLE Dim_Date (
    date_key   INT         PRIMARY KEY,   -- YYYYMMDD integer format
    full_date  DATE        NOT NULL UNIQUE,
    day        TINYINT     NOT NULL,
    month      TINYINT     NOT NULL,
    quarter    TINYINT     NOT NULL,
    year       SMALLINT    NOT NULL,
    is_weekend BOOLEAN     NOT NULL
) ENGINE=InnoDB;

-- 2. Dim_Customer (SCD Type 2 enabled)
CREATE TABLE Dim_Customer (
    customer_key   INT AUTO_INCREMENT PRIMARY KEY, -- Surrogate Key
    customer_id    INT          NOT NULL,          -- Operational Natural Key
    full_name      VARCHAR(150) NOT NULL,
    email          VARCHAR(150) NOT NULL,
    city           VARCHAR(100) NOT NULL,
    loyalty_tier   VARCHAR(50)  NOT NULL,
    signup_date    DATE         NOT NULL,
    -- SCD Type 2 Tracking Columns
    effective_date DATE         NOT NULL,
    end_date       DATE         NULL,
    is_current     BOOLEAN      NOT NULL DEFAULT TRUE,
    INDEX idx_dim_customer_natural (customer_id),
    INDEX idx_dim_customer_current (customer_id, is_current)
) ENGINE=InnoDB;

-- 3. Dim_Product (Denormalized with Category)
CREATE TABLE Dim_Product (
    product_key   INT AUTO_INCREMENT PRIMARY KEY, -- Surrogate Key
    product_id    INT          NOT NULL UNIQUE,   -- Operational Natural Key
    product_name  VARCHAR(150) NOT NULL,
    category_name VARCHAR(100) NOT NULL,
    unit_price    DECIMAL(10,2) NOT NULL,
    INDEX idx_dim_product_natural (product_id)
) ENGINE=InnoDB;

-- 4. Dim_Store
CREATE TABLE Dim_Store (
    store_key  INT AUTO_INCREMENT PRIMARY KEY, -- Surrogate Key
    store_id   INT          NOT NULL UNIQUE,   -- Operational Natural Key
    store_name VARCHAR(100) NOT NULL,
    city       VARCHAR(100) NOT NULL,
    region     VARCHAR(50)  NOT NULL,
    manager    VARCHAR(100) NOT NULL,
    store_type VARCHAR(50)  NOT NULL,
    INDEX idx_dim_store_natural (store_id)
) ENGINE=InnoDB;

-- 5. Fact_Sales
CREATE TABLE Fact_Sales (
    sales_key       INT AUTO_INCREMENT PRIMARY KEY, -- Surrogate Key
    order_id        INT           NOT NULL,
    order_item_id   INT           NOT NULL UNIQUE,
    date_key        INT           NOT NULL,
    customer_key    INT           NOT NULL,
    product_key     INT           NOT NULL,
    store_key       INT           NOT NULL,
    quantity_sold   INT           NOT NULL,
    unit_price      DECIMAL(10,2) NOT NULL,
    discount_amount DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    total_revenue   DECIMAL(12,2) NOT NULL,
    CONSTRAINT fk_fact_date
        FOREIGN KEY (date_key) REFERENCES Dim_Date(date_key),
    CONSTRAINT fk_fact_customer
        FOREIGN KEY (customer_key) REFERENCES Dim_Customer(customer_key),
    CONSTRAINT fk_fact_product
        FOREIGN KEY (product_key) REFERENCES Dim_Product(product_key),
    CONSTRAINT fk_fact_store
        FOREIGN KEY (store_key) REFERENCES Dim_Store(store_key),
    -- Indexes on all Foreign Keys for optimal join performance
    INDEX idx_fact_date     (date_key),
    INDEX idx_fact_customer (customer_key),
    INDEX idx_fact_product  (product_key),
    INDEX idx_fact_store    (store_key)
) ENGINE=InnoDB;