from datetime import date
import pandas as pd

from src.base_etl import BaseETL
from src.db_manager import TransformationError


class DateETL(BaseETL):
    """Pre-populates Dim_Date for the full calendar range of orders."""

    def __init__(self, db_manager, logger, start_date="2025-01-01", end_date="2027-12-31"):
        super().__init__(db_manager, logger)
        self.start_date = start_date
        self.end_date = end_date

    def extract(self):
        dates = pd.date_range(start=self.start_date, end=self.end_date, freq="D")
        self.rows_extracted = len(dates)
        return dates

    def transform(self, dates):
        records = []
        for dt in dates:
            date_key = int(dt.strftime("%Y%m%d"))
            records.append((
                date_key,
                dt.date(),
                dt.day,
                dt.month,
                (dt.month - 1) // 3 + 1,
                dt.year,
                bool(dt.weekday() >= 5),
            ))
        return records

    def load(self, records):
        conn = self.db_manager.get_dw_connection()
        cursor = conn.cursor()
        try:
            sql = """
                INSERT IGNORE INTO Dim_Date
                    (date_key, full_date, day, month, quarter, year, is_weekend)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """
            cursor.executemany(sql, records)
            conn.commit()
            self.rows_loaded = cursor.rowcount
        finally:
            cursor.close()
            conn.close()


class StoreETL(BaseETL):
    """Extracts Stores from OLTP and loads Dim_Store in DW."""

    def extract(self):
        conn = self.db_manager.get_oltp_connection()
        try:
            df = pd.read_sql(
                "SELECT store_id, store_name, city, region, manager, store_type FROM Stores",
                conn,
            )
            self.rows_extracted = len(df)
            return df
        finally:
            conn.close()

    def transform(self, df: pd.DataFrame):
        if df.empty:
            raise TransformationError("Stores table returned zero rows.")
        df["store_name"] = df["store_name"].astype(str).str.strip()
        df["city"] = df["city"].astype(str).str.strip().str.title()
        df["manager"] = df["manager"].astype(str).str.strip().str.title()
        return df

    def load(self, df: pd.DataFrame):
        conn = self.db_manager.get_dw_connection()
        cursor = conn.cursor()
        try:
            sql = """
                INSERT INTO Dim_Store (store_id, store_name, city, region, manager, store_type)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    store_name = VALUES(store_name),
                    city = VALUES(city),
                    region = VALUES(region),
                    manager = VALUES(manager),
                    store_type = VALUES(store_type)
            """
            rows = [
                (int(r.store_id), r.store_name, r.city, r.region, r.manager, r.store_type)
                for r in df.itertuples(index=False)
            ]
            cursor.executemany(sql, rows)
            conn.commit()
            self.rows_loaded = len(rows)
        finally:
            cursor.close()
            conn.close()


class ProductETL(BaseETL):
    """Denormalizes Products + Categories and cleans product names."""

    def extract(self):
        conn = self.db_manager.get_oltp_connection()
        try:
            query = """
                SELECT p.product_id, p.product_name, c.category_name, p.unit_price
                FROM Products p
                JOIN Categories c ON p.category_id = c.category_id
            """
            df = pd.read_sql(query, conn)
            self.rows_extracted = len(df)
            return df
        finally:
            conn.close()

    def transform(self, df: pd.DataFrame):
        if df.empty:
            raise TransformationError("Products table returned zero rows.")
        original_names = df["product_name"].copy()
        df["product_name"] = df["product_name"].astype(str).str.strip().str.title()
        df["category_name"] = df["category_name"].astype(str).str.strip()
        self.rows_cleaned = int((original_names != df["product_name"]).sum())
        return df

    def load(self, df: pd.DataFrame):
        conn = self.db_manager.get_dw_connection()
        cursor = conn.cursor()
        try:
            sql = """
                INSERT INTO Dim_Product (product_id, product_name, category_name, unit_price)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    product_name = VALUES(product_name),
                    category_name = VALUES(category_name),
                    unit_price = VALUES(unit_price)
            """
            rows = [
                (int(r.product_id), r.product_name, r.category_name, float(r.unit_price))
                for r in df.itertuples(index=False)
            ]
            cursor.executemany(sql, rows)
            conn.commit()
            self.rows_loaded = len(rows)
        finally:
            cursor.close()
            conn.close()


class CustomerETL(BaseETL):
    """Cleanses, deduplicates, and loads Dim_Customer using SCD Type 2."""

    def extract(self):
        conn = self.db_manager.get_oltp_connection()
        try:
            df = pd.read_sql(
                "SELECT customer_id, full_name, email, city, loyalty_tier, signup_date FROM Customers",
                conn,
            )
            self.rows_extracted = len(df)
            return df
        finally:
            conn.close()

    def transform(self, df: pd.DataFrame):
        if df.empty:
            raise TransformationError("Customers table returned zero rows.")

        # 1. Handle NULL emails
        null_email_count = int(df["email"].isna().sum())
        df["email"] = df["email"].fillna("unknown@novamart.local").astype(str).str.strip().str.lower()

        # 2. Standardize casing & whitespace
        original_names = df["full_name"].copy()
        df["full_name"] = df["full_name"].astype(str).str.strip().str.title()
        df["city"] = df["city"].astype(str).str.strip().str.title()
        name_cleaned_count = int((original_names != df["full_name"]).sum())

        # 3. Deduplicate on (full_name, email), keeping earliest customer_id
        before_dedup = len(df)
        df = df.sort_values("customer_id").drop_duplicates(subset=["full_name", "email"], keep="first")
        dropped_count = before_dedup - len(df)

        self.rows_cleaned = null_email_count + name_cleaned_count + dropped_count
        self.logger.info(
            f"[CustomerETL] Fixed {null_email_count} NULL emails, "
            f"cleaned {name_cleaned_count} names, dropped {dropped_count} duplicate customers."
        )
        return df

    def load(self, df: pd.DataFrame):
        conn = self.db_manager.get_dw_connection()
        cursor = conn.cursor(dictionary=True)
        today = date.today()
        loaded = 0

        try:
            for r in df.itertuples(index=False):
                cursor.execute(
                    """
                    SELECT customer_key, full_name, email, city, loyalty_tier
                    FROM Dim_Customer
                    WHERE customer_id = %s AND is_current = TRUE
                    """,
                    (int(r.customer_id),),
                )
                existing = cursor.fetchone()

                if existing is None:
                    cursor.execute(
                        """
                        INSERT INTO Dim_Customer
                            (customer_id, full_name, email, city, loyalty_tier, signup_date, effective_date, end_date, is_current)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, NULL, TRUE)
                        """,
                        (int(r.customer_id), r.full_name, r.email, r.city, r.loyalty_tier, r.signup_date, today),
                    )
                    loaded += 1
                elif existing["city"] != r.city or existing["loyalty_tier"] != r.loyalty_tier:
                    # SCD Type 2: close old record and insert new current version
                    cursor.execute(
                        "UPDATE Dim_Customer SET end_date = %s, is_current = FALSE WHERE customer_key = %s",
                        (today, existing["customer_key"]),
                    )
                    cursor.execute(
                        """
                        INSERT INTO Dim_Customer
                            (customer_id, full_name, email, city, loyalty_tier, signup_date, effective_date, end_date, is_current)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, NULL, TRUE)
                        """,
                        (int(r.customer_id), r.full_name, r.email, r.city, r.loyalty_tier, r.signup_date, today),
                    )
                    loaded += 1
                elif existing["full_name"] != r.full_name or existing["email"] != r.email:
                    # SCD Type 1: overwrite non-analytical attributes in place
                    cursor.execute(
                        """
                        UPDATE Dim_Customer
                        SET full_name = %s, email = %s
                        WHERE customer_key = %s
                        """,
                        (r.full_name, r.email, existing["customer_key"]),
                    )
                    loaded += 1

            conn.commit()
            self.rows_loaded = loaded
        finally:
            cursor.close()
            conn.close()