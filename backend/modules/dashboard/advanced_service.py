"""
==============================================================================
DỊCH VỤ PHÂN TÍCH NÂNG CAO & TỐI ƯU CHIẾN LƯỢC (ADVANCED ANALYTICS SERVICE)
==============================================================================
Bao phủ toàn bộ thuật toán Python/SQL cho 6 giai đoạn:
- GĐ 1: Quản lý kênh bán hàng động (sales_channels) & bộ lọc đồng bộ
- GĐ 2: So sánh doanh thu (MoM / QoQ / YoY) & Phân tích Pareto 80/20
- GĐ 3: Thuật toán RFM chấm điểm 1-5, Repeat Rate, Historical CLV, Apriori & Gợi ý
- GĐ 4: Dự báo doanh thu (Linear Regression + Moving Average 7 ngày), Backtest MAPE/MAE & CI 95%
- GĐ 5: Độ co giãn cầu theo giá (Price Elasticity), What-if Simulation, Đánh giá & Phân bổ Ads
- GĐ 6: Cấu hình & Cảnh báo ngưỡng doanh thu/tồn kho, Xuất Excel (.xlsx) & PDF tiếng Việt
==============================================================================
"""

from __future__ import annotations

import io
import math
import os
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from itertools import combinations
from typing import Any, Dict, List, Optional, Tuple

from backend.config.db import DB_TYPE, get_db_connection


_DEFAULT_CHANNELS = [
    ("store", "Cửa hàng trực tiếp", "store", 0.0),
    ("shopee", "Shopee", "online", 6.5),
    ("tiktok", "TikTok Shop", "online", 7.0),
    ("website", "Website", "online", 1.5),
    ("agency", "Đại lý", "agency", 12.0),
]


def _normalize_row(row: Any) -> Dict[str, Any]:
    if row is None:
        return {}
    if isinstance(row, dict):
        return dict(row)
    return dict(row)


def _normalize_rows(rows: List[Any]) -> List[Dict[str, Any]]:
    return [_normalize_row(r) for r in (rows or [])]


def _parse_dt(val: Any) -> Optional[datetime]:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val
    s = str(val).strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s[:len(fmt) + 3] if "%f" in fmt else s[:19 if "H" in fmt else 10], fmt)
        except Exception:
            continue
    try:
        return datetime.fromisoformat(s.replace("Z", ""))
    except Exception:
        return None


def _net_item_revenue_expr() -> str:
    """Biểu thức SQL phân bổ doanh thu thuần về từng dòng order_items để khớp 100% với Dashboard & P&L."""
    return "CASE WHEN o.total_amount > 0 THEN (oi.total_price * 1.0 * o.net_amount / o.total_amount) ELSE oi.total_price END"


def _build_filter_sql(filters: Dict[str, Any], include_item_joins: bool = False) -> Tuple[str, List[Any]]:
    """Tạo mệnh đề WHERE đồng bộ cho thời gian, sản phẩm, nhóm hàng, khu vực, kênh bán, nhân viên."""
    clauses = ["o.status = 'completed'"]
    params: List[Any] = []

    if filters.get("user_id") is not None:
        clauses.append("o.user_id = ?")
        params.append(int(filters["user_id"]))
    if filters.get("employee_id") is not None:
        clauses.append("o.user_id = ?")
        params.append(int(filters["employee_id"]))
    if filters.get("channel") and str(filters["channel"]).lower() != "all":
        clauses.append("o.channel = ?")
        params.append(str(filters["channel"]))
    if filters.get("region") and str(filters["region"]).lower() != "all":
        clauses.append("c.city = ?")
        params.append(str(filters["region"]))
    if filters.get("from_date"):
        clauses.append("o.order_date >= ?")
        params.append(str(filters["from_date"]))
    if filters.get("to_date"):
        to_val = str(filters["to_date"])
        if len(to_val) == 10:
            to_val += " 23:59:59"
        clauses.append("o.order_date <= ?")
        params.append(to_val)
    if include_item_joins:
        if filters.get("product_id"):
            clauses.append("oi.product_id = ?")
            params.append(int(filters["product_id"]))
        if filters.get("category_id"):
            clauses.append("p.category_id = ?")
            params.append(int(filters["category_id"]))
    else:
        if filters.get("product_id"):
            clauses.append("EXISTS (SELECT 1 FROM order_items oi_f WHERE oi_f.order_id = o.id AND oi_f.product_id = ?)")
            params.append(int(filters["product_id"]))
        if filters.get("category_id"):
            clauses.append(
                "EXISTS (SELECT 1 FROM order_items oi_f JOIN products p_f ON oi_f.product_id = p_f.id "
                "WHERE oi_f.order_id = o.id AND p_f.category_id = ?)"
            )
            params.append(int(filters["category_id"]))

    return " AND ".join(clauses), params


class AdvancedAnalyticsService:
    # ==========================================================================
    # SCHEMA & QUẢN LÝ KÊNH BÁN HÀNG ĐỘNG (GIAI ĐOẠN 1)
    # ==========================================================================
    @staticmethod
    def ensure_schema(conn=None):
        own_conn = conn is None
        if own_conn:
            conn = get_db_connection()
        cursor = conn.cursor()
        try:
            if DB_TYPE == "mssql":
                cursor.execute("""
                    IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'sales_channels')
                    BEGIN
                        CREATE TABLE dbo.sales_channels (
                            id INT IDENTITY(1,1) PRIMARY KEY,
                            code NVARCHAR(50) NOT NULL UNIQUE,
                            name NVARCHAR(120) NOT NULL UNIQUE,
                            channel_type NVARCHAR(40) NOT NULL DEFAULT 'online',
                            commission_rate DECIMAL(5,2) NOT NULL DEFAULT 0,
                            is_active BIT NOT NULL DEFAULT 1,
                            created_at DATETIME DEFAULT GETDATE()
                        );
                    END
                """)
                cursor.execute("""
                    IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'revenue_alert_configs')
                    BEGIN
                        CREATE TABLE dbo.revenue_alert_configs (
                            id INT IDENTITY(1,1) PRIMARY KEY,
                            user_id INT NOT NULL DEFAULT 0,
                            period_type NVARCHAR(20) NOT NULL DEFAULT 'month',
                            min_revenue_threshold DECIMAL(18,2) NOT NULL DEFAULT 0,
                            low_stock_threshold INT NOT NULL DEFAULT 10,
                            updated_at DATETIME DEFAULT GETDATE(),
                            CONSTRAINT UQ_Alert_User_Period UNIQUE (user_id, period_type)
                        );
                    END
                """)
            else:
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS sales_channels (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        code TEXT NOT NULL UNIQUE,
                        name TEXT NOT NULL UNIQUE,
                        channel_type TEXT NOT NULL DEFAULT 'online',
                        commission_rate REAL NOT NULL DEFAULT 0,
                        is_active INTEGER NOT NULL DEFAULT 1,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS revenue_alert_configs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL DEFAULT 0,
                        period_type TEXT NOT NULL DEFAULT 'month',
                        min_revenue_threshold REAL NOT NULL DEFAULT 0,
                        low_stock_threshold INTEGER NOT NULL DEFAULT 10,
                        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE (user_id, period_type)
                    )
                """)

            for code, name, ctype, comm in _DEFAULT_CHANNELS:
                cursor.execute("SELECT id FROM sales_channels WHERE code = ? OR name = ?", (code, name))
                if not cursor.fetchone():
                    cursor.execute(
                        "INSERT INTO sales_channels (code, name, channel_type, commission_rate, is_active) VALUES (?, ?, ?, ?, 1)",
                        (code, name, ctype, comm),
                    )
            conn.commit()
        finally:
            if own_conn:
                conn.close()

    @staticmethod
    def list_channels(include_inactive: bool = False) -> List[Dict[str, Any]]:
        conn = get_db_connection()
        try:
            AdvancedAnalyticsService.ensure_schema(conn)
            cur = conn.cursor()
            sql = "SELECT id, code, name, channel_type, commission_rate, is_active FROM sales_channels"
            if not include_inactive:
                sql += " WHERE is_active = 1"
            sql += " ORDER BY id ASC"
            cur.execute(sql)
            rows = _normalize_rows(cur.fetchall())
            for r in rows:
                r["commission_rate"] = float(r.get("commission_rate") or 0)
                r["is_active"] = bool(r.get("is_active", 1))
            return rows
        finally:
            conn.close()

    @staticmethod
    def create_channel(code: str, name: str, channel_type: str = "online", commission_rate: float = 0.0) -> Dict[str, Any]:
        code_clean = code.strip().lower().replace(" ", "_")
        name_clean = name.strip()
        ctype = channel_type.strip().lower()
        if ctype not in ("store", "online", "agency"):
            raise ValueError("Loại kênh phải là 'store' (Cửa hàng), 'online' (Trực tuyến) hoặc 'agency' (Đại lý).")
        if not code_clean or not name_clean:
            raise ValueError("Mã kênh và tên kênh không được để trống.")
        if commission_rate < 0 or commission_rate > 100:
            raise ValueError("Tỷ lệ chiết khấu/hoa hồng phải nằm trong khoảng 0% - 100%.")

        conn = get_db_connection()
        try:
            AdvancedAnalyticsService.ensure_schema(conn)
            cur = conn.cursor()
            cur.execute("SELECT id FROM sales_channels WHERE LOWER(code) = ? OR LOWER(name) = LOWER(?)", (code_clean, name_clean))
            if cur.fetchone():
                raise ValueError(f"Kênh bán hàng '{name_clean}' hoặc mã '{code_clean}' đã tồn tại.")
            cur.execute(
                "INSERT INTO sales_channels (code, name, channel_type, commission_rate, is_active) VALUES (?, ?, ?, ?, 1)",
                (code_clean, name_clean, ctype, float(commission_rate)),
            )
            conn.commit()
            cur.execute("SELECT id, code, name, channel_type, commission_rate, is_active FROM sales_channels WHERE code = ?", (code_clean,))
            row = _normalize_row(cur.fetchone())
            row["commission_rate"] = float(row.get("commission_rate") or 0)
            row["is_active"] = bool(row.get("is_active", 1))
            return row
        finally:
            conn.close()

    @staticmethod
    def get_filter_options(user_id: Optional[int] = None, role: str = "user") -> Dict[str, Any]:
        conn = get_db_connection()
        try:
            AdvancedAnalyticsService.ensure_schema(conn)
            cur = conn.cursor()
            channels = AdvancedAnalyticsService.list_channels()

            cur.execute("SELECT id, name FROM categories ORDER BY name ASC")
            categories = _normalize_rows(cur.fetchall())

            if role in ("admin", "manager"):
                cur.execute("SELECT id, sku, name FROM products ORDER BY name ASC")
                products = _normalize_rows(cur.fetchall())
                cur.execute("SELECT DISTINCT city FROM customers WHERE city IS NOT NULL AND city <> '' ORDER BY city ASC")
                regions = [r["city"] for r in _normalize_rows(cur.fetchall())]
                cur.execute("SELECT id, full_name, email, role FROM users ORDER BY full_name ASC")
                employees = _normalize_rows(cur.fetchall())
            else:
                cur.execute("SELECT id, sku, name FROM products WHERE user_id = ? ORDER BY name ASC", (user_id,))
                products = _normalize_rows(cur.fetchall())
                cur.execute(
                    "SELECT DISTINCT city FROM customers WHERE user_id = ? AND city IS NOT NULL AND city <> '' ORDER BY city ASC",
                    (user_id,),
                )
                regions = [r["city"] for r in _normalize_rows(cur.fetchall())]
                employees = []

            return {
                "channels": channels,
                "categories": categories,
                "products": products,
                "regions": regions,
                "employees": employees,
            }
        finally:
            conn.close()

    # ==========================================================================
    # GIAI ĐOẠN 2: SO SÁNH DOANH THU (THÁNG/QUÝ/NĂM - MoM/QoQ/YoY) & PARETO 80/20
    # ==========================================================================
    @staticmethod
    def _period_bounds(period: str, year: int, month: int, quarter: int) -> Tuple[datetime, datetime, datetime, datetime, datetime, datetime, str, str, str]:
        p = period.lower()
        if p == "year":
            curr_start = datetime(year, 1, 1)
            curr_end = datetime(year, 12, 31, 23, 59, 59)
            prev_start = datetime(year - 1, 1, 1)
            prev_end = datetime(year - 1, 12, 31, 23, 59, 59)
            yoy_start, yoy_end = prev_start, prev_end
            return curr_start, curr_end, prev_start, prev_end, yoy_start, yoy_end, f"Năm {year}", f"Năm {year - 1}", f"Năm {year - 1}"

        if p == "quarter":
            q = max(1, min(4, quarter))
            start_m = (q - 1) * 3 + 1
            end_m = start_m + 2
            curr_start = datetime(year, start_m, 1)
            next_q_start = datetime(year + 1, 1, 1) if end_m == 12 else datetime(year, end_m + 1, 1)
            curr_end = next_q_start - timedelta(seconds=1)

            prev_q = 4 if q == 1 else q - 1
            prev_y = year - 1 if q == 1 else year
            p_start_m = (prev_q - 1) * 3 + 1
            p_end_m = p_start_m + 2
            prev_start = datetime(prev_y, p_start_m, 1)
            prev_next = datetime(prev_y + 1, 1, 1) if p_end_m == 12 else datetime(prev_y, p_end_m + 1, 1)
            prev_end = prev_next - timedelta(seconds=1)

            yoy_start = datetime(year - 1, start_m, 1)
            yoy_next = datetime(year, 1, 1) if end_m == 12 else datetime(year - 1, end_m + 1, 1)
            yoy_end = yoy_next - timedelta(seconds=1)
            return curr_start, curr_end, prev_start, prev_end, yoy_start, yoy_end, f"Q{q}/{year}", f"Q{prev_q}/{prev_y}", f"Q{q}/{year - 1}"

        # Mặc định: month
        m = max(1, min(12, month))
        curr_start = datetime(year, m, 1)
        next_m = datetime(year + 1, 1, 1) if m == 12 else datetime(year, m + 1, 1)
        curr_end = next_m - timedelta(seconds=1)

        prev_m = 12 if m == 1 else m - 1
        prev_y = year - 1 if m == 1 else year
        prev_start = datetime(prev_y, prev_m, 1)
        prev_end = curr_start - timedelta(seconds=1)

        yoy_start = datetime(year - 1, m, 1)
        yoy_next = datetime(year, 1, 1) if m == 12 else datetime(year - 1, m + 1, 1)
        yoy_end = yoy_next - timedelta(seconds=1)
        return curr_start, curr_end, prev_start, prev_end, yoy_start, yoy_end, f"{m:02d}/{year}", f"{prev_m:02d}/{prev_y}", f"{m:02d}/{year - 1}"

    @staticmethod
    def _query_period_metrics(cursor, start_dt: datetime, end_dt: datetime, base_filters: Dict[str, Any]) -> Dict[str, float]:
        f = dict(base_filters)
        f["from_date"] = start_dt.strftime("%Y-%m-%d %H:%M:%S")
        f["to_date"] = end_dt.strftime("%Y-%m-%d %H:%M:%S")
        where_sql, params = _build_filter_sql(f, include_item_joins=True)
        net_expr = _net_item_revenue_expr()

        sql = f"""
            SELECT
                COUNT(DISTINCT o.id) AS orders_count,
                COALESCE(SUM({net_expr}), 0) AS net_revenue,
                COALESCE(SUM(oi.cost_price * oi.quantity), 0) AS total_cogs,
                COALESCE(SUM(oi.quantity), 0) AS total_units
            FROM order_items oi
            JOIN orders o ON oi.order_id = o.id
            LEFT JOIN products p ON oi.product_id = p.id
            LEFT JOIN customers c ON o.customer_id = c.id
            WHERE {where_sql}
        """
        cursor.execute(sql, tuple(params))
        row = _normalize_row(cursor.fetchone())
        net_rev = round(float(row.get("net_revenue") or 0), 2)
        cogs = round(float(row.get("total_cogs") or 0), 2)
        gross_profit = round(net_rev - cogs, 2)
        orders_cnt = int(row.get("orders_count") or 0)
        return {
            "net_revenue": net_rev,
            "total_cogs": cogs,
            "gross_profit": gross_profit,
            "gross_margin_pct": round((gross_profit / net_rev) * 100, 2) if net_rev > 0 else 0.0,
            "orders_count": orders_cnt,
            "total_units": int(row.get("total_units") or 0),
            "aov": round(net_rev / orders_cnt, 2) if orders_cnt > 0 else 0.0,
        }

    @staticmethod
    def _delta_block(curr: float, ref: float) -> Dict[str, Any]:
        diff = round(curr - ref, 2)
        pct = round((diff / ref) * 100, 2) if ref > 0 else (100.0 if curr > 0 else 0.0)
        return {"diff": diff, "growth_pct": pct}

    @staticmethod
    def compare_revenue_periods(
        period: str = "month",
        year: Optional[int] = None,
        month: Optional[int] = None,
        quarter: Optional[int] = None,
        filters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        now = datetime.now()
        y = int(year or now.year)
        m = int(month or now.month)
        q = int(quarter or ((m - 1) // 3 + 1))
        base_filters = dict(filters or {})

        c_s, c_e, p_s, p_e, yoy_s, yoy_e, c_lbl, p_lbl, yoy_lbl = AdvancedAnalyticsService._period_bounds(period, y, m, q)

        conn = get_db_connection()
        try:
            cur = conn.cursor()
            curr_m = AdvancedAnalyticsService._query_period_metrics(cur, c_s, c_e, base_filters)
            prev_m = AdvancedAnalyticsService._query_period_metrics(cur, p_s, p_e, base_filters)
            yoy_m = AdvancedAnalyticsService._query_period_metrics(cur, yoy_s, yoy_e, base_filters)

            # Chuỗi biểu đồ tự động thay đổi theo đúng kỳ đang chọn (Tháng / Quý / Năm)
            trend = []
            if period == "year":
                for ty in (y - 2, y - 1, y):
                    ys, ye = datetime(ty, 1, 1), datetime(ty, 12, 31, 23, 59, 59)
                    ym_data = AdvancedAnalyticsService._query_period_metrics(cur, ys, ye, base_filters)
                    trend.append({
                        "label": f"Năm {ty}",
                        "net_revenue": ym_data["net_revenue"],
                        "gross_profit": ym_data["gross_profit"],
                        "orders_count": ym_data["orders_count"],
                    })
            elif period == "quarter":
                cur_q_idx = y * 4 + (q - 1)
                for offset in range(3, -1, -1):
                    q_idx = cur_q_idx - offset
                    ty, tq0 = divmod(q_idx, 4)
                    tq = tq0 + 1
                    sm = (tq - 1) * 3 + 1
                    em = sm + 2
                    qs = datetime(ty, sm, 1)
                    qe = (datetime(ty + 1, 1, 1) if em == 12 else datetime(ty, em + 1, 1)) - timedelta(seconds=1)
                    qm_data = AdvancedAnalyticsService._query_period_metrics(cur, qs, qe, base_filters)
                    trend.append({
                        "label": f"Q{tq}/{ty}",
                        "net_revenue": qm_data["net_revenue"],
                        "gross_profit": qm_data["gross_profit"],
                        "orders_count": qm_data["orders_count"],
                    })
            else:
                for offset in range(5, -1, -1):
                    m_idx = (y * 12 + (m - 1)) - offset
                    ty, tm = divmod(m_idx, 12)
                    tm += 1
                    ms = datetime(ty, tm, 1)
                    me = (datetime(ty + 1, 1, 1) if tm == 12 else datetime(ty, tm + 1, 1)) - timedelta(seconds=1)
                    mm = AdvancedAnalyticsService._query_period_metrics(cur, ms, me, base_filters)
                    trend.append({
                        "label": f"{tm:02d}/{ty}",
                        "net_revenue": mm["net_revenue"],
                        "gross_profit": mm["gross_profit"],
                        "orders_count": mm["orders_count"],
                    })

            return {
                "period_type": period,
                "labels": {"current": c_lbl, "previous": p_lbl, "yoy": yoy_lbl},
                "current": curr_m,
                "previous": prev_m,
                "yoy": yoy_m,
                "vs_previous": {
                    "revenue": AdvancedAnalyticsService._delta_block(curr_m["net_revenue"], prev_m["net_revenue"]),
                    "gross_profit": AdvancedAnalyticsService._delta_block(curr_m["gross_profit"], prev_m["gross_profit"]),
                    "orders": AdvancedAnalyticsService._delta_block(curr_m["orders_count"], prev_m["orders_count"]),
                },
                "vs_yoy": {
                    "revenue": AdvancedAnalyticsService._delta_block(curr_m["net_revenue"], yoy_m["net_revenue"]),
                    "gross_profit": AdvancedAnalyticsService._delta_block(curr_m["gross_profit"], yoy_m["gross_profit"]),
                    "orders": AdvancedAnalyticsService._delta_block(curr_m["orders_count"], yoy_m["orders_count"]),
                },
                "monthly_trend": trend,
            }
        finally:
            conn.close()

    @staticmethod
    def pareto_analysis(entity: str = "product", filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        ent = (entity or "product").lower()
        if ent not in ("product", "customer"):
            raise ValueError("Tham số entity phải là 'product' hoặc 'customer'.")

        where_sql, params = _build_filter_sql(filters or {}, include_item_joins=True)
        net_expr = _net_item_revenue_expr()

        conn = get_db_connection()
        try:
            cur = conn.cursor()
            if ent == "product":
                sql = f"""
                    SELECT
                        p.id AS entity_id,
                        p.sku AS code,
                        COALESCE(p.name, 'Sản phẩm #' + CAST(oi.product_id AS VARCHAR)) AS name,
                        COALESCE(cat.name, 'Chưa phân loại') AS group_name,
                        COALESCE(SUM({net_expr}), 0) AS net_revenue,
                        COALESCE(SUM(({net_expr}) - (oi.cost_price * oi.quantity)), 0) AS gross_profit,
                        COALESCE(SUM(oi.quantity), 0) AS units_sold,
                        COUNT(DISTINCT o.id) AS orders_count
                    FROM order_items oi
                    JOIN orders o ON oi.order_id = o.id
                    LEFT JOIN products p ON oi.product_id = p.id
                    LEFT JOIN categories cat ON p.category_id = cat.id
                    LEFT JOIN customers c ON o.customer_id = c.id
                    WHERE {where_sql}
                    GROUP BY p.id, p.sku, p.name, cat.name, oi.product_id
                    ORDER BY net_revenue DESC
                """
                if DB_TYPE != "mssql":
                    sql = sql.replace("CAST(oi.product_id AS VARCHAR)", "CAST(oi.product_id AS TEXT)").replace("'Sản phẩm #' + ", "'Sản phẩm #' || ")
            else:
                sql = f"""
                    SELECT
                        c.id AS entity_id,
                        COALESCE(c.phone, c.email, '') AS code,
                        COALESCE(c.name, 'Khách vãng lai') AS name,
                        COALESCE(c.city, 'Khác') AS group_name,
                        COALESCE(SUM({net_expr}), 0) AS net_revenue,
                        COALESCE(SUM(({net_expr}) - (oi.cost_price * oi.quantity)), 0) AS gross_profit,
                        COALESCE(SUM(oi.quantity), 0) AS units_sold,
                        COUNT(DISTINCT o.id) AS orders_count
                    FROM order_items oi
                    JOIN orders o ON oi.order_id = o.id
                    LEFT JOIN products p ON oi.product_id = p.id
                    LEFT JOIN customers c ON o.customer_id = c.id
                    WHERE {where_sql} AND c.id IS NOT NULL
                    GROUP BY c.id, c.phone, c.email, c.name, c.city
                    ORDER BY net_revenue DESC
                """
            cur.execute(sql, tuple(params))
            rows = _normalize_rows(cur.fetchall())

            total_revenue = sum(float(r.get("net_revenue") or 0) for r in rows)
            items = []
            cumulative_rev = 0.0
            core_80_count = 0
            reached_80 = False

            for idx, r in enumerate(rows, 1):
                rev = round(float(r.get("net_revenue") or 0), 2)
                gp = round(float(r.get("gross_profit") or 0), 2)
                share = round((rev / total_revenue) * 100, 2) if total_revenue > 0 else 0.0
                cumulative_rev += rev
                cum_pct = round((cumulative_rev / total_revenue) * 100, 2) if total_revenue > 0 else 0.0
                is_core = not reached_80
                if is_core:
                    core_80_count += 1
                if cum_pct >= 80.0:
                    reached_80 = True

                items.append({
                    "rank": idx,
                    "entity_id": r.get("entity_id"),
                    "code": r.get("code") or "",
                    "name": r.get("name") or "Không tên",
                    "group_name": r.get("group_name") or "",
                    "net_revenue": rev,
                    "gross_profit": gp,
                    "units_sold": int(r.get("units_sold") or 0),
                    "orders_count": int(r.get("orders_count") or 0),
                    "revenue_share_pct": share,
                    "cumulative_pct": cum_pct,
                    "is_core_80": is_core,
                })

            total_entities = len(items)
            core_ratio = round((core_80_count / total_entities) * 100, 1) if total_entities > 0 else 0.0
            return {
                "entity": ent,
                "total_revenue": round(total_revenue, 2),
                "total_entities": total_entities,
                "core_80_count": core_80_count,
                "core_80_entity_pct": core_ratio,
                "threshold_pct": 80.0,
                "items": items,
                "has_sufficient_data": total_entities >= 2 and total_revenue > 0,
            }
        finally:
            conn.close()

    # ==========================================================================
    # GIAI ĐOẠN 3: RFM 1-5, REPEAT RATE, HISTORICAL CLV, APRIORI & GỢI Ý BÁN KÈM
    # ==========================================================================
    @staticmethod
    def _score_quintile(values: List[float], reverse: bool = False) -> List[int]:
        """Chấm điểm 1..5 dựa theo thứ hạng phân vị (quintile)."""
        n = len(values)
        if n == 0:
            return []
        if n == 1:
            return [3]
        indexed = sorted(enumerate(values), key=lambda x: x[1], reverse=reverse)
        scores = [3] * n
        for rank, (orig_idx, _) in enumerate(indexed):
            pct = rank / max(1, n - 1)
            scores[orig_idx] = min(5, max(1, int(pct * 5) + 1))
        return scores

    @staticmethod
    def _classify_rfm_segment(r_score: int, f_score: int, m_score: int) -> str:
        avg_fm = (f_score + m_score) / 2.0
        if r_score >= 4 and avg_fm >= 4.0:
            return "Champions"
        if r_score >= 3 and f_score >= 4:
            return "Loyal"
        if r_score >= 4 and f_score <= 2:
            return "New"
        if r_score >= 3 and avg_fm >= 2.5:
            return "Potential"
        if r_score <= 2 and avg_fm >= 3.0:
            return "At-Risk"
        return "Lost"

    @staticmethod
    def rfm_and_clv_analysis(filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        where_sql, params = _build_filter_sql(filters or {}, include_item_joins=False)
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            sql = f"""
                SELECT
                    c.id AS customer_id,
                    c.name,
                    c.email,
                    c.phone,
                    COALESCE(c.city, 'Khác') AS city,
                    COUNT(DISTINCT o.id) AS frequency,
                    COALESCE(SUM(o.net_amount), 0) AS monetary,
                    MIN(o.order_date) AS first_order_date,
                    MAX(o.order_date) AS last_order_date
                FROM orders o
                JOIN customers c ON o.customer_id = c.id
                WHERE {where_sql}
                GROUP BY c.id, c.name, c.email, c.phone, c.city
            """
            cur.execute(sql, tuple(params))
            rows = _normalize_rows(cur.fetchall())

            # Lấy COGS theo từng khách hàng để tính Historical CLV theo cả doanh thu & lợi nhuận gộp
            where_i, params_i = _build_filter_sql(filters or {}, include_item_joins=True)
            cur.execute(f"""
                SELECT o.customer_id, COALESCE(SUM(oi.cost_price * oi.quantity), 0) AS total_cogs
                FROM order_items oi
                JOIN orders o ON oi.order_id = o.id
                LEFT JOIN products p ON oi.product_id = p.id
                LEFT JOIN customers c ON o.customer_id = c.id
                WHERE {where_i} AND o.customer_id IS NOT NULL
                GROUP BY o.customer_id
            """, tuple(params_i))
            cogs_map = {r["customer_id"]: float(r.get("total_cogs") or 0) for r in _normalize_rows(cur.fetchall())}

            if not rows:
                return {
                    "has_sufficient_data": False,
                    "summary": {
                        "total_customers": 0,
                        "repeat_customers": 0,
                        "repeat_customer_rate_pct": 0.0,
                        "avg_historical_clv": 0.0,
                        "avg_gross_profit_clv": 0.0,
                        "total_clv": 0.0,
                    },
                    "segment_distribution": [],
                    "customers": [],
                }

            # Mốc tham chiếu = ngày đơn gần nhất + 1 ngày (ổn định kể cả dữ liệu lịch sử)
            parsed_dates = [_parse_dt(r.get("last_order_date")) for r in rows]
            valid_dts = [d for d in parsed_dates if d is not None]
            ref_date = max(valid_dts) if valid_dts else datetime.now()

            recencies, frequencies, monetaries = [], [], []
            for r, last_dt in zip(rows, parsed_dates):
                rec = max(0, (ref_date - last_dt).days) if last_dt else 999
                freq = int(r.get("frequency") or 0)
                mon = float(r.get("monetary") or 0)
                recencies.append(float(rec))
                frequencies.append(float(freq))
                monetaries.append(mon)

            # Recency càng nhỏ điểm càng cao (reverse=True); Frequency & Monetary càng lớn điểm càng cao
            r_scores = AdvancedAnalyticsService._score_quintile(recencies, reverse=True)
            f_scores = AdvancedAnalyticsService._score_quintile(frequencies, reverse=False)
            m_scores = AdvancedAnalyticsService._score_quintile(monetaries, reverse=False)

            customers_out = []
            seg_stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"segment": "", "count": 0, "total_clv": 0.0, "total_orders": 0})
            repeat_count = 0

            for idx, r in enumerate(rows):
                cid = r["customer_id"]
                rec = int(recencies[idx])
                freq = int(frequencies[idx])
                mon = round(monetaries[idx], 2)
                cogs = round(cogs_map.get(cid, 0.0), 2)
                gp_clv = round(mon - cogs, 2)
                rs, fs, ms = r_scores[idx], f_scores[idx], m_scores[idx]
                seg = AdvancedAnalyticsService._classify_rfm_segment(rs, fs, ms)

                if freq >= 2:
                    repeat_count += 1

                first_dt = _parse_dt(r.get("first_order_date"))
                last_dt = parsed_dates[idx]
                lifespan_days = max(1, (last_dt - first_dt).days) if (first_dt and last_dt) else 1

                customers_out.append({
                    "customer_id": cid,
                    "name": r.get("name") or "Khách hàng",
                    "email": r.get("email") or "",
                    "phone": r.get("phone") or "",
                    "city": r.get("city") or "Khác",
                    "recency_days": rec,
                    "frequency": freq,
                    "monetary": mon,
                    "historical_clv": mon,
                    "gross_profit_clv": gp_clv,
                    "aov": round(mon / freq, 2) if freq > 0 else 0.0,
                    "lifespan_days": lifespan_days,
                    "r_score": rs,
                    "f_score": fs,
                    "m_score": ms,
                    "rfm_code": f"{rs}{fs}{ms}",
                    "rfm_total": rs + fs + ms,
                    "segment": seg,
                })

                s_obj = seg_stats[seg]
                s_obj["segment"] = seg
                s_obj["count"] += 1
                s_obj["total_clv"] = round(s_obj["total_clv"] + mon, 2)
                s_obj["total_orders"] += freq

            customers_out.sort(key=lambda x: x["historical_clv"], reverse=True)
            total_c = len(customers_out)
            total_clv = round(sum(c["historical_clv"] for c in customers_out), 2)
            total_gp_clv = round(sum(c["gross_profit_clv"] for c in customers_out), 2)
            seg_dist = sorted(seg_stats.values(), key=lambda s: s["total_clv"], reverse=True)
            for s in seg_dist:
                s["pct"] = round((s["count"] / total_c) * 100, 1) if total_c > 0 else 0.0

            return {
                "has_sufficient_data": total_c > 0,
                "summary": {
                    "total_customers": total_c,
                    "repeat_customers": repeat_count,
                    "repeat_customer_rate_pct": round((repeat_count / total_c) * 100, 2) if total_c > 0 else 0.0,
                    "avg_historical_clv": round(total_clv / total_c, 2) if total_c > 0 else 0.0,
                    "avg_gross_profit_clv": round(total_gp_clv / total_c, 2) if total_c > 0 else 0.0,
                    "total_clv": total_clv,
                },
                "segment_distribution": seg_dist,
                "customers": customers_out,
            }
        finally:
            conn.close()

    @staticmethod
    def market_basket_apriori(
        min_support: float = 0.02,
        min_confidence: float = 0.15,
        filters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        where_sql, params = _build_filter_sql(filters or {}, include_item_joins=True)
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute(f"""
                SELECT o.id AS order_id, oi.product_id, COALESCE(p.name, 'SP') AS product_name, COALESCE(p.sku, '') AS sku
                FROM order_items oi
                JOIN orders o ON oi.order_id = o.id
                LEFT JOIN products p ON oi.product_id = p.id
                LEFT JOIN customers c ON o.customer_id = c.id
                WHERE {where_sql} AND oi.product_id IS NOT NULL
            """, tuple(params))
            rows = _normalize_rows(cur.fetchall())

            baskets: Dict[int, set] = defaultdict(set)
            prod_meta: Dict[int, Dict[str, Any]] = {}
            for r in rows:
                oid = int(r["order_id"])
                pid = int(r["product_id"])
                baskets[oid].add(pid)
                prod_meta[pid] = {"id": pid, "name": r["product_name"], "sku": r["sku"]}

            total_tx = len(baskets)
            if total_tx < 3:
                return {
                    "has_sufficient_data": False,
                    "message": "Chưa đủ giao dịch hoàn tất (cần tối thiểu 3 đơn hàng) để khai phá luật kết hợp Apriori.",
                    "total_transactions": total_tx,
                    "multi_item_transactions": 0,
                    "rules": [],
                }

            multi_tx = sum(1 for items in baskets.values() if len(items) >= 2)
            item_counts: Counter = Counter()
            pair_counts: Counter = Counter()

            for items in baskets.values():
                for pid in items:
                    item_counts[pid] += 1
                if len(items) >= 2:
                    for a, b in combinations(sorted(items), 2):
                        pair_counts[(a, b)] += 1

            rules = []
            for (a, b), ab_count in pair_counts.items():
                support = ab_count / total_tx
                if support < min_support:
                    continue
                supp_a = item_counts[a] / total_tx
                supp_b = item_counts[b] / total_tx

                for ant, cons, supp_ant, supp_cons in ((a, b, supp_a, supp_b), (b, a, supp_b, supp_a)):
                    conf = ab_count / item_counts[ant]
                    if conf < min_confidence:
                        continue
                    lift = conf / supp_cons if supp_cons > 0 else 0.0
                    rules.append({
                        "antecedent_id": ant,
                        "antecedent_name": prod_meta[ant]["name"],
                        "antecedent_sku": prod_meta[ant]["sku"],
                        "consequent_id": cons,
                        "consequent_name": prod_meta[cons]["name"],
                        "consequent_sku": prod_meta[cons]["sku"],
                        "co_occurrence": ab_count,
                        "support": round(support, 4),
                        "support_pct": round(support * 100, 2),
                        "confidence": round(conf, 4),
                        "confidence_pct": round(conf * 100, 2),
                        "lift": round(lift, 3),
                    })

            rules.sort(key=lambda r: (r["lift"], r["confidence"], r["support"]), reverse=True)
            return {
                "has_sufficient_data": len(rules) > 0,
                "message": "" if rules else "Không tìm thấy cặp sản phẩm nào đạt ngưỡng Support/Confidence hiện tại. Hãy thử giảm ngưỡng lọc.",
                "total_transactions": total_tx,
                "multi_item_transactions": multi_tx,
                "min_support": min_support,
                "min_confidence": min_confidence,
                "rules": rules[:40],
            }
        finally:
            conn.close()

    @staticmethod
    def recommend_for_customer(customer_id: int, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute("SELECT id, name, email, phone, city FROM customers WHERE id = ?", (customer_id,))
            cust = _normalize_row(cur.fetchone())
            if not cust:
                raise ValueError(f"Không tìm thấy khách hàng ID {customer_id}.")

            # Sản phẩm khách đã từng mua
            cur.execute("""
                SELECT DISTINCT oi.product_id, p.name, p.sku
                FROM order_items oi
                JOIN orders o ON oi.order_id = o.id
                JOIN products p ON oi.product_id = p.id
                WHERE o.customer_id = ? AND o.status = 'completed'
            """, (customer_id,))
            bought_rows = _normalize_rows(cur.fetchall())
            bought_ids = {int(r["product_id"]) for r in bought_rows}

            basket_res = AdvancedAnalyticsService.market_basket_apriori(min_support=0.01, min_confidence=0.1, filters=filters)
            recs_by_pid: Dict[int, Dict[str, Any]] = {}

            for rule in basket_res.get("rules", []):
                if rule["antecedent_id"] in bought_ids and rule["consequent_id"] not in bought_ids:
                    cid = rule["consequent_id"]
                    score = round(rule["confidence"] * rule["lift"], 4)
                    if cid not in recs_by_pid or score > recs_by_pid[cid]["score"]:
                        recs_by_pid[cid] = {
                            "product_id": cid,
                            "name": rule["consequent_name"],
                            "sku": rule["consequent_sku"],
                            "reason": f"Thường được mua cùng '{rule['antecedent_name']}' (Confidence {rule['confidence_pct']}%, Lift {rule['lift']})",
                            "confidence_pct": rule["confidence_pct"],
                            "lift": rule["lift"],
                            "score": score,
                            "source": "apriori",
                        }

            recommendations = sorted(recs_by_pid.values(), key=lambda x: x["score"], reverse=True)[:6]

            # Nếu chưa đủ 5 gợi ý từ Apriori, bổ sung top sản phẩm bán chạy khách chưa mua
            if len(recommendations) < 5:
                exclude = bought_ids | {r["product_id"] for r in recommendations}
                where_sql, params = _build_filter_sql(filters or {}, include_item_joins=True)
                cur.execute(f"""
                    SELECT oi.product_id, p.name, p.sku, SUM(oi.quantity) AS sold_qty
                    FROM order_items oi
                    JOIN orders o ON oi.order_id = o.id
                    JOIN products p ON oi.product_id = p.id
                    LEFT JOIN customers c ON o.customer_id = c.id
                    WHERE {where_sql}
                    GROUP BY oi.product_id, p.name, p.sku
                    ORDER BY sold_qty DESC
                """, tuple(params))
                for r in _normalize_rows(cur.fetchall()):
                    pid = int(r["product_id"])
                    if pid in exclude:
                        continue
                    recommendations.append({
                        "product_id": pid,
                        "name": r["name"],
                        "sku": r["sku"],
                        "reason": f"Sản phẩm bán chạy hàng đầu ({int(r['sold_qty'])} lượt bán) mà khách chưa từng mua",
                        "confidence_pct": None,
                        "lift": None,
                        "score": 0.0,
                        "source": "popular",
                    })
                    if len(recommendations) >= 5:
                        break

            return {
                "customer": cust,
                "purchased_products": bought_rows,
                "recommendations": recommendations,
            }
        finally:
            conn.close()

    # ==========================================================================
    # GIAI ĐOẠN 4: DỰ BÁO DOANH THU (LINEAR REGRESSION + MA7, MAPE/MAE, CI 95%)
    # ==========================================================================
    @staticmethod
    def _fit_linear_regression(y_vals: List[float]) -> Tuple[float, float]:
        """OLS đơn giản y = a + b*x với x = 0..n-1."""
        n = len(y_vals)
        if n == 0:
            return 0.0, 0.0
        if n == 1:
            return y_vals[0], 0.0
        x_mean = (n - 1) / 2.0
        y_mean = sum(y_vals) / n
        num = sum((i - x_mean) * (y_vals[i] - y_mean) for i in range(n))
        den = sum((i - x_mean) ** 2 for i in range(n))
        slope = num / den if den != 0 else 0.0
        intercept = y_mean - slope * x_mean
        return intercept, slope

    @staticmethod
    def _eval_errors(actual: List[float], predicted: List[float]) -> Dict[str, Any]:
        if not actual or len(actual) != len(predicted):
            return {"mae": 0.0, "mape": None, "residuals": [], "std_error": 0.0}
        abs_errs = [abs(a - p) for a, p in zip(actual, predicted)]
        residuals = [a - p for a, p in zip(actual, predicted)]
        mae = round(sum(abs_errs) / len(abs_errs), 2)
        non_zero = [(a, p) for a, p in zip(actual, predicted) if a > 0]
        mape = round((sum(abs(a - p) / a for a, p in non_zero) / len(non_zero)) * 100, 2) if non_zero else None
        std_err = statistics.stdev(residuals) if len(residuals) >= 2 else (abs_errs[0] if abs_errs else 0.0)
        return {"mae": mae, "mape": mape, "residuals": residuals, "std_error": round(std_err, 2)}

    @staticmethod
    def forecast_revenue(
        history_days: int = 180,
        horizon: int = 14,
        filters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if horizon not in (7, 14, 30):
            raise ValueError("Chân trời dự báo chỉ hỗ trợ 7, 14 hoặc 30 ngày.")
        history_days = max(21, min(730, int(history_days)))

        f = dict(filters or {})
        conn = get_db_connection()
        try:
            cur = conn.cursor()
            where_sql, params = _build_filter_sql(f, include_item_joins=False)
            cur.execute(f"""
                SELECT o.order_date, o.net_amount
                FROM orders o
                LEFT JOIN customers c ON o.customer_id = c.id
                WHERE {where_sql}
                ORDER BY o.order_date ASC
            """, tuple(params))
            rows = _normalize_rows(cur.fetchall())

            daily_map: Dict[str, float] = defaultdict(float)
            valid_dates: List[datetime] = []
            for r in rows:
                dt = _parse_dt(r.get("order_date"))
                if dt:
                    dkey = dt.strftime("%Y-%m-%d")
                    daily_map[dkey] += float(r.get("net_amount") or 0)
                    valid_dates.append(dt)

            active_days = len(daily_map)
            if active_days < 10:
                return {
                    "has_sufficient_data": False,
                    "warning": f"Thiếu dữ liệu lịch sử để huấn luyện và đánh giá dự báo (hiện chỉ có {active_days} ngày có đơn hàng, cần tối thiểu 10 ngày).",
                    "horizon": horizon,
                    "history_days": history_days,
                    "models": {},
                    "recommended_model": None,
                    "history_series": [],
                    "forecast_series": [],
                }

            end_date = max(valid_dates).replace(hour=0, minute=0, second=0, microsecond=0)
            earliest = min(valid_dates).replace(hour=0, minute=0, second=0, microsecond=0)
            span_days = min(history_days - 1, max(13, (end_date - earliest).days))
            start_date = end_date - timedelta(days=span_days)

            series_dates: List[str] = []
            series_vals: List[float] = []
            cur_d = start_date
            while cur_d <= end_date:
                key = cur_d.strftime("%Y-%m-%d")
                series_dates.append(key)
                series_vals.append(round(daily_map.get(key, 0.0), 2))
                cur_d += timedelta(days=1)

            n = len(series_vals)
            # Chia train / test theo đúng thứ tự thời gian (80/20, test tối thiểu 7 ngày)
            test_size = max(7, min(horizon, n // 4))
            train_size = n - test_size
            train_y = series_vals[:train_size]
            test_y = series_vals[train_size:]

            # 1) Linear Regression trên tập train -> dự báo tập test
            a_tr, b_tr = AdvancedAnalyticsService._fit_linear_regression(train_y)
            lr_test_pred = [max(0.0, round(a_tr + b_tr * (train_size + i), 2)) for i in range(test_size)]
            lr_eval = AdvancedAnalyticsService._eval_errors(test_y, lr_test_pred)

            # 2) Moving Average 7 ngày (rolling out-of-sample trên tập test)
            ma_test_pred = []
            rolling_buf = list(train_y)
            for i in range(test_size):
                win = rolling_buf[-7:] if len(rolling_buf) >= 7 else rolling_buf
                pred = max(0.0, round(sum(win) / len(win), 2)) if win else 0.0
                ma_test_pred.append(pred)
                rolling_buf.append(test_y[i])
            ma_eval = AdvancedAnalyticsService._eval_errors(test_y, ma_test_pred)

            # Chọn mô hình có sai số thấp hơn (ưu tiên MAPE nếu có, fallback MAE)
            lr_score = lr_eval["mape"] if lr_eval["mape"] is not None else lr_eval["mae"]
            ma_score = ma_eval["mape"] if ma_eval["mape"] is not None else ma_eval["mae"]
            best_model = "moving_average_7" if ma_score < lr_score else "linear_regression"
            best_eval = ma_eval if best_model == "moving_average_7" else lr_eval
            best_test_pred = ma_test_pred if best_model == "moving_average_7" else lr_test_pred

            # Khoảng dự báo 95% dựa trên sai số ngoài mẫu (out-of-sample std error)
            z_95 = 1.96
            half_width = round(z_95 * best_eval["std_error"], 2)
            covered = sum(
                1 for actual, pred in zip(test_y, best_test_pred)
                if max(0.0, pred - half_width) <= actual <= (pred + half_width)
            )
            empirical_coverage_pct = round((covered / test_size) * 100, 1) if test_size > 0 else 0.0

            # Huấn luyện lại trên toàn bộ lịch sử để dự báo `horizon` ngày tương lai
            a_full, b_full = AdvancedAnalyticsService._fit_linear_regression(series_vals)
            ma_full_buf = list(series_vals)
            forecast_series = []
            for h in range(1, horizon + 1):
                f_date = (end_date + timedelta(days=h)).strftime("%Y-%m-%d")
                lr_val = max(0.0, round(a_full + b_full * (n - 1 + h), 2))
                win = ma_full_buf[-7:] if len(ma_full_buf) >= 7 else ma_full_buf
                ma_val = max(0.0, round(sum(win) / len(win), 2)) if win else 0.0
                ma_full_buf.append(ma_val)

                chosen = ma_val if best_model == "moving_average_7" else lr_val
                # Mở rộng nhẹ độ bất định theo sqrt(h/7) cho horizon xa hơn
                scale = math.sqrt(max(1.0, h / 7.0))
                hw = round(half_width * scale, 2)
                forecast_series.append({
                    "date": f_date,
                    "predicted": chosen,
                    "linear_regression": lr_val,
                    "moving_average_7": ma_val,
                    "lower_95": max(0.0, round(chosen - hw, 2)),
                    "upper_95": round(chosen + hw, 2),
                })

            warning_msg = None
            if active_days < 30:
                warning_msg = f"Dữ liệu hiện có {active_days} ngày phát sinh đơn hàng (nên có tối thiểu 30 ngày để khoảng dự báo 95% ổn định hơn)."

            return {
                "has_sufficient_data": True,
                "warning": warning_msg,
                "horizon": horizon,
                "history_days_used": n,
                "active_days": active_days,
                "train_size": train_size,
                "test_size": test_size,
                "recommended_model": best_model,
                "recommended_label": "Moving Average 7 ngày (MA7)" if best_model == "moving_average_7" else "Linear Regression (Hồi quy tuyến tính)",
                "models": {
                    "linear_regression": {
                        "label": "Linear Regression",
                        "mae": lr_eval["mae"],
                        "mape": lr_eval["mape"],
                        "std_error": lr_eval["std_error"],
                        "slope_per_day": round(b_full, 2),
                    },
                    "moving_average_7": {
                        "label": "Moving Average 7 ngày",
                        "mae": ma_eval["mae"],
                        "mape": ma_eval["mape"],
                        "std_error": ma_eval["std_error"],
                    },
                },
                "prediction_interval_95": {
                    "half_width_base": half_width,
                    "empirical_coverage_pct": empirical_coverage_pct,
                    "target_coverage_pct": 95.0,
                    "coverage_ok": empirical_coverage_pct >= 80.0,
                },
                "total_forecast_revenue": round(sum(x["predicted"] for x in forecast_series), 2),
                "history_series": [{"date": d, "actual": v} for d, v in zip(series_dates[-60:], series_vals[-60:])],
                "forecast_series": forecast_series,
            }
        finally:
            conn.close()

    # ==========================================================================
    # GIAI ĐOẠN 5: PRICE ELASTICITY, WHAT-IF SIMULATION & PHÂN BỔ NGÂN SÁCH ADS
    # ==========================================================================
    @staticmethod
    def estimate_price_elasticity(product_id: Optional[int] = None, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        f = dict(filters or {})
        if product_id:
            f["product_id"] = int(product_id)
        where_sql, params = _build_filter_sql(f, include_item_joins=True)

        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute(f"""
                SELECT oi.product_id, p.name AS product_name, oi.unit_price, oi.quantity, oi.cost_price, o.order_date
                FROM order_items oi
                JOIN orders o ON oi.order_id = o.id
                LEFT JOIN products p ON oi.product_id = p.id
                LEFT JOIN customers c ON o.customer_id = c.id
                WHERE {where_sql} AND oi.unit_price > 0 AND oi.quantity > 0
            """, tuple(params))
            rows = _normalize_rows(cur.fetchall())

            # Gom theo từng mức giá (làm tròn 1.000đ) để ước lượng đường cầu Q(P)
            price_buckets: Dict[float, Dict[str, float]] = defaultdict(lambda: {"qty": 0.0, "tx": 0.0, "rev": 0.0, "cost": 0.0})
            for r in rows:
                p_val = round(float(r["unit_price"]) / 1000.0) * 1000.0
                q_val = float(r["quantity"])
                c_val = float(r.get("cost_price") or 0)
                b = price_buckets[p_val]
                b["qty"] += q_val
                b["tx"] += 1
                b["rev"] += float(r["unit_price"]) * q_val
                b["cost"] += c_val * q_val

            points = []
            for p_val, b in sorted(price_buckets.items()):
                avg_qty = b["qty"] / b["tx"]
                points.append({
                    "price": p_val,
                    "avg_quantity_per_order": round(avg_qty, 3),
                    "total_quantity": int(b["qty"]),
                    "transactions": int(b["tx"]),
                })

            total_obs = len(rows)
            distinct_prices = len(points)
            if distinct_prices < 3 or total_obs < 6:
                return {
                    "has_sufficient_data": False,
                    "warning": f"Không đủ biến động giá lịch sử để ước lượng độ co giãn cầu (chỉ có {distinct_prices} mức giá từ {total_obs} dòng bán; cần tối thiểu 3 mức giá và 6 quan sát).",
                    "elasticity": None,
                    "r_squared": None,
                    "distinct_price_points": distinct_prices,
                    "observations": total_obs,
                    "recommendation": {
                        "action": "insufficient_data",
                        "title": "Chưa đủ dữ liệu biến động giá",
                        "detail": "Hãy thử nghiệm các chương trình khuyến mãi/giá khác nhau hoặc chạy seed dữ liệu 24 tháng để hệ thống đủ quan sát hồi quy log-log.",
                    },
                    "price_points": points,
                }

            # Hồi quy log-log OLS: ln(Q) = alpha + epsilon * ln(P)
            xs = [math.log(pt["price"]) for pt in points]
            ys = [math.log(pt["avg_quantity_per_order"]) for pt in points]
            x_mean = sum(xs) / len(xs)
            y_mean = sum(ys) / len(ys)
            sxx = sum((x - x_mean) ** 2 for x in xs)
            sxy = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, ys))
            syy = sum((y - y_mean) ** 2 for y in ys)

            epsilon = round(sxy / sxx, 3) if sxx > 0 else 0.0
            r_sq = round((sxy ** 2) / (sxx * syy), 3) if (sxx > 0 and syy > 0) else 0.0

            abs_e = abs(epsilon)
            if epsilon < 0 and abs_e > 1.15:
                rec = {
                    "action": "discount_or_promo",
                    "title": "Cầu co giãn mạnh — Nên giảm giá nhẹ hoặc khuyến mãi theo combo",
                    "detail": f"Hệ số co giãn ε = {epsilon} (|ε| > 1.15): Khi giảm giá 5–10%, sản lượng dự kiến tăng mạnh hơn tỷ lệ giảm giá, giúp tổng doanh thu tăng trưởng.",
                }
            elif epsilon < 0 and abs_e < 0.85:
                rec = {
                    "action": "increase_price",
                    "title": "Cầu ít co giãn — Có dư địa tăng giá 3–5% để tăng biên lợi nhuận",
                    "detail": f"Hệ số co giãn ε = {epsilon} (|ε| < 0.85): Khách hàng ít nhạy cảm về giá; tăng giá nhẹ 3–5% giúp tăng trực tiếp lợi nhuận gộp mà sản lượng giảm không đáng kể.",
                }
            else:
                rec = {
                    "action": "keep_price_bundle",
                    "title": "Cầu co giãn đơn vị / ổn định — Nên giữ giá niêm yết & tối ưu combo",
                    "detail": f"Hệ số co giãn ε = {epsilon}: Thay đổi giá tác động cân bằng lên doanh thu. Ưu tiên giữ giá ổn định và bán kèm combo để nâng giá trị đơn trung bình (AOV).",
                }

            return {
                "has_sufficient_data": True,
                "warning": None,
                "elasticity": epsilon,
                "r_squared": r_sq,
                "distinct_price_points": distinct_prices,
                "observations": total_obs,
                "recommendation": rec,
                "price_points": points,
            }
        finally:
            conn.close()

    @staticmethod
    def what_if_simulation(
        price_change_pct: float,
        product_id: Optional[int] = None,
        filters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if price_change_pct < -50 or price_change_pct > 100:
            raise ValueError("Tỷ lệ thay đổi giá mô phỏng phải nằm trong khoảng -50% đến +100%.")

        f = dict(filters or {})
        if product_id:
            f["product_id"] = int(product_id)
        where_sql, params = _build_filter_sql(f, include_item_joins=True)
        net_expr = _net_item_revenue_expr()

        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute(f"""
                SELECT
                    COALESCE(SUM(oi.quantity), 0) AS total_units,
                    COALESCE(SUM({net_expr}), 0) AS net_revenue,
                    COALESCE(SUM(oi.cost_price * oi.quantity), 0) AS total_cogs
                FROM order_items oi
                JOIN orders o ON oi.order_id = o.id
                LEFT JOIN products p ON oi.product_id = p.id
                LEFT JOIN customers c ON o.customer_id = c.id
                WHERE {where_sql}
            """, tuple(params))
            row = _normalize_row(cur.fetchone())

            base_units = float(row.get("total_units") or 0)
            base_rev = float(row.get("net_revenue") or 0)
            base_cogs = float(row.get("total_cogs") or 0)
            base_gp = round(base_rev - base_cogs, 2)

            if base_units <= 0 or base_rev <= 0:
                return {
                    "has_sufficient_data": False,
                    "warning": "Không có dữ liệu bán hàng trong phạm vi lọc để chạy mô phỏng What-if.",
                    "price_change_pct": price_change_pct,
                }

            base_avg_price = base_rev / base_units
            base_avg_cost = base_cogs / base_units

            el_res = AdvancedAnalyticsService.estimate_price_elasticity(product_id=product_id, filters=filters)
            if el_res["has_sufficient_data"] and el_res["elasticity"] is not None:
                # Giới hạn hệ số trong biên độ kinh tế hợp lý [-3.0, -0.1] nếu log-log ra dương bất thường do nhiễu nhỏ
                raw_e = float(el_res["elasticity"])
                used_elasticity = raw_e if raw_e < 0 else -0.8
                elasticity_note = f"Ước lượng thực tế từ dữ liệu lịch sử (ε = {raw_e})" if raw_e < 0 else f"Dữ liệu lịch sử có ε dương ({raw_e}), hiệu chỉnh về mức thận trọng ε = -0.8"
            else:
                used_elasticity = -1.1
                elasticity_note = "Thiếu biến động giá lịch sử, tạm dùng hệ số tham chiếu bán lẻ tiêu chuẩn (ε = -1.1)"

            def _sim(pct: float) -> Dict[str, Any]:
                price_ratio = 1.0 + (pct / 100.0)
                new_price = base_avg_price * price_ratio
                # Công thức co giãn hằng số: Q_new = Q_base * (P_new / P_base) ^ epsilon
                new_units = max(0.0, base_units * (price_ratio ** used_elasticity))
                new_rev = round(new_units * new_price, 2)
                new_cogs = round(new_units * base_avg_cost, 2)
                new_gp = round(new_rev - new_cogs, 2)
                return {
                    "price_change_pct": pct,
                    "avg_unit_price": round(new_price, 2),
                    "units": round(new_units, 1),
                    "units_diff": round(new_units - base_units, 1),
                    "units_change_pct": round(((new_units - base_units) / base_units) * 100, 2),
                    "net_revenue": new_rev,
                    "revenue_diff": round(new_rev - base_rev, 2),
                    "revenue_change_pct": round(((new_rev - base_rev) / base_rev) * 100, 2),
                    "total_cogs": new_cogs,
                    "gross_profit": new_gp,
                    "gross_profit_diff": round(new_gp - base_gp, 2),
                    "gross_profit_change_pct": round(((new_gp - base_gp) / abs(base_gp)) * 100, 2) if base_gp != 0 else 0.0,
                }

            return {
                "has_sufficient_data": True,
                "elasticity_used": round(used_elasticity, 3),
                "elasticity_source_sufficient": el_res["has_sufficient_data"],
                "elasticity_note": elasticity_note,
                "baseline": {
                    "avg_unit_price": round(base_avg_price, 2),
                    "avg_unit_cost": round(base_avg_cost, 2),
                    "units": round(base_units, 1),
                    "net_revenue": round(base_rev, 2),
                    "total_cogs": round(base_cogs, 2),
                    "gross_profit": base_gp,
                },
                "simulated": _sim(float(price_change_pct)),
                "preset_scenarios": [_sim(5.0), _sim(-10.0)],
            }
        finally:
            conn.close()

    @staticmethod
    def channel_ads_and_budget_allocation(
        total_budget: float,
        target_revenue: float = 0.0,
        months: int = 6,
        filters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if total_budget < 0 or target_revenue < 0:
            raise ValueError("Ngân sách quảng cáo và chỉ tiêu doanh thu không được âm.")
        months = max(1, min(24, int(months)))

        cutoff = (datetime.now() - timedelta(days=months * 30)).strftime("%Y-%m-%d 00:00:00")
        cutoff_ym = (datetime.now() - timedelta(days=months * 30)).strftime("%Y-%m")
        f = dict(filters or {})
        f.setdefault("from_date", cutoff)
        where_sql, params = _build_filter_sql(f, include_item_joins=True)
        net_expr = _net_item_revenue_expr()

        conn = get_db_connection()
        try:
            cur = conn.cursor()
            cur.execute(f"""
                SELECT
                    o.channel,
                    COUNT(DISTINCT o.id) AS orders_count,
                    COALESCE(SUM({net_expr}), 0) AS net_revenue,
                    COALESCE(SUM(oi.cost_price * oi.quantity), 0) AS total_cogs
                FROM order_items oi
                JOIN orders o ON oi.order_id = o.id
                LEFT JOIN products p ON oi.product_id = p.id
                LEFT JOIN customers c ON o.customer_id = c.id
                WHERE {where_sql}
                GROUP BY o.channel
            """, tuple(params))
            rev_rows = _normalize_rows(cur.fetchall())

            # Chi phí quảng cáo lịch sử theo kênh từ financial_expenses
            try:
                cur.execute("""
                    SELECT channel, COALESCE(SUM(marketing_expense), 0) AS ads_spend
                    FROM financial_expenses
                    WHERE month_year >= ? AND channel <> 'All'
                    GROUP BY channel
                """, (cutoff_ym,))
                ads_map = {r["channel"]: float(r.get("ads_spend") or 0) for r in _normalize_rows(cur.fetchall())}
            except Exception:
                ads_map = {}

            if not rev_rows:
                return {
                    "has_sufficient_data": False,
                    "warning": "Chưa có dữ liệu doanh thu kênh bán trong giai đoạn này để đánh giá và phân bổ ngân sách.",
                    "total_budget": total_budget,
                    "target_revenue": target_revenue,
                    "channels": [],
                }

            channel_metrics = []
            for r in rev_rows:
                ch = r["channel"] or "Khác"
                rev = round(float(r.get("net_revenue") or 0), 2)
                cogs = round(float(r.get("total_cogs") or 0), 2)
                gp = round(rev - cogs, 2)
                ads = round(ads_map.get(ch, 0.0), 2)
                roas = round(rev / ads, 2) if ads > 0 else None
                roi_pct = round(((gp - ads) / ads) * 100, 1) if ads > 0 else None
                margin_pct = round((gp / rev) * 100, 1) if rev > 0 else 0.0

                # Trọng số hiệu quả = kết hợp lợi nhuận gộp dương + điểm ROAS (nếu có chi phí Ads)
                eff_score = max(0.0, gp) * (1.0 + min(roas or 1.0, 10.0) * 0.15)
                if eff_score <= 0:
                    eff_score = max(1.0, rev * 0.1)
                channel_metrics.append({
                    "channel": ch,
                    "orders_count": int(r.get("orders_count") or 0),
                    "historical_revenue": rev,
                    "historical_gross_profit": gp,
                    "gross_margin_pct": margin_pct,
                    "historical_ads_spend": ads,
                    "roas": roas,
                    "roi_pct": roi_pct,
                    "_score": eff_score,
                })

            total_score = sum(c["_score"] for c in channel_metrics) or 1.0
            # Phân bổ đảm bảo tổng phân bổ BẰNG CHÍNH XÁC 100% total_budget và target_revenue
            allocated_budget_sum = 0.0
            allocated_target_sum = 0.0
            channel_metrics.sort(key=lambda x: x["_score"], reverse=True)

            for idx, c in enumerate(channel_metrics):
                weight = c["_score"] / total_score
                c["allocation_weight_pct"] = round(weight * 100, 2)
                if idx < len(channel_metrics) - 1:
                    b_alloc = round(total_budget * weight, 2)
                    t_alloc = round(target_revenue * weight, 2)
                    allocated_budget_sum += b_alloc
                    allocated_target_sum += t_alloc
                else:
                    b_alloc = round(total_budget - allocated_budget_sum, 2)
                    t_alloc = round(target_revenue - allocated_target_sum, 2)
                c["allocated_budget"] = b_alloc
                c["allocated_target_revenue"] = t_alloc
                c.pop("_score", None)

            # Đảm bảo tổng trọng số hiển thị = 100.0%
            if channel_metrics:
                w_sum = round(sum(c["allocation_weight_pct"] for c in channel_metrics[:-1]), 2)
                channel_metrics[-1]["allocation_weight_pct"] = round(100.0 - w_sum, 2)

            return {
                "has_sufficient_data": True,
                "months": months,
                "total_budget": round(total_budget, 2),
                "allocated_budget_total": round(sum(c["allocated_budget"] for c in channel_metrics), 2),
                "target_revenue": round(target_revenue, 2),
                "allocated_target_total": round(sum(c["allocated_target_revenue"] for c in channel_metrics), 2),
                "channels": channel_metrics,
            }
        finally:
            conn.close()

    # ==========================================================================
    # GIAI ĐOẠN 6: CẢNH BÁO NGƯỠNG DOANH THU / TỒN KHO & XUẤT EXCEL / PDF
    # ==========================================================================
    @staticmethod
    def save_alert_config(user_id: int, period_type: str, min_revenue_threshold: float, low_stock_threshold: int = 10) -> Dict[str, Any]:
        pt = (period_type or "month").lower()
        if pt not in ("month", "quarter", "year"):
            raise ValueError("Kỳ cảnh báo phải là 'month', 'quarter' hoặc 'year'.")
        if min_revenue_threshold < 0 or low_stock_threshold < 0:
            raise ValueError("Ngưỡng doanh thu và ngưỡng tồn kho không được âm.")

        conn = get_db_connection()
        try:
            AdvancedAnalyticsService.ensure_schema(conn)
            cur = conn.cursor()
            cur.execute("SELECT id FROM revenue_alert_configs WHERE user_id = ? AND period_type = ?", (user_id, pt))
            row = cur.fetchone()
            now_sql = "GETDATE()" if DB_TYPE == "mssql" else "CURRENT_TIMESTAMP"
            if row:
                cur.execute(
                    f"UPDATE revenue_alert_configs SET min_revenue_threshold = ?, low_stock_threshold = ?, updated_at = {now_sql} WHERE user_id = ? AND period_type = ?",
                    (float(min_revenue_threshold), int(low_stock_threshold), user_id, pt),
                )
            else:
                cur.execute(
                    "INSERT INTO revenue_alert_configs (user_id, period_type, min_revenue_threshold, low_stock_threshold) VALUES (?, ?, ?, ?)",
                    (user_id, pt, float(min_revenue_threshold), int(low_stock_threshold)),
                )
            conn.commit()
            return {
                "user_id": user_id,
                "period_type": pt,
                "min_revenue_threshold": float(min_revenue_threshold),
                "low_stock_threshold": int(low_stock_threshold),
            }
        finally:
            conn.close()

    @staticmethod
    def check_alerts(user_id: int, role: str, period_type: str = "month") -> Dict[str, Any]:
        pt = (period_type or "month").lower()
        if pt not in ("month", "quarter", "year"):
            pt = "month"

        conn = get_db_connection()
        try:
            AdvancedAnalyticsService.ensure_schema(conn)
            cur = conn.cursor()
            cur.execute(
                "SELECT min_revenue_threshold, low_stock_threshold FROM revenue_alert_configs WHERE user_id = ? AND period_type = ?",
                (user_id, pt),
            )
            cfg = _normalize_row(cur.fetchone())
            min_rev = float(cfg.get("min_revenue_threshold") or 0.0)
            low_stock_lim = int(cfg.get("low_stock_threshold") if cfg.get("low_stock_threshold") is not None else 10)

            now = datetime.now()
            scope_filters: Dict[str, Any] = {} if role in ("admin", "manager") else {"user_id": user_id}
            c_s, c_e, *_ = AdvancedAnalyticsService._period_bounds(pt, now.year, now.month, (now.month - 1) // 3 + 1)
            curr_m = AdvancedAnalyticsService._query_period_metrics(cur, c_s, c_e, scope_filters)

            if role in ("admin", "manager"):
                cur.execute(
                    "SELECT id, sku, name, stock_quantity, selling_price FROM products WHERE COALESCE(is_active, 1) = 1 AND stock_quantity <= ? ORDER BY stock_quantity ASC",
                    (low_stock_lim,),
                )
            else:
                cur.execute(
                    "SELECT id, sku, name, stock_quantity, selling_price FROM products WHERE user_id = ? AND COALESCE(is_active, 1) = 1 AND stock_quantity <= ? ORDER BY stock_quantity ASC",
                    (user_id, low_stock_lim),
                )
            low_stock_items = _normalize_rows(cur.fetchall())
            for item in low_stock_items:
                item["selling_price"] = float(item.get("selling_price") or 0)

            rev_below = min_rev > 0 and curr_m["net_revenue"] < min_rev
            shortfall = round(max(0.0, min_rev - curr_m["net_revenue"]), 2) if min_rev > 0 else 0.0

            alerts = []
            if rev_below:
                alerts.append({
                    "type": "revenue_below_threshold",
                    "severity": "danger",
                    "title": f"Doanh thu kỳ ({pt}) dưới ngưỡng mục tiêu",
                    "message": f"Doanh thu hiện tại đạt {curr_m['net_revenue']:,.0f} ₫, còn thiếu {shortfall:,.0f} ₫ so với ngưỡng {min_rev:,.0f} ₫.",
                })
            if low_stock_items:
                alerts.append({
                    "type": "low_stock",
                    "severity": "warning",
                    "title": f"Có {len(low_stock_items)} sản phẩm tồn kho thấp (≤ {low_stock_lim})",
                    "message": ", ".join(f"{x['name']} (còn {x['stock_quantity']})" for x in low_stock_items[:5]),
                })

            return {
                "period_type": pt,
                "config": {
                    "min_revenue_threshold": min_rev,
                    "low_stock_threshold": low_stock_lim,
                },
                "current_revenue": curr_m["net_revenue"],
                "revenue_below_threshold": rev_below,
                "revenue_shortfall": shortfall,
                "low_stock_count": len(low_stock_items),
                "low_stock_items": low_stock_items,
                "alerts": alerts,
            }
        finally:
            conn.close()

    @staticmethod
    def export_excel_report(filters: Optional[Dict[str, Any]] = None) -> bytes:
        import openpyxl
        from openpyxl.styles import Font, PatternFill

        wb = openpyxl.Workbook()
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")

        # Sheet 1: So sánh doanh thu
        ws1 = wb.active
        ws1.title = "So Sanh Doanh Thu"
        comp = AdvancedAnalyticsService.compare_revenue_periods("month", filters=filters)
        ws1.append(["Chỉ số", comp["labels"]["current"], comp["labels"]["previous"], "Chênh lệch kỳ trước", "% Tăng trưởng", comp["labels"]["yoy"], "% Cùng kỳ năm trước"])
        for cell in ws1[1]:
            cell.font = header_font
            cell.fill = header_fill
        ws1.append([
            "Doanh thu thuần (VNĐ)", comp["current"]["net_revenue"], comp["previous"]["net_revenue"],
            comp["vs_previous"]["revenue"]["diff"], comp["vs_previous"]["revenue"]["growth_pct"],
            comp["yoy"]["net_revenue"], comp["vs_yoy"]["revenue"]["growth_pct"],
        ])
        ws1.append([
            "Lợi nhuận gộp (VNĐ)", comp["current"]["gross_profit"], comp["previous"]["gross_profit"],
            comp["vs_previous"]["gross_profit"]["diff"], comp["vs_previous"]["gross_profit"]["growth_pct"],
            comp["yoy"]["gross_profit"], comp["vs_yoy"]["gross_profit"]["growth_pct"],
        ])
        ws1.append([
            "Số đơn hoàn thành", comp["current"]["orders_count"], comp["previous"]["orders_count"],
            comp["vs_previous"]["orders"]["diff"], comp["vs_previous"]["orders"]["growth_pct"],
            comp["yoy"]["orders_count"], comp["vs_yoy"]["orders"]["growth_pct"],
        ])

        # Sheet 2: Pareto 80/20 Sản phẩm
        ws2 = wb.create_sheet("Pareto 80-20 San Pham")
        pareto = AdvancedAnalyticsService.pareto_analysis("product", filters=filters)
        ws2.append(["Hạng", "SKU", "Tên Sản Phẩm", "Danh Mục", "Doanh Thu Thuần (VNĐ)", "Lợi Nhuận Gộp (VNĐ)", "Tỷ Trọng (%)", "Lũy Kế (%)", "Nhóm 80%"])
        for cell in ws2[1]:
            cell.font = header_font
            cell.fill = header_fill
        for it in pareto["items"]:
            ws2.append([
                it["rank"], it["code"], it["name"], it["group_name"],
                it["net_revenue"], it["gross_profit"], it["revenue_share_pct"],
                it["cumulative_pct"], "Nhóm 80% chủ lực" if it["is_core_80"] else "Nhóm 20% còn lại",
            ])

        # Sheet 3: RFM & CLV Khách hàng
        ws3 = wb.create_sheet("Khach Hang RFM CLV")
        rfm = AdvancedAnalyticsService.rfm_and_clv_analysis(filters=filters)
        ws3.append(["Khách Hàng", "Khu Vực", "Recency (ngày)", "Frequency (đơn)", "Historical CLV (VNĐ)", "Lợi Nhuận CLV (VNĐ)", "Điểm RFM", "Phân Khúc"])
        for cell in ws3[1]:
            cell.font = header_font
            cell.fill = header_fill
        for c in rfm["customers"]:
            ws3.append([
                c["name"], c["city"], c["recency_days"], c["frequency"],
                c["historical_clv"], c["gross_profit_clv"], c["rfm_code"], c["segment"],
            ])

        # Sheet 4: Dự báo doanh thu 14 ngày
        ws4 = wb.create_sheet("Du Bao Doanh Thu")
        fc = AdvancedAnalyticsService.forecast_revenue(180, 14, filters=filters)
        ws4.append(["Ngày", "Dự Báo (VNĐ)", "Linear Regression", "Moving Average 7d", "Cận Dưới 95%", "Cận Trên 95%"])
        for cell in ws4[1]:
            cell.font = header_font
            cell.fill = header_fill
        for frow in fc.get("forecast_series", []):
            ws4.append([frow["date"], frow["predicted"], frow["linear_regression"], frow["moving_average_7"], frow["lower_95"], frow["upper_95"]])

        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    @staticmethod
    def export_pdf_report(filters: Optional[Dict[str, Any]] = None) -> bytes:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

        # Nạp font Unicode hỗ trợ đầy đủ tiếng Việt có dấu trên Windows/Linux
        font_name = "Helvetica"
        font_bold = "Helvetica-Bold"
        candidates = [
            ("VNFont", "C:/Windows/Fonts/arial.ttf", "VNFontBold", "C:/Windows/Fonts/arialbd.ttf"),
            ("VNFont", "C:/Windows/Fonts/segoeui.ttf", "VNFontBold", "C:/Windows/Fonts/segoeuib.ttf"),
            ("VNFont", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "VNFontBold", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ]
        for reg_name, reg_path, b_name, b_path in candidates:
            if os.path.exists(reg_path):
                try:
                    if reg_name not in pdfmetrics.getRegisteredFontNames():
                        pdfmetrics.registerFont(TTFont(reg_name, reg_path))
                    font_name = reg_name
                    if os.path.exists(b_path):
                        if b_name not in pdfmetrics.getRegisteredFontNames():
                            pdfmetrics.registerFont(TTFont(b_name, b_path))
                        font_bold = b_name
                    else:
                        font_bold = reg_name
                    break
                except Exception:
                    continue

        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("VNTitle", parent=styles["Title"], fontName=font_bold, fontSize=16, leading=22, textColor=colors.HexColor("#0f172a"))
        h2_style = ParagraphStyle("VNH2", parent=styles["Heading2"], fontName=font_bold, fontSize=12, leading=16, textColor=colors.HexColor("#1e3a8a"), spaceBefore=12, spaceAfter=6)
        body_style = ParagraphStyle("VNBody", parent=styles["Normal"], fontName=font_name, fontSize=9.5, leading=14, textColor=colors.HexColor("#334155"))

        comp = AdvancedAnalyticsService.compare_revenue_periods("month", filters=filters)
        pareto = AdvancedAnalyticsService.pareto_analysis("product", filters=filters)
        rfm = AdvancedAnalyticsService.rfm_and_clv_analysis(filters=filters)
        fc = AdvancedAnalyticsService.forecast_revenue(180, 14, filters=filters)

        story = [
            Paragraph("BÁO CÁO PHÂN TÍCH DOANH THU & CHIẾN LƯỢC KINH DOANH — NOVA AI", title_style),
            Paragraph(f"Ngày xuất báo cáo: {datetime.now().strftime('%d/%m/%Y %H:%M')}", body_style),
            Spacer(1, 10),
            Paragraph("1. Tổng Quan & So Sánh Doanh Thu", h2_style),
        ]

        t1_data = [
            ["Chỉ số", comp["labels"]["current"], comp["labels"]["previous"], "% Kỳ trước", "% Cùng kỳ năm trước"],
            [
                "Doanh thu thuần",
                f"{comp['current']['net_revenue']:,.0f} đ",
                f"{comp['previous']['net_revenue']:,.0f} đ",
                f"{comp['vs_previous']['revenue']['growth_pct']}%",
                f"{comp['vs_yoy']['revenue']['growth_pct']}%",
            ],
            [
                "Lợi nhuận gộp",
                f"{comp['current']['gross_profit']:,.0f} đ",
                f"{comp['previous']['gross_profit']:,.0f} đ",
                f"{comp['vs_previous']['gross_profit']['growth_pct']}%",
                f"{comp['vs_yoy']['gross_profit']['growth_pct']}%",
            ],
            [
                "Số đơn hoàn thành",
                str(comp["current"]["orders_count"]),
                str(comp["previous"]["orders_count"]),
                f"{comp['vs_previous']['orders']['growth_pct']}%",
                f"{comp['vs_yoy']['orders']['growth_pct']}%",
            ],
        ]
        t1 = Table(t1_data, colWidths=[120, 110, 110, 80, 100])
        t1.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), font_bold),
            ("FONTNAME", (0, 1), (-1, -1), font_name),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("PADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(t1)

        story.append(Paragraph(f"2. Phân Tích Pareto 80/20 Sản Phẩm ({pareto['core_80_count']}/{pareto['total_entities']} sản phẩm tạo 80% doanh thu)", h2_style))
        t2_data = [["Hạng", "Sản Phẩm", "Doanh Thu Thuần", "Tỷ Trọng", "Lũy Kế"]]
        for it in pareto["items"][:8]:
            t2_data.append([
                str(it["rank"]),
                it["name"][:36],
                f"{it['net_revenue']:,.0f} đ",
                f"{it['revenue_share_pct']}%",
                f"{it['cumulative_pct']}%",
            ])
        t2 = Table(t2_data, colWidths=[38, 212, 115, 75, 80])
        t2.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), font_bold),
            ("FONTNAME", (0, 1), (-1, -1), font_name),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(t2)

        rfm_s = rfm["summary"]
        story.append(Paragraph("3. Chỉ Số Khách Hàng (RFM & Historical CLV)", h2_style))
        story.append(Paragraph(
            f"Tổng khách hàng: <b>{rfm_s['total_customers']}</b> | "
            f"Tỷ lệ khách quay lại (Repeat Rate): <b>{rfm_s['repeat_customer_rate_pct']}%</b> | "
            f"CLV trung bình: <b>{rfm_s['avg_historical_clv']:,.0f} đ</b>",
            body_style,
        ))

        story.append(Paragraph("4. Dự Báo Doanh Thu 14 Ngày Tới", h2_style))
        if fc.get("has_sufficient_data"):
            story.append(Paragraph(
                f"Mô hình đề xuất: <b>{fc['recommended_label']}</b> | "
                f"Tổng doanh thu dự báo 14 ngày: <b>{fc['total_forecast_revenue']:,.0f} đ</b> | "
                f"Độ bao phủ khoảng 95%: <b>{fc['prediction_interval_95']['empirical_coverage_pct']}%</b>",
                body_style,
            ))
        else:
            story.append(Paragraph(fc.get("warning") or "Chưa đủ dữ liệu để dự báo.", body_style))

        doc.build(story)
        return buf.getvalue()
