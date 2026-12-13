"""
==============================================================================
BỘ KHỞI TẠO DỮ LIỆU MẪU ĐỒ ÁN 24 THÁNG (DATABASE SEEDER - PYTHON)
==============================================================================
Tự động nạp dữ liệu demo thực tế tối thiểu 24 tháng (tương thích SQLite & MSSQL):
1. 5 Tài khoản mẫu (Admin, Manager, 2 Sales, User) - Mật khẩu: 123456
2. 5 Kênh bán hàng động (Cửa hàng trực tiếp, Shopee, TikTok Shop, Website, Đại lý)
3. 5 Danh mục & 16 sản phẩm với giá vốn, giá bán, tồn kho (có sản phẩm sắp hết hàng)
4. 24 Khách hàng đa khu vực & đa hành vi mua lặp lại
5. ~900+ đơn hàng trải dài 24 tháng (730 ngày):
   - Nhiều nhân viên bán hàng
   - Giỏ hàng nhiều món có cặp sản phẩm thường mua kèm (phục vụ Apriori)
   - Biến động giá theo đợt tác động lên sản lượng (phục vụ Price Elasticity)
   - Đơn hoàn thành, đang giao, hủy và hoàn tiền
6. Chi phí vận hành & quảng cáo (OPEX/Ads) 24 tháng theo từng kênh
==============================================================================
"""

import sys
import math
import random
from datetime import datetime, timedelta
from pathlib import Path
import bcrypt

for _stream in (sys.stdout, sys.stderr):
    _reconfigure = getattr(_stream, "reconfigure", None)
    if callable(_reconfigure):
        _reconfigure(encoding="utf-8")

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

from backend.config.db import get_db_connection, init_db, DB_TYPE


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def _insert_and_get_id(cursor, sql_mssql: str, sql_sqlite: str, params: tuple):
    if DB_TYPE == "mssql":
        cursor.execute(sql_mssql, params)
        row = cursor.fetchone()
        if isinstance(row, dict):
            return list(row.values())[0]
        return row[0] if row else None
    cursor.execute(sql_sqlite, params)
    return cursor.lastrowid


def seed_database(force: bool = False):
    init_db()
    conn = get_db_connection()
    cursor = conn.cursor()

    check_sql = "SELECT TOP 1 id FROM users" if DB_TYPE == "mssql" else "SELECT id FROM users LIMIT 1"
    cursor.execute(check_sql)
    if cursor.fetchone() and not force:
        print("ℹ️ CSDL đã có dữ liệu mẫu. Bỏ qua bước seed.")
        conn.close()
        return

    rng = random.Random(2026)
    print(f"🌱 Đang khởi tạo dữ liệu mẫu 24 tháng vào CSDL ({DB_TYPE.upper()})...")
    hashed_pw = hash_password("123456")

    # 1. Seed Users (nhiều nhân viên bán hàng)
    users_data = [
        ("Quản Trị Viên (Admin)", "admin@dacn.vn", hashed_pw, "admin"),
        ("Giám Đốc Kinh Doanh (Manager)", "manager@dacn.vn", hashed_pw, "manager"),
        ("Nguyễn Minh Quân (Sales)", "sales@dacn.vn", hashed_pw, "sales"),
        ("Trần Hải Yến (Sales 2)", "sales2@dacn.vn", hashed_pw, "sales"),
        ("Người Dùng Hệ Thống (User)", "user@dacn.vn", hashed_pw, "user"),
    ]
    user_ids = []
    for u in users_data:
        uid = _insert_and_get_id(
            cursor,
            "INSERT INTO users (full_name, email, password_hash, role) OUTPUT INSERTED.id VALUES (?, ?, ?, ?)",
            "INSERT INTO users (full_name, email, password_hash, role) VALUES (?, ?, ?, ?)",
            u,
        )
        user_ids.append(uid)

    # 2. Seed Categories
    categories = [
        ("Thời trang nam nữ", "Quần áo, áo khoác, phụ kiện thời trang dạo phố và công sở"),
        ("Thiết bị điện tử", "Tai nghe chống ồn, bàn phím cơ, phụ kiện công nghệ cao cấp"),
        ("Đồ gia dụng tiện ích", "Nồi chiên không dầu, máy xay sinh tố mini, đồ bếp hiện đại"),
        ("Mỹ phẩm & Chăm sóc da", "Kem chống nắng, serum phục hồi, sữa rửa mặt dịu nhẹ"),
        ("Thể thao & Dã ngoại", "Giày chạy bộ đệm khí, bình nước giữ nhiệt thể thao"),
    ]
    cat_ids = []
    for c in categories:
        cid = _insert_and_get_id(
            cursor,
            "INSERT INTO categories (name, description) OUTPUT INSERTED.id VALUES (?, ?)",
            "INSERT INTO categories (name, description) VALUES (?, ?)",
            c,
        )
        cat_ids.append(cid)

    # 3. Seed Products (có 3 sản phẩm tồn kho thấp <= 10 để kiểm thử cảnh báo tồn kho)
    products = [
        ("SKU-001", "Áo thun Polo Cotton Compact", cat_ids[0], 95000, 249000, 185),
        ("SKU-002", "Quần Tây âu Slimfit Co giãn", cat_ids[0], 140000, 389000, 110),
        ("SKU-003", "Áo khoác gió chống nước 2 lớp", cat_ids[0], 160000, 420000, 42),
        ("SKU-004", "Váy lụa hoa nhí Vintage", cat_ids[0], 120000, 350000, 8),
        ("SKU-005", "Tai nghe không dây Bluetooth Pro ANC", cat_ids[1], 280000, 690000, 95),
        ("SKU-006", "Bàn phím cơ không dây RGB 87 phím", cat_ids[1], 420000, 890000, 7),
        ("SKU-007", "Chuột gaming không dây Ergonomic", cat_ids[1], 180000, 450000, 60),
        ("SKU-008", "Củ sạc nhanh GaN 65W 3 cổng", cat_ids[1], 130000, 320000, 140),
        ("SKU-009", "Nồi chiên không dầu điện tử 6L", cat_ids[2], 580000, 1290000, 6),
        ("SKU-010", "Máy xay sinh tố cầm tay sạc USB", cat_ids[2], 110000, 269000, 88),
        ("SKU-011", "Bình đun siêu tốc inox 304", cat_ids[2], 90000, 219000, 52),
        ("SKU-012", "Serum phục hồi da Vitamin B5 & HA", cat_ids[3], 150000, 360000, 120),
        ("SKU-013", "Kem chống nắng quang phổ rộng SPF50+", cat_ids[3], 130000, 310000, 95),
        ("SKU-014", "Sữa rửa mặt tạo bọt dịu nhẹ 150ml", cat_ids[3], 75000, 189000, 160),
        ("SKU-015", "Giày chạy bộ đệm khí Air Cushion", cat_ids[4], 290000, 750000, 34),
        ("SKU-016", "Bình nước thể thao giữ nhiệt 1000ml", cat_ids[4], 65000, 179000, 210),
    ]
    prod_ids = []
    for p in products:
        pid = _insert_and_get_id(
            cursor,
            """INSERT INTO products (sku, name, category_id, cost_price, selling_price, stock_quantity, user_id)
               OUTPUT INSERTED.id VALUES (?, ?, ?, ?, ?, ?, ?)""",
            """INSERT INTO products (sku, name, category_id, cost_price, selling_price, stock_quantity, user_id)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (*p, user_ids[0]),
        )
        prod_ids.append(pid)

    # 4. Seed 24 Customers (đa tỉnh thành, khách mua lặp lại nhiều)
    customers = [
        ("Nguyễn Văn An", "nguyenvanan@gmail.com", "0901234567", "Hà Nội"),
        ("Trần Thị Mai", "tranmai89@gmail.com", "0912345678", "TP. Hồ Chí Minh"),
        ("Lê Hoàng Long", "lehoanglong@outlook.com", "0987654321", "Đà Nẵng"),
        ("Phạm Thu Hương", "thuhuong.pham@gmail.com", "0933221100", "Hà Nội"),
        ("Vũ Đình Khoa", "khoavd@fpt.edu.vn", "0944556677", "Cần Thơ"),
        ("Đặng Minh Tuấn", "tuan.dang@gmail.com", "0977889900", "Hải Phòng"),
        ("Bùi Phương Thảo", "thaobui@gmail.com", "0966112233", "TP. Hồ Chí Minh"),
        ("Hoàng Gia Bảo", "giabao.hoang@gmail.com", "0922334455", "Nha Trang"),
        ("Ngô Bích Ngọc", "ngocngo@gmail.com", "0911223344", "Huế"),
        ("Đỗ Anh Dũng", "dungdo@gmail.com", "0988776655", "Bình Dương"),
        ("Trịnh Kim Chi", "chitrinh@gmail.com", "0944112233", "Hà Nội"),
        ("Lý Quốc Toản", "toanly@gmail.com", "0933445566", "TP. Hồ Chí Minh"),
        ("Phan Nhật Minh", "nhatminh.phan@gmail.com", "0905123456", "Đà Nẵng"),
        ("Võ Ngọc Ánh", "ngocanh.vo@gmail.com", "0918765432", "TP. Hồ Chí Minh"),
        ("Đinh Quang Khải", "khai.dinh@gmail.com", "0971234890", "Hà Nội"),
        ("Hồ Mỹ Linh", "mylinh.ho@gmail.com", "0939887766", "Cần Thơ"),
        ("Dương Gia Hưng", "giahung.duong@gmail.com", "0962334455", "Bình Dương"),
        ("Mai Khánh Linh", "khanhlinh.mai@gmail.com", "0948776655", "Hải Phòng"),
        ("Tạ Đức Mạnh", "ducmanh.ta@gmail.com", "0903445566", "Hà Nội"),
        ("Lương Thùy Trang", "thuytrang.luong@gmail.com", "0914556677", "TP. Hồ Chí Minh"),
        ("Cao Hoàng Nam", "hoangnam.cao@gmail.com", "0981223344", "Đà Nẵng"),
        ("Châu Bảo Ngọc", "baongoc.chau@gmail.com", "0926334455", "Huế"),
        ("Đoàn Minh Trí", "minhtri.doan@gmail.com", "0974556677", "Nha Trang"),
        ("Nguyễn Thảo Vy", "thaovy.nguyen@gmail.com", "0937665544", "TP. Hồ Chí Minh"),
    ]
    cust_ids = []
    for name, email, phone, city in customers:
        cid = _insert_and_get_id(
            cursor,
            "INSERT INTO customers (name, email, phone, city, segment, user_id) OUTPUT INSERTED.id VALUES (?, ?, ?, ?, 'New', ?)",
            "INSERT INTO customers (name, email, phone, city, segment, user_id) VALUES (?, ?, ?, ?, 'New', ?)",
            (name, email, phone, city, user_ids[0]),
        )
        cust_ids.append(cid)

    # 5. Seed Orders & Order Items trong 24 tháng (730 ngày)
    # Các cặp sản phẩm hay mua kèm (tạo luật kết hợp Apriori thực tế)
    affinity_bundles = [
        (0, 1),      # Áo Polo + Quần Tây
        (0, 2),      # Áo Polo + Áo khoác gió
        (4, 7),      # Tai nghe Bluetooth + Củ sạc GaN
        (5, 6),      # Bàn phím cơ + Chuột gaming
        (11, 12),    # Serum B5 + Kem chống nắng
        (11, 13),    # Serum B5 + Sữa rửa mặt
        (14, 15),    # Giày chạy bộ + Bình nước thể thao
        (8, 10),     # Nồi chiên + Bình đun siêu tốc
    ]
    channels = ["Shopee", "TikTok Shop", "Website", "Cửa hàng trực tiếp", "Đại lý"]
    channel_weights = [0.30, 0.26, 0.18, 0.16, 0.10]
    payment_methods = ["COD", "Chuyển khoản QR", "Thẻ tín dụng", "Ví MoMo"]
    seller_pool = [user_ids[0], user_ids[1], user_ids[2], user_ids[3]]

    now = datetime.now()
    order_counter = 10001
    # Trọng số khách hàng để tạo phân phối Pareto 80/20 rõ rệt (top 20% khách mua nhiều hơn)
    cust_weights = [6.0 if i < 5 else (2.5 if i < 12 else 0.9) for i in range(len(cust_ids))]

    for day_offset in range(730, -1, -1):
        order_date = now - timedelta(days=day_offset)
        # Xu hướng tăng trưởng nhẹ theo thời gian + tính mùa vụ cuối năm
        trend_factor = 1.0 + (730 - day_offset) / 1460.0
        season_factor = 1.25 if order_date.month in (11, 12) else (1.1 if order_date.month in (6, 7) else 1.0)
        expected_orders = 1.1 * trend_factor * season_factor
        daily_orders = max(1, int(round(expected_orders + rng.uniform(-0.6, 0.9))))

        # Biến động giá theo đợt (giảm giá / tăng giá) để mô hình Price Elasticity ước lượng được độ co giãn âm
        cycle_idx = (day_offset // 20) % 5
        price_mult_map = [0.85, 0.92, 1.00, 1.06, 1.12]
        price_mult = price_mult_map[cycle_idx]

        for _ in range(daily_orders):
            # Nhóm At-Risk (chỉ số 18..21) ngừng mua trong 120 ngày gần nhất
            if day_offset < 120:
                eligible_idx = [i for i in range(len(cust_ids)) if i not in (18, 19, 20, 21)]
                w = [cust_weights[i] for i in eligible_idx]
                c_idx = rng.choices(eligible_idx, weights=w, k=1)[0]
            else:
                c_idx = rng.choices(range(len(cust_ids)), weights=cust_weights, k=1)[0]
            customer_id = cust_ids[c_idx]

            channel = rng.choices(channels, weights=channel_weights, k=1)[0]
            r_status = rng.random()
            if r_status < 0.84:
                status = "completed"
            elif r_status < 0.90:
                status = "shipping"
            elif r_status < 0.96:
                status = "cancelled"
            else:
                status = "refunded"

            seller_id = rng.choice(seller_pool)
            pay_method = rng.choice(payment_methods)
            order_code = f"ORD-{order_counter}"
            order_counter += 1

            # Chọn sản phẩm: 55% mua theo cặp bundle, 45% mua ngẫu nhiên 1-3 món
            chosen_indices = []
            if rng.random() < 0.55:
                a, b = rng.choice(affinity_bundles)
                chosen_indices = [a, b]
                if rng.random() < 0.25:
                    extra = rng.randint(0, len(products) - 1)
                    if extra not in chosen_indices:
                        chosen_indices.append(extra)
            else:
                # Tạo Pareto sản phẩm: 4 sản phẩm chủ lực (0, 4, 8, 14) xuất hiện thường xuyên hơn
                prod_weights = [4.0 if i in (0, 4, 8, 14) else 1.0 for i in range(len(products))]
                k_items = rng.choices([1, 2, 3], weights=[0.45, 0.40, 0.15], k=1)[0]
                chosen_indices = list(dict.fromkeys(rng.choices(range(len(products)), weights=prod_weights, k=k_items)))

            order_total = 0.0
            items_to_insert = []
            for p_idx in chosen_indices:
                p = products[p_idx]
                base_cost = float(p[3])
                base_price = float(p[4])
                unit_price = round(base_price * price_mult / 1000) * 1000
                # Khi giá thấp hơn -> nhu cầu (số lượng mua) tăng lên theo độ co giãn cầu ~ -1.35
                demand_boost = max(0.5, (base_price / unit_price) ** 1.35)
                base_qty = 1 if rng.random() > 0.32 * demand_boost else (2 if rng.random() > 0.35 * demand_boost else 3)
                qty = base_qty + (2 if channel == "Đại lý" else 0)
                item_total = unit_price * qty
                order_total += item_total
                items_to_insert.append((prod_ids[p_idx], qty, unit_price, base_cost, item_total))

            discount = round(order_total * rng.choice([0.05, 0.08, 0.10])) if rng.random() < 0.35 else 0.0
            net_total = max(0.0, order_total - discount)
            dt_full = order_date.replace(hour=rng.randint(8, 21), minute=rng.randint(0, 59), second=rng.randint(0, 59))
            date_str = dt_full.strftime("%Y-%m-%d %H:%M:%S")

            order_id = _insert_and_get_id(
                cursor,
                """INSERT INTO orders (order_code, customer_id, channel, total_amount, discount_amount, net_amount, payment_method, status, order_date, user_id)
                   OUTPUT INSERTED.id VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                """INSERT INTO orders (order_code, customer_id, channel, total_amount, discount_amount, net_amount, payment_method, status, order_date, user_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (order_code, customer_id, channel, order_total, discount, net_total, pay_method, status, date_str, seller_id),
            )

            for item in items_to_insert:
                cursor.execute(
                    """INSERT INTO order_items (order_id, product_id, quantity, unit_price, cost_price, total_price)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (order_id, item[0], item[1], item[2], item[3], item[4]),
                )

    # 6. Cập nhật tổng chi tiêu, số đơn và ngày mua cuối cho customers
    cursor.execute("""
        UPDATE customers
        SET total_spent = (
            SELECT COALESCE(SUM(net_amount), 0)
            FROM orders
            WHERE orders.customer_id = customers.id AND orders.status = 'completed'
        ),
        orders_count = (
            SELECT COUNT(id)
            FROM orders
            WHERE orders.customer_id = customers.id AND orders.status = 'completed'
        ),
        last_order_date = (
            SELECT MAX(order_date)
            FROM orders
            WHERE orders.customer_id = customers.id AND orders.status = 'completed'
        )
    """)

    # 7. Seed chi phí vận hành & quảng cáo (OPEX/Ads) cho 24 tháng theo từng kênh
    channel_ads_base = {
        "Shopee": 3200000,
        "TikTok Shop": 4100000,
        "Website": 1800000,
        "Cửa hàng trực tiếp": 1200000,
        "Đại lý": 900000,
    }
    for m_offset in range(24):
        dt_m = (now.replace(day=1) - timedelta(days=30 * m_offset))
        month_key = dt_m.strftime("%Y-%m")
        for ch, ads_base in channel_ads_base.items():
            ads_cost = round(ads_base * (0.85 + 0.3 * math.sin(m_offset / 2.0 + 1.0)), -4)
            rent_cost = 4000000 if ch == "Cửa hàng trực tiếp" else 500000
            salary_cost = 3500000 if ch in ("Shopee", "TikTok Shop", "Cửa hàng trực tiếp") else 1800000
            util_cost = 400000
            other_cost = 300000
            try:
                cursor.execute(
                    """INSERT INTO financial_expenses
                       (month_year, channel, rent_expense, salary_expense, marketing_expense, utilities_expense, other_expense, note, updated_by)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (month_key, ch, rent_cost, salary_cost, ads_cost, util_cost, other_cost, "Seed 24 tháng", user_ids[0]),
                )
            except Exception:
                pass

    conn.commit()
    conn.close()
    print(f"🎉 Đã nạp thành công {order_counter - 10001} đơn hàng (24 tháng) & chi phí Ads vào CSDL!")


if __name__ == "__main__":
    seed_database()
