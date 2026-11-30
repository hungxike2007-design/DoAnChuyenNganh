"""
==============================================================================
ROUTER QUẢN LÝ SẢN PHẨM & DANH MỤC (PRODUCT ROUTER - FASTAPI)
==============================================================================
Chức năng:
- Lấy danh sách sản phẩm & danh mục kho hàng
- Hỗ trợ Bảng Giá Riêng Theo Từng Tài Khoản (Custom / Tiered Pricing per User)
- Thêm sản phẩm mới vào kho
- Cấu hình & quản lý bảng giá riêng (B2B / Sales Tier)
==============================================================================
"""

from fastapi import APIRouter, HTTPException, Depends, Query, Request
from pydantic import BaseModel, Field
from typing import Optional
from backend.config.db import DB_TYPE, execute_insert_and_get_id, get_db_connection
from backend.modules.auth.auth_router import get_current_user, require_roles

router = APIRouter(prefix="/api/products", tags=["Products & Categories"])


class CreateCategoryRequest(BaseModel):
    name: str
    description: Optional[str] = ""


class AddStockRequest(BaseModel):
    addQuantity: int = Field(..., gt=0, description="Số lượng nhập thêm vào kho")


class CreateProductRequest(BaseModel):
    sku: str
    name: str
    categoryId: int
    costPrice: float
    sellingPrice: float
    stockQuantity: int
    imageUrl: Optional[str] = ""


class UpdateProductRequest(BaseModel):
    name: str
    categoryId: Optional[int] = None
    costPrice: Optional[float] = None
    sellingPrice: float = Field(..., gt=0)
    stockQuantity: int = Field(..., ge=0)
    isActive: Optional[int] = 1
    imageUrl: Optional[str] = ""


class SetCustomPriceRequest(BaseModel):
    userId: int = Field(..., description="ID của người dùng được gán giá riêng")
    productId: int = Field(..., description="ID của sản phẩm")
    customPrice: float = Field(..., gt=0, description="Mức giá bán riêng (VNĐ)")
    note: Optional[str] = ""


@router.get("/")
def get_products(
    include_inactive: bool = Query(False),
    user: dict = Depends(get_current_user)
):
    user_role = (user.get("role") or "user").lower()
    user_id = int(user["sub"]) if user.get("sub") else None

    conn = get_db_connection()
    cursor = conn.cursor()

    where_clauses = ["p.user_id = ?"]
    if not include_inactive:
        where_clauses.append("COALESCE(p.is_active, 1) = 1")
    where_sql = "WHERE " + " AND ".join(where_clauses)

    # Chỉ trả về sản phẩm thuộc kho của chính tài khoản đang đăng nhập
    if user_id is not None:
        cursor.execute(f"""
            SELECT p.*, c.name as category_name,
                   upp.custom_price,
                   COALESCE(upp.custom_price, p.selling_price) as effective_price,
                   CASE WHEN upp.custom_price IS NOT NULL THEN 1 ELSE 0 END as has_custom_price
            FROM products p
            LEFT JOIN categories c ON p.category_id = c.id
            LEFT JOIN user_product_prices upp ON p.id = upp.product_id AND upp.user_id = ?
            {where_sql}
            ORDER BY p.id DESC
        """, (user_id, user_id))
        products = [dict(r) for r in cursor.fetchall()]
        for p in products:
            p["base_price"] = float(p.get("selling_price", 0) or 0)
            p["selling_price"] = float(p.get("effective_price", p["base_price"]))
            p["has_custom_price"] = bool(p.get("has_custom_price", 0))
            p["custom_price"] = float(p["custom_price"]) if p.get("custom_price") is not None else None
    else:
        products = []

    conn.close()

    # Nếu là Sales hoặc User thường: ẩn giá vốn nhập hàng (Bảo mật tài chính)
    if user_role in ["sales", "user"]:
        for p in products:
            p.pop("cost_price", None)

    return {"success": True, "data": products}


@router.get("/categories")
def get_categories():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM categories ORDER BY id ASC")
    categories = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return {"success": True, "data": categories}


@router.post("/categories")
def create_category(req: CreateCategoryRequest, user: dict = Depends(get_current_user)):
    """Thêm danh mục sản phẩm mới."""
    name = (req.name or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Tên danh mục không được để trống.")
    desc = (req.description or "").strip()

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM categories WHERE LOWER(name) = LOWER(?)", (name,))
        existing = cursor.fetchone()
        if existing:
            return {"success": True, "data": dict(existing), "message": f"Danh mục '{existing['name']}' đã tồn tại."}

        cat_id = execute_insert_and_get_id(
            cursor,
            "INSERT INTO categories (name, description) VALUES (?, ?)",
            (name, desc)
        )
        conn.commit()
        return {
            "success": True,
            "data": {"id": cat_id, "name": name, "description": desc},
            "message": f"Đã thêm danh mục '{name}' thành công!"
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Lỗi khi thêm danh mục: {str(e)}")
    finally:
        conn.close()


@router.patch("/{product_id}/stock")
def add_product_stock(product_id: int, req: AddStockRequest, request: Request, user: dict = Depends(get_current_user)):
    """Nhập thêm số lượng tồn kho cho sản phẩm thuộc kho của chính người dùng."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id, name, sku, stock_quantity, user_id FROM products WHERE id = ?", (product_id,))
        prod = cursor.fetchone()
        if not prod:
            raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm.")
        prod_dict = dict(prod)

        role = (user.get("role") or "user").lower()
        uid = int(user.get("sub", 0))
        if prod_dict.get("user_id") != uid:
            raise HTTPException(status_code=403, detail="Bạn chỉ có quyền nhập kho cho sản phẩm của chính mình.")

        old_stock = int(prod_dict.get("stock_quantity") or 0)
        new_stock = old_stock + int(req.addQuantity)
        cursor.execute("UPDATE products SET stock_quantity = ? WHERE id = ?", (new_stock, product_id))
        conn.commit()

        from backend.modules.audit.audit_service import AuditService
        AuditService.record_audit(
            "ADD_STOCK", "products", str(product_id), uid, user.get("email", ""), role,
            {"stock_quantity": old_stock}, {"stock_quantity": new_stock, "added": req.addQuantity},
            request.client.host if request and request.client else "",
            request.headers.get("user-agent", "") if request else ""
        )
        return {
            "success": True,
            "stock_quantity": new_stock,
            "message": f"Đã nhập thêm {req.addQuantity} vào '{prod_dict['name']}' (Tồn mới: {new_stock})."
        }
    finally:
        conn.close()


@router.post("/")
def create_product(req: CreateProductRequest, user: dict = Depends(get_current_user)):
    """Thêm sản phẩm mới vào kho hàng."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        user_id = int(user["sub"])
        product_id = execute_insert_and_get_id(cursor, """
            INSERT INTO products (sku, name, category_id, cost_price, selling_price, stock_quantity, image_url, user_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (req.sku, req.name, req.categoryId, req.costPrice, req.sellingPrice, req.stockQuantity, req.imageUrl, user_id))
        conn.commit()
        conn.close()
        return {"success": True, "message": "Thêm sản phẩm thành công vào kho của bạn!", "id": product_id}
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=400, detail=f"Lỗi khi thêm sản phẩm: {str(e)}")


@router.put("/{product_id}")
def update_product(product_id: int, req: UpdateProductRequest, request: Request, user: dict = Depends(get_current_user)):
    """Cập nhật thông tin sản phẩm & tồn kho (Admin/Manager hoặc người tạo sản phẩm)."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM products WHERE id = ?", (product_id,))
        prod = cursor.fetchone()
        if not prod:
            raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm.")
        prod_dict = dict(prod)

        role = (user.get("role") or "user").lower()
        uid = int(user.get("sub", 0))
        if prod_dict.get("user_id") != uid:
            raise HTTPException(status_code=403, detail="Bạn chỉ có quyền sửa sản phẩm trong kho của chính mình.")

        new_cost = float(req.costPrice) if (req.costPrice is not None and role in ("admin", "manager")) else float(prod_dict.get("cost_price") or 0)
        new_cat = req.categoryId if req.categoryId is not None else prod_dict.get("category_id")
        new_active = 1 if (req.isActive is None or req.isActive) else 0
        cursor.execute("""
            UPDATE products
            SET name = ?, category_id = ?, cost_price = ?, selling_price = ?, stock_quantity = ?, is_active = ?, image_url = ?
            WHERE id = ?
        """, (req.name.strip(), new_cat, new_cost, req.sellingPrice, req.stockQuantity, new_active, req.imageUrl or "", product_id))
        conn.commit()

        from backend.modules.audit.audit_service import AuditService
        AuditService.record_audit(
            "UPDATE_PRODUCT", "products", str(product_id), uid, user.get("email", ""), role,
            {"name": prod_dict.get("name"), "selling_price": float(prod_dict.get("selling_price") or 0), "stock_quantity": prod_dict.get("stock_quantity")},
            {"name": req.name.strip(), "selling_price": req.sellingPrice, "stock_quantity": req.stockQuantity, "is_active": new_active},
            request.client.host if request and request.client else "",
            request.headers.get("user-agent", "") if request else ""
        )
        return {"success": True, "message": f"Đã cập nhật sản phẩm '{req.name.strip()}' thành công!"}
    finally:
        conn.close()


@router.delete("/{product_id}")
def delete_product(product_id: int, request: Request, user: dict = Depends(get_current_user)):
    """Xóa mềm (ẩn) sản phẩm nếu đã phát sinh đơn hàng, hoặc xóa vĩnh viễn nếu chưa từng bán."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id, name, sku, user_id FROM products WHERE id = ?", (product_id,))
        prod = cursor.fetchone()
        if not prod:
            raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm.")
        prod_dict = dict(prod)

        role = (user.get("role") or "user").lower()
        uid = int(user.get("sub", 0))
        if prod_dict.get("user_id") != uid:
            raise HTTPException(status_code=403, detail="Bạn chỉ có quyền xóa sản phẩm trong kho của chính mình.")

        cursor.execute("SELECT COUNT(id) as cnt FROM order_items WHERE product_id = ?", (product_id,))
        ref_row = cursor.fetchone()
        has_orders = (dict(ref_row).get("cnt", 0) or 0) > 0 if ref_row else False

        if has_orders:
            cursor.execute("UPDATE products SET is_active = 0 WHERE id = ?", (product_id,))
            action_msg = f"Sản phẩm '{prod_dict['name']}' đã có lịch sử đơn hàng nên đã chuyển sang trạng thái Ngừng kinh doanh."
            mode = "soft_deleted"
        else:
            cursor.execute("DELETE FROM products WHERE id = ?", (product_id,))
            action_msg = f"Đã xóa vĩnh viễn sản phẩm '{prod_dict['name']}'."
            mode = "deleted"
        conn.commit()

        from backend.modules.audit.audit_service import AuditService
        AuditService.record_audit(
            "DELETE_PRODUCT", "products", str(product_id), uid, user.get("email", ""), role,
            {"sku": prod_dict.get("sku"), "name": prod_dict.get("name")}, {"mode": mode},
            request.client.host if request and request.client else "",
            request.headers.get("user-agent", "") if request else ""
        )
        return {"success": True, "message": action_msg, "mode": mode}
    finally:
        conn.close()


# ==============================================================================
# QUẢN LÝ BẢNG GIÁ RIÊNG CHO TỪNG USER (TIERED / CUSTOM PRICING)
# ==============================================================================

@router.post("/custom-price")
def set_custom_price(
    req: SetCustomPriceRequest,
    request: Request,
    admin: dict = Depends(require_roles("admin", "manager"))
):
    """Thiết lập mức giá bán riêng cho một tài khoản cụ thể đối với một sản phẩm."""
    if req.customPrice <= 0:
        raise HTTPException(status_code=400, detail="Mức giá bán riêng phải lớn hơn 0 VNĐ!")

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # Kiểm tra người dùng tồn tại
        cursor.execute("SELECT id FROM users WHERE id = ?", (req.userId,))
        user_row = cursor.fetchone()
        if not user_row:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản người dùng tương ứng!")

        # Kiểm tra sản phẩm và giá vốn để cảnh báo nếu bán dưới giá vốn
        cursor.execute("SELECT cost_price, selling_price, name FROM products WHERE id = ?", (req.productId,))
        prod = cursor.fetchone()
        if not prod:
            raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm tương ứng!")

        cost_price = float(prod.get("cost_price", 0) or 0)
        warning = None
        if req.customPrice < cost_price:
            warning = f"Cảnh báo: Mức giá riêng ({req.customPrice:,.0f} đ) thấp hơn giá vốn ({cost_price:,.0f} đ)!"

        # Upsert vào bảng user_product_prices
        cursor.execute("SELECT id, custom_price FROM user_product_prices WHERE user_id = ? AND product_id = ?", (req.userId, req.productId))
        existing = cursor.fetchone()
        now_sql = "GETDATE()" if DB_TYPE == "mssql" else "CURRENT_TIMESTAMP"
        if existing:
            cursor.execute(f"""
                UPDATE user_product_prices
                SET custom_price = ?, note = ?, updated_at = {now_sql}
                WHERE id = ?
            """, (req.customPrice, req.note or "", existing["id"]))
        else:
            cursor.execute("""
                INSERT INTO user_product_prices (user_id, product_id, custom_price, note)
                VALUES (?, ?, ?, ?)
            """, (req.userId, req.productId, req.customPrice, req.note or ""))

        conn.commit()
        from backend.modules.audit.audit_service import AuditService
        AuditService.record_audit("UPDATE_PRICE", "user_product_prices", f"user:{req.userId},product:{req.productId}",
            int(admin["sub"]), str(admin.get("email") or ""), str(admin.get("role") or ""),
            {"price": float(existing["custom_price"])} if existing else None, {"price": req.customPrice},
            request.client.host if request.client else "", request.headers.get("user-agent", ""))
        return {
            "success": True,
            "message": f"Đã thiết lập mức giá riêng {req.customPrice:,.0f} đ cho sản phẩm '{prod['name']}'!",
            "warning": warning
        }
    finally:
        conn.close()


@router.get("/custom-prices")
def list_custom_prices(admin: dict = Depends(require_roles("admin", "manager"))):
    """Lấy danh sách toàn bộ các mức giá riêng đã thiết lập trong hệ thống."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        updated_expr = "CONVERT(VARCHAR(19), upp.updated_at, 120)" if DB_TYPE == "mssql" else "strftime('%Y-%m-%d %H:%M:%S', upp.updated_at)"
        cursor.execute(f"""
            SELECT upp.id, upp.user_id, u.full_name as user_name, u.email as user_email, u.role as user_role,
                   upp.product_id, p.name as product_name, p.sku as product_sku, p.cost_price, p.selling_price as standard_price,
                   upp.custom_price, upp.note,
                   {updated_expr} as updated_at
            FROM user_product_prices upp
            JOIN users u ON upp.user_id = u.id
            JOIN products p ON upp.product_id = p.id
            ORDER BY upp.id DESC
        """)
        rows = cursor.fetchall()
        data = []
        for r in rows:
            item = dict(r)
            item["custom_price"] = float(item["custom_price"])
            item["standard_price"] = float(item["standard_price"])
            item["cost_price"] = float(item["cost_price"])
            data.append(item)
        return {"success": True, "data": data}
    finally:
        conn.close()


@router.delete("/custom-price/{price_id}")
def delete_custom_price(price_id: int, admin: dict = Depends(require_roles("admin", "manager"))):
    """Hủy thiết lập mức giá riêng, đưa về áp dụng giá niêm yết chuẩn của kho hàng."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM user_product_prices WHERE id = ?", (price_id,))
        conn.commit()
        return {"success": True, "message": "Đã hủy mức giá riêng này, đưa về giá niêm yết chuẩn!"}
    finally:
        conn.close()
