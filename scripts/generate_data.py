import os
import random
from datetime import date, timedelta

import mysql.connector
from dotenv import load_dotenv
from faker import Faker

load_dotenv()

fake = Faker()
Faker.seed(42)
random.seed(42)


def get_oltp_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", 3306)),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("OLTP_DB", "novamart_oltp"),
    )


def inject_casing_whitespace(text: str) -> str:
    """Inject ~10% inconsistent casing and leading/trailing spaces."""
    if random.random() < 0.10:
        return f"  {text.lower()}  "
    return text


def main():
    conn = get_oltp_connection()
    cursor = conn.cursor()

    try:
        # 1. Categories (8 rows)
        categories = [
            ("Electronics", "Phones, laptops, accessories"),
            ("Apparel", "Clothing and footwear"),
            ("Home & Kitchen", "Appliances and cookware"),
            ("Groceries", "Daily food and beverages"),
            ("Sports", "Fitness and outdoor gear"),
            ("Beauty", "Skincare and cosmetics"),
            ("Books", "Fiction, non-fiction, and education"),
            ("Toys", "Games and children toys"),
        ]
        cursor.executemany(
            "INSERT IGNORE INTO Categories (category_name, description) VALUES (%s, %s)",
            categories,
        )
        conn.commit()
        cursor.execute("SELECT category_id FROM Categories")
        category_ids = [row[0] for row in cursor.fetchall()]

        # 2. Stores (12 rows across 4 regions & 3 types)
        regions = ["North", "South", "East", "West"]
        store_types = ["Flagship", "Express", "Online"]
        stores = []
        for i in range(1, 13):
            region = regions[(i - 1) % len(regions)]
            stype = store_types[(i - 1) % len(store_types)]
            stores.append(
                (f"NovaMart {region} {stype} #{i}", fake.city(), region, fake.name(), stype)
            )
        cursor.executemany(
            "INSERT INTO Stores (store_name, city, region, manager, store_type) VALUES (%s, %s, %s, %s, %s)",
            stores,
        )
        conn.commit()
        cursor.execute("SELECT store_id FROM Stores")
        store_ids = [row[0] for row in cursor.fetchall()]

        # 3. Products (75 rows, $5.00 - $1,200.00)
        products = []
        for _ in range(75):
            raw_name = fake.catch_phrase().split()[0] + " " + fake.word().capitalize()
            name = inject_casing_whitespace(raw_name)
            cat_id = random.choice(category_ids)
            price = round(random.uniform(5.00, 1200.00), 2)
            products.append((name, cat_id, price))
        cursor.executemany(
            "INSERT INTO Products (product_name, category_id, unit_price) VALUES (%s, %s, %s)",
            products,
        )
        conn.commit()
        cursor.execute("SELECT product_id, unit_price FROM Products")
        product_rows = cursor.fetchall()

        # 4. Customers (250 base + ~3% duplicates = ~257 rows)
        customers = []
        for _ in range(250):
            name = inject_casing_whitespace(fake.name())
            email = None if random.random() < 0.08 else fake.email()
            city = fake.city()
            loyalty = random.choice(["Standard", "Silver", "Gold"])
            signup = fake.date_between(start_date="-3y", end_date="-1y")
            customers.append((name, email, city, loyalty, signup))

        duplicates = random.sample(customers, k=max(1, int(len(customers) * 0.03)))
        customers.extend(duplicates)

        cursor.executemany(
            "INSERT INTO Customers (full_name, email, city, loyalty_tier, signup_date) VALUES (%s, %s, %s, %s, %s)",
            customers,
        )
        conn.commit()
        cursor.execute("SELECT customer_id FROM Customers")
        customer_ids = [row[0] for row in cursor.fetchall()]

        # 5. Orders (800 rows spread across 18 months: 2025-07-01 to 2026-12-28)
        start_date = date(2025, 7, 1)
        end_date = date(2026, 12, 28)
        days_range = (end_date - start_date).days

        orders = []
        for _ in range(800):
            cust_id = random.choice(customer_ids)
            st_id = random.choice(store_ids)
            ord_date = start_date + timedelta(days=random.randint(0, days_range))
            status = random.choice(["Completed", "Completed", "Completed", "Shipped"])
            orders.append((cust_id, st_id, ord_date, status))
        cursor.executemany(
            "INSERT INTO Orders (customer_id, store_id, order_date, status) VALUES (%s, %s, %s, %s)",
            orders,
        )
        conn.commit()
        cursor.execute("SELECT order_id FROM Orders")
        order_ids = [row[0] for row in cursor.fetchall()]

        # 6. Order_Items (1-5 items per order -> ~2,400 rows, ~2% negative discounts)
        order_items = []
        for oid in order_ids:
            num_items = random.randint(1, 5)
            chosen_products = random.sample(product_rows, k=num_items)
            for pid, price in chosen_products:
                qty = random.randint(1, 10)
                price_f = float(price)
                if random.random() < 0.02:
                    discount = round(-random.uniform(1.00, 20.00), 2)
                else:
                    discount = round(random.uniform(0.00, min(50.00, price_f * qty * 0.2)), 2)
                order_items.append((oid, pid, qty, price_f, discount))

        cursor.executemany(
            "INSERT INTO Order_Items (order_id, product_id, quantity, unit_price, discount_amount) VALUES (%s, %s, %s, %s, %s)",
            order_items,
        )
        conn.commit()

        print(f"Inserted: {len(categories)} categories, {len(stores)} stores, "
              f"{len(products)} products, {len(customers)} customers, "
              f"{len(orders)} orders, {len(order_items)} order_items.")
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    main()