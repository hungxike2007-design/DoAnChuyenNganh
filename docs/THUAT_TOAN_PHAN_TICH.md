# TÀI LIỆU GIẢI THÍCH THUẬT TOÁN PHÂN TÍCH & DỰ BÁO DOANH THU

Tài liệu này mô tả chi tiết công thức toán học, dữ liệu đầu vào và cách kiểm chứng của toàn bộ các thuật toán định lượng bằng **Python/SQL** trong hệ thống (`backend/modules/dashboard/advanced_service.py`). **Nova AI (Gemini)** chỉ đóng vai trò diễn giải kết quả đã tính và đề xuất hành động, không thay thế bước tính toán.

---

## 1. Đồng Bộ Chỉ Số Tài Chính (Lợi Nhuận Gộp)
* **Doanh thu thuần đơn hàng:** `net_amount = total_amount - discount_amount` (chỉ tính các đơn `status = 'completed'`).
* **Phân bổ doanh thu thuần về từng dòng sản phẩm (`order_items`):**
  $$\text{NetItemRev} = \text{total\_price} \times \frac{\text{net\_amount}}{\text{total\_amount}}$$
* **Lợi nhuận gộp:**
  $$\text{GrossProfit} = \text{NetRevenue} - \sum (\text{cost\_price} \times \text{quantity})$$
* Công thức này được áp dụng đồng nhất trên **Dashboard**, **Pivot Table**, **Báo cáo P&L** và **Phân Tích Nâng Cao**.

---

## 2. So Sánh Doanh Thu Theo Kỳ & Phân Tích Pareto 80/20
* **So sánh kỳ (MoM / QoQ / YoY):**
  $$\Delta = R_{\text{hiện tại}} - R_{\text{kỳ so sánh}}, \qquad \text{Growth (\%)} = \frac{\Delta}{R_{\text{kỳ so sánh}}} \times 100\%$$
* **Pareto 80/20:** Sắp xếp toàn bộ sản phẩm (hoặc khách hàng) theo doanh thu thuần giảm dần, tính tỷ trọng từng phần tử $s_i = R_i / \sum R$ và tỷ lệ lũy kế $C_k = \sum_{i=1}^k s_i$. Nhóm phần tử tính đến khi $C_k \ge 80\%$ được gắn nhãn **Nhóm 80% chủ lực**.

---

## 3. Phân Tích Khách Hàng (RFM 1–5, Repeat Rate, CLV & Apriori)
* **RFM tự động:** Từ các đơn `completed`, tính:
  * **Recency (R):** Số ngày từ đơn gần nhất đến mốc tham chiếu (càng nhỏ điểm càng cao, thang 1–5 bằng phân vị quintile).
  * **Frequency (F):** Tổng số đơn hoàn tất (thang 1–5).
  * **Monetary (M):** Tổng doanh thu thuần tích lũy (thang 1–5).
  * Phân khúc tự động: `Champions`, `Loyal`, `New`, `Potential`, `At-Risk`, `Lost`.
* **Repeat Customer Rate:** $\frac{\text{Số khách có } \ge 2 \text{ đơn hoàn tất}}{\text{Tổng số khách có đơn}} \times 100\%$.
* **Historical CLV:** Tổng doanh thu thuần tích lũy (và lợi nhuận gộp tích lũy) của từng khách hàng trong toàn bộ lịch sử giao dịch.
* **Luật kết hợp Apriori (Market Basket):** Trên tập $N$ giỏ hàng hoàn tất, với mỗi cặp sản phẩm $(A, B)$ xuất hiện cùng nhau trong $n_{AB}$ giỏ:
  $$\text{Support}(A, B) = \frac{n_{AB}}{N}, \qquad \text{Confidence}(A \to B) = \frac{n_{AB}}{n_A}, \qquad \text{Lift}(A \to B) = \frac{\text{Confidence}(A \to B)}{n_B / N}$$
  Luật có $\text{Lift} > 1$ cho thấy hai sản phẩm có tương quan mua kèm tích cực, được dùng để gợi ý bán kèm cho từng khách hàng.

---

## 4. Dự Báo Doanh Thu (Linear Regression, MA7, MAPE/MAE & CI 95%)
* Chuỗi doanh thu ngày liên tục được chia **Train / Test theo đúng thứ tự thời gian** (không xáo trộn ngẫu nhiên).
* **Mô hình 1 — Linear Regression (OLS):** $\hat{y}_t = a + b \cdot t$.
* **Mô hình 2 — Moving Average 7 ngày (MA7):** $\hat{y}_t = \frac{1}{7} \sum_{k=1}^{7} y_{t-k}$ (rolling out-of-sample trên tập test).
* **Đánh giá & Chọn mô hình tự động:** Tính trên tập Test:
  $$\text{MAE} = \frac{1}{m}\sum |y_i - \hat{y}_i|, \qquad \text{MAPE (\%)} = \frac{100}{m}\sum_{y_i > 0} \left|\frac{y_i - \hat{y}_i}{y_i}\right|$$
  Hệ thống tự chọn mô hình có sai số thấp hơn.
* **Khoảng dự báo 95% (Prediction Interval):** Dựa trên độ lệch chuẩn sai số ngoài mẫu $\sigma_{\text{test}}$:
  $$[\max(0, \hat{y}_{t+h} - 1.96\sigma_{\text{test}}\sqrt{\max(1, h/7)}),\; \hat{y}_{t+h} + 1.96\sigma_{\text{test}}\sqrt{\max(1, h/7)}]$$
  Kèm kiểm tra **tỷ lệ bao phủ thực tế (Empirical Coverage %)** trên tập test và cảnh báo khi thiếu dữ liệu (`< 10` ngày từ chối dự báo, `< 30` ngày cảnh báo độ ổn định).

---

## 5. Độ Co Giãn Cầu Theo Giá, What-if & Phân Bổ Ngân Sách Ads
* **Price Elasticity (Log-Log OLS):** Gom lịch sử bán theo từng mức giá $P_k$ và sản lượng trung bình mỗi đơn $Q_k$, ước lượng:
  $$\ln(Q_k) = \alpha + \varepsilon \ln(P_k)$$
  Nếu có dưới 3 mức giá khác nhau hoặc dưới 6 quan sát, hệ thống thông báo rõ *thiếu biến động giá*.
* **What-if Simulation:** Với tỷ lệ thay đổi giá $\Delta p\%$ ($r = 1 + \Delta p/100$):
  $$P_{\text{mới}} = P_0 \cdot r, \qquad Q_{\text{mới}} = Q_0 \cdot r^{\varepsilon}, \qquad \text{LN Gộp}_{\text{mới}} = Q_{\text{mới}} (P_{\text{mới}} - C_0)$$
* **Phân bổ Ngân sách Ads & Chỉ tiêu Doanh thu:** Tính hiệu quả lịch sử theo từng kênh (`ROAS = Doanh thu / Chi phí Ads`, lợi nhuận gộp, biên lợi nhuận), tính trọng số hiệu quả $w_i$ ($\sum w_i = 1$) và điều chỉnh phần dư làm tròn ở kênh cuối để **tổng phân bổ luôn bằng chính xác 100%** ngân sách và chỉ tiêu nhập vào.
