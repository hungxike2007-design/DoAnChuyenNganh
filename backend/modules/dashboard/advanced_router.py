"""
==============================================================================
ROUTER PHÂN TÍCH NÂNG CAO & TỐI ƯU CHIẾN LƯỢC (ADVANCED ANALYTICS ROUTER)
==============================================================================
Prefix: /api/analytics
Áp dụng phân quyền RBAC (admin, manager, sales, user) tại Backend:
- admin / manager: xem toàn hệ thống hoặc lọc theo từng nhân viên
- sales / user: tự động cách ly dữ liệu theo chính tài khoản đang đăng nhập
==============================================================================
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field

from backend.config.ai_config import generate_ai_response, is_ai_ready
from backend.modules.auth.auth_router import get_current_user, require_roles
from backend.modules.dashboard.advanced_service import AdvancedAnalyticsService

router = APIRouter(prefix="/api/analytics", tags=["Advanced Analytics & Strategy"])


def _scope_filters(
    user: dict,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    channel: Optional[str] = None,
    region: Optional[str] = None,
    product_id: Optional[int] = None,
    category_id: Optional[int] = None,
    employee_id: Optional[int] = None,
) -> Dict[str, Any]:
    role = (user.get("role") or "user").lower()
    uid = int(user.get("sub", 0))
    filters: Dict[str, Any] = {
        "from_date": from_date,
        "to_date": to_date,
        "channel": channel,
        "region": region,
        "product_id": product_id,
        "category_id": category_id,
    }
    if role in ("admin", "manager"):
        if employee_id:
            filters["employee_id"] = int(employee_id)
    else:
        filters["user_id"] = uid
    return filters


class CreateChannelRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=50)
    name: str = Field(..., min_length=2, max_length=120)
    channel_type: str = Field("online", description="store | online | agency")
    commission_rate: float = Field(0.0, ge=0.0, le=100.0)


class WhatIfRequest(BaseModel):
    price_change_pct: float = Field(..., ge=-50.0, le=100.0)
    product_id: Optional[int] = None
    channel: Optional[str] = None
    region: Optional[str] = None
    category_id: Optional[int] = None
    from_date: Optional[str] = None
    to_date: Optional[str] = None


class BudgetAllocationRequest(BaseModel):
    total_budget: float = Field(..., ge=0.0)
    target_revenue: float = Field(0.0, ge=0.0)
    months: int = Field(6, ge=1, le=24)


class AlertConfigRequest(BaseModel):
    period_type: str = Field("month", description="month | quarter | year")
    min_revenue_threshold: float = Field(0.0, ge=0.0)
    low_stock_threshold: int = Field(10, ge=0, le=10000)


class AiAdviceRequest(BaseModel):
    topic: str = Field("overview", description="overview | pareto | rfm | forecast | pricing | budget")
    context_data: Dict[str, Any] = Field(default_factory=dict)


# ==============================================================================
# GĐ 1: KÊNH BÁN HÀNG ĐỘNG & BỘ LỌC ĐỒNG BỘ
# ==============================================================================
@router.get("/channels")
def list_sales_channels(include_inactive: bool = False, user: dict = Depends(get_current_user)):
    return {"success": True, "data": AdvancedAnalyticsService.list_channels(include_inactive=include_inactive)}


@router.post("/channels")
def create_sales_channel(req: CreateChannelRequest, admin: dict = Depends(require_roles("admin", "manager"))):
    try:
        ch = AdvancedAnalyticsService.create_channel(req.code, req.name, req.channel_type, req.commission_rate)
        return {"success": True, "message": f"Đã thêm kênh bán hàng '{ch['name']}'!", "data": ch}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/filters")
def get_filter_options(user: dict = Depends(get_current_user)):
    uid = int(user.get("sub", 0))
    role = (user.get("role") or "user").lower()
    return {"success": True, "data": AdvancedAnalyticsService.get_filter_options(user_id=uid, role=role)}


# ==============================================================================
# GĐ 2: SO SÁNH DOANH THU (THÁNG/QUÝ/NĂM - MoM/QoQ/YoY) & PARETO 80/20
# ==============================================================================
@router.get("/period-comparison")
def period_comparison(
    period: str = Query("month", pattern="^(month|quarter|year)$"),
    year: Optional[int] = None,
    month: Optional[int] = Query(None, ge=1, le=12),
    quarter: Optional[int] = Query(None, ge=1, le=4),
    channel: Optional[str] = None,
    region: Optional[str] = None,
    product_id: Optional[int] = None,
    category_id: Optional[int] = None,
    employee_id: Optional[int] = None,
    user: dict = Depends(get_current_user),
):
    filters = _scope_filters(user, channel=channel, region=region, product_id=product_id, category_id=category_id, employee_id=employee_id)
    data = AdvancedAnalyticsService.compare_revenue_periods(period=period, year=year, month=month, quarter=quarter, filters=filters)
    return {"success": True, "data": data}


@router.get("/pareto")
def pareto_80_20(
    entity: str = Query("product", pattern="^(product|customer)$"),
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    channel: Optional[str] = None,
    region: Optional[str] = None,
    product_id: Optional[int] = None,
    category_id: Optional[int] = None,
    employee_id: Optional[int] = None,
    user: dict = Depends(get_current_user),
):
    filters = _scope_filters(user, from_date, to_date, channel, region, product_id, category_id, employee_id)
    data = AdvancedAnalyticsService.pareto_analysis(entity=entity, filters=filters)
    return {"success": True, "data": data}


# ==============================================================================
# GĐ 3: RFM 1-5, REPEAT RATE, HISTORICAL CLV, APRIORI & GỢI Ý BÁN KÈM
# ==============================================================================
@router.get("/customers-rfm-clv")
def customers_rfm_clv(
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    channel: Optional[str] = None,
    region: Optional[str] = None,
    employee_id: Optional[int] = None,
    user: dict = Depends(get_current_user),
):
    filters = _scope_filters(user, from_date, to_date, channel, region, employee_id=employee_id)
    return {"success": True, "data": AdvancedAnalyticsService.rfm_and_clv_analysis(filters=filters)}


@router.get("/market-basket")
def market_basket(
    min_support: float = Query(0.02, ge=0.001, le=1.0),
    min_confidence: float = Query(0.15, ge=0.01, le=1.0),
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    channel: Optional[str] = None,
    region: Optional[str] = None,
    employee_id: Optional[int] = None,
    user: dict = Depends(get_current_user),
):
    filters = _scope_filters(user, from_date, to_date, channel, region, employee_id=employee_id)
    return {"success": True, "data": AdvancedAnalyticsService.market_basket_apriori(min_support, min_confidence, filters=filters)}


@router.get("/recommendations/{customer_id}")
def customer_recommendations(customer_id: int, user: dict = Depends(get_current_user)):
    filters = _scope_filters(user)
    try:
        return {"success": True, "data": AdvancedAnalyticsService.recommend_for_customer(customer_id, filters=filters)}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ==============================================================================
# GĐ 4: DỰ BÁO DOANH THU (LINEAR REGRESSION + MA7, MAPE/MAE, CI 95%)
# ==============================================================================
@router.get("/forecast")
def revenue_forecast(
    history_days: int = Query(180, ge=21, le=730),
    horizon: int = Query(14),
    channel: Optional[str] = None,
    region: Optional[str] = None,
    employee_id: Optional[int] = None,
    user: dict = Depends(get_current_user),
):
    if horizon not in (7, 14, 30):
        raise HTTPException(status_code=400, detail="Chân trời dự báo chỉ hỗ trợ 7, 14 hoặc 30 ngày.")
    filters = _scope_filters(user, channel=channel, region=region, employee_id=employee_id)
    return {"success": True, "data": AdvancedAnalyticsService.forecast_revenue(history_days, horizon, filters=filters)}


# ==============================================================================
# GĐ 5: PRICE ELASTICITY, WHAT-IF SIMULATION, PHÂN BỔ NGÂN SÁCH ADS & NOVA AI
# ==============================================================================
@router.get("/price-elasticity")
def price_elasticity(
    product_id: Optional[int] = None,
    channel: Optional[str] = None,
    category_id: Optional[int] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    user: dict = Depends(get_current_user),
):
    filters = _scope_filters(user, from_date, to_date, channel, product_id=product_id, category_id=category_id)
    return {"success": True, "data": AdvancedAnalyticsService.estimate_price_elasticity(product_id=product_id, filters=filters)}


@router.post("/what-if")
def what_if_simulation(req: WhatIfRequest, user: dict = Depends(get_current_user)):
    filters = _scope_filters(user, req.from_date, req.to_date, req.channel, req.region, req.product_id, req.category_id)
    try:
        return {"success": True, "data": AdvancedAnalyticsService.what_if_simulation(req.price_change_pct, req.product_id, filters=filters)}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/budget-allocation")
def budget_allocation(req: BudgetAllocationRequest, user: dict = Depends(get_current_user)):
    filters = _scope_filters(user)
    try:
        return {
            "success": True,
            "data": AdvancedAnalyticsService.channel_ads_and_budget_allocation(
                total_budget=req.total_budget,
                target_revenue=req.target_revenue,
                months=req.months,
                filters=filters,
            ),
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/ai-advice")
def nova_ai_explain(req: AiAdviceRequest, user: dict = Depends(get_current_user)):
    """Nova AI chỉ diễn giải kết quả đã được Python/SQL tính toán và đề xuất chiến lược hành động."""
    prompt = f"""
Bạn là Nova AI — Cố vấn chiến lược doanh thu cấp cao.
Dựa CHỈ trên số liệu tính toán thực tế từ hệ thống dưới đây (chủ đề: {req.topic}), hãy:
1. Tóm tắt 3 phát hiện quan trọng nhất bằng số liệu cụ thể (không tự bịa số mới).
2. Chỉ ra rủi ro hoặc điểm nghẽn chính cần lưu ý.
3. Đề xuất 3 hành động ưu tiên thực tế cho tuần tới.

Dữ liệu đầu vào từ Python/SQL:
{req.context_data}
"""
    fallback = (
        "### Phân Tích Nhanh Từ Nova AI\n"
        "- **Nhận định chính:** Dữ liệu đã được tổng hợp tự động từ SQL/Python. Hãy ưu tiên tập trung nguồn lực vào nhóm 20% sản phẩm chủ lực tạo 80% doanh thu (Pareto) và tối ưu tỷ lệ chuyển đổi trên kênh có ROAS cao nhất.\n"
        "- **Hành động đề xuất:** (1) Đóng gói combo theo các cặp Apriori có Lift > 1.2; (2) Theo dõi sát khoảng dự báo 95% và ngưỡng cảnh báo doanh thu; (3) Kiểm tra nhập bổ sung các mặt hàng sắp hết tồn kho."
    )
    try:
        reply = generate_ai_response(prompt)
        is_live = bool(is_ai_ready)
    except Exception:
        reply = fallback
        is_live = False
    return {"success": True, "data": {"advice": reply, "is_live_ai": is_live, "provider": "Nova AI"}}


# ==============================================================================
# GĐ 6: CẢNH BÁO NGƯỠNG DOANH THU / TỒN KHO & XUẤT EXCEL / PDF TIẾNG VIỆT
# ==============================================================================
@router.get("/alerts")
def get_alerts(period_type: str = Query("month", pattern="^(month|quarter|year)$"), user: dict = Depends(get_current_user)):
    uid = int(user.get("sub", 0))
    role = (user.get("role") or "user").lower()
    return {"success": True, "data": AdvancedAnalyticsService.check_alerts(uid, role, period_type)}


@router.post("/alerts/config")
def save_alert_config(req: AlertConfigRequest, user: dict = Depends(get_current_user)):
    uid = int(user.get("sub", 0))
    try:
        cfg = AdvancedAnalyticsService.save_alert_config(uid, req.period_type, req.min_revenue_threshold, req.low_stock_threshold)
        return {"success": True, "message": "Đã lưu cấu hình ngưỡng cảnh báo!", "data": cfg}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/export/excel")
def export_excel(
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    channel: Optional[str] = None,
    region: Optional[str] = None,
    product_id: Optional[int] = None,
    category_id: Optional[int] = None,
    employee_id: Optional[int] = None,
    user: dict = Depends(get_current_user),
):
    filters = _scope_filters(user, from_date, to_date, channel, region, product_id, category_id, employee_id)
    content = AdvancedAnalyticsService.export_excel_report(filters=filters)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=bao_cao_phan_tich_doanh_thu.xlsx"},
    )


@router.get("/export/pdf")
def export_pdf(
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    channel: Optional[str] = None,
    region: Optional[str] = None,
    product_id: Optional[int] = None,
    category_id: Optional[int] = None,
    employee_id: Optional[int] = None,
    user: dict = Depends(get_current_user),
):
    filters = _scope_filters(user, from_date, to_date, channel, region, product_id, category_id, employee_id)
    content = AdvancedAnalyticsService.export_pdf_report(filters=filters)
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=bao_cao_phan_tich_doanh_thu.pdf"},
    )
