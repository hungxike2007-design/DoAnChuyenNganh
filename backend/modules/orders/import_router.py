"""
==============================================================================
ROUTER NHẬP DỮ LIỆU TỪ FILE EXCEL / CSV (IMPORT ROUTER - FASTAPI)
==============================================================================
Các Endpoint:
- POST /api/import/orders: Nhập file danh sách đơn hàng đa kênh (.csv, .xlsx, .xls)
- POST /api/import/products: Nhập file danh sách sản phẩm & tồn kho (.csv, .xlsx, .xls)
- GET  /api/import/template/orders: Tải file mẫu CSV đơn hàng chuẩn tiếng Việt
- GET  /api/import/template/products: Tải file mẫu CSV sản phẩm chuẩn tiếng Việt
==============================================================================
"""

import io
import re
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, Response, Request
from pydantic import BaseModel
from typing import Any, List, Optional
from backend.modules.auth.auth_router import get_current_user, require_roles
from backend.modules.orders.import_service import ImportService

router = APIRouter(prefix="/api/import", tags=["Data Import (Excel & CSV)"])


class ExportExcelRequest(BaseModel):
    filename: str = "export"
    sheetName: str = "Data"
    rows: List[List[Any]]


@router.post("/orders")
async def import_orders(
    request: Request,
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user)
):
    """
    Nạp danh sách đơn hàng từ file CSV hoặc Excel:
    - Gán chặt chẽ dữ liệu với tài khoản cửa hàng đang đăng nhập (user_id).
    - Tự động nhận diện các cột: Mã đơn, Kênh, Khách hàng, Sản phẩm, Đơn giá, v.v.
    """
    try:
        user_id = int(user.get("sub", 0)) if user.get("sub") else None
        contents = await file.read()
        if len(contents) == 0:
            raise HTTPException(status_code=400, detail="File tải lên hoàn toàn rỗng!")

        file_name = file.filename or ""
        result = ImportService.import_orders_from_file(contents, file_name, user_id=user_id)
        if result.get("success"):
            from backend.modules.audit.audit_service import AuditService
            AuditService.record_audit("IMPORT_EXCEL", "orders", file_name, user_id, str(user.get("email") or ""), str(user.get("role") or ""),
                new_value={"filename": file_name, "imported_orders_count": result.get("imported_orders_count", 0),
                           "updated_orders_count": result.get("updated_orders_count", 0), "imported_items_count": result.get("imported_items_count", 0)},
                ip_address=request.client.host if request and request.client else "",
                user_agent=request.headers.get("user-agent", "") if request else "")
        return result
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi xử lý file đơn hàng: {str(e)}")


@router.post("/products")
async def import_products(
    request: Request,
    file: UploadFile = File(...),
    user: dict = Depends(require_roles("admin", "manager"))
):
    """
    Nạp danh mục sản phẩm và số lượng tồn kho từ file CSV hoặc Excel:
    - Chỉ dành cho Quản Lý (Manager) hoặc Quản Trị Viên (Admin).
    - Tự động cập nhật sản phẩm nếu trùng SKU, thêm mới nếu chưa có.
    """
    try:
        user_id = int(user.get("sub", 0)) if user.get("sub") else None
        contents = await file.read()
        if len(contents) == 0:
            raise HTTPException(status_code=400, detail="File tải lên hoàn toàn rỗng!")

        file_name = file.filename or ""
        result = ImportService.import_products_from_file(contents, file_name, user_id=user_id)
        if result.get("success"):
            from backend.modules.audit.audit_service import AuditService
            AuditService.record_audit("IMPORT_EXCEL", "products", file_name, user_id, str(user.get("email") or ""), str(user.get("role") or ""),
                new_value={"filename": file_name, "created_count": result.get("created_count", 0),
                           "updated_count": result.get("updated_count", 0)},
                ip_address=request.client.host if request and request.client else "",
                user_agent=request.headers.get("user-agent", "") if request else "")
        return result
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi xử lý file sản phẩm: {str(e)}")


@router.get("/template/orders")
def download_order_template():
    """Tải file mẫu CSV danh sách đơn hàng đa kênh với mã hóa UTF-8 BOM chuẩn hiển thị tốt trên Excel tiếng Việt."""
    csv_bytes = ImportService.get_order_template_csv()
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": "attachment; filename=mau_import_don_hang.csv"
        }
    )


@router.get("/template/products")
def download_product_template():
    """Tải file mẫu CSV danh mục sản phẩm với mã hóa UTF-8 BOM chuẩn hiển thị tốt trên Excel tiếng Việt."""
    csv_bytes = ImportService.get_product_template_csv()
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": "attachment; filename=mau_import_san_pham.csv"
        }
    )


@router.post("/export-xlsx")
def export_xlsx(req: ExportExcelRequest, user: dict = Depends(get_current_user)):
    """Xuất dữ liệu bảng sang file Excel (.xlsx) chuẩn, không lỗi tách cột trên WPS/Excel mọi locale."""
    if not req.rows:
        raise HTTPException(status_code=400, detail="Không có dữ liệu để xuất file Excel.")
    if len(req.rows) > 5000:
        raise HTTPException(status_code=400, detail="Số dòng xuất tối đa 5000 dòng mỗi lần.")

    import openpyxl
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    sheet_title = re.sub(r"[\\/*?:\[\]]", "_", req.sheetName or "Data").strip()[:31] or "Data"
    ws.title = sheet_title

    for r_idx, row in enumerate(req.rows, start=1):
        clean_row = []
        for cell in row:
            if isinstance(cell, str) and cell.startswith(("=", "+", "@")):
                clean_row.append("'" + cell)
            else:
                clean_row.append(cell)
        ws.append(clean_row)
        if r_idx == 1:
            for c_idx in range(1, len(clean_row) + 1):
                c = ws.cell(row=1, column=c_idx)
                c.font = Font(bold=True, color="0F172A")
                c.fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")

    for col_idx, col in enumerate(ws.columns, start=1):
        max_len = max((len(str(cell.value or "")) for cell in col), default=8)
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 4, 12), 45)

    buf = io.BytesIO()
    wb.save(buf)
    safe_base = re.sub(r"[^a-zA-Z0-9_-]", "_", req.filename.removesuffix(".xlsx")) or "export"
    return Response(
        content=buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{safe_base}.xlsx"'},
    )
