import pandas as pd

from src.base_etl import BaseETL
from src.db_manager import TransformationError


class SalesETL(BaseETL):
    """Extracts Orders + Order_Items, cleans discounts, maps surrogate keys, loads Fact_Sales."""

    def extract(self):
        conn = self.db_manager.get_oltp_connection()
        try:
            query = """
                SELECT
                    oi.order_item_id,
                    o.order_id,
                    o.order_date,
                    o.customer_id,
                    o.store_id,
                    oi.product_id,
                    oi.quantity AS quantity_sold,
                    oi.unit_price,
                    oi.discount_amount
                FROM Order_Items oi
                JOIN Orders o ON oi.order_id = o.order_id
            """
            df = pd.read_sql(query, conn)
            self.rows_extracted = len(df)
            return df
        finally:
            conn.close()

    def transform(self, df: pd.DataFrame):
        if df.empty:
            raise TransformationError("Orders/Order_Items returned zero rows.")

        # 1. Fix negative discounts -> 0.00
        neg_mask = df["discount_amount"] < 0
        self.rows_cleaned = int(neg_mask.sum())
        if self.rows_cleaned > 0:
            self.logger.warning(
                f"[SalesETL] Detected {self.rows_cleaned} negative discount_amount values; reset to 0.00."
            )
            df.loc[neg_mask, "discount_amount"] = 0.00

        # 2. Compute derived metric: total_revenue
        df["total_revenue"] = (df["quantity_sold"] * df["unit_price"] - df["discount_amount"]).round(2)

        # 3. Compute integer date_key (YYYYMMDD)
        df["date_key"] = pd.to_datetime(df["order_date"]).dt.strftime("%Y%m%d").astype(int)

        # 4. Lookup surrogate keys from DW dimensions
        dw_conn = self.db_manager.get_dw_connection()
        try:
            cust_map = pd.read_sql(
                "SELECT customer_id, customer_key FROM Dim_Customer WHERE is_current = TRUE", dw_conn
            ).set_index("customer_id")["customer_key"].to_dict()

            prod_map = pd.read_sql(
                "SELECT product_id, product_key FROM Dim_Product", dw_conn
            ).set_index("product_id")["product_key"].to_dict()

            store_map = pd.read_sql(
                "SELECT store_id, store_key FROM Dim_Store", dw_conn
            ).set_index("store_id")["store_key"].to_dict()
        finally:
            dw_conn.close()

        df["customer_key"] = df["customer_id"].map(cust_map)
        df["product_key"] = df["product_id"].map(prod_map)
        df["store_key"] = df["store_id"].map(store_map)

        # Drop rows whose customer_id was deduplicated/dropped in Dim_Customer
        before_drop = len(df)
        df = df.dropna(subset=["customer_key", "product_key", "store_key"])
        unmapped = before_drop - len(df)
        if unmapped > 0:
            self.logger.info(
                f"[SalesETL] Skipped {unmapped} sales lines referencing deduplicated/unmapped customer IDs."
            )

        return df

    def load(self, df: pd.DataFrame):
        conn = self.db_manager.get_dw_connection()
        cursor = conn.cursor()
        try:
            sql = """
                INSERT IGNORE INTO Fact_Sales (
                    order_id, order_item_id, date_key, customer_key,
                    product_key, store_key, quantity_sold, unit_price,
                    discount_amount, total_revenue
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            rows = [
                (
                    int(r.order_id),
                    int(r.order_item_id),
                    int(r.date_key),
                    int(r.customer_key),
                    int(r.product_key),
                    int(r.store_key),
                    int(r.quantity_sold),
                    float(r.unit_price),
                    float(r.discount_amount),
                    float(r.total_revenue),
                )
                for r in df.itertuples(index=False)
            ]
            cursor.executemany(sql, rows)
            conn.commit()
            self.rows_loaded = cursor.rowcount
        finally:
            cursor.close()
            conn.close()