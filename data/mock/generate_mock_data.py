"""生成仿真电商交易 Mock 数据 → DuckDB"""

import random
from datetime import date, timedelta
from pathlib import Path

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DB_PATH = PROJECT_ROOT / "data" / "warehouse.duckdb"

CATEGORIES_L1 = ["鞋服", "数码", "美妆", "食品", "家居", "运动", "母婴", "图书"]
CATEGORIES_L2 = {
    "鞋服": ["运动鞋", "休闲鞋", "T恤", "外套"],
    "数码": ["手机", "耳机", "平板", "配件"],
    "美妆": ["护肤", "彩妆", "香水"],
    "食品": ["零食", "饮料", "生鲜"],
    "家居": ["家具", "厨具", "装饰"],
    "运动": ["健身器材", "户外装备"],
    "母婴": ["奶粉", "玩具", "童装"],
    "图书": ["文学", "科技", "教育"],
}
PROVINCES = {
    "浙江": ["杭州", "宁波", "温州"],
    "江苏": ["南京", "苏州", "无锡"],
    "广东": ["广州", "深圳", "东莞"],
    "北京": ["北京"],
    "上海": ["上海"],
    "四川": ["成都", "绵阳"],
}
CAMPAIGN_TYPES = ["大促", "新品", "日常"]
COUPON_TYPES = ["满减", "折扣", "无门槛"]
MEMBER_LEVELS = ["普通", "银卡", "金卡", "钻石"]
AGE_GROUPS = ["18-24", "25-34", "35-44", "45+"]
GENDERS = ["男", "女"]
PURCHASE_POWER = ["高", "中", "低"]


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
