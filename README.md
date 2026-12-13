# HỆ THỐNG PHÂN TÍCH DOANH THU, DỰ BÁO & TỐI ƯU CHIẾN LƯỢC BÁN HÀNG — NOVA AI

> **Đề tài Đồ Án Chuyên Ngành / Tốt Nghiệp Ngành Công Nghệ Thông Tin**  
> **Backend:** Python (FastAPI Framework) — Kiến trúc Feature-Based Modular Architecture  
> **Frontend:** JavaScript (ES6+), HTML5, CSS3 Clean Light Theme + Chart.js (Responsive Desktop, Tablet & Mobile)  
> **Cơ sở dữ liệu:** Microsoft SQL Server (SSMS) & SQLite (Dual-Database & Multi-Tenant Isolation)  
> **Thuật toán định lượng & AI:** Tính toán thực bằng Python/SQL (`Pareto 80/20`, `RFM 1–5`, `CLV`, `Apriori`, `Linear Regression + MA7 + CI 95%`, `Price Elasticity`, `What-if`) kết hợp **Nova AI** (nền tảng Google Gemini `gemini-3.5-flash`) để diễn giải & tư vấn chiến lược.

---

## 🎬 VIDEO DEMO GIAO DIỆN HỆ THỐNG

![Demo Hệ Thống Phân Tích Doanh Thu & Nova AI](docs/demo_walkthrough.gif)

*Hệ thống cung cấp trọn bộ công cụ cho chủ shop và quản lý doanh nghiệp bán lẻ đa kênh (Cửa hàng trực tiếp, Shopee, TikTok Shop, Website, Đại lý): từ theo dõi KPIs doanh thu, phân tích đa chiều Pivot, dự báo doanh thu 7/14/30 ngày, mô phỏng tăng/giảm giá What-if cho đến trợ lý **Nova AI** hỗ trợ hỏi đáp, lập kế hoạch 4 tuần và viết kịch bản marketing tự động.*

---

## 🌟 CÁC PHÂN HỆ NGHIỆP VỤ CHÍNH

### 1. Trung Tâm Chức Năng & Xác Thực Đa Tài Khoản (Multi-Tenant RBAC)
* **Trung Tâm Chức Năng (`/frontend/index.html`):** Giao diện tổng hợp toàn bộ phân hệ dưới dạng thẻ trực quan kèm ô tìm kiếm nhanh, tự động hiển thị đúng theo vai trò tài khoản (`admin`, `manager`, `sales`, `user`).
* **Bảo mật & Cách ly dữ liệu:** Xác thực Cookie/JWT, mã hóa mật khẩu `bcrypt`, khôi phục mật khẩu OTP 6 số, tự chuyển trang khi hết phiên (`401`). Ràng buộc `UNIQUE(user_id, sku)` và `UNIQUE(user_id, order_code)` cho phép mỗi tài khoản tự do đặt mã sản phẩm và mã đơn hàng riêng mà không xung đột hay ghi đè dữ liệu của nhau.
* **Quản lý kênh bán hàng động (`sales_channels`):** Hỗ trợ cấu hình linh hoạt nhóm Cửa hàng, Online (Shopee, TikTok Shop, Website...) và Đại lý.

### 2. Bảng Điều Khiển Doanh Thu & Phân Tích Đa Chiều (Dashboard & Pivot Matrix)
* **Đồng bộ chuẩn công thức tài chính:** `Lợi nhuận gộp = Doanh thu thuần - Giá vốn` nhất quán 100% giữa Dashboard, Pivot Table, Báo cáo P&L và Phân Tích Nâng Cao.
* **Pivot Table & Dynamic Heatmap:** Ghép nối chéo 4 chiều (*Kênh bán, Danh mục, Tỉnh thành, Tháng*) $\times$ 3 chỉ số (*Doanh thu thuần, Lợi nhuận gộp, Số đơn hàng*), tự tráo đổi trục & chặn lỗi `400` khi chọn trùng trục, tích hợp **Nova AI Đọc Vị Ma Trận** và xuất CSV.

### 3. Phân Tích Nâng Cao, Dự Báo & Tối Ưu Chiến Lược (`/frontend/analytics/advanced-analytics.html`)
* **So sánh doanh thu theo kỳ (MoM / QoQ / YoY):** So sánh theo Tháng, Quý, Năm với kỳ trước & cùng kỳ năm trước kèm chênh lệch, `%` tăng trưởng, bộ lọc đồng bộ 7 tiêu chí (thời gian, kênh, khu vực, nhóm hàng, sản phẩm, nhân viên) và biểu đồ cột tự đổi theo kỳ.
* **Phân tích Pareto 80/20:** Xác định chính xác nhóm sản phẩm / khách hàng chủ lực tạo ra 80% tổng doanh thu với biểu đồ cột + đường tỷ lệ lũy kế + ngưỡng 80%.
* **Phân tích Khách hàng & Giỏ hàng (RFM 1–5, CLV & Apriori):**
  * Chấm điểm **R–F–M thang 1–5** bằng phân vị, tự động phân khúc (*Champions, Loyal, Potential, New, At-Risk, Lost*), tính **Repeat Customer Rate (%)** và **Historical CLV**.
  * Khai phá luật kết hợp **Apriori** (`Support`, `Confidence`, `Lift`) để gợi ý sản phẩm bán kèm và đề xuất sản phẩm riêng cho từng khách hàng.
* **Dự báo Doanh thu (Linear Regression + Moving Average 7 ngày):** Dự báo **7, 14 và 30 ngày**, chia train/test theo thứ tự thời gian, so sánh **MAPE / MAE**, tự động chọn mô hình sai số thấp hơn và vẽ **khoảng dự báo 95% (Prediction Interval)** kèm tỷ lệ bao phủ thực tế.
* **Tối ưu Giá, What-if & Phân bổ Ngân sách Ads:** Ước lượng **độ co giãn cầu theo giá (Price Elasticity)** bằng hồi quy log-log OLS, mô phỏng **What-if** (`+5%`, `-10%`, tùy chỉnh), đánh giá ROAS từng kênh và phân bổ ngân sách Ads + chỉ tiêu doanh thu khớp chính xác 100%.
* **Cảnh báo & Xuất Báo Cáo:** Cấu hình ngưỡng doanh thu theo kỳ & ngưỡng tồn kho thấp, xuất báo cáo **Excel (`.xlsx` 4 sheet)** và **PDF tiếng Việt đầy đủ (Unicode)** theo bộ lọc.

> 📖 Xem chi tiết công thức toán học và cơ chế kiểm chứng tại: [docs/THUAT_TOAN_PHAN_TICH.md](docs/THUAT_TOAN_PHAN_TICH.md)

### 4. Báo Cáo Tài Chính P&L & Chi Phí Vận Hành (OPEX)
* Tính tự động chuỗi **Doanh thu thuần $\rightarrow$ Giá vốn (COGS) $\rightarrow$ Lợi nhuận gộp $\rightarrow$ Chi phí OPEX $\rightarrow$ EBITDA**, cho phép cập nhật 5 nhóm chi phí theo từng tháng (`YYYY-MM`).

### 5. Quản Lý Đơn Hàng, Kho Hàng & Import Excel/CSV
* Tạo đơn hàng tự kiểm tra giá bán (`> 0`), số lượng (`> 0`), giảm giá hợp lệ và **chặn bán vượt tồn kho**; tự hoàn kho khi hủy/hoàn đơn; hỗ trợ **Xóa hàng loạt đơn hàng** (`bulk-delete`).
* Import CSV/Excel chuẩn **UTF-8 BOM** không lỗi font tiếng Việt, tự gộp nhiều dòng cùng `order_code` thành 1 đơn nhiều món và cách ly kho hàng/khách hàng theo từng tài khoản.

### 6. Trung Tâm Trợ Lý Kinh Doanh Hợp Nhất — NOVA AI Workspace (`/frontend/ai/index.html`)
Gộp 4 công cụ AI vào một giao diện duy nhất (tự ẩn tab Chiến lược với role không phải `admin`/`manager`):
1. **Trợ lý nghiệp vụ (Copilot):** Hỏi đáp trực tiếp trên dữ liệu SQL thời gian thực.
2. **Kế hoạch doanh thu (DSS Planner):** Chia hạn mức 4 kênh và lập lộ trình hành động 4 tuần.
3. **Chiến lược bán hàng:** Phân tích hàng tồn chậm, giá động, combo xả kho & hiển thị bảng Markdown trong lịch sử.
4. **AI Marketing Studio:** Chọn sản phẩm từ kho hoặc tự nhập để xuất kịch bản TikTok 30s, Facebook Ads AIDA & từ khóa SEO.

### 7. Nhật Ký Kiểm Toán Hệ Thống (Audit Logs)
* Ghi vết tự động mọi thao tác quan trọng (cập nhật/xóa đơn, sửa chi phí OPEX, import Excel/CSV) kèm User ID, Role, Email, giá trị cũ/mới, IP và thời gian cho Admin giám sát.

---

## 📂 CẤU TRÚC THƯ MỤC DỰ ÁN (FEATURE-BASED ARCHITECTURE)

```text
HeThongDACN/
├── .env.example                    # File mẫu cấu hình biến môi trường
├── main.py                         # Entry point khởi chạy FastAPI (tự giải phóng cổng 8000)
├── database_mssql.sql              # Schema khởi tạo Microsoft SQL Server
├── requirements.txt                # Thư viện Python (FastAPI, Pandas, OpenPyXL, ReportLab...)
├── IMPLEMENTATION_PLAN.md          # Checklist tiến độ 6 giai đoạn nâng cấp
├── DEVOPS.md                       # Hướng dẫn pytest, Docker Compose và migration
│
├── backend/
│   ├── main.py                     # Cấu hình CORS, đăng ký toàn bộ API routers, mount /frontend
│   ├── config/                     # db.py (MSSQL/SQLite), ai_config.py (Gemini & Fallback)
│   └── modules/
│       ├── ai/                     # ai_router, gemini_service, planner_router, planner_service
│       ├── audit/                  # audit_router, audit_service
│       ├── auth/                   # auth_router, auth_service
│       ├── dashboard/              # revenue_router, analytics_service, pivot_*, advanced_router/service
│       ├── financial/              # financial_router, financial_service
│       ├── orders/                 # import_router, import_service
│       └── products/               # product_router
│
├── frontend/
│   ├── index.html                  # Trung Tâm Chức Năng (App Hub)
│   ├── assets/                     # css/main.css (Clean Light + Mobile Responsive), js/api.js
│   ├── analytics/                  # advanced-analytics.html, advanced-analytics.js (5 tab Chart.js)
│   ├── ai/                         # index.html (Nova AI Hub), revenue-ai.css/js, 4 công cụ AI
│   ├── auth/                       # login, register, forgot-password
│   ├── dashboard/                  # dashboard, pivot-table
│   ├── customers/                  # customer-rfm
│   ├── financial/                  # pnl-report
│   ├── orders/                     # orders, import_helper
│   ├── products/                   # products
│   └── users/                      # users
│
├── migrations/                     # 001_audit_logs, 002_..., 003_multi_tenant_unique, 004_sales_channels_and_alerts
├── data/                           # seed.py (24 tháng), seed_demo_24m.py, các file CSV mẫu
├── docs/                           # demo_walkthrough.gif, THUAT_TOAN_PHAN_TICH.md, TIEN_DO_TUAN_5.md
└── tests/                          # Bộ kiểm thử tự động pytest (77 test cases)
```

---

## 🛠️ HƯỚNG DẪN CÀI ĐẶT & KHỞI CHẠY

```bash
# 1. Cài đặt thư viện Python
pip install -r requirements.txt

# 2. Cấu hình file .env (copy từ .env.example)
# DB_TYPE=mssql (hoặc sqlite), GEMINI_API_KEY=..., JWT_SECRET=...

# 3. Khởi tạo CSDL & dữ liệu mẫu 24 tháng
# - Với SQL Server: chạy database_mssql.sql và các file trong migrations/, sau đó chạy:
python data/seed_demo_24m.py
# - Với SQLite (DB_TYPE=sqlite):
python data/seed.py

# 4. Khởi chạy hệ thống
python main.py
```
Truy cập tại: **http://127.0.0.1:8000**

---

## 🔑 TÀI KHOẢN MẪU DEMO (Mật khẩu mặc định: `123456`)

| Vai Trò | Email Đăng Nhập | Mật Khẩu | Quyền Hạn Chính |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin@dacn.vn` | `123456` | Toàn quyền quản trị, thêm kênh bán, xóa hàng loạt đơn, xem Audit Logs |
| **Manager** | `manager@dacn.vn` | `123456` | Xem báo cáo toàn hệ thống, phân tích nâng cao, dùng đủ 4 công cụ Nova AI |
| **Sales** | `sales@dacn.vn` | `123456` | Quản lý đơn hàng & kho cá nhân (ẩn giá vốn COGS) |
| **User** | `user@dacn.vn` | `123456` | Quản lý dữ liệu bán hàng, P&L, Pivot, Phân Tích Nâng Cao & Nova AI |

---

## 🧪 KIỂM THỬ TỰ ĐỘNG (77/77 PASS)

```bash
python -m pytest -q
```
Bao phủ đầy đủ Unit Test & Integration Test cho: Auth/RBAC, API Endpoints, Financial P&L, RFM, Audit Logs, End-to-End và toàn bộ 6 giai đoạn Phân Tích Nâng Cao (`tests/test_advanced_analytics.py`). Xem thêm hướng dẫn Docker Compose tại [DEVOPS.md](DEVOPS.md).
