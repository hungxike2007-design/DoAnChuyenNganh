"""
Unit & Integration Tests cho toàn bộ 6 giai đoạn Phân Tích Nâng Cao & Tối Ưu Chiến Lược.
"""

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.modules.dashboard.advanced_service import AdvancedAnalyticsService


@pytest.fixture
def client():
    return TestClient(app)


def _login_client(client, email, password="123456"):
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    return res.json()


def test_stage1_stock_and_price_validation_on_create_order(client):
    """GĐ 1: Chặn bán vượt tồn kho, số lượng <= 0 và giá bán <= 0."""
    _login_client(client, "admin@dacn.vn")
    prods = client.get("/api/products/").json()["data"]
    assert len(prods) > 0
    prod = prods[0]
    pid = prod["id"]
    stock = int(prod.get("stock_quantity") or 0)

    # Số lượng <= 0 bị chặn 400
    r_zero = client.post("/api/revenue/orders", json={"channel": "Shopee", "items": [{"productId": pid, "quantity": 0}]})
    assert r_zero.status_code == 400

    # Giá bán <= 0 bị chặn 400
    r_neg_price = client.post("/api/revenue/orders", json={"channel": "Shopee", "items": [{"productId": pid, "quantity": 1, "unitPrice": -5000}]})
    assert r_neg_price.status_code == 400

    # Vượt tồn kho bị chặn 400
    r_over = client.post("/api/revenue/orders", json={"channel": "Shopee", "items": [{"productId": pid, "quantity": stock + 9999}]})
    assert r_over.status_code == 400


def test_stage1_dynamic_channels_and_rbac(client):
    """GĐ 1: Danh sách kênh bán động có đủ store/online/agency; user thường không được tạo kênh mới."""
    _login_client(client, "user@dacn.vn")
    res_list = client.get("/api/analytics/channels")
    assert res_list.status_code == 200
    types = {c["channel_type"] for c in res_list.json()["data"]}
    assert {"store", "online", "agency"}.issubset(types)

    res_forbid = client.post("/api/analytics/channels", json={"code": "test_ch", "name": "Kênh Test", "channel_type": "online", "commission_rate": 4})
    assert res_forbid.status_code == 403


def test_stage2_period_comparison_and_pareto_80_20(client):
    """GĐ 2: So sánh doanh thu theo kỳ (MoM/YoY) và Pareto 80/20 có lũy kế <= 100%."""
    _login_client(client, "admin@dacn.vn")
    res_cmp = client.get("/api/analytics/period-comparison?period=month")
    assert res_cmp.status_code == 200
    data = res_cmp.json()["data"]
    assert "current" in data and "previous" in data and "yoy" in data
    assert abs(data["current"]["gross_profit"] - (data["current"]["net_revenue"] - data["current"]["total_cogs"])) < 0.05

    res_par = client.get("/api/analytics/pareto?entity=product")
    assert res_par.status_code == 200
    pdata = res_par.json()["data"]
    assert pdata["threshold_pct"] == 80.0
    if pdata["items"]:
        assert pdata["items"][-1]["cumulative_pct"] <= 100.05


def test_stage3_rfm_1_to_5_clv_and_apriori(client):
    """GĐ 3: RFM chấm điểm 1-5, Repeat Rate, Historical CLV, Apriori Support/Confidence/Lift."""
    _login_client(client, "admin@dacn.vn")
    res_rfm = client.get("/api/analytics/customers-rfm-clv")
    assert res_rfm.status_code == 200
    rdata = res_rfm.json()["data"]
    assert 0.0 <= rdata["summary"]["repeat_customer_rate_pct"] <= 100.0
    for c in rdata["customers"]:
        assert 1 <= c["r_score"] <= 5
        assert 1 <= c["f_score"] <= 5
        assert 1 <= c["m_score"] <= 5

    res_apr = client.get("/api/analytics/market-basket?min_support=0.01&min_confidence=0.1")
    assert res_apr.status_code == 200
    adata = res_apr.json()["data"]
    assert "rules" in adata
    for rule in adata["rules"]:
        assert 0 < rule["support"] <= 1.0
        assert 0 < rule["confidence"] <= 1.0
        assert rule["lift"] >= 0.0


def test_stage4_forecast_lr_ma7_and_ci_95(client):
    """GĐ 4: Dự báo 7/14/30 ngày, so sánh MAPE/MAE, khoảng tin cậy 95%, chặn horizon không hợp lệ."""
    _login_client(client, "admin@dacn.vn")
    assert client.get("/api/analytics/forecast?horizon=10").status_code == 400

    for h in (7, 14, 30):
        res = client.get(f"/api/analytics/forecast?history_days=180&horizon={h}")
        assert res.status_code == 200
        d = res.json()["data"]
        if d["has_sufficient_data"]:
            assert len(d["forecast_series"]) == h
            assert d["recommended_model"] in ("linear_regression", "moving_average_7")
            for row in d["forecast_series"]:
                assert row["lower_95"] <= row["predicted"] <= row["upper_95"]


def test_stage5_elasticity_what_if_and_exact_budget_allocation(client):
    """GĐ 5: Price Elasticity, What-if (+5%, -10%, tùy chỉnh) và tổng phân bổ ngân sách khớp 100%."""
    _login_client(client, "admin@dacn.vn")
    res_el = client.get("/api/analytics/price-elasticity")
    assert res_el.status_code == 200

    res_wi = client.post("/api/analytics/what-if", json={"price_change_pct": 5})
    assert res_wi.status_code == 200
    wi = res_wi.json()["data"]
    if wi.get("has_sufficient_data"):
        assert len(wi["preset_scenarios"]) == 2

    total_budget = 25000000.0
    target_rev = 180000000.0
    res_bg = client.post("/api/analytics/budget-allocation", json={"total_budget": total_budget, "target_revenue": target_rev, "months": 12})
    assert res_bg.status_code == 200
    bg = res_bg.json()["data"]
    if bg.get("has_sufficient_data"):
        assert abs(bg["allocated_budget_total"] - total_budget) < 0.05
        assert abs(bg["allocated_target_total"] - target_rev) < 0.05


def test_stage6_alerts_and_vietnamese_excel_pdf_export(client):
    """GĐ 6: Lưu & kiểm tra cảnh báo ngưỡng doanh thu/tồn kho, xuất Excel (.xlsx) & PDF tiếng Việt."""
    _login_client(client, "admin@dacn.vn")
    save_res = client.post("/api/analytics/alerts/config", json={
        "period_type": "month",
        "min_revenue_threshold": 999999999,
        "low_stock_threshold": 15,
    })
    assert save_res.status_code == 200

    chk = client.get("/api/analytics/alerts?period_type=month")
    assert chk.status_code == 200
    assert chk.json()["data"]["revenue_below_threshold"] is True

    # Xuất Excel hợp lệ (magic bytes PK)
    xlsx = client.get("/api/analytics/export/excel")
    assert xlsx.status_code == 200
    assert xlsx.content[:2] == b"PK"

    # Xuất PDF hợp lệ (magic bytes %PDF)
    pdf = client.get("/api/analytics/export/pdf")
    assert pdf.status_code == 200
    assert pdf.content[:4] == b"%PDF"


def test_stage6_advanced_analytics_page_loads(client):
    """GĐ 6: Trang giao diện Phân Tích Nâng Cao trả về HTTP 200."""
    res = client.get("/frontend/analytics/advanced-analytics.html")
    assert res.status_code == 200
    assert "Phân Tích Nâng Cao" in res.text


def test_unit_quintile_and_linear_regression():
    """Unit test độc lập cho thuật toán chấm điểm RFM 1-5 và hồi quy tuyến tính."""
    scores = AdvancedAnalyticsService._score_quintile([10, 20, 30, 40, 50], reverse=False)
    assert scores[0] == 1 and scores[-1] == 5
    intercept, slope = AdvancedAnalyticsService._fit_linear_regression([100.0, 110.0, 120.0, 130.0])
    assert abs(intercept - 100.0) < 1e-6 and abs(slope - 10.0) < 1e-6
