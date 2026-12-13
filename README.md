# HỆ THỐNG PHÂN TÍCH DOANH THU & TỐI ƯU CHIẾN LƯỢC BÁN HÀNG TÍCH HỢP NOVA AI

> **Đề tài Đồ Án Chuyên Ngành / Tốt Nghiệp Ngành Công Nghệ Thông Tin**  
> **Backend:** Python (FastAPI Framework) — Kiến trúc Feature-Based Modular Architecture  
> **Frontend:** JavaScript (ES6+), HTML5, CSS3 Clean Light Theme (Responsive Desktop & Mobile)  
> **Cơ sở dữ liệu:** Microsoft SQL Server (SSMS) & SQLite (Hỗ trợ Dual-Database & Multi-Tenant Isolation)  
> **Trí tuệ nhân tạo:** **Nova AI** (vận hành trên nền tảng Google Gemini API `gemini-3.5-flash`) — Trung tâm trợ lý tích hợp 4 công cụ kinh doanh  

---

## 🌟 TỔNG QUAN CÁC PHÂN HỆ NGHIỆP VỤ CỐT LÕI

Hệ thống giải quyết trọn vẹn bài toán **Phân tích Doanh thu, Quản trị Hiệu suất Tài chính, Cách ly Dữ liệu Đa tài khoản (Multi-Tenant) & Tối ưu Chiến lược Bán lẻ Đa kênh** (Shopee, TikTok Shop, Cửa hàng trực tiếp, Website):

### 1. Xác Thực, Phân Quyền (RBAC) & Cách Ly Đa Tài Khoản (Multi-Tenant)
* **Bảo mật phiên đăng nhập:** Hỗ trợ xác thực bằng **HttpOnly Cookie / JWT**, mã hóa mật khẩu bằng `bcrypt` có Salt, tự động chuyển hướng đăng nhập khi phiên hết hạn (`401`).
* **Khôi phục mật khẩu:** Cấp mã OTP 6 chữ số có thời hạn 15 phút.
* **Phân quyền 4 vai trò:** `admin` (Toàn quyền quản trị, xóa hàng loạt đơn hàng, xem nhật ký kiểm toán), `manager` (Xem báo cáo tổng hợp & lập chiến lược), `sales` / `user` (Quản lý kho hàng, đơn hàng, khách hàng và báo cáo độc lập của tài khoản).
* **Tự do đặt mã theo từng tài khoản:** Ràng buộc `UNIQUE(user_id, sku)` và `UNIQUE(user_id, order_code)` cho phép mỗi tài khoản tự do sử dụng mã SKU và mã đơn hàng riêng mà không xung đột hay ghi đè dữ liệu của tài khoản khác.

### 2. Bảng Điều Khiển Doanh Thu Đa Kênh (Executive Dashboard)
* **Giám sát KPIs thời gian thực:** Doanh thu thuần, Lợi nhuận gộp, Biên lợi nhuận gộp (%), Giá trị đơn trung bình (AOV), Tỷ lệ hủy/hoàn đơn.
* **Biểu đồ trực quan (Chart.js):** Chuỗi thời gian doanh thu (7 / 30 / 90 / 180 ngày), tỷ trọng 4 kênh bán lẻ, Top sản phẩm bán chạy và cảnh báo tồn kho thấp.

### 3. Phân Tích Doanh Thu Đa Chiều (Pivot Table & Heatmap Matrix)
* **Ma trận ghép nối chéo linh hoạt:** Tùy biến 4 chiều dữ liệu (*Kênh bán hàng, Danh mục sản phẩm, Tỉnh/Thành phố, Tháng*) theo 3 chỉ số (*Tổng Doanh Thu, Lợi Nhuận Gộp, Số Lượng Đơn Hàng*).
* **Bản đồ nhiệt (Dynamic Heatmap) & Biểu đồ cột chồng:** Tự động tô màu gradient theo mật độ doanh số, tự tráo đổi trục trên giao diện và chặn lỗi `400 Bad Request` nếu chọn trùng 2 trục.
* **Nova AI Đọc Vị Ma Trận:** Tự động phát hiện "con bò sữa" chủ lực, vùng trũng doanh số và đề xuất hành động cụ thể; hỗ trợ xuất ma trận ra file CSV UTF-8.

### 4. Phân Khúc Khách Hàng RFM (Recency - Frequency - Monetary)
* Tự động chấm điểm và phân loại khách hàng thành các nhóm hành vi (*New, VIP, Loyal, Potential, At-Risk, Lost*) kèm danh sách tương tác và chỉ số chi tiêu tích lũy riêng theo từng tài khoản.

### 5. Báo Cáo Tài Chính P&L & Chi Phí Vận Hành (OPEX)
* Tính toán tự động chuỗi chỉ số: **Doanh thu thuần $\rightarrow$ Giá vốn (COGS) $\rightarrow$ Lợi nhuận gộp $\rightarrow$ Chi phí vận hành (OPEX) $\rightarrow$ EBITDA**.
* Cho phép mọi vai trò (`admin`, `manager`, `sales`, `user`) cập nhật 5 nhóm chi phí vận hành theo kỳ tháng (`YYYY-MM`) và theo dõi lịch sử biến động.

### 6. Quản Lý Đơn Hàng, Kho Hàng & Nhập Liệu Excel/CSV
* **Import thông minh chuẩn UTF-8 BOM:** Tải file mẫu CSV tiếng Việt không lỗi font trên Excel, tự động nhận diện cột, gộp nhiều dòng cùng `order_code` thành 1 đơn hàng nhiều món, tự tạo mới sản phẩm & khách hàng vào đúng kho của tài khoản đang đăng nhập.
* **Quản lý vận hành:** Tạo đơn hàng thủ công tự trừ tồn kho, cập nhật trạng thái đơn tự động hoàn kho khi hủy/hoàn, hỗ trợ **Xóa hàng loạt đơn hàng** (`bulk-delete`), ẩn giá vốn (`cost_price`) đối với vai trò `sales`/`user`.

### 7. Trung Tâm Trợ Lý Kinh Doanh Hợp Nhất — NOVA AI Workspace
Gộp toàn bộ 4 công cụ AI vào một không gian làm việc thống nhất tại `/frontend/ai/index.html` (tự động ẩn tab Chiến lược đối với tài khoản không phải `admin`/`manager`):
1. **Trợ lý nghiệp vụ (Copilot):** Hỏi đáp thời gian thực trực tiếp trên dữ liệu SQL của doanh nghiệp.
2. **Kế hoạch doanh thu (DSS Planner):** Phân rã mục tiêu doanh thu thành hạn mức 4 kênh và lộ trình hành động 4 tuần.
3. **Chiến lược bán hàng (Pricing & Combo):** Phân tích hàng tồn chậm, đề xuất giá động & combo xả kho, hỗ trợ hiển thị bảng Markdown trong lịch sử.
4. **Nội dung Marketing (Marketing Studio):** Bố cục 3 cột chọn sản phẩm từ kho hoặc tự nhập, xuất kịch bản TikTok 30s, Facebook Ads AIDA và bộ từ khóa SEO.

### 8. Nhật Ký Kiểm Toán Hệ Thống (Audit Logs)
* Tự động ghi vết mọi thao tác quan trọng (cập nhật trạng thái/xóa đơn hàng, sửa chi phí OPEX, import Excel/CSV, sửa giá) kèm User ID, Role, Email, giá trị cũ/mới, IP và thời gian thực cho Admin tra cứu.

---

## 📂 CẤU TRÚC THƯ MỤC DỰ ÁN (FEATURE-BASED ARCHITECTURE)

```text
HeThongDACN/
├── .env.example                    # File mẫu cấu hình biến môi trường an toàn
├── .env                            # [BẢO MẬT] Cấu hình CSDL & API Key (bị chặn bởi .gitignore)
├── main.py                         # Entry point khởi chạy FastAPI (tự giải phóng cổng 8000)
├── database_mssql.sql              # Schema khởi tạo cơ sở dữ liệu Microsoft SQL Server
├── requirements.txt                # Thư viện Python cần thiết
├── DEVOPS.md                       # Hướng dẫn pytest, Docker Compose và migration
├── Dockerfile & docker-compose.yml # Cấu hình đóng gói container
│
├── backend/                        # MÃ NGUỒN BACKEND MODULAR (FASTAPI)
│   ├── main.py                     # Đăng ký routers, CORS, Static mount /frontend
│   ├── config/
│   │   ├── db.py                   # Adapter kết nối Microsoft SQL Server & SQLite
│   │   └── ai_config.py            # Cấu hình Gemini Client & Mock Fallback an toàn
│   └── modules/
│       ├── ai/                     # ai_router, gemini_service, planner_router, planner_service
│       ├── audit/                  # audit_router, audit_service (Nhật ký kiểm toán)
│       ├── auth/                   # auth_router, auth_service (Cookie/JWT, Bcrypt, OTP, RBAC)
│       ├── dashboard/              # revenue_router, analytics_service, pivot_router, pivot_service
│       ├── financial/              # financial_router, financial_service (P&L, OPEX, EBITDA)
│       ├── orders/                 # import_router, import_service (Import CSV/Excel Multi-Tenant)
│       └── products/               # product_router (Kho hàng, danh mục, ẩn giá vốn)
│
├── frontend/                       # GIAO DIỆN NGƯỜI DÙNG (HTML/CSS/JS)
│   ├── index.html                  # Chuyển hướng trang chủ
│   ├── assets/                     # css/main.css (Clean Light + Responsive), js/api.js
│   ├── auth/                       # login.html, register.html, forgot-password.html, auth.js
│   ├── dashboard/                  # dashboard.html/js/css, pivot-table.html/js
│   ├── customers/                  # customer-rfm.html, rfm.js
│   ├── financial/                  # pnl-report.html, pnl-report.js
│   ├── orders/                     # orders.html, orders.js, import_helper.js
│   ├── products/                   # products.html, products.js
│   ├── users/                      # users.html, users.js
│   └── ai/                         # index.html (Nova AI Hub), revenue-ai.css/js,
│                                   # ai-copilot, revenue-planner, ai-strategy, marketing-studio
│
├── migrations/                     # Script cập nhật CSDL an toàn (non-destructive)
│   ├── 001_audit_logs.sql
│   ├── 002_remove_order_profit_tables.sql
│   └── 003_multi_tenant_unique.sql # Đổi UNIQUE(sku), UNIQUE(order_code) sang phạm vi theo user_id
│
├── data/                           # Seeder & file mẫu CSV/Excel kiểm thử
├── docs/                           # Báo cáo tiến độ & tài liệu đánh giá
└── tests/                          # Bộ kiểm thử tự động pytest (68 test cases)
```

---

## 🛠️ HƯỚNG DẪN CÀI ĐẶT & KHỞI CHẠY

### Bước 1: Cài đặt thư viện
```bash
pip install -r requirements.txt
```

### Bước 2: Cấu hình `.env`
Sao chép `.env.example` thành `.env` và điền thông số:
```env
DB_TYPE=mssql
DB_SERVER=localhost
DB_DATABASE=RevenueSystemDB
DB_TRUSTED_CONNECTION=yes

GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-3.5-flash
JWT_SECRET=your_super_secret_jwt_key_2026
```
*(Nếu chưa cấu hình API Key, hệ thống tự động dùng chế độ Mock AI thông minh để demo không gián đoạn).*

### Bước 3: Thiết lập Cơ sở dữ liệu
* **Cách A — Microsoft SQL Server (SSMS):** Chạy [database_mssql.sql](database_mssql.sql) rồi chạy các file trong thư mục `migrations/` (`001` $\rightarrow$ `003`) để bật đầy đủ Audit Logs và Multi-Tenant UNIQUE theo từng user.
* **Cách B — SQLite (chạy nhanh):** Đặt `DB_TYPE=sqlite` trong `.env` và chạy `python data/seed.py`.

### Bước 4: Khởi chạy hệ thống
```bash
python main.py
```
Truy cập ứng dụng tại: **http://127.0.0.1:8000**

---

## 🔑 TÀI KHOẢN MẪU DEMO (Mật khẩu mặc định: `123456`)

| Vai Trò | Email Đăng Nhập | Mật Khẩu | Quyền Hạn Chính |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin@dacn.vn` | `123456` | Toàn quyền quản trị, quản lý người dùng, xóa hàng loạt đơn, xem Audit Logs |
| **Manager** | `manager@dacn.vn` | `123456` | Xem báo cáo doanh thu, P&L, Pivot Table, dùng đầy đủ 4 công cụ Nova AI |
| **Sales** | `sales@dacn.vn` | `123456` | Quản lý đơn hàng & kho cá nhân (ẩn giá vốn COGS) |
| **User** | `user@dacn.vn` | `123456` | Quản lý dữ liệu bán hàng, cập nhật OPEX, xem P&L, Pivot & Nova AI (trừ tab Chiến lược) |

---

## 📡 DANH MỤC API ENDPOINTS CHÍNH

| Nhóm API | Method | Endpoint | Mô Tả |
| :--- | :---: | :--- | :--- |
| **Hệ thống** | `GET` | `/api/health` | Kiểm tra trạng thái server và kết nối CSDL |
| **Xác thực** | `POST` | `/api/auth/login` | Đăng nhập (thiết lập phiên Cookie/JWT) |
| | `POST` | `/api/auth/register` | Đăng ký tài khoản mới |
| | `GET` | `/api/auth/me` | Lấy thông tin tài khoản hiện tại |
| | `POST` | `/api/auth/forgot-password` | Tạo và gửi mã OTP khôi phục mật khẩu |
| **Dashboard & Đơn hàng** | `GET` | `/api/revenue/kpis` | Chỉ số KPI tổng hợp theo khung thời gian |
| | `GET` | `/api/revenue/timeline` | Chuỗi thời gian doanh thu theo ngày |
| | `GET` | `/api/revenue/channels` | Tỷ trọng doanh thu 4 kênh bán lẻ |
| | `GET` | `/api/revenue/top-products` | Xếp hạng sản phẩm bán chạy nhất |
| | `GET` | `/api/revenue/rfm` | Phân khúc khách hàng RFM |
| | `POST` | `/api/revenue/orders` | Tạo đơn hàng mới (tự trừ tồn kho) |
| | `POST` | `/api/revenue/orders/bulk-delete` | Xóa hàng loạt đơn hàng và tự động hoàn kho |
| **Pivot Đa Chiều** | `GET` | `/api/analytics/pivot/metadata` | Danh sách 4 chiều & 3 chỉ số tính toán |
| | `POST` | `/api/analytics/pivot/matrix` | Tính ma trận Pivot & Heatmap (chặn trùng trục `400`) |
| | `POST` | `/api/analytics/pivot/ai-insights` | Nova AI phân tích và đọc vị ma trận |
| **Tài chính P&L** | `GET` | `/api/financial/pnl-report` | Báo cáo P&L chi tiết (Doanh thu, COGS, OPEX, EBITDA) |
| | `GET/POST` | `/api/financial/expenses` | Xem lịch sử & cập nhật chi phí vận hành OPEX |
| **Kho hàng & Import** | `GET/POST` | `/api/products/` | Danh sách sản phẩm trong kho cá nhân / Thêm sản phẩm |
| | `POST` | `/api/import/orders` | Import đơn hàng từ CSV/Excel (cách ly theo `user_id`) |
| | `POST` | `/api/import/products` | Import sản phẩm từ CSV/Excel (cách ly theo `user_id`) |
| | `GET` | `/api/import/template/orders` | Tải file mẫu CSV đơn hàng chuẩn UTF-8 BOM |
| | `GET` | `/api/import/template/products` | Tải file mẫu CSV sản phẩm chuẩn UTF-8 BOM |
| **Nova AI** | `GET/POST` | `/api/planner/baseline`, `/api/planner/generate` | Trích xuất baseline & lập kế hoạch doanh thu 4 tuần |
| | `POST` | `/api/ai/copilot` | Trò chuyện thời gian thực với Trợ lý nghiệp vụ |
| | `POST` | `/api/ai/marketing-script` | Sinh kịch bản TikTok 30s, Facebook Ads & SEO |
| **Kiểm toán** | `GET` | `/api/audit/logs` | Tra cứu nhật ký kiểm toán hệ thống (Admin) |

---

## 🧪 KIỂM THỬ & TRIỂN KHAI

Chạy toàn bộ bộ kiểm thử tự động (68 test cases bao phủ Auth, API, Financial, RFM, Audit và E2E):
```bash
python -m pytest -q
```
Xem thêm hướng dẫn Docker Compose và quy trình DevOps tại [DEVOPS.md](DEVOPS.md).
