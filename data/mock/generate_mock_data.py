"""Generate simulated e-commerce mock data and load it into DuckDB."""

import random
from datetime import date, timedelta
from pathlib import Path

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DB_PATH = PROJECT_ROOT / "data" / "warehouse.duckdb"

CATEGORIES_L1 = ["Apparel", "Electronics", "Beauty", "Food", "Home", "Sports", "Baby", "Books"]
CATEGORIES_L2 = {
    "Apparel": ["Sneakers", "Casual shoes", "T-shirts", "Jackets"],
    "Electronics": ["Phones", "Headphones", "Tablets", "Accessories"],
    "Beauty": ["Skincare", "Makeup", "Fragrance"],
    "Food": ["Snacks", "Drinks", "Fresh"],
    "Home": ["Furniture", "Kitchenware", "Decor"],
    "Sports": ["Fitness equipment", "Outdoor gear"],
    "Baby": ["Formula", "Toys", "Kids clothing"],
    "Books": ["Fiction", "Technology", "Education"],
}
PROVINCES = {
    "Zhejiang": ["Hangzhou", "Ningbo", "Wenzhou"],
    "Jiangsu": ["Nanjing", "Suzhou", "Wuxi"],
    "Guangdong": ["Guangzhou", "Shenzhen", "Dongguan"],
    "Beijing": ["Beijing"],
    "Shanghai": ["Shanghai"],
    "Sichuan": ["Chengdu", "Mianyang"],
}
CAMPAIGN_TYPES = ["Promotion", "New Arrival", "Everyday"]
COUPON_TYPES = ["Spend and save", "Discount", "No minimum"]
MEMBER_LEVELS = ["Regular", "Silver", "Gold", "Diamond"]
AGE_GROUPS = ["18-24", "25-34", "35-44", "45+"]
GENDERS = ["Male", "Female"]
PURCHASE_POWER = ["High", "Medium", "Low"]


def generate_users(n: int = 5000) -> list[dict]:
    users = []
    for i in range(n):
        users.append(
            {
                "user_id": f"U{i:06d}",
                "age_group": random.choice(AGE_GROUPS),
                "gender": random.choice(GENDERS),
                "purchase_power": random.choice(PURCHASE_POWER),
            }
        )
    return users


def generate_orders(n: int = 80000, users: list[dict] | None = None) -> list[dict]:
    if users is None:
        users = generate_users()
    user_ids = [u["user_id"] for u in users]
    new_users = set(random.sample(user_ids, int(len(user_ids) * 0.15)))

    start_date = date(2024, 1, 1)
    end_date = date(2025, 6, 30)
    orders = []

    for i in range(n):
        cat_l1 = random.choice(CATEGORIES_L1)
        province = random.choice(list(PROVINCES.keys()))
        order_date = start_date + timedelta(
            days=random.randint(0, (end_date - start_date).days)
        )
        uid = random.choice(user_ids)
        orders.append(
            {
                "order_id": f"O{i:08d}",
                "order_date": order_date.isoformat(),
                "category_l1": cat_l1,
                "category_l2": random.choice(CATEGORIES_L2[cat_l1]),
                "sales_amount": round(random.uniform(50, 5000), 2),
                "user_id": uid,
                "is_new_user": uid in new_users,
                "member_level": random.choice(MEMBER_LEVELS),
                "province": province,
                "city": random.choice(PROVINCES[province]),
            }
        )
    return orders


def generate_campaign_orders(n: int = 15000, users: list[dict] | None = None) -> list[dict]:
    if users is None:
        users = generate_users()
    user_ids = [u["user_id"] for u in users]
    start_date = date(2024, 1, 1)
    end_date = date(2025, 6, 30)
    orders = []

    for i in range(n):
        order_date = start_date + timedelta(
            days=random.randint(0, (end_date - start_date).days)
        )
        orders.append(
            {
                "order_id": f"CO{i:07d}",
                "order_date": order_date.isoformat(),
                "campaign_type": random.choice(CAMPAIGN_TYPES),
                "coupon_type": random.choice(COUPON_TYPES),
                "campaign_sales_amount": round(random.uniform(100, 8000), 2),
                "user_id": random.choice(user_ids),
                "category_l1": random.choice(CATEGORIES_L1),
            }
        )
    return orders


def main():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = duckdb.connect(str(DB_PATH))

    users = generate_users(5000)
    orders = generate_orders(80000, users)
    campaign_orders = generate_campaign_orders(15000, users)

    conn.execute("""
        CREATE TABLE users (
            user_id VARCHAR, age_group VARCHAR, gender VARCHAR, purchase_power VARCHAR
        )
    """)
    conn.executemany(
        "INSERT INTO users VALUES (?, ?, ?, ?)",
        [(u["user_id"], u["age_group"], u["gender"], u["purchase_power"]) for u in users],
    )

    conn.execute("""
        CREATE TABLE orders (
            order_id VARCHAR, order_date DATE, category_l1 VARCHAR, category_l2 VARCHAR,
            sales_amount DOUBLE, user_id VARCHAR, is_new_user BOOLEAN,
            member_level VARCHAR, province VARCHAR, city VARCHAR
        )
    """)
    conn.executemany(
        "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (
                o["order_id"], o["order_date"], o["category_l1"], o["category_l2"],
                o["sales_amount"], o["user_id"], o["is_new_user"],
                o["member_level"], o["province"], o["city"],
            )
            for o in orders
        ],
    )

    conn.execute("""
        CREATE TABLE campaign_orders (
            order_id VARCHAR, order_date DATE, campaign_type VARCHAR,
            coupon_type VARCHAR, campaign_sales_amount DOUBLE,
            user_id VARCHAR, category_l1 VARCHAR
        )
    """)
    conn.executemany(
        "INSERT INTO campaign_orders VALUES (?, ?, ?, ?, ?, ?, ?)",
        [
            (
                c["order_id"], c["order_date"], c["campaign_type"],
                c["coupon_type"], c["campaign_sales_amount"],
                c["user_id"], c["category_l1"],
            )
            for c in campaign_orders
        ],
    )

    count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    date_range = conn.execute(
        "SELECT MIN(order_date), MAX(order_date) FROM orders"
    ).fetchone()
    print(f"Generated {count} orders, date range: {date_range[0]} ~ {date_range[1]}")
    conn.close()


if __name__ == "__main__":
    main()
