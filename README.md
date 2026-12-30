# NovaMart Retail Sales & Inventory Data Warehouse Pipeline

An end-to-end **Operational-to-Analytical (OLTP → OLAP) Data Pipeline** built with **MySQL**, **Python (OOP)**, and **Git/GitHub**. It models NovaMart's 3NF transactional database, designs a Star Schema data warehouse with SCD Type 2 tracking, cleans and migrates messy retail data through a modular ETL pipeline, and runs analytical SQL queries for executive reporting.

---

## Architecture Diagrams

### Operational Database (OLTP — 3NF)
![NovaMart OLTP EER Diagram](docs/oltp_eer_diagram.png)

### Data Warehouse (OLAP — Star Schema)
![NovaMart DW Star Schema](docs/dw_star_schema.png)

---

## Repository Structure

```text
novamart-dw-pipeline/
├── docs/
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