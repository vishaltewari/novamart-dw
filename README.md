# NovaMart Retail Sales & Inventory Data Warehouse Pipeline

An end-to-end **Operational-to-Analytical (OLTP → OLAP) Data Pipeline** built with **MySQL**, **Python (OOP)**, and **Git/GitHub**. It models NovaMart's 3NF transactional database, designs a Star Schema data warehouse with **SCD Type 2** tracking, cleans and migrates messy retail data through a modular ETL pipeline, and runs analytical SQL queries for executive reporting.

---

## System Architecture

![NovaMart System Architecture](docs/architecture_diagram.png)

### Operational Database (OLTP — 3NF)
![NovaMart OLTP EER Diagram](docs/oltp_eer_diagram.png)

### Data Warehouse (OLAP — Star Schema)
![NovaMart DW Star Schema](docs/dw_star_schema.png)

---

## Repository Structure

```text
novamart-dw-pipeline/
├── docs/
│   ├── architecture_diagram.png
│   ├── oltp_eer_diagram.png
│   └── dw_star_schema.png
├── scripts/
│   └── generate_data.py
├── sql/
│   ├── 01_oltp_schema.sql
│   ├── 02_dw_schema.sql
│   └── 03_analytics_queries.sql
├── src/
│   ├── __init__.py
│   ├── db_manager.py
│   ├── base_etl.py
│   ├── dimension_etl.py
│   ├── fact_etl.py
│   └── main.py
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Setup Instructions (From Scratch)

### Prerequisites
- **Python 3.10+**
- **MySQL 8.0+** server running locally
- **MySQL Workbench** (recommended for running SQL scripts and inspecting results)
- **Git**

### 1. Clone the Repository
```bash
git clone [https://github.com/](https://github.com/)<your-username>/novamart-dw-pipeline.git
cd novamart-dw-pipeline
```

### 2. Create & Activate a Virtual Environment
```bash
python -m venv venv

# Windows (PowerShell):
.\venv\Scripts\Activate.ps1

# Windows (CMD):
venv\Scripts\activate.bat

# macOS / Linux:
source venv/bin/activate
```

### 3. Install Python Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables
Copy `.env.example` to `.env`:
```bash
# macOS / Linux / Git Bash:
cp .env.example .env

# Windows (PowerShell):
Copy-Item .env.example .env
```
Open `.env` and fill in your local MySQL credentials:
```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=your_mysql_user
DB_PASSWORD=your_mysql_password
OLTP_DB=novamart_oltp
DW_DB=novamart_dw
```
*(Note: `.env` is ignored by Git so credentials are never committed.)*

### 5. Create the MySQL Schemas
Open **MySQL Workbench**, connect to your local MySQL server, and run these two scripts in order:
1. `sql/01_oltp_schema.sql` — creates `novamart_oltp` (6 normalized 3NF tables)
2. `sql/02_dw_schema.sql` — creates `novamart_dw` (Star Schema with `Fact_Sales` and 4 dimensions)

### 6. Generate Synthetic Operational Data
```bash
python scripts/generate_data.py
```
Populates `novamart_oltp` using fixed seeds (`42`) with intentional data quality anomalies to test the ETL pipeline:
- ~8% `NULL` customer emails
- ~10% inconsistent casing & leading/trailing whitespace
- ~3% duplicate customer records
- ~2% negative `discount_amount` values

### 7. Run the OOP Python ETL Pipeline
```bash
python src/main.py
```
Runs in strict dependency order (`DateETL` → `StoreETL` → `ProductETL` → `CustomerETL` → `SalesETL`), cleanses anomalies, maps operational IDs to surrogate keys, handles **SCD Type 2** updates on `Dim_Customer`, loads `novamart_dw`, and writes execution metrics to `etl_pipeline.log`.

### 8. Run Analytical SQL Queries
Open `sql/03_analytics_queries.sql` in **MySQL Workbench** against `novamart_dw` and execute to generate:
1. **Monthly Revenue Growth** (MoM % via `LAG()`)
2. **Top 3 Regional Products per Category** (CTE + `DENSE_RANK()`)
3. **Customer Spending Tiers** (`Gold`, `Silver`, `Bronze` via `CASE`)
4. **Weekend vs. Weekday Performance** (Order Volume, Units Sold, Revenue, AOV)

### 9. Verify SCD Type 1 In-Place Updates (Optional)
Non-analytical attributes (`full_name` and `email`) use **SCD Type 1** to overwrite existing values in place without creating duplicate historical rows:

1. Update **only** `full_name` or `email` in `novamart_oltp.Customers`:
   ```sql
   UPDATE novamart_oltp.Customers
   SET full_name = 'SCD1 Test Name',
       email = 'scd1.test@example.com'
   WHERE customer_id = 1;
2. Re-run `python src/main.py`.
3. Query `novamart_dw.Dim_Customer`:
   ```sql
   SELECT customer_key, customer_id, full_name, city, loyalty_tier,
       effective_date, end_date, is_current
   FROM novamart_dw.Dim_Customer
   WHERE customer_id = 1
   ORDER BY customer_key;
   ```
   You will see the updated full_name and email on the existing active row (`is_current = 1`) with the same customer_key and no new historical row created.

### 10. Verify SCD Type 2 History Tracking (Optional)
1. Update a customer's `city` or `loyalty_tier` in `novamart_oltp.Customers`:
   ```sql
   UPDATE novamart_oltp.Customers
   SET city = 'Mumbai', loyalty_tier = 'Gold'
   WHERE customer_id = 1;
   ```
2. Re-run `python src/main.py`.
3. Query `novamart_dw.Dim_Customer`:
   ```sql
   SELECT customer_key, customer_id, full_name, city, loyalty_tier,
          effective_date, end_date, is_current
   FROM novamart_dw.Dim_Customer
   WHERE customer_id = 1
   ORDER BY customer_key;
   ```
   You will see both the closed historical row (`is_current = 0`) and the new active row (`is_current = 1`).