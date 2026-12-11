from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from backend.modules.auth.auth_router import get_current_user, require_roles
from backend.modules.dashboard import advanced_service as svc
from backend.config.db import get_db_connection

router = APIRouter(prefix="/api/analytics", tags=["Advanced analytics"])

def _scope(user):
    return None if (user.get("role") or "").lower() in ("admin","manager") else int(user["sub"])

@router.get("/period-comparison")
def period_comparison(period: str="month", year: int=Query(...,ge=2000,le=2100), month: int|None=Query(None,ge=1,le=12), user=Depends(get_current_user)):
    try: return {"success":True,"data":svc.compare_period(year,period,month,_scope(user))}
    except ValueError as e: raise HTTPException(400,str(e))

@router.get("/pareto")
def pareto(entity: str=Query("product",pattern="^(product|customer)$"), user=Depends(get_current_user)):
    return {"success":True,"data":svc.pareto(entity,_scope(user))}

@router.get("/customers")
def customer_analytics(user=Depends(get_current_user)):
    return {"success":True,"data":svc.customer_metrics(_scope(user))}

@router.get("/basket")
def basket(support: float=Query(.02,ge=0,le=1),confidence: float=Query(.1,ge=0,le=1), user=Depends(get_current_user)):
    return {"success":True,"data":svc.basket_analysis(support,confidence,_scope(user))}

@router.get("/recommendations/{customer_id}")
def recommendations(customer_id: int, limit: int=Query(5,ge=1,le=20), user=Depends(get_current_user)):
    return {"success":True,"data":svc.customer_recommendations(customer_id,limit,_scope(user))}

@router.get("/breakdown")
def breakdown(dimension: str=Query("channel",pattern="^(channel|category|city|employee|product)$"),user=Depends(get_current_user)):
    return {"success":True,"data":svc.breakdown(dimension,_scope(user))}

@router.get("/forecast-evaluation")
def forecast_evaluation(history_days: int=Query(180,ge=30,le=720), horizon: int=Query(14,ge=7,le=90), user=Depends(get_current_user)):
    return {"success":True,"data":svc.forecast_evaluation(history_days,horizon,_scope(user))}

class WhatIfRequest(BaseModel):
    price_change_pct: float=Field(...,ge=-90,le=200)

@router.post("/what-if")
def what_if(req: WhatIfRequest,user=Depends(get_current_user)):
    return {"success":True,"data":svc.what_if(req.price_change_pct,_scope(user))}

@router.get("/revenue-alert")
def revenue_alert(threshold: float=Query(...,ge=0),period: str=Query("month",pattern="^(month|year)$"),user=Depends(get_current_user)):
    return {"success":True,"data":svc.revenue_threshold(threshold,period,_scope(user))}

@router.get("/marketing-budget")
def marketing_budget(budget: float=Query(...,ge=0),months: int=Query(6,ge=1,le=24),user=Depends(get_current_user)):
    return {"success":True,"data":svc.allocate_marketing_budget(budget,_scope(user),months)}

@router.get("/report.pdf")
def report_pdf(user=Depends(require_roles("admin","manager"))):
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.pdfgen import canvas
        import io, os
        font_path=next((p for p in (os.getenv("REPORT_FONT"),r"C:\Windows\Fonts\arial.ttf",r"C:\Windows\Fonts\segoeui.ttf","/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf") if p and os.path.isfile(p)),None)
        font="Helvetica"
        if font_path:
            try: pdfmetrics.registerFont(TTFont("ReportFont",font_path));font="ReportFont"
            except Exception: pass
        kpis=svc.compare_period(__import__('datetime').date.today().year,"month",__import__('datetime').date.today().month)["current"]
        pareto=svc.pareto("product"); customers=svc.customer_metrics(); forecast=svc.forecast_evaluation()
        buf=io.BytesIO(); c=canvas.Canvas(buf,pagesize=A4); _,h=A4
        c.setFont(font,17);c.drawString(42,h-48,"Báo cáo phân tích bán hàng")
        c.setFont(font,10);y=h-82
        best=forecast["best_model"]
        mape=f"{forecast['models'][best]['mape_pct']}% ({best})" if best else "chưa đủ ngày có doanh thu thực tế để tính"
        lines=[f"Ngày lập: {__import__('datetime').date.today()}",f"Doanh thu tháng: {kpis['revenue']:,.0f} VND",f"Lợi nhuận gộp: {kpis['gross_profit']:,.0f} VND",f"Số đơn: {kpis['orders']}",f"AOV: {kpis['aov']:,.0f} VND",f"Sản phẩm đóng góp 80% doanh thu: {pareto['contributors_to_80pct']} ({pareto['contributors_share_pct']}% danh mục)",f"Tỷ lệ khách quay lại: {customers['repeat_rate_pct']}%",f"CLV lịch sử bình quân: {customers['historical_clv_avg']:,.0f} VND",f"MAPE backtest tốt nhất: {mape}"]
        for line in lines:c.drawString(42,y,line);y-=23
        c.setFont(font,9);c.drawString(42,40,"CLV là trung bình doanh thu lịch sử/khách hàng; dự báo là đánh giá backtest.")
        c.save();return Response(buf.getvalue(),media_type="application/pdf",headers={"Content-Disposition":"attachment; filename=sales_analytics_report.pdf"})
    except ImportError: raise HTTPException(503,"Thiếu thư viện reportlab; cài dependencies trong requirements.txt.")

