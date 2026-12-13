"""
Script nạp bổ sung dữ liệu demo 24 tháng (AN TOÀN - KHÔNG XÓA DỮ LIỆU HIỆN CÓ)
Phục vụ kiểm thử trực tiếp 6 giai đoạn Phân Tích Nâng Cao:
- So sánh kỳ MoM / QoQ / YoY (đủ 24 tháng)
- Pareto 80/20 sản phẩm & khách hàng
- RFM 1-5, Repeat Rate, CLV & Apriori Market Basket (nhiều giỏ >= 2 sản phẩm)
- Dự báo doanh thu Linear Regression + MA7 + CI 95%
- Price Elasticity (5 mức giá biến động) & What-if Simulation
- Chi phí Ads theo từng kênh (financial_expenses) để tính ROAS & Phân bổ ngân sách
"""

import math
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config.db import DB_TYPE, get_db_connection


def seed_24m_demo_addon():
    conn = get_db_connection()
    cur = conn.cursor()

    # Gỡ bỏ CHECK constraint cứng trên cột orders.channel (nếu còn từ schema cũ) để hỗ trợ kênh bán động (Đại lý, v.v.)
    if DB_TYPE == "mssql":
        cur.execute("""
            SELECT cc.name FROM sys.check_constraints cc
            JOIN sys.tables t ON cc.parent_object_id = t.object_id
            JOIN sys.columns c ON cc.parent_object_id = c.object_id AND cc.parent_column_id = c.column_id
            WHERE t.name = 'orders' AND c.name = 'channel'
        """)
        for r in cur.fetchall():
            cname = r["name"] if isinstance(r, dict) else r[0]
            cur.execute(f"ALTER TABLE dbo.orders DROP CONSTRAINT [{cname}]")
            print(f"🔓 Đã gỡ CHECK constraint kênh bán cứng cũ: {cname}")
        conn.commit()

    # Nếu đã nạp bộ DEMO24 rồi thì bỏ qua để tránh nhân đôi
    cur.execute("SELECT COUNT(id) AS cnt FROM orders WHERE order_code LIKE 'DEMO24-%'")
    row = cur.fetchone()
    existing = (row["cnt"] if isinstance(row, dict) else row[0]) or 0
    if existing > 0:
        print(f"ℹ️ Đã có sẵn {existing} đơn hàng DEMO24 trong CSDL. Bỏ qua nạp trùng.")
        conn.close()
        return

    rng = random.Random(202612)

    # Lấy sản phẩm hiện có của Admin (user_id = 1)
    cur.execute("SELECT id, sku, name, cost_price, selling_price FROM products WHERE user_id = 1 ORDER BY id ASC")
    prods = [dict(r) for r in cur.fetchall()]
    if len(prods) < 6:
        # Bổ sung vài sản phẩm mẫu cho user 1 nếu kho đang ít
        defaults = [
            ("DEMO-SP-01", "Áo Polo Thể Thao Cotton", 1, 110000, 260000, 120),
            ("DEMO-SP-02", "Quần Tây Slimfit Công Sở", 1, 150000, 390000, 95),
            ("DEMO-SP-03", "Tai Nghe Bluetooth Pro ANC", 2, 290000, 690000, 65),
            ("DEMO-SP-04", "Củ Sạc Nhanh GaN 65W", 2, 130000, 320000, 140),
            ("DEMO-SP-05", "Serum Vitamin B5 Phục Hồi", 4, 155000, 360000, 80),
            ("DEMO-SP-06", "Kem Chống Nắng SPF50+", 4, 135000, 310000, 9),
            ("DEMO-SP-07", "Giày Chạy Bộ Air Cushion", 5, 310000, 750000, 7),
            ("DEMO-SP-08", "Bình Nước Giữ Nhiệt 1000ml", 5, 75000, 195000, 150),
        ]
        for sku, name, cat_id, cp, sp, st in defaults:
            cur.execute("SELECT id FROM products WHERE user_id = 1 AND sku = ?", (sku,))
            if not cur.fetchone():
                cur.execute(
                    "INSERT INTO products (sku, name, category_id, cost_price, selling_price, stock_quantity, user_id) VALUES (?, ?, ?, ?, ?, ?, 1)",
                    (sku, name, cat_id, cp, sp, st),
                )
        conn.commit()
        cur.execute("SELECT id, sku, name, cost_price, selling_price FROM products WHERE user_id = 1 ORDER BY id ASC")
        prods = [dict(r) for r in cur.fetchall()]

    # Lấy khách hàng hiện có
    cur.execute("SELECT id, name FROM customers ORDER BY id ASC")
    custs = [dict(r) for r in cur.fetchall()]
    if len(custs) < 10:
        demo_custs = [
            ("Nguyễn Hoàng Anh", "hoanganh.demo@gmail.com", "0909111221", "Hà Nội"),
            ("Trần Minh Châu", "minhchau.demo@gmail.com", "0909111222", "TP. Hồ Chí Minh"),
            ("Lê Quốc Đạt", "quocdat.demo@gmail.com", "0909111223", "Đà Nẵng"),
            ("Phạm Bảo Hân", "baohan.demo@gmail.com", "0909111224", "TP. Hồ Chí Minh"),
            ("Vũ Gia Khánh", "giakhanh.demo@gmail.com", "0909111225", "Hà Nội"),
            ("Đặng Ngọc Lan", "ngoclan.demo@gmail.com", "0909111226", "Cần Thơ"),
            ("Bùi Tấn Lộc", "tanloc.demo@gmail.com", "0909111227", "Hải Phòng"),
            ("Hoàng Thảo Nhi", "thaonhi.demo@gmail.com", "0909111228", "Bình Dương"),
            ("Ngô Tuấn Kiệt", "tuankiet.demo@gmail.com", "0909111229", "Huế"),
            ("Đỗ Phương Linh", "phuonglinh.demo@gmail.com", "0909111230", "Nha Trang"),
        ]
        for n, e, p, c in demo_custs:
            cur.execute("SELECT id FROM customers WHERE email = ?", (e,))
            if not cur.fetchone():
                cur.execute(
                    "INSERT INTO customers (name, email, phone, city, segment, user_id) VALUES (?, ?, ?, ?, 'New', 1)",
                    (n, e, p, c),
                )
        conn.commit()
        cur.execute("SELECT id, name FROM customers ORDER BY id ASC")
        custs = [dict(r) for r in cur.fetchall()]

    prods = prods[:12]
    n_p = len(prods)
    bundles = [(0, 1), (2, 3), (4, 5)]
    if n_p >= 8:
        bundles.append((6, 7))

    channels = ["Shopee", "TikTok Shop", "Website", "Cửa hàng trực tiếp", "Đại lý"]
    ch_weights = [0.30, 0.27, 0.18, 0.15, 0.10]
    pay_methods = ["COD", "Chuyển khoản QR", "Thẻ tín dụng", "Ví MoMo"]
    cust_weights = [5.5 if i < 3 else (2.2 if i < 7 else 0.8) for i in range(len(custs))]

    now = datetime.now()
    price_mults = [0.85, 0.92, 1.00, 1.06, 1.12]
    created_orders = 0

    # Sinh ~420 đơn trải đều 24 tháng (mỗi 2 ngày 1-2 đơn + 60 ngày gần nhất mỗi ngày 1-2 đơn để Forecast mịn)
    day_offsets = list(range(730, 60, -2)) + list(range(60, 0, -1))
    seq = 1
    for day_offset in day_offsets:
        dt = now - timedelta(days=day_offset)
        trend = 1.0 + (730 - day_offset) / 1460.0
        n_ord = 2 if (day_offset <= 60 and rng.random() < 0.55) else 1
        pm = price_mults[(day_offset // 15) % len(price_mults)]

        for _ in range(n_ord):
            c_idx = rng.choices(range(len(custs)), weights=cust_weights, k=1)[0]
            cust_id = custs[c_idx]["id"]
            ch = rng.choices(channels, weights=ch_weights, k=1)[0]
            status = "completed" if rng.random() < 0.88 else rng.choice(["cancelled", "refunded", "shipping"])
            order_code = f"DEMO24-{seq:04d}"
            seq += 1

            if rng.random() < 0.60:
                a, b = rng.choice(bundles)
                chosen = [a % n_p, b % n_p]
                if chosen[0] == chosen[1]:
                    chosen = [0, min(1, n_p - 1)]
            else:
                p_weights = [4.0 if i < 3 else 1.0 for i in range(n_p)]
                chosen = list(dict.fromkeys(rng.choices(range(n_p), weights=p_weights, k=rng.choice([1, 2]))))

            tot = 0.0
            items = []
            for pi in chosen:
                pr = prods[pi]
                base_p = float(pr.get("selling_price") or 250000)
                base_c = float(pr.get("cost_price") or base_p * 0.6)
                up = max(10000.0, round(base_p * pm / 1000.0) * 1000.0)
                # Quy luật cầu ngược chiều giá bán
                demand_ratio = (base_p / up) ** 1.4
                qty = max(1, int(round(rng.uniform(0.8, 2.2) * demand_ratio * (1.2 if trend > 1.3 else 1.0))))
                if ch == "Đại lý":
                    qty += 2
                it_tot = up * qty
                tot += it_tot
                items.append((pr["id"], qty, up, base_c, it_tot))

            disc = round(tot * rng.choice([0.05, 0.08])) if rng.random() < 0.35 else 0.0
            net = max(0.0, tot - disc)
            dt_str = dt.replace(hour=rng.randint(8, 21), minute=rng.randint(0, 59), second=0).strftime("%Y-%m-%d %H:%M:%S")

            if DB_TYPE == "mssql":
                cur.execute(
                    """INSERT INTO orders (order_code, customer_id, channel, total_amount, discount_amount, net_amount, payment_method, status, order_date, user_id)
                       OUTPUT INSERTED.id VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                    (order_code, cust_id, ch, tot, disc, net, rng.choice(pay_methods), status, dt_str),
                )
                oid_row = cur.fetchone()
                oid = list(oid_row.values())[0] if isinstance(oid_row, dict) else oid_row[0]
            else:
                cur.execute(
                    """INSERT INTO orders (order_code, customer_id, channel, total_amount, discount_amount, net_amount, payment_method, status, order_date, user_id)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                    (order_code, cust_id, ch, tot, disc, net, rng.choice(pay_methods), status, dt_str),
                )
                oid = cur.lastrowid

            for it in items:
                cur.execute(
                    "INSERT INTO order_items (order_id, product_id, quantity, unit_price, cost_price, total_price) VALUES (?, ?, ?, ?, ?, ?)",
                    (oid, it[0], it[1], it[2], it[3], it[4]),
                )
            created_orders += 1

    # Nạp chi phí Ads 12 tháng gần nhất vào financial_expenses theo từng kênh (không ghi đè bản ghi cũ)
    ads_base = {"Shopee": 3500000, "TikTok Shop": 4200000, "Website": 1900000, "Cửa hàng trực tiếp": 1100000, "Đại lý": 900000}
    ads_added = 0
    for m_off in range(12):
        ym = (now.replace(day=1) - timedelta(days=30 * m_off)).strftime("%Y-%m")
        for ch, base_ads in ads_base.items():
            cur.execute("SELECT id FROM financial_expenses WHERE month_year = ? AND channel = ?", (ym, ch))
            if not cur.fetchone():
                ads_val = round(base_ads * (0.85 + 0.3 * math.sin(m_off + 1)), -4)
                cur.execute(
                    """INSERT INTO financial_expenses
                       (month_year, channel, rent_expense, salary_expense, marketing_expense, utilities_expense, other_expense, note, updated_by)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                    (ym, ch, 2000000 if ch == "Cửa hàng trực tiếp" else 500000, 3000000, ads_val, 350000, 250000, "Dữ liệu Ads demo 12 tháng"),
                )
                ads_added += 1

    conn.commit()
    conn.close()
    print(f"✅ Đã nạp bổ sung {created_orders} đơn hàng (24 tháng) và {ads_added} bản ghi chi phí Ads theo kênh!")


if __name__ == "__main__":
    seed_24m_demo_addon()
