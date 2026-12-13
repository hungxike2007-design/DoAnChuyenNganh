"""
==============================================================================
DỊCH VỤ PHÂN TÍCH DOANH THU SQL SERVER (ANALYTICS SERVICE - MSSQL)
==============================================================================
Thực hiện các truy vấn T-SQL tối ưu trên Microsoft SQL Server:
- Tổng hợp KPI tài chính (Doanh thu thuần, Lợi nhuận gộp, AOV, Tỷ lệ hủy)
- Chuỗi thời gian doanh thu (CONVERT format 120)
- Tỷ trọng kênh bán lẻ
- Top sản phẩm bán chạy (OFFSET FETCH NEXT)
- Cảnh báo tồn kho & Phân khúc khách hàng RFM
==============================================================================
"""

from datetime import datetime, timedelta
from typing import Any, Optional
from backend.config.db import get_db_connection, sql_date_group, sql_paginate


class AnalyticsService:
    @staticmethod
    def get_kpis(days: int = 180, user_id: Optional[int] = None) -> dict:
        date_limit = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        conn = get_db_connection()
        cursor = conn.cursor()

        # 1. Thống kê đơn hàng và doanh thu
        order_sql = """
            SELECT 
                COUNT(id) as total_orders,
                COALESCE(SUM(CASE WHEN status = 'completed' THEN net_amount ELSE 0 END), 0) as total_revenue,
                COALESCE(SUM(CASE WHEN status = 'completed' THEN discount_amount ELSE 0 END), 0) as total_discount,
                COALESCE(SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END), 0) as cancelled_orders,
                COALESCE(SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END), 0) as completed_orders
            FROM orders
            WHERE order_date >= ?
        """
        params: list[Any] = [date_limit]
        if user_id:
            order_sql += " AND user_id = ?"
            params.append(user_id)

        cursor.execute(order_sql, tuple(params))
        order_stats = cursor.fetchone() or {}

        # 2. Lợi nhuận gộp: SUM((unit_price - cost_price) * quantity)
        profit_sql = """
            SELECT 
                COALESCE(SUM((oi.unit_price - oi.cost_price) * oi.quantity), 0) as gross_profit
            FROM order_items oi
            JOIN orders o ON oi.order_id = o.id
            WHERE o.status = 'completed' AND o.order_date >= ?
        """
        profit_params: list[Any] = [date_limit]
        if user_id:
            profit_sql += " AND o.user_id = ?"
            profit_params.append(user_id)

        cursor.execute(profit_sql, tuple(profit_params))
        profit_row = cursor.fetchone() or {}

        conn.close()

        total_orders = order_stats.get("total_orders", 0) or 0
        completed_orders = order_stats.get("completed_orders", 0) or 0
        total_revenue = float(order_stats.get("total_revenue", 0.0) or 0.0)
        gross_profit = float(profit_row.get("gross_profit", 0.0) or 0.0)

        aov = round(total_revenue / completed_orders) if completed_orders > 0 else 0
        profit_margin = round((gross_profit / total_revenue) * 100, 1) if total_revenue > 0 else 0.0
        cancel_rate = round((order_stats.get("cancelled_orders", 0) / total_orders) * 100, 1) if total_orders > 0 else 0.0

        return {
            "totalRevenue": total_revenue,
            "grossProfit": gross_profit,
            "profitMargin": profit_margin,
            "totalOrders": total_orders,
            "completedOrders": completed_orders,
            "aov": aov,
            "cancelRate": cancel_rate,
            "totalDiscount": float(order_stats.get("total_discount", 0.0) or 0.0),
            "daysAnalyzed": days
        }

    @staticmethod
    def get_revenue_timeline(days: int = 30, user_id: Optional[int] = None) -> list:
        date_limit = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        conn = get_db_connection()
        cursor = conn.cursor()

        date_col = sql_date_group("order_date")
        sql = f"""
            SELECT 
                {date_col} as [date],
                COUNT(id) as order_count,
                COALESCE(SUM(CASE WHEN status = 'completed' THEN net_amount ELSE 0 END), 0) as revenue
            FROM orders
            WHERE order_date >= ?
        """
        params: list[Any] = [date_limit]
        if user_id:
            sql += " AND user_id = ?"
            params.append(user_id)

        sql += f"""
            GROUP BY {date_col}
            ORDER BY [date] ASC
        """
        cursor.execute(sql, tuple(params))
        rows = cursor.fetchall()
        conn.close()

        for r in rows:
            r["revenue"] = float(r.get("revenue", 0.0) or 0.0)
        return rows

    @staticmethod
    def get_channel_breakdown(days: int = 180, user_id: Optional[int] = None) -> list:
        date_limit = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        conn = get_db_connection()
        cursor = conn.cursor()

        sql = """
            SELECT 
                channel,
                COUNT(id) as order_count,
                SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) as completed_count,
                COALESCE(SUM(CASE WHEN status = 'completed' THEN net_amount ELSE 0 END), 0) as total_revenue
            FROM orders
            WHERE order_date >= ?
        """
        params: list[Any] = [date_limit]
        if user_id:
            sql += " AND user_id = ?"
            params.append(user_id)

        sql += """
            GROUP BY channel
            ORDER BY total_revenue DESC
        """
        cursor.execute(sql, tuple(params))
        rows = cursor.fetchall()
        conn.close()

        for r in rows:
            r["total_revenue"] = float(r.get("total_revenue", 0.0) or 0.0)
        return rows

    @staticmethod
    def get_top_products(limit: int = 8, user_id: Optional[int] = None, days: Optional[int] = None) -> list:
        conn = get_db_connection()
        cursor = conn.cursor()

        sql = """
            SELECT 
                p.id,
                p.sku,
                p.name,
                c.name as category_name,
                p.selling_price,
                p.cost_price,
                p.stock_quantity,
                SUM(oi.quantity) as total_sold,
                SUM(oi.total_price) as total_revenue,
                SUM((oi.unit_price - oi.cost_price) * oi.quantity) as total_profit
            FROM order_items oi
            JOIN products p ON oi.product_id = p.id
            LEFT JOIN categories c ON p.category_id = c.id
            JOIN orders o ON oi.order_id = o.id
            WHERE o.status = 'completed'
        """
        params = []
        if user_id:
            sql += " AND o.user_id = ?"
            params.append(user_id)

        if days is not None:
            sql += " AND o.order_date >= ?"
            params.append((datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S"))

        pagination = sql_paginate(int(limit))
        sql += f"""
            GROUP BY p.id, p.sku, p.name, c.name, p.selling_price, p.cost_price, p.stock_quantity
            ORDER BY total_sold DESC
            {pagination}
        """

        cursor.execute(sql, tuple(params))
        rows = cursor.fetchall()
        conn.close()

        for r in rows:
            r["selling_price"] = float(r.get("selling_price", 0.0) or 0.0)
            r["cost_price"] = float(r.get("cost_price", 0.0) or 0.0)
            r["total_revenue"] = float(r.get("total_revenue", 0.0) or 0.0)
            r["total_profit"] = float(r.get("total_profit", 0.0) or 0.0)
        return rows

    @staticmethod
    def get_inventory_alerts(threshold: int = 40, user_id: Optional[int] = None) -> list:
        conn = get_db_connection()
        cursor = conn.cursor()

        sql = """
            SELECT 
                p.id,
                p.sku,
                p.name,
                c.name as category_name,
                p.selling_price,
                p.cost_price,
                p.stock_quantity
            FROM products p
            LEFT JOIN categories c ON p.category_id = c.id
            WHERE p.stock_quantity <= ?
        """
        params = [threshold]
        if user_id:
            sql += " AND p.user_id = ?"
            params.append(user_id)

        sql += " ORDER BY p.stock_quantity ASC"
        cursor.execute(sql, tuple(params))
        rows = cursor.fetchall()
        conn.close()

        for r in rows:
            r["selling_price"] = float(r.get("selling_price", 0.0) or 0.0)
            r["cost_price"] = float(r.get("cost_price", 0.0) or 0.0)
        return rows

    @staticmethod
    def get_customer_segments(user_id: Optional[int] = None) -> dict:
        conn = get_db_connection()
        cursor = conn.cursor()

        seg_sql = """
            SELECT 
                segment,
                COUNT(id) as customer_count,
                COALESCE(SUM(total_spent), 0) as total_revenue,
                COALESCE(AVG(total_spent), 0) as avg_spent
            FROM customers
        """
        params = []
        if user_id:
            seg_sql += " WHERE user_id = ?"
            params.append(user_id)

        seg_sql += """
            GROUP BY segment
            ORDER BY total_revenue DESC
        """
        if params:
            cursor.execute(seg_sql, tuple(params))
        else:
            cursor.execute(seg_sql)
        segments = cursor.fetchall()

        date_col = sql_date_group("last_order_date")
        cust_sql = f"""
            SELECT 
                id, name, email, phone, city, segment, total_spent, orders_count,
                {date_col} as last_order_date
            FROM customers
        """
        cust_params = []
        if user_id:
            cust_sql += " WHERE user_id = ?"
            cust_params.append(user_id)

        cust_sql += """
            ORDER BY total_spent DESC
        """

        if cust_params:
            cursor.execute(cust_sql, tuple(cust_params))
        else:
            cursor.execute(cust_sql)
        top_customers = cursor.fetchall()

        conn.close()

        for s in segments:
            s["total_revenue"] = float(s.get("total_revenue", 0.0) or 0.0)
            s["avg_spent"] = float(s.get("avg_spent", 0.0) or 0.0)

        for c in top_customers:
            c["total_spent"] = float(c.get("total_spent", 0.0) or 0.0)

        return {
            "segments": segments,
            "topCustomers": top_customers,
            "customers": top_customers
        }

    @staticmethod
    def get_context_for_ai(user_id: Optional[int] = None) -> dict:
        kpis = AnalyticsService.get_kpis(60, user_id=user_id)
        channels = AnalyticsService.get_channel_breakdown(60, user_id=user_id)
        top_products = AnalyticsService.get_top_products(5, user_id=user_id)
        inventory_alerts = AnalyticsService.get_inventory_alerts(40, user_id=user_id)
        segments = AnalyticsService.get_customer_segments(user_id=user_id)

        return {
            "kpis": kpis,
            "channels": channels,
            "top_products": top_products,
            "inventory_alerts": inventory_alerts,
            "segments": segments["segments"]
        }

    @staticmethod
    def get_planning_baseline(days: int = 30, user_id: Optional[int] = None) -> dict:
        kpis = AnalyticsService.get_kpis(days, user_id=user_id)
        channels = AnalyticsService.get_channel_breakdown(days, user_id=user_id)
        top_products = AnalyticsService.get_top_products(5, user_id=user_id, days=days)
        inventory_alerts = AnalyticsService.get_inventory_alerts(40, user_id=user_id)

        total_rev = kpis["totalRevenue"]
        for ch in channels:
            ch["share_percent"] = round((ch["total_revenue"] / total_rev * 100), 1) if total_rev > 0 else 0.0
            ch["aov"] = round(ch["total_revenue"] / ch["completed_count"]) if ch["completed_count"] else 0

        return {
            "baselineDays": days,
            "baselineRevenue": kpis["totalRevenue"],
            "baselineProfit": kpis["grossProfit"],
            "baselineMargin": kpis["profitMargin"],
            "baselineOrders": kpis["completedOrders"],
            "baselineAov": kpis["aov"],
            "channels": channels,
            "topProducts": top_products,
            "inventoryAlerts": inventory_alerts
        }

    @staticmethod
    def get_revenue_forecast(history_days: int = 90, forecast_days: int = 14, user_id: Optional[int] = None) -> dict:
        """Dự báo doanh thu theo chuỗi thời gian (Linear Regression + Day-of-Week Seasonality)."""
        import math

        timeline = AnalyticsService.get_revenue_timeline(history_days, user_id=user_id)
        if not timeline:
            return {
                "history": [],
                "forecast": [],
                "summary": {
                    "predicted_total": 0.0,
                    "avg_daily": 0.0,
                    "recent_avg_daily": 0.0,
                    "growth_vs_recent_pct": 0.0,
                    "trend_direction": "flat",
                    "forecast_days": forecast_days,
                },
            }

        rev_map = {str(r["date"])[:10]: float(r.get("revenue", 0.0) or 0.0) for r in timeline}
        sorted_dates = sorted(rev_map.keys())
        first_dt = datetime.strptime(sorted_dates[0], "%Y-%m-%d").date()
        end_dt = max(datetime.now().date(), datetime.strptime(sorted_dates[-1], "%Y-%m-%d").date())
        min_start = end_dt - timedelta(days=history_days - 1)
        start_dt = max(first_dt, min_start)

        history_series = []
        cur = start_dt
        while cur <= end_dt:
            ds = cur.strftime("%Y-%m-%d")
            history_series.append({"date": ds, "revenue": rev_map.get(ds, 0.0)})
            cur += timedelta(days=1)

        n = len(history_series)
        ys = [p["revenue"] for p in history_series]
        mean_x = (n - 1) / 2.0
        mean_y = sum(ys) / n if n > 0 else 0.0

        denom = sum((i - mean_x) ** 2 for i in range(n))
        slope = (sum((i - mean_x) * (ys[i] - mean_y) for i in range(n)) / denom) if denom > 0 and n >= 3 else 0.0
        intercept = mean_y - slope * mean_x

        # Tính hệ số mùa vụ theo thứ trong tuần, giới hạn [0.65, 1.45] tránh nhiễu ngoại lệ
        dow_buckets = {d: [] for d in range(7)}
        for idx, p in enumerate(history_series):
            wd = datetime.strptime(p["date"], "%Y-%m-%d").weekday()
            dow_buckets[wd].append(p["revenue"])
        dow_factor = {}
        for wd in range(7):
            if mean_y > 0 and dow_buckets[wd]:
                raw_factor = (sum(dow_buckets[wd]) / len(dow_buckets[wd])) / mean_y
                dow_factor[wd] = max(0.65, min(1.45, raw_factor))
            else:
                dow_factor[wd] = 1.0

        if n >= 3:
            residuals = [(ys[i] - max(0.0, intercept + slope * i)) ** 2 for i in range(n)]
            rmse = math.sqrt(sum(residuals) / (n - 2))
        else:
            rmse = 0.0

        forecast_series = []
        for k in range(1, forecast_days + 1):
            f_dt = end_dt + timedelta(days=k)
            trend_val = max(0.0, intercept + slope * (n - 1 + k))
            pred = round(max(0.0, trend_val * dow_factor[f_dt.weekday()]))
            forecast_series.append({
                "date": f_dt.strftime("%Y-%m-%d"),
                "predicted": pred,
                "lower": round(max(0.0, pred - rmse)),
                "upper": round(pred + rmse),
            })

        predicted_total = round(sum(p["predicted"] for p in forecast_series))
        avg_daily = round(predicted_total / forecast_days) if forecast_days > 0 else 0.0
        recent_slice = ys[-min(14, n):]
        recent_avg_daily = round(sum(recent_slice) / len(recent_slice)) if recent_slice else 0.0
        growth_pct = round(((avg_daily - recent_avg_daily) / recent_avg_daily) * 100, 1) if recent_avg_daily > 0 else 0.0
        trend_direction = "up" if slope > 5000 else ("down" if slope < -5000 else "flat")

        return {
            "history": history_series[-30:],
            "forecast": forecast_series,
            "summary": {
                "predicted_total": predicted_total,
                "avg_daily": avg_daily,
                "recent_avg_daily": recent_avg_daily,
                "growth_vs_recent_pct": growth_pct,
                "trend_direction": trend_direction,
                "forecast_days": forecast_days,
            },
        }
