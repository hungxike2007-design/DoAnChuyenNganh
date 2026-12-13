"""
==============================================================================
ROUTER PHÂN TÍCH DOANH THU & BIỂU ĐỒ (REVENUE ROUTER - FASTAPI)
==============================================================================
Các Endpoint:
- GET /api/revenue/kpis: Thẻ chỉ số tổng quan (Doanh thu, Lợi nhuận, AOV...)
- GET /api/revenue/timeline: Doanh thu theo chuỗi thời gian
- GET /api/revenue/channels: Tỷ lệ doanh thu theo Shopee, TikTok Shop, Cửa hàng, Web
- GET /api/revenue/top-products: Danh sách sản phẩm bán chạy nhất
- GET /api/revenue/inventory-alerts: Sản phẩm sắp hết hàng hoặc tồn kho lâu
- GET /api/revenue/rfm: Phân khúc khách hàng theo giá trị chi tiêu
==============================================================================
"""

from fastapi import APIRouter, Query, Depends, HTTPException, Request
from pydantic import BaseModel, Field, model_validator
from typing import Any, Dict, List, Optional
from backend.modules.dashboard.analytics_service import AnalyticsService
from backend.modules.auth.auth_router import require_roles, get_current_user
from backend.config.db import DB_TYPE, execute_insert_and_get_id, get_db_connection

router = APIRouter(prefix="/api/revenue", tags=["Revenue & Analytics"])


def _normalize_row(row):
    if row is None:
        return None
    if isinstance(row, dict):
        return row
    if hasattr(row, "keys"):
        try:
            return {key: row[key] for key in row.keys()}
        except Exception:
            pass
    if hasattr(row, "_mapping"):
        try:
            return {key: row._mapping[key] for key in row._mapping.keys()}
        except Exception:
            pass
    return dict(row)


def _normalize_rows(rows) -> List[Dict[str, Any]]:
    return [d for r in rows if (d := _normalize_row(r)) is not None]


def _table_has_columns(cursor, table_name: str, required_columns: List[str]) -> bool:
    try:
        if DB_TYPE == "mssql":
            for col in required_columns:
                cursor.execute("SELECT COL_LENGTH(?, ?) AS col_len", (table_name, col))
                row = _normalize_row(cursor.fetchone())
                if not row or row.get("col_len") is None:
                    return False
            return True
        cursor.execute(f"PRAGMA table_info({table_name})")
        columns = set()
        for column_info in cursor.fetchall():
            if isinstance(column_info, dict):
                columns.add(column_info.get("name"))
            else:
                columns.add(column_info[1])
        return all(column in columns for column in required_columns)
    except Exception:
        return False


def _resolve_target_user(user: dict, view_user_id: Optional[int] = None) -> Optional[int]:
    role = (user.get("role") or "").lower()
    if role in ["admin", "manager"]:
        return view_user_id
    return int(user["sub"])



@router.get("/kpis")
def get_kpis(days: int = Query(180, ge=1, le=720), view_user_id: Optional[int] = Query(None), user: dict = Depends(get_current_user)):
    target_user_id = _resolve_target_user(user, view_user_id)
    data = AnalyticsService.get_kpis(days, user_id=target_user_id)
    return {"success": True, "data": data}


@router.get("/timeline")
def get_timeline(days: int = Query(30, ge=1, le=180), view_user_id: Optional[int] = Query(None), user: dict = Depends(get_current_user)):
    target_user_id = _resolve_target_user(user, view_user_id)
    data = AnalyticsService.get_revenue_timeline(days, user_id=target_user_id)
    return {"success": True, "data": data}


@router.get("/forecast")
def get_revenue_forecast(
    history_days: int = Query(90, ge=14, le=365),
    forecast_days: int = Query(14, ge=3, le=60),
    view_user_id: Optional[int] = Query(None),
    user: dict = Depends(get_current_user)
):
    target_user_id = _resolve_target_user(user, view_user_id)
    data = AnalyticsService.get_revenue_forecast(history_days=history_days, forecast_days=forecast_days, user_id=target_user_id)
    return {"success": True, "data": data}


@router.get("/channels")
def get_channels(days: int = Query(180, ge=1, le=720), view_user_id: Optional[int] = Query(None), user: dict = Depends(get_current_user)):
    target_user_id = _resolve_target_user(user, view_user_id)
    data = AnalyticsService.get_channel_breakdown(days, user_id=target_user_id)
    return {"success": True, "data": data}


@router.get("/top-products")
def get_top_products(
    limit: int = Query(8, ge=1, le=50),
    view_user_id: Optional[int] = Query(None),
    user: dict = Depends(get_current_user),
    days: Optional[int] = Query(None, ge=1, le=720),
):
    target_user_id = _resolve_target_user(user, view_user_id)
    data = AnalyticsService.get_top_products(limit, user_id=target_user_id, days=days)
    if user.get("role") in ["sales", "user"]:
        for p in data:
            p.pop("cost_price", None)
            p.pop("total_profit", None)
    return {"success": True, "data": data}


@router.get("/inventory-alerts")
def get_inventory_alerts(threshold: int = Query(40, ge=1, le=500), view_user_id: Optional[int] = Query(None), user: dict = Depends(get_current_user)):
    target_user_id = _resolve_target_user(user, view_user_id)
    data = AnalyticsService.get_inventory_alerts(threshold, user_id=target_user_id)
    if user.get("role") in ["sales", "user"]:
        for p in data:
            p.pop("cost_price", None)
    return {"success": True, "data": data}


@router.get("/rfm")
def get_customer_rfm(user: dict = Depends(get_current_user)):
    from backend.modules.dashboard.advanced_service import customer_metrics
    target_user_id = None if (user.get("role") or "").lower() in ("admin", "manager") else int(user["sub"])
    data = customer_metrics(user_id=target_user_id)
    data["topCustomers"] = data["customers"]
    return {"success": True, "data": data}




@router.get("/user-rankings")
def get_user_rankings(user: dict = Depends(get_current_user)):
    """Bảng xếp hạng doanh thu và hiệu suất người dùng (Chỉ dành cho Admin & Manager)."""
    user_role = (user.get("role") or "").lower()
    if user_role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Chỉ Quản trị viên (Admin) hoặc Quản lý (Manager) mới có quyền xem Bảng xếp hạng người dùng!")

    conn = get_db_connection()
    cursor = conn.cursor()
    last_order_sql = "strftime('%Y-%m-%d', MAX(o.order_date)) as last_order_date" if DB_TYPE != 'mssql' else "CONVERT(VARCHAR(10), MAX(o.order_date), 120) as last_order_date"
    query = f"""
        SELECT 
            u.id, 
            u.full_name, 
            u.email, 
            u.role,
            COUNT(o.id) as total_orders,
            COALESCE(SUM(o.net_amount), 0) as total_revenue,
            COALESCE(AVG(o.net_amount), 0) as avg_order_value,
            {last_order_sql}
        FROM users u
        LEFT JOIN orders o ON u.id = o.user_id AND o.status = 'completed'
        GROUP BY u.id, u.full_name, u.email, u.role
        ORDER BY total_revenue DESC, total_orders DESC
    """
    cursor.execute(query)
    rankings = _normalize_rows(cursor.fetchall())
    conn.close()

    for r in rankings:
        r["total_revenue"] = float(r.get("total_revenue", 0.0) or 0.0)
        r["avg_order_value"] = float(r.get("avg_order_value", 0.0) or 0.0)
        r["total_orders"] = int(r.get("total_orders", 0) or 0)

    return {"success": True, "data": rankings}


@router.get("/orders")
def get_orders(
    limit: int = Query(50, ge=1, le=200),
    channel: str = Query("All"),
    status: str = Query("All"),
    view_user_id: Optional[int] = Query(None),
    user: dict = Depends(get_current_user)
):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        db_type = DB_TYPE
        order_date_select = "strftime('%Y-%m-%d %H:%M:%S', o.order_date) as order_date" if db_type != 'mssql' else "CONVERT(VARCHAR(19), o.order_date, 120) as order_date"
        order_date_group = "strftime('%Y-%m-%d %H:%M:%S', o.order_date)" if db_type != 'mssql' else "CONVERT(VARCHAR(19), o.order_date, 120)"
        product_summary_expr = "GROUP_CONCAT(p.name || ' (x' || oi.quantity || ')', ', ')" if db_type != 'mssql' else "STRING_AGG(CONCAT(p.name, ' (x', oi.quantity, ')'), ', ')"
        query = f"""
            SELECT o.id, o.order_code, o.channel, o.total_amount, o.discount_amount, o.net_amount,
                   o.payment_method, o.status, {order_date_select},
                   c.name as customer_name, c.phone as customer_phone,
                   COALESCE({product_summary_expr}, 'Sản phẩm đặt hàng') as product_summary
            FROM orders o
            LEFT JOIN customers c ON o.customer_id = c.id
            LEFT JOIN order_items oi ON o.id = oi.order_id
            LEFT JOIN products p ON oi.product_id = p.id
            WHERE 1=1
        """
        params = []
        user_role = (user.get("role") or "").lower()
        if user_role not in ["admin", "manager"]:
            try:
                uid = int(user.get("sub", 0))
                query += " AND o.user_id = ?"
                params.append(uid)
            except Exception:
                pass
        elif view_user_id:
            query += " AND o.user_id = ?"
            params.append(view_user_id)

        if channel and channel != "All":
            query += " AND o.channel = ?"
            params.append(channel)
        if status and status != "All":
            query += " AND o.status = ?"
            params.append(status)
        if db_type == "mssql":
            limit_clause = f"ORDER BY o.id DESC OFFSET 0 ROWS FETCH NEXT {limit} ROWS ONLY"
        else:
            limit_clause = f"ORDER BY o.id DESC LIMIT {limit} OFFSET 0"
        query += f"""
            GROUP BY o.id, o.order_code, o.channel, o.total_amount, o.discount_amount, o.net_amount,
                     o.payment_method, o.status, {order_date_group}, c.name, c.phone
            {limit_clause}
        """

        cursor.execute(query, tuple(params))
        orders = _normalize_rows(cursor.fetchall())
        conn.close()

        for o in orders:
            o["total_amount"] = float(o.get("total_amount", 0.0) or 0.0)
            o["net_amount"] = float(o.get("net_amount", 0.0) or 0.0)
            o["discount_amount"] = float(o.get("discount_amount", 0.0) or 0.0)

        return {"success": True, "data": orders}
    except Exception as e:
        print(f"⚠️ [Orders API Error]: {e}", flush=True)
        raise HTTPException(
            status_code=500,
            detail="Không thể tải danh sách đơn hàng. Vui lòng thử lại hoặc liên hệ quản trị viên."
        ) from e


class OrderItemInput(BaseModel):
    productId: Optional[int] = Field(default=None, gt=0)
    productName: Optional[str] = Field(default=None, max_length=200)
    unitPrice: Optional[float] = Field(default=None, gt=0, allow_inf_nan=False)
    quantity: int = Field(default=1, ge=1, le=10000)

    @model_validator(mode="after")
    def require_product_reference(self):
        if self.productId is None and not (self.productName or "").strip():
            raise ValueError("Mỗi dòng hàng cần productId hoặc productName.")
        return self


class CreateOrderRequest(BaseModel):
    channel: str = Field(..., min_length=1, max_length=60)
    customerId: Optional[int] = Field(default=1, gt=0)
    paymentMethod: Optional[str] = Field(default="COD", max_length=60)
    discountAmount: Optional[float] = Field(default=0.0, ge=0, allow_inf_nan=False)
    items: List[OrderItemInput] = Field(..., min_length=1, max_length=100)


class UpdateOrderStatusRequest(BaseModel):
    status: str


class BulkDeleteOrdersRequest(BaseModel):
    orderIds: List[int]


class CustomerUpsertRequest(BaseModel):
    name: str
    email: str
    phone: Optional[str] = ""
    city: Optional[str] = ""


@router.post("/orders")
def create_order(req: CreateOrderRequest, user: dict = Depends(get_current_user)):
    """Tạo đơn hàng mới (tự động gắn với tài khoản đang đăng nhập user_id, hỗ trợ cả tự nhập sản phẩm thủ công)."""
    if not req.channel.strip():
        raise HTTPException(status_code=400, detail="Kênh bán hàng không được để trống.")

    import random
    from datetime import datetime

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        user_id = int(user["sub"])
        role = (user.get("role") or "user").lower()
        total_amount = 0.0
        items_data = []

        def _fetch_one(query: str, params=()):
            cursor.execute(query, params)
            row = cursor.fetchone()
            return _normalize_row(row)

        if req.customerId is not None and not _fetch_one("SELECT id FROM customers WHERE id = ?", (req.customerId,)):
            raise HTTPException(status_code=404, detail="Không tìm thấy khách hàng đã chọn.")

        for item in req.items:
            prod_id = item.productId
            quantity = item.quantity

            if prod_id and prod_id > 0:
                prod = _fetch_one("SELECT id, selling_price, cost_price, name, user_id, stock_quantity FROM products WHERE id = ?", (prod_id,))
                if not prod:
                    raise HTTPException(status_code=404, detail=f"Không tìm thấy sản phẩm có ID {prod_id}")
                if role not in ("admin", "manager") and prod.get("user_id") not in (None, user_id):
                    raise HTTPException(status_code=403, detail="Bạn chỉ có thể chọn sản phẩm thuộc kho hàng của chính mình.")
                unit_price = float(item.unitPrice if item.unitPrice is not None else prod["selling_price"])
                if unit_price <= 0:
                    raise HTTPException(status_code=400, detail=f"Giá bán của sản phẩm '{prod['name']}' phải lớn hơn 0.")
                cost_price = float(prod.get("cost_price") or unit_price * 0.7)
            else:
                prod_name = (item.productName or "Sản phẩm đặt hàng").strip()
                if not prod_name:
                    raise HTTPException(status_code=400, detail="Tên sản phẩm tùy chỉnh không được để trống.")
                unit_price = float(item.unitPrice if item.unitPrice is not None else 100000.0)
                if unit_price <= 0:
                    unit_price = 100000.0

                existing_sql = "SELECT id, selling_price, cost_price FROM products WHERE LOWER(name) = LOWER(?) AND user_id = ? LIMIT 1" if DB_TYPE != "mssql" else "SELECT TOP 1 id, selling_price, cost_price FROM products WHERE LOWER(name) = LOWER(?) AND user_id = ?"
                existing = _fetch_one(existing_sql, (prod_name, user_id))
                if existing:
                    prod_id = existing["id"]
                    cost_price = float(existing.get("cost_price") or unit_price * 0.7)
                else:
                    cost_price = round(unit_price * 0.7)
                    sku = f"SKU-{random.randint(1000, 9999)}"
                    product_columns = ["sku", "name", "cost_price", "selling_price", "stock_quantity", "user_id"]
                    product_values = [sku, prod_name, cost_price, unit_price, 100, user_id]
                    if _table_has_columns(cursor, "products", ["category_id"]):
                        product_columns.insert(2, "category_id")
                        product_values.insert(2, 1)

                    cols_sql = ", ".join(product_columns)
                    placeholders = ", ".join(["?"] * len(product_values))
                    if DB_TYPE == "mssql":
                        insert_sql = f"INSERT INTO products ({cols_sql}) OUTPUT INSERTED.id VALUES ({placeholders})"
                    else:
                        insert_sql = f"INSERT INTO products ({cols_sql}) VALUES ({placeholders})"
                    cursor.execute(insert_sql, tuple(product_values))
                    if DB_TYPE == "mssql":
                        row_prod = _normalize_row(cursor.fetchone())
                        prod_id = row_prod["id"] if row_prod else None
                    else:
                        prod_id = cursor.lastrowid

            total_price = unit_price * quantity
            total_amount += total_price
            items_data.append({
                "product_id": prod_id,
                "quantity": quantity,
                "unit_price": unit_price,
                "cost_price": cost_price,
                "total_price": total_price
            })

        # Validate aggregate quantities per SKU before changing stock, including duplicate lines.
        requested_stock = {}
        for line in items_data:
            requested_stock[line["product_id"]] = requested_stock.get(line["product_id"], 0) + line["quantity"]
        for product_id, requested_qty in requested_stock.items():
            stock = _fetch_one("SELECT name, stock_quantity FROM products WHERE id = ?", (product_id,))
            if not stock:
                raise HTTPException(status_code=404, detail=f"Không tìm thấy sản phẩm ID {product_id}.")
            available = int(stock.get("stock_quantity") or 0)
            if requested_qty > available:
                raise HTTPException(status_code=409, detail=f"Sản phẩm '{stock.get('name')}' chỉ còn {available}, không đủ {requested_qty}.")

        discount = float(req.discountAmount or 0.0)
        if discount < 0 or discount > total_amount:
            raise HTTPException(status_code=400, detail="Số tiền giảm giá phải nằm trong khoảng từ 0 đến tổng giá trị đơn!")

        order_code = f"ORD-{datetime.now().strftime('%Y%m%d%H%M')}-{random.randint(100, 999)}"
        net_amount = max(0.0, total_amount - discount)

        if DB_TYPE == "mssql":
            cursor.execute("""
                INSERT INTO orders (order_code, customer_id, channel, total_amount, discount_amount, net_amount, payment_method, status, order_date, user_id)
                OUTPUT INSERTED.id
                VALUES (?, ?, ?, ?, ?, ?, ?, 'completed', GETDATE(), ?)
            """, (order_code, req.customerId, req.channel, total_amount, discount, net_amount, req.paymentMethod, user_id))
            row = _normalize_row(cursor.fetchone())
            order_id = row["id"] if row else None
        else:
            cursor.execute("""
                INSERT INTO orders (order_code, customer_id, channel, total_amount, discount_amount, net_amount, payment_method, status, order_date, user_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'completed', datetime('now'), ?)
            """, (order_code, req.customerId, req.channel, total_amount, discount, net_amount, req.paymentMethod, user_id))
            order_id = cursor.lastrowid

        for it in items_data:
            cursor.execute("""
                INSERT INTO order_items (order_id, product_id, quantity, unit_price, cost_price, total_price)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (order_id, it["product_id"], it["quantity"], it["unit_price"], it["cost_price"], it["total_price"]))

            cursor.execute("""
                UPDATE products 
                SET stock_quantity = CASE WHEN stock_quantity >= ? THEN stock_quantity - ? ELSE 0 END
                WHERE id = ?
            """, (it["quantity"], it["quantity"], it["product_id"]))

        if req.customerId:
            if _table_has_columns(cursor, "customers", ["total_spent", "orders_count", "last_order_date"]):
                date_expr = "GETDATE()" if DB_TYPE == "mssql" else "datetime('now')"
                cursor.execute(f"""
                    UPDATE customers 
                    SET total_spent = COALESCE(total_spent, 0) + ?,
                        orders_count = COALESCE(orders_count, 0) + 1,
                        last_order_date = {date_expr}
                    WHERE id = ?
                """, (net_amount, req.customerId))

        conn.commit()
        conn.close()

        return {
            "success": True,
            "message": f"Tạo đơn hàng {order_code} thành công qua kênh '{req.channel}'!",
            "data": {
                "order_id": order_id,
                "order_code": order_code,
                "total_amount": total_amount,
                "discount_amount": discount,
                "net_amount": net_amount,
                "channel": req.channel
            }
        }
    except HTTPException:
        try: conn.rollback()
        except Exception: pass
        conn.close()
        raise
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=500, detail=f"Lỗi khi tạo đơn hàng: {str(e)}")


@router.get("/orders/{order_id}")
def get_order_detail(order_id: int, user: dict = Depends(get_current_user)):
    """Lấy chi tiết đơn hàng và danh sách sản phẩm trong đơn."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        date_expr = "strftime('%Y-%m-%d %H:%M:%S', o.order_date) as order_date" if DB_TYPE != "mssql" else "CONVERT(VARCHAR(19), o.order_date, 120) as order_date"
        cursor.execute(f"""
            SELECT o.id, o.order_code, o.customer_id, o.channel, o.total_amount, o.discount_amount, o.net_amount,
                   o.payment_method, o.status, {date_expr}, o.user_id,
                   c.name as customer_name, c.phone as customer_phone, c.email as customer_email
            FROM orders o
            LEFT JOIN customers c ON o.customer_id = c.id
            WHERE o.id = ?
        """, (order_id,))
        order = _normalize_row(cursor.fetchone())
        if not order:
            raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng.")

        role = (user.get("role") or "user").lower()
        uid = int(user.get("sub", 0))
        if role not in ("admin", "manager") and order.get("user_id") != uid:
            raise HTTPException(status_code=403, detail="Bạn không có quyền xem đơn hàng của tài khoản khác.")

        cursor.execute("""
            SELECT oi.id, oi.product_id, p.sku, p.name as product_name, oi.quantity,
                   oi.unit_price, oi.cost_price, oi.total_price
            FROM order_items oi
            LEFT JOIN products p ON oi.product_id = p.id
            WHERE oi.order_id = ?
        """, (order_id,))
        items = _normalize_rows(cursor.fetchall())
        for it in items:
            it["unit_price"] = float(it.get("unit_price", 0.0) or 0.0)
            it["total_price"] = float(it.get("total_price", 0.0) or 0.0)
            if role in ("sales", "user"):
                it.pop("cost_price", None)
            else:
                it["cost_price"] = float(it.get("cost_price", 0.0) or 0.0)

        order["total_amount"] = float(order.get("total_amount", 0.0) or 0.0)
        order["discount_amount"] = float(order.get("discount_amount", 0.0) or 0.0)
        order["net_amount"] = float(order.get("net_amount", 0.0) or 0.0)
        order["items"] = items
        return {"success": True, "data": order}
    finally:
        conn.close()


def _rollback_order_effects(cursor, order_id: int, order: Dict[str, Any], old_status: str, new_status: str) -> None:
    """Hoàn tồn kho khi hủy/xóa đơn và đồng bộ chi tiêu khách hàng."""
    cancel_states = {"cancelled", "refunded"}
    if old_status not in cancel_states and new_status in cancel_states:
        cursor.execute("SELECT product_id, quantity FROM order_items WHERE order_id = ?", (order_id,))
        for it_norm in _normalize_rows(cursor.fetchall()):
            cursor.execute("UPDATE products SET stock_quantity = stock_quantity + ? WHERE id = ?", (it_norm["quantity"], it_norm["product_id"]))

    cust_id = order.get("customer_id")
    net_amt = float(order.get("net_amount") or 0.0)
    if cust_id and _table_has_columns(cursor, "customers", ["total_spent", "orders_count"]):
        if old_status == "completed" and new_status != "completed":
            cursor.execute("""
                UPDATE customers
                SET total_spent = CASE WHEN total_spent >= ? THEN total_spent - ? ELSE 0 END,
                    orders_count = CASE WHEN orders_count > 0 THEN orders_count - 1 ELSE 0 END
                WHERE id = ?
            """, (net_amt, net_amt, cust_id))
        elif old_status != "completed" and new_status == "completed":
            cursor.execute("""
                UPDATE customers
                SET total_spent = COALESCE(total_spent, 0) + ?,
                    orders_count = COALESCE(orders_count, 0) + 1
                WHERE id = ?
            """, (net_amt, cust_id))


@router.patch("/orders/{order_id}/status")
def update_order_status(order_id: int, req: UpdateOrderStatusRequest, request: Request, user: dict = Depends(get_current_user)):
    """Cập nhật trạng thái đơn hàng; tự động hoàn tồn kho và đồng bộ chi tiêu khách hàng khi hủy/hoàn."""
    allowed_statuses = {"processing", "shipping", "completed", "cancelled", "refunded"}
    new_status = (req.status or "").strip().lower()
    if new_status not in allowed_statuses:
        raise HTTPException(status_code=400, detail=f"Trạng thái không hợp lệ! Chỉ chấp nhận: {', '.join(sorted(allowed_statuses))}")

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id, order_code, status, user_id, customer_id, net_amount FROM orders WHERE id = ?", (order_id,))
        order = _normalize_row(cursor.fetchone())
        if not order:
            raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng.")

        role = (user.get("role") or "user").lower()
        uid = int(user.get("sub", 0))
        if role not in ("admin", "manager") and order.get("user_id") != uid:
            raise HTTPException(status_code=403, detail="Bạn không có quyền sửa trạng thái đơn hàng của tài khoản khác.")

        old_status = (order.get("status") or "").lower()
        if old_status == new_status:
            return {"success": True, "message": "Trạng thái đơn hàng giữ nguyên.", "data": {"id": order_id, "status": new_status}}

        cursor.execute("UPDATE orders SET status = ? WHERE id = ?", (new_status, order_id))
        _rollback_order_effects(cursor, order_id, order, old_status, new_status)

        conn.commit()
        from backend.modules.audit.audit_service import AuditService
        AuditService.record_audit(
            "UPDATE_ORDER_STATUS", "orders", str(order_id), uid, str(user.get("email") or ""), role,
            {"status": old_status}, {"status": new_status},
            request.client.host if request and request.client else "",
            request.headers.get("user-agent", "") if request else ""
        )
        return {"success": True, "message": f"Đã cập nhật trạng thái đơn {order['order_code']} sang '{new_status}'.", "data": {"id": order_id, "status": new_status}}
    finally:
        conn.close()


@router.post("/orders/bulk-delete")
def bulk_delete_orders(req: BulkDeleteOrdersRequest, request: Request, user: dict = Depends(get_current_user)):
    """Xóa nhiều đơn hàng cùng lúc (kiểm tra quyền sở hữu, hoàn tồn kho & đồng bộ chi tiêu khách)."""
    unique_ids = list(dict.fromkeys(int(oid) for oid in req.orderIds if int(oid) > 0))
    if not unique_ids:
        raise HTTPException(status_code=400, detail="Vui lòng chọn ít nhất 1 đơn hàng để xóa.")
    if len(unique_ids) > 200:
        raise HTTPException(status_code=400, detail="Chỉ cho phép xóa tối đa 200 đơn hàng trong một lần.")

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        placeholders = ", ".join("?" for _ in unique_ids)
        cursor.execute(
            f"SELECT id, order_code, status, user_id, customer_id, net_amount FROM orders WHERE id IN ({placeholders})",
            tuple(unique_ids),
        )
        orders = _normalize_rows(cursor.fetchall())
        if len(orders) != len(unique_ids):
            raise HTTPException(status_code=404, detail="Một hoặc nhiều đơn hàng đã chọn không còn tồn tại.")

        role = (user.get("role") or "user").lower()
        uid = int(user.get("sub", 0))
        if any(o.get("user_id") != uid for o in orders):
            raise HTTPException(status_code=403, detail="Bạn chỉ có quyền xóa đơn hàng của chính mình.")

        for o in orders:
            oid = int(o["id"])
            old_status = (o.get("status") or "").lower()
            _rollback_order_effects(cursor, oid, o, old_status, "cancelled")
            cursor.execute("DELETE FROM order_items WHERE order_id = ?", (oid,))
            cursor.execute("DELETE FROM orders WHERE id = ?", (oid,))

        conn.commit()
        from backend.modules.audit.audit_service import AuditService
        AuditService.record_audit(
            "BULK_DELETE_ORDERS", "orders", ",".join(str(i) for i in unique_ids), uid,
            str(user.get("email") or ""), role,
            {"order_codes": [o.get("order_code") for o in orders]}, {"deleted_count": len(orders)},
            request.client.host if request and request.client else "",
            request.headers.get("user-agent", "") if request else ""
        )
        return {
            "success": True,
            "deleted_count": len(orders),
            "message": f"Đã xóa thành công {len(orders)} đơn hàng và cập nhật lại tồn kho!",
        }
    finally:
        conn.close()


@router.get("/customers")
def list_customers(user: dict = Depends(get_current_user)):
    """Lấy danh sách khách hàng phục vụ chọn khách khi tạo đơn và quản lý CSKH."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        role = (user.get("role") or "user").lower()
        uid = int(user.get("sub", 0))
        if role in ("admin", "manager"):
            cursor.execute("SELECT id, name, email, phone, city, segment, total_spent, orders_count FROM customers ORDER BY id DESC")
        else:
            cursor.execute("SELECT id, name, email, phone, city, segment, total_spent, orders_count FROM customers WHERE user_id = ? OR id = 1 ORDER BY id DESC", (uid,))
        rows = _normalize_rows(cursor.fetchall())
        for r in rows:
            r["total_spent"] = float(r.get("total_spent", 0.0) or 0.0)
            r["orders_count"] = int(r.get("orders_count", 0) or 0)
        return {"success": True, "data": rows}
    finally:
        conn.close()


@router.post("/customers")
def create_customer(req: CustomerUpsertRequest, user: dict = Depends(get_current_user)):
    """Thêm khách hàng mới."""
    name_clean = req.name.strip()
    email_clean = req.email.strip().lower()
    if not name_clean or not email_clean:
        raise HTTPException(status_code=400, detail="Tên và Email khách hàng không được để trống!")

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id FROM customers WHERE email = ?", (email_clean,))
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail="Email khách hàng này đã tồn tại trong hệ thống!")

        uid = int(user.get("sub", 1))
        cust_id = execute_insert_and_get_id(cursor, """
            INSERT INTO customers (name, email, phone, city, segment, total_spent, orders_count, user_id)
            VALUES (?, ?, ?, ?, 'New', 0, 0, ?)
        """, (name_clean, email_clean, (req.phone or "").strip(), (req.city or "").strip(), uid))
        conn.commit()
        return {"success": True, "message": f"Đã thêm khách hàng '{name_clean}' thành công!", "data": {"id": cust_id}}
    finally:
        conn.close()


@router.put("/customers/{customer_id}")
def update_customer(customer_id: int, req: CustomerUpsertRequest, user: dict = Depends(get_current_user)):
    """Cập nhật thông tin khách hàng."""
    name_clean = req.name.strip()
    email_clean = req.email.strip().lower()
    if not name_clean or not email_clean:
        raise HTTPException(status_code=400, detail="Tên và Email khách hàng không được để trống!")

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id, user_id FROM customers WHERE id = ?", (customer_id,))
        cust = _normalize_row(cursor.fetchone())
        if not cust:
            raise HTTPException(status_code=404, detail="Không tìm thấy khách hàng.")

        role = (user.get("role") or "user").lower()
        uid = int(user.get("sub", 0))
        if role not in ("admin", "manager") and cust.get("user_id") != uid:
            raise HTTPException(status_code=403, detail="Bạn không có quyền sửa thông tin khách hàng này.")

        cursor.execute("SELECT id FROM customers WHERE email = ? AND id <> ?", (email_clean, customer_id))
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail="Email này đang được dùng cho khách hàng khác!")

        cursor.execute("""
            UPDATE customers
            SET name = ?, email = ?, phone = ?, city = ?
            WHERE id = ?
        """, (name_clean, email_clean, (req.phone or "").strip(), (req.city or "").strip(), customer_id))
        conn.commit()
        return {"success": True, "message": "Đã cập nhật thông tin khách hàng thành công!"}
    finally:
        conn.close()
