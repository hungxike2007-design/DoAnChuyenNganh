"""
Bộ kiểm thử toàn diện toàn bộ các chức năng từ cũ đến mới (End-to-End API Test Suite)
Kiểm tra từng phân hệ: Auth, Dashboard, Products, Orders, RFM, Financial, Pivot, AI, Planner, Audit, Import.
"""
import pytest
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

def get_auth_client(email, password="123456"):
    c = TestClient(app)
    res = c.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    return c

class TestHealthAndStatic:
    def test_health_check(self):
        res = client.get("/api/health")
        assert res.status_code == 200
        assert res.json()["status"] == "healthy"

    def test_root_redirect(self):
        res = client.get("/", follow_redirects=False)
        assert res.status_code in (301, 302, 307, 308)
        assert "/frontend/index.html" in res.headers["location"]

    def test_legacy_static_redirect(self):
        res = client.get("/static/dashboard.html", follow_redirects=False)
        assert res.status_code in (301, 302, 307, 308)
        assert "dashboard.html" in res.headers["location"]

    def test_frontend_assets_disable_cache_and_expose_crud(self):
        checks = {
            "/frontend/orders/orders.html": "exportOrdersCsv",
            "/frontend/products/products.html": "product-modal-title",
            "/frontend/customers/customer-rfm.html": "openCustomerModal",
            "/frontend/users/users.html": "openCreateUserModal",
        }
        for path, marker in checks.items():
            res = client.get(path)
            assert res.status_code == 200
            assert "no-store" in res.headers.get("cache-control", "")
            assert marker in res.text


class TestAuthModule:
    def test_admin_login_success(self):
        res = client.post("/api/auth/login", json={"email": "admin@dacn.vn", "password": "123456"})
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert data["data"]["user"]["role"] == "admin"
        assert "dacn_token" in res.cookies

    def test_manager_login_success(self):
        res = client.post("/api/auth/login", json={"email": "manager@dacn.vn", "password": "123456"})
        assert res.status_code == 200
        assert res.json()["data"]["user"]["role"] == "manager"

    def test_login_invalid_password(self):
        res = client.post("/api/auth/login", json={"email": "admin@dacn.vn", "password": "wrongpassword"})
        assert res.status_code == 401

    def test_get_me_with_cookie(self):
        c = get_auth_client("admin@dacn.vn")
        res = c.get("/api/auth/me")
        assert res.status_code == 200
        assert res.json()["data"]["email"] == "admin@dacn.vn"

    def test_get_me_unauthorized(self):
        c = TestClient(app)
        res = c.get("/api/auth/me")
        assert res.status_code == 401

    def test_admin_get_users_list(self):
        c = get_auth_client("admin@dacn.vn")
        res = c.get("/api/auth/users")
        assert res.status_code == 200
        assert len(res.json()["data"]) > 0

    def test_user_cannot_get_users_list(self):
        c_sales = get_auth_client("sales@dacn.vn")
        res = c_sales.get("/api/auth/users")
        assert res.status_code == 403

    def test_admin_create_user_update_role_and_change_password(self):
        import random
        c = get_auth_client("admin@dacn.vn")
        email = f"e2e_staff_{random.randint(10000, 99999)}@dacn.vn"
        res_create = c.post("/api/auth/users", json={
            "fullName": "Nhân Viên Test E2E",
            "email": email,
            "password": "password123",
            "role": "sales"
        })
        assert res_create.status_code == 200
        created_id = res_create.json()["data"]["id"]

        res_role = c.put(f"/api/auth/users/{created_id}/role", json={"role": "manager"})
        assert res_role.status_code == 200
        assert res_role.json()["success"] is True

        c_new = get_auth_client(email, "password123")
        res_cp = c_new.post("/api/auth/change-password", json={
            "oldPassword": "password123",
            "newPassword": "newpassword456"
        })
        assert res_cp.status_code == 200
        # Đăng nhập lại bằng mật khẩu mới
        c_new_after = get_auth_client(email, "newpassword456")
        assert c_new_after.get("/api/auth/me").json()["data"]["role"] == "manager"

    def test_forgot_password_flow(self):
        res = client.post("/api/auth/forgot-password", json={"email": "admin@dacn.vn"})
        assert res.status_code == 200
        assert res.json()["success"] is True

    def test_logout(self):
        c = get_auth_client("admin@dacn.vn")
        res = c.post("/api/auth/logout")
        assert res.status_code == 200
        # Cookie should be cleared
        res_me = c.get("/api/auth/me")
        assert res_me.status_code == 401


class TestDashboardAndRevenueModule:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.admin = get_auth_client("admin@dacn.vn")

    def test_kpis(self):
        res = self.admin.get("/api/revenue/kpis?days=180")
        assert res.status_code == 200
        data = res.json()["data"]
        assert "totalRevenue" in data
        assert "grossProfit" in data
        assert "aov" in data

    def test_timeline(self):
        res = self.admin.get("/api/revenue/timeline?days=30")
        assert res.status_code == 200
        data = res.json()["data"]
        assert isinstance(data, list) or "timeline" in data

    def test_channels(self):
        res = self.admin.get("/api/revenue/channels?days=180")
        assert res.status_code == 200
        data = res.json()["data"]
        assert isinstance(data, list) or "channels" in data

    def test_top_products(self):
        res = self.admin.get("/api/revenue/top-products?limit=8")
        assert res.status_code == 200
        assert isinstance(res.json()["data"], list)

    def test_inventory_alerts(self):
        res = self.admin.get("/api/revenue/inventory-alerts?threshold=40")
        assert res.status_code == 200
        assert isinstance(res.json()["data"], list)

    def test_rfm(self):
        res = self.admin.get("/api/revenue/rfm")
        assert res.status_code == 200
        data = res.json()["data"]
        assert isinstance(data, list) or "customers" in data or "segments" in data

    def test_user_rankings(self):
        res = self.admin.get("/api/revenue/user-rankings")
        assert res.status_code == 200
        assert isinstance(res.json()["data"], list)

    def test_get_orders(self):
        res = self.admin.get("/api/revenue/orders?limit=20")
        assert res.status_code == 200
        assert isinstance(res.json()["data"], list)
        assert len(res.json()["data"]) > 0

    def test_create_order_existing_product(self):
        payload = {
            "channel": "Website",
            "customerId": 1,
            "paymentMethod": "COD",
            "items": [{"productId": 1, "quantity": 1, "unitPrice": 249000}]
        }
        res = self.admin.post("/api/revenue/orders", json=payload)
        assert res.status_code == 200
        assert res.json()["success"] is True
        assert "order_id" in res.json()["data"]

    def test_create_order_custom_product(self):
        payload = {
            "channel": "Shopee",
            "customerId": 1,
            "paymentMethod": "Chuyển khoản QR",
            "discountAmount": 10000,
            "items": [{"productName": "Sản phẩm Tùy biến E2E", "quantity": 2, "unitPrice": 150000}]
        }
        res = self.admin.post("/api/revenue/orders", json=payload)
        assert res.status_code == 200
        data = res.json()["data"]
        assert res.json()["success"] is True
        assert data["net_amount"] == 290000

    def test_revenue_forecast(self):
        res = self.admin.get("/api/revenue/forecast?history_days=90&forecast_days=14")
        assert res.status_code == 200
        data = res.json()["data"]
        assert "forecast" in data
        assert "summary" in data
        assert len(data["forecast"]) in (0, 14)

    def test_order_detail_and_status_rollback(self):
        # Lấy tồn kho sản phẩm #1 trước khi đặt
        prods = self.admin.get("/api/products/").json()["data"]
        prod1 = prods[0]
        prod_id = prod1["id"]
        stock_before = prod1["stock_quantity"]

        res_create = self.admin.post("/api/revenue/orders", json={
            "channel": "Website",
            "customerId": 1,
            "paymentMethod": "COD",
            "discountAmount": 5000,
            "items": [{"productId": prod_id, "quantity": 2, "unitPrice": prod1["selling_price"]}]
        })
        assert res_create.status_code == 200
        order_id = res_create.json()["data"]["order_id"]

        res_detail = self.admin.get(f"/api/revenue/orders/{order_id}")
        assert res_detail.status_code == 200
        assert len(res_detail.json()["data"]["items"]) == 1
        assert res_detail.json()["data"]["discount_amount"] == 5000

        # Hủy đơn -> hoàn lại tồn kho
        res_cancel = self.admin.patch(f"/api/revenue/orders/{order_id}/status", json={"status": "cancelled"})
        assert res_cancel.status_code == 200

        prods_after = self.admin.get("/api/products/").json()["data"]
        prod1_after = next(p for p in prods_after if p["id"] == prod_id)
        assert prod1_after["stock_quantity"] == stock_before

    def test_bulk_delete_orders_and_permission_isolation(self):
        prods = self.admin.get("/api/products/").json()["data"]
        prod1 = prods[0]
        prod_id = prod1["id"]
        stock_before = prod1["stock_quantity"]

        o1 = self.admin.post("/api/revenue/orders", json={
            "channel": "Website", "customerId": 1, "paymentMethod": "COD",
            "items": [{"productId": prod_id, "quantity": 1, "unitPrice": prod1["selling_price"]}]
        }).json()["data"]["order_id"]
        o2 = self.admin.post("/api/revenue/orders", json={
            "channel": "Shopee", "customerId": 1, "paymentMethod": "COD",
            "items": [{"productId": prod_id, "quantity": 2, "unitPrice": prod1["selling_price"]}]
        }).json()["data"]["order_id"]

        c_sales = get_auth_client("sales@dacn.vn")
        res_forbidden = c_sales.post("/api/revenue/orders/bulk-delete", json={"orderIds": [o1, o2]})
        assert res_forbidden.status_code == 403

        c_mgr = get_auth_client("manager@dacn.vn")
        res_mgr_forbidden = c_mgr.post("/api/revenue/orders/bulk-delete", json={"orderIds": [o1, o2]})
        assert res_mgr_forbidden.status_code == 403

        res_del = self.admin.post("/api/revenue/orders/bulk-delete", json={"orderIds": [o1, o2]})
        assert res_del.status_code == 200
        assert res_del.json()["deleted_count"] == 2
        assert self.admin.get(f"/api/revenue/orders/{o1}").status_code == 404

        prods_after = self.admin.get("/api/products/").json()["data"]
        assert next(p for p in prods_after if p["id"] == prod_id)["stock_quantity"] == stock_before

    def test_customer_crud(self):
        import random
        res_list = self.admin.get("/api/revenue/customers")
        assert res_list.status_code == 200
        assert isinstance(res_list.json()["data"], list)

        email = f"cust_e2e_{random.randint(10000, 99999)}@example.com"
        res_add = self.admin.post("/api/revenue/customers", json={
            "name": "Khách Hàng E2E",
            "email": email,
            "phone": "0909998888",
            "city": "Đà Nẵng"
        })
        assert res_add.status_code == 200
        cust_id = res_add.json()["data"]["id"]

        res_upd = self.admin.put(f"/api/revenue/customers/{cust_id}", json={
            "name": "Khách Hàng E2E Updated",
            "email": email,
            "phone": "0909998889",
            "city": "Hà Nội"
        })
        assert res_upd.status_code == 200


class TestProductsModule:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.admin = get_auth_client("admin@dacn.vn")

    def test_products_require_auth(self):
        c_anon = TestClient(app)
        assert c_anon.get("/api/products/").status_code == 401

    def test_get_products(self):
        res = self.admin.get("/api/products/")
        assert res.status_code == 200
        assert len(res.json()["data"]) > 0

    def test_products_isolated_per_user(self):
        import random
        sku = f"SKU-ISO-{random.randint(10000, 99999)}"
        created = self.admin.post("/api/products/", json={
            "sku": sku, "name": "SP Riêng Admin", "categoryId": 1,
            "costPrice": 40000, "sellingPrice": 90000, "stockQuantity": 15
        }).json()
        prod_id = created["id"]

        c_mgr = get_auth_client("manager@dacn.vn")
        mgr_ids = {p["id"] for p in c_mgr.get("/api/products/").json()["data"]}
        assert prod_id not in mgr_ids

        res_upd = c_mgr.put(f"/api/products/{prod_id}", json={
            "name": "Sửa trộm", "categoryId": 1, "costPrice": 10000, "sellingPrice": 50000, "stockQuantity": 1
        })
        assert res_upd.status_code == 403
        assert c_mgr.delete(f"/api/products/{prod_id}").status_code == 403
        assert self.admin.delete(f"/api/products/{prod_id}").status_code == 200

    def test_get_categories(self):
        res = self.admin.get("/api/products/categories")
        assert res.status_code == 200
        assert len(res.json()["data"]) > 0

    def test_create_update_and_delete_product(self):
        import random
        sku = f"SKU-E2E-{random.randint(10000, 99999)}"
        payload = {
            "sku": sku,
            "name": "Sản phẩm Kiểm thử E2E",
            "categoryId": 1,
            "costPrice": 50000,
            "sellingPrice": 120000,
            "stockQuantity": 80
        }
        res = self.admin.post("/api/products/", json=payload)
        assert res.status_code == 200
        assert res.json()["success"] is True
        prod_id = res.json()["id"]

        res_upd = self.admin.put(f"/api/products/{prod_id}", json={
            "name": "Sản phẩm E2E Đã Sửa",
            "categoryId": 1,
            "costPrice": 55000,
            "sellingPrice": 135000,
            "stockQuantity": 95,
            "isActive": 1
        })
        assert res_upd.status_code == 200

        res_del = self.admin.delete(f"/api/products/{prod_id}")
        assert res_del.status_code == 200

    def test_get_custom_prices(self):
        res = self.admin.get("/api/products/custom-prices")
        assert res.status_code == 200

    def test_set_and_delete_custom_price(self):
        # Thiết lập giá riêng cho sales@dacn.vn (id=3 trong cả seed.py và DB chuẩn)
        res = self.admin.post("/api/products/custom-price", json={
            "userId": 3,
            "productId": 1,
            "customPrice": 220000,
            "note": "Giá sỉ đại lý E2E"
        })
        assert res.status_code == 200
        assert res.json()["success"] is True

        # Tìm ID của giá riêng vừa tạo để xóa
        res_list = self.admin.get("/api/products/custom-prices")
        assert res_list.status_code == 200
        matching = [item for item in res_list.json()["data"] if item["user_id"] == 3 and item["product_id"] == 1]
        assert len(matching) > 0
        price_id = matching[0]["id"]

        # Hủy giá riêng
        res_del = self.admin.delete(f"/api/products/custom-price/{price_id}")
        assert res_del.status_code == 200
        assert res_del.json()["success"] is True


class TestFinancialModule:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.admin = get_auth_client("admin@dacn.vn")

    def test_pnl_report(self):
        res = self.admin.get("/api/financial/pnl-report")
        assert res.status_code == 200
        data = res.json()["data"]
        assert "summary" in data
        assert "statement" in data

    def test_get_expenses(self):
        res = self.admin.get("/api/financial/expenses")
        assert res.status_code == 200

    def test_upsert_expense(self):
        payload = {
            "month_year": "2026-11",
            "channel": "All",
            "rent_expense": 15000000,
            "salary_expense": 25000000,
            "marketing_expense": 15000000,
            "utilities_expense": 5000000,
            "other_expense": 0,
            "note": "Chi phí kiểm thử tự động"
        }
        res = self.admin.post("/api/financial/expenses", json=payload)
        assert res.status_code == 200
        assert res.json()["success"] is True


class TestPivotModule:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.admin = get_auth_client("admin@dacn.vn")

    def test_pivot_metadata(self):
        res = self.admin.get("/api/analytics/pivot/metadata")
        assert res.status_code == 200
        data = res.json()["data"]
        assert "dimensions" in data
        assert "metrics" in data

    def test_pivot_matrix(self):
        payload = {
            "row_dim": "channel",
            "col_dim": "category",
            "val_metric": "net_amount",
            "agg_func": "sum"
        }
        res = self.admin.post("/api/analytics/pivot/matrix", json=payload)
        assert res.status_code == 200
        data = res.json()["data"]
        assert "matrix" in data
        assert "row_headers" in data


class TestAIAndPlannerModule:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.admin = get_auth_client("admin@dacn.vn")

    def test_planner_baseline(self):
        res = self.admin.get("/api/planner/baseline?days=30")
        assert res.status_code == 200
        assert "baselineRevenue" in res.json()["data"]

    def test_planner_history(self):
        res = self.admin.get("/api/planner/history")
        assert res.status_code == 200

    def test_copilot_history(self):
        res = self.admin.get("/api/ai/copilot/history")
        assert res.status_code == 200

    def test_marketing_history(self):
        res = self.admin.get("/api/ai/marketing-history")
        assert res.status_code == 200

    def test_copilot_requires_auth(self):
        c_anon = TestClient(app)
        res = c_anon.post("/api/ai/copilot", json={"message": "Doanh thu hôm nay?"})
        assert res.status_code == 401

    def test_copilot_tools_hide_cost_for_sales(self, monkeypatch):
        from backend.modules.ai import gemini_service
        captured = {}

        def fake_generate(prompt, system_instruction="", response_mime_type=None, tools=None):
            captured["tools"] = tools or []
            for fn in captured["tools"]:
                if fn.__name__ == "tool_get_products_and_inventory":
                    captured["prod_result"] = fn()
                elif fn.__name__ == "tool_get_rfm_summary":
                    captured["rfm_result"] = fn()
            return "Đã tra cứu số liệu."

        monkeypatch.setattr(gemini_service, "generate_ai_response", fake_generate)
        c_sales = get_auth_client("sales@dacn.vn")
        res = c_sales.post("/api/ai/copilot", json={"message": "Sản phẩm bán chạy?"})
        assert res.status_code == 200
        assert len(captured.get("tools", [])) == 4
        for p in captured["prod_result"]["top_products"]:
            assert "cost_price" not in p
            assert "total_profit" not in p
        assert "error" in captured["rfm_result"]


class TestAuditModule:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.admin = get_auth_client("admin@dacn.vn")

    def test_get_audit_logs(self):
        res = self.admin.get("/api/audit/logs")
        assert res.status_code == 200
        assert isinstance(res.json()["data"], list)


class TestImportModule:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.admin = get_auth_client("admin@dacn.vn")

    def test_download_orders_template(self):
        res = self.admin.get("/api/import/template/orders")
        assert res.status_code == 200

    def test_download_products_template(self):
        res = self.admin.get("/api/import/template/products")
        assert res.status_code == 200

    def test_import_orders_csv(self):
        # Tải template và nạp lại
        tmpl = self.admin.get("/api/import/template/orders").text
        files = {"file": ("test_orders.csv", tmpl.encode("utf-8"), "text/csv")}
        res = self.admin.post("/api/import/orders", files=files)
        assert res.status_code == 200
        assert res.json()["success"] is True

    def test_import_products_csv(self):
        tmpl = self.admin.get("/api/import/template/products").text
        files = {"file": ("test_products.csv", tmpl.encode("utf-8"), "text/csv")}
        res = self.admin.post("/api/import/products", files=files)
        assert res.status_code == 200
        assert res.json()["success"] is True

    def test_reject_junk_orders_and_products_csv(self):
        junk_csv = "cot_a,cot_b\nlinh tinh,123\n".encode("utf-8")
        res_ord = self.admin.post("/api/import/orders", files={"file": ("junk.csv", junk_csv, "text/csv")})
        assert res_ord.status_code == 400

        bad_row_csv = "Tên sản phẩm,Đơn giá,Số lượng\nÁo thun,khong_phai_so,0\n".encode("utf-8")
        res_bad = self.admin.post("/api/import/orders", files={"file": ("bad_row.csv", bad_row_csv, "text/csv")})
        assert res_bad.status_code == 400

        res_prod = self.admin.post("/api/import/products", files={"file": ("junk_prod.csv", junk_csv, "text/csv")})
        assert res_prod.status_code == 400

    def test_export_xlsx_valid_workbook(self):
        import io
        import openpyxl
        res = self.admin.post("/api/import/export-xlsx", json={
            "filename": "ma_tran_pivot",
            "sheetName": "Pivot Matrix",
            "rows": [
                ["Kênh Bán Hàng", "Thời trang nam nữ", "TỔNG HÀNG"],
                ["Shopee", 1960000, 2260000],
            ]
        })
        assert res.status_code == 200
        wb = openpyxl.load_workbook(io.BytesIO(res.content))
        ws = wb.active
        assert ws is not None
        assert ws["A1"].value == "Kênh Bán Hàng"
        assert ws["B2"].value == 1960000
