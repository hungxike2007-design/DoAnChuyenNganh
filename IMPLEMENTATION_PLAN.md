# IMPLEMENTATION PLAN — NÂNG CẤP HỆ THỐNG PHÂN TÍCH & TỐI ƯU DOANH THU (6 GIAI ĐOẠN)

> **Nhánh phát triển:** `feat/advanced-analytics-v2` (tạo từ `master`, chưa commit/push)  
> **Trạng thái:** ✅ **HOÀN THÀNH 6/6 GIAI ĐOẠN — 77/77 PYTEST PASS**

---

## Checklist 6 Giai Đoạn

### Giai đoạn 1 – Hoàn thiện dữ liệu bán hàng
- [x] Đồng bộ công thức `Lợi nhuận gộp = Doanh thu thuần - Giá vốn` trên Dashboard (`analytics_service.py`), Pivot (`pivot_service.py`) và P&L (`financial_service.py`).
- [x] Kiểm tra giá bán (`> 0`), số lượng (`> 0`), giảm giá (`0 <= discount <= total`) và chặn bán vượt tồn kho khi tạo đơn (`revenue_router.py`).
- [x] Quản lý kênh bán hàng động (`sales_channels`: Cửa hàng trực tiếp, Online - Shopee/TikTok/Website, Đại lý) tương thích SQL Server & SQLite.
- [x] Chuẩn hóa kiểm tra dữ liệu nhập CSV/Excel & cách ly Multi-Tenant (`import_service.py`).
- [x] Nâng cấp `data/seed.py` sinh dữ liệu 24 tháng (nhiều nhân viên, khách mua lại, cặp sản phẩm Apriori, biến động giá, chi phí Ads 24 tháng, đơn hủy/hoàn).
- [x] Migration `migrations/004_sales_channels_and_alerts.sql` tương thích SQL Server & SQLite.

### Giai đoạn 2 – Phân tích doanh thu
- [x] So sánh doanh thu theo tháng, quý, năm, kỳ trước (MoM/QoQ) và cùng kỳ năm trước (YoY) kèm chênh lệch & `%` tăng trưởng.
- [x] Đồng bộ bộ lọc: thời gian, sản phẩm, nhóm hàng, khu vực, kênh bán, nhân viên.
- [x] Phân tích Pareto 80/20 (sản phẩm & khách hàng) với biểu đồ Chart.js (cột doanh thu, đường lũy kế, ngưỡng 80%) và bảng nhóm 80% chủ lực.

### Giai đoạn 3 – Phân tích khách hàng
- [x] Thuật toán RFM tự động chấm điểm 1–5 bằng phân vị (quintile) và phân khúc tự động.
- [x] Tính Repeat Customer Rate (%) và Historical CLV (doanh thu & lợi nhuận gộp tích lũy).
- [x] Thuật toán Apriori (Support, Confidence, Lift) + gợi ý bán kèm & gợi ý sản phẩm theo từng khách hàng.

### Giai đoạn 4 – Dự báo doanh thu
- [x] Mô hình Linear Regression + Moving Average 7 ngày (MA7) cho 7, 14 và 30 ngày.
- [x] Chia train/test theo thứ tự thời gian, so sánh MAPE & MAE, tự động chọn mô hình sai số thấp hơn.
- [x] Khoảng dự báo 95% dựa trên sai số ngoài mẫu, kiểm tra độ bao phủ thực tế (Empirical Coverage %) và cảnh báo khi thiếu dữ liệu.
- [x] Biểu đồ Chart.js 3 lớp (Thực tế, Dự báo, Khoảng 95%).

### Giai đoạn 5 – Tối ưu chiến lược bán hàng
- [x] Ước lượng Price Elasticity (Log-Log OLS) + khuyến nghị tăng/giảm giá/combo và cảnh báo khi thiếu biến động giá.
- [x] What-if Simulation (+5%, -10%, tùy chỉnh) so sánh sản lượng, doanh thu, lợi nhuận trước/sau.
- [x] Đánh giá hiệu quả Ads từng kênh (ROAS/ROI) & phân bổ ngân sách + chỉ tiêu doanh thu khớp chính xác 100%.
- [x] Tích hợp Nova AI (`/api/analytics/ai-advice`) diễn giải kết quả tính toán và đề xuất hành động.

### Giai đoạn 6 – Cảnh báo, báo cáo và kiểm thử
- [x] Cấu hình ngưỡng doanh thu theo kỳ & cảnh báo tự động khi doanh thu dưới ngưỡng hoặc tồn kho thấp.
- [x] Xuất báo cáo Excel (`.xlsx` 4 sheet) và PDF tiếng Việt đầy đủ (Unicode font) theo bộ lọc.
- [x] Áp dụng phân quyền RBAC (`admin`, `manager`, `sales`, `user`) tại Backend.
- [x] Unit test & Integration test (`tests/test_advanced_analytics.py`): **77/77 PASS** (68 cũ + 9 mới).
- [x] Tài liệu giải thích thuật toán bằng tiếng Việt (`docs/THUAT_TOAN_PHAN_TICH.md`).
