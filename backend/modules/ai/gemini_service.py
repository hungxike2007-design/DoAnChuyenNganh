"""
==============================================================================
DỊCH VỤ CỐ VẤN KINH DOANH GEMINI AI (GEMINI AI SERVICE - PYTHON)
==============================================================================
Tích hợp Google GenAI SDK để thực hiện 3 nghiệp vụ cốt lõi:
1. Tự động tóm tắt hiệu suất kinh doanh (Executive Briefing & Anomaly Detection).
2. Đề xuất chiến lược giá, Combo bán kèm và Flash Sale xả hàng tồn kho.
3. Trợ lý AI Copilot trả lời mọi câu hỏi về tình hình doanh nghiệp.
==============================================================================
"""

import json
from backend.config.ai_config import generate_ai_response, is_ai_ready, GEMINI_MODEL
from backend.config.db import execute_insert_and_get_id, get_db_connection
from backend.modules.dashboard.analytics_service import AnalyticsService


class GeminiService:
    @staticmethod
    def generate_executive_summary(user_id: int | None = None) -> dict:
        context = AnalyticsService.get_context_for_ai(user_id=user_id)
        kpis = context["kpis"]
        channels = context["channels"]
        top_products = context["top_products"]

        system_instruction = (
            "Bạn là Giám đốc Phân tích Dữ liệu và Cố vấn Chiến lược Kinh doanh cao cấp. "
            "Hãy đọc báo cáo số liệu thực tế được cung cấp và đưa ra bản tóm tắt chiến lược chuyên nghiệp, "
            "ngắn gọn, mạch lạc bằng Tiếng Việt với định dạng Markdown. Bắt buộc tuân thủ dữ liệu thực tế và không suy đoán ngoài ngữ cảnh được cung cấp."
        )

        prompt = f"""
<context>
Dưới đây là số liệu kinh doanh thực tế trích xuất từ cơ sở dữ liệu hệ thống:
- Tổng doanh thu (60 ngày qua): {kpis['totalRevenue']:,.0f} VNĐ
- Lợi nhuận gộp: {kpis['grossProfit']:,.0f} VNĐ (Tỷ suất lợi nhuận: {kpis['profitMargin']}%)
- Tổng số đơn hàng: {kpis['totalOrders']} (Số đơn thành công: {kpis['completedOrders']}, Tỷ lệ hủy/hoàn: {kpis['cancelRate']}%)
- Giá trị trung bình đơn (AOV): {kpis['aov']:,.0f} VNĐ

Thống kê theo kênh bán hàng:
{json.dumps(channels, ensure_ascii=False, indent=2)}

Top 5 sản phẩm bán chạy nhất:
{json.dumps(top_products, ensure_ascii=False, indent=2)}
</context>
<rules>
- Chỉ dùng dữ liệu trong context.
- Chỉ đưa ra nhận định dựa trên số liệu được cung cấp.
- Trả lời theo 3 phần: Điểm sáng, rủi ro, hành động cụ thể.
</rules>
<user_prompt>
Hãy phân tích theo cấu trúc sau:
1. 🌟 **Điểm sáng kinh doanh:** Những chỉ số hoặc kênh bán hàng hoạt động xuất sắc nhất.
2. ⚠️ **Rủi ro & Điểm nghẽn cần khắc phục:** Cảnh báo về tỷ lệ hủy, sản phẩm biên lợi nhuận thấp hoặc kênh hoạt động kém.
3. 🚀 **3 Hành động cụ thể (Action Items):** Đưa ra 3 khuyến nghị hành động ngay trong tuần tới để tăng 15% doanh thu.
</user_prompt>
"""

        ai_text = generate_ai_response(prompt, system_instruction)

        # Lưu lại vào DB để tra cứu lịch sử
        conn = get_db_connection()
        cursor = conn.cursor()
        log_id = execute_insert_and_get_id(cursor, """
            INSERT INTO ai_strategy_logs (title, strategy_type, user_prompt, ai_response, metrics_context, created_by)
            VALUES (?, 'summary', ?, ?, ?, ?)
        """, (
            "Báo cáo Đánh giá Hiệu suất Kinh doanh Tổng quan",
            "Yêu cầu AI tóm tắt hiệu suất 60 ngày gần nhất",
            ai_text,
            json.dumps({"kpis": kpis, "channels": channels}, ensure_ascii=False),
            user_id
        ))
        conn.commit()
        conn.close()

        return {
            "id": log_id,
            "title": "Báo cáo Đánh giá Hiệu suất Kinh doanh Tổng quan",
            "content": ai_text,
            "isLiveAI": is_ai_ready,
            "model": GEMINI_MODEL
        }

    @staticmethod
    def generate_pricing_and_bundle_strategy(user_id: int | None = None) -> dict:
        context = AnalyticsService.get_context_for_ai(user_id=user_id)
        alerts = context["inventory_alerts"]
        top_products = context["top_products"]

        system_instruction = (
            "Bạn là Chuyên gia Tối ưu Giá (Dynamic Pricing) và Chiến lược Giỏ hàng (Cross-sell/Up-sell). "
            "Mục tiêu là tối đa hóa lợi nhuận và giải phóng hàng tồn kho mà không làm tổn hại hình ảnh thương hiệu. "
            "Hãy tối ưu dựa trên dữ liệu thực tế và tránh đưa ra giả định không có căn cứ."
        )

        prompt = f"""
<context>
Dữ liệu kho hàng hiện tại:
- Danh sách sản phẩm tồn kho cần đẩy mạnh xả hàng hoặc đang bán chậm:
{json.dumps(alerts, ensure_ascii=False, indent=2)}

- Danh sách sản phẩm bán chạy nhất (Best-sellers):
{json.dumps(top_products, ensure_ascii=False, indent=2)}
</context>
<rules>
- Chỉ tính toán dựa trên số lượng tồn kho và dữ liệu bán chạy được cung cấp.
- Không tăng mức giảm giá xuống dưới giá vốn nếu không có căn cứ kinh doanh rõ ràng.
- Chỉ đề xuất chiến lược có thể thực thi trong 1 tuần tới.
</rules>
<user_prompt>
Hãy xây dựng chiến lược tối ưu:
1. 🎯 **Gợi ý 2 gói Combo (Cross-sell Bundles):** Ghép 1 sản phẩm bán chạy với 1 sản phẩm bán chậm, nêu rõ tỷ lệ giảm giá đề xuất (ví dụ: Giảm 12% khi mua combo) và lý do khách hàng sẽ mua.
2. 🏷️ **Chiến lược Dynamic Pricing (Giá linh hoạt):** Đề xuất mức giá khuyến mãi tối ưu cho sản phẩm tồn kho sao cho vẫn giữ được biên lợi nhuận trên giá vốn (COGS).
3. ⏱️ **Kế hoạch Flash Sale:** Khung giờ vàng và kênh bán hàng phù hợp nhất để kích hoạt chương trình.
</user_prompt>
"""

        ai_text = generate_ai_response(prompt, system_instruction)

        conn = get_db_connection()
        cursor = conn.cursor()
        log_id = execute_insert_and_get_id(cursor, """
            INSERT INTO ai_strategy_logs (title, strategy_type, user_prompt, ai_response, metrics_context, created_by)
            VALUES (?, 'pricing', ?, ?, ?, ?)
        """, (
            "Chiến lược Giá Động & Gợi ý Combo Tối Ưu Tồn Kho",
            "Yêu cầu AI đề xuất Dynamic Pricing và Combo Bundles",
            ai_text,
            json.dumps({"alerts": alerts, "top_products": top_products}, ensure_ascii=False),
            user_id
        ))
        conn.commit()
        conn.close()

        return {
            "id": log_id,
            "title": "Chiến lược Giá Động & Gợi ý Combo Tối Ưu Tồn Kho",
            "content": ai_text,
            "isLiveAI": is_ai_ready,
            "model": GEMINI_MODEL
        }

    @staticmethod
    def generate_revenue_goal_plan(target_revenue: float, days: int = 30, user_id: int | None = None) -> dict:
        baseline = AnalyticsService.get_planning_baseline(days, user_id=user_id)

        baseline_rev = float(baseline.get("baselineRevenue", 0.0))
        current_aov = float(baseline.get("baselineAov", 0.0)) or 350000.0
        channels = baseline.get("channels", [])
        top_products = baseline.get("topProducts", [])
        inventory_alerts = baseline.get("inventoryAlerts", [])

        growth_rate = round(((target_revenue - baseline_rev) / baseline_rev) * 100, 1) if baseline_rev > 0 else 0.0
        target_aov = round(current_aov * 1.05)
        required_orders = round(target_revenue / target_aov) if target_aov > 0 else 0
        daily_target = round(target_revenue / days) if days > 0 else 0

        # Phân bổ chỉ tiêu cho từng kênh theo tỷ trọng lịch sử
        channel_quotas = []
        for ch in channels:
            ch_name = ch.get("channel", "Khác")
            share = (ch.get("share_percent", 0.0) or 0.0) / 100.0
            ch_target_rev = round(target_revenue * share)
            ch_aov = ch.get("aov", 0) or target_aov
            ch_target_orders = round(ch_target_rev / ch_aov) if ch_aov > 0 else 0
            channel_quotas.append({
                "channel": ch_name,
                "sharePercent": ch.get("share_percent", 0.0),
                "targetRevenue": ch_target_rev,
                "targetOrders": ch_target_orders,
                "currentAov": ch_aov
            })

        system_instruction = (
            "Bạn là Giám đốc Chiến lược Doanh thu cấp cao (Chief Revenue Officer). "
            "Nhiệm vụ của bạn là lập kế hoạch phân rã mục tiêu doanh thu và xây dựng lộ trình hành động 4 tuần "
            "thực tế, có tính khả thi cao bằng Tiếng Việt với định dạng Markdown chuyên nghiệp. "
            "Tất cả phân tích phải dựa trên dữ liệu đầu vào được cung cấp và không suy đoán không có căn cứ."
        )

        prompt = f"""
<context>
Dưới đây là bài toán thiết lập mục tiêu kinh doanh cho chu kỳ {days} ngày tới:
- Doanh thu cơ sở (thực tế kỳ trước): {baseline_rev:,.0f} VNĐ
- Doanh thu mục tiêu đề ra: {target_revenue:,.0f} VNĐ (Tăng trưởng: {growth_rate:+.1f}%)
- Giá trị đơn hàng mục tiêu (Target AOV): {target_aov:,.0f} VNĐ (AOV hiện tại: {current_aov:,.0f} VNĐ)
- Tổng số đơn hàng thành công cần đạt: {required_orders:,} đơn (Trung bình: {daily_target:,.0f} VNĐ/ngày)

Phân bổ chỉ tiêu sơ bộ theo 4 kênh bán lẻ:
{json.dumps(channel_quotas, ensure_ascii=False, indent=2)}

Top 3 sản phẩm bán chạy nhất hiện tại:
{json.dumps(top_products[:3], ensure_ascii=False, indent=2)}

Danh sách sản phẩm tồn kho cần đẩy mạnh xả hàng:
{json.dumps(inventory_alerts[:3], ensure_ascii=False, indent=2)}
</context>
<rules>
- Chỉ dựa trên dữ liệu thật có trong context.
- Cân nhắc rủi ro hủy đơn và biên lợi nhuận thực tế trước khi đề xuất giảm giá.
- Lộ trình phải chia theo 4 tuần rõ ràng, có mục tiêu và hành động thực thi.
</rules>
<user_prompt>
Hãy xây dựng bản Kế Hoạch Chiến Lược Phân Rã Mục Tiêu Doanh Thu theo cấu trúc sau:
1. 🎯 **Đánh giá Tính Khả Thi & Thách Thức (Feasibility Analysis):** Đánh giá mức tăng trưởng {growth_rate:+.1f}% có khả thi với nguồn lực hiện tại không và 2 thách thức lớn nhất cần giải quyết.
2. 📊 **Chiến Lược Phân Bổ Hạn Mức Kênh (Channel Allocation Strategy):** Hướng dẫn kênh nào nên tập trung tăng ngân sách ads, kênh nào nên dùng để chốt đơn AOV cao.
3. 📦 **Đòn Bẩy Sản Phẩm & Giải Phóng Vốn Tồn Kho (Product & Inventory Leverage):** Chiến lược bán kèm (Cross-sell/Bundle) giữa sản phẩm Best-seller và hàng tồn kho để vừa thu hồi vốn vừa đóng góp vào doanh thu mục tiêu.
4. 🚀 **Lộ Trình Hành Động 4 Tuần (4-Week Step-by-Step Action Roadmap):**
   - **Tuần 1 (Khởi động & Tái kích hoạt):** Hành động với tệp khách cũ RFM và chuẩn bị kho hàng.
   - **Tuần 2 (Tăng tốc & Kích cầu Combo):** Chiến dịch marketing đa kênh và gói combo kích AOV.
   - **Tuần 3 (Đợt sóng Mega Sale giữa kỳ):** Khung giờ vàng Flash sale và đẩy mạnh kênh TikTok/Shopee.
   - **Tuần 4 (Nước rút & Hoàn tất KPI):** Chăm sóc khách VIP, gọi lại giỏ hàng bỏ quên và đánh giá cán đích.
5. 🛡️ **Quản Trị Rủi Ro & Vòng Bảo Vệ An Toàn (Guardrails):** Cảnh báo tỷ lệ hủy đơn và nguyên tắc không giảm giá dưới giá vốn (COGS).
</user_prompt>
"""

        ai_text = generate_ai_response(prompt, system_instruction)

        conn = get_db_connection()
        cursor = conn.cursor()
        log_id = execute_insert_and_get_id(cursor, """
            INSERT INTO ai_strategy_logs (title, strategy_type, user_prompt, ai_response, metrics_context, created_by)
            VALUES (?, 'goal_plan', ?, ?, ?, ?)
        """, (
            f"Kế Hoạch Phân Bổ Mục Tiêu Doanh Thu: {target_revenue:,.0f} VNĐ",
            f"Mục tiêu {target_revenue:,.0f} VNĐ trong {days} ngày (Tăng trưởng: {growth_rate:+.1f}%)",
            ai_text,
            json.dumps({
                "targetRevenue": target_revenue,
                "baselineRevenue": baseline_rev,
                "growthRate": growth_rate,
                "requiredOrders": required_orders,
                "targetAov": target_aov,
                "dailyTarget": daily_target,
                "channelQuotas": channel_quotas
            }, ensure_ascii=False),
            user_id
        ))
        conn.commit()
        conn.close()

        return {
            "id": log_id,
            "title": f"Kế Hoạch Phân Bổ Mục Tiêu Doanh Thu: {target_revenue:,.0f} VNĐ",
            "targetRevenue": target_revenue,
            "baselineRevenue": baseline_rev,
            "growthRate": growth_rate,
            "requiredOrders": required_orders,
            "targetAov": target_aov,
            "dailyTarget": daily_target,
            "days": days,
            "channelQuotas": channel_quotas,
            "content": ai_text,
            "isLiveAI": is_ai_ready,
            "model": GEMINI_MODEL
        }

    @staticmethod
    def chat_copilot(user_query: str, history: list | None = None, analytics_user_id: int | None = None, chat_user_id: int | None = None, user_id: int | None = None, user_role: str = "admin") -> dict:
        # Tương thích ngược: nếu truyền user_id cũ
        if chat_user_id is None and user_id is not None:
            chat_user_id = user_id
        if analytics_user_id is None and user_id is not None:
            analytics_user_id = user_id

        role_clean = (user_role or "user").lower()
        is_staff = role_clean in ("sales", "user")
        kpis = AnalyticsService.get_kpis(60, user_id=analytics_user_id)

        def tool_get_kpis(days: int = 30) -> dict:
            """Lấy chỉ số KPI tổng quan (doanh thu, lợi nhuận gộp, số đơn, AOV, tỷ lệ hủy) trong `days` ngày gần nhất (7..365)."""
            safe_days = max(1, min(int(days or 30), 365))
            return AnalyticsService.get_kpis(safe_days, user_id=analytics_user_id)

        def tool_get_channels(days: int = 60) -> list:
            """Lấy doanh thu và số đơn hàng theo từng kênh bán lẻ (Shopee, TikTok Shop, Cửa hàng trực tiếp, Website)."""
            safe_days = max(1, min(int(days or 60), 365))
            return AnalyticsService.get_channel_breakdown(safe_days, user_id=analytics_user_id)

        def tool_get_products_and_inventory(limit: int = 8, stock_threshold: int = 40) -> dict:
            """Tra cứu Top sản phẩm bán chạy nhất và các sản phẩm sắp hết / tồn kho dưới ngưỡng."""
            safe_limit = max(1, min(int(limit or 8), 25))
            safe_thresh = max(1, min(int(stock_threshold or 40), 500))
            top_products = AnalyticsService.get_top_products(safe_limit, user_id=analytics_user_id)
            alerts = AnalyticsService.get_inventory_alerts(safe_thresh, user_id=analytics_user_id)
            if is_staff:
                for p in top_products:
                    p.pop("cost_price", None)
                    p.pop("total_profit", None)
                for a in alerts:
                    a.pop("cost_price", None)
            return {"top_products": top_products, "inventory_alerts": alerts}

        def tool_get_rfm_summary() -> dict:
            """Lấy thống kê phân khúc khách hàng RFM (VIP, Loyal, Potential, At-Risk, New). Chỉ khả dụng cho Admin/Manager."""
            if is_staff:
                return {"error": "Tài khoản nhân viên/người dùng không có quyền xem báo cáo phân khúc RFM toàn hệ thống."}
            data = AnalyticsService.get_customer_segments(user_id=analytics_user_id)
            return {"segments": data.get("segments", []), "topCustomers": (data.get("topCustomers") or [])[:5]}

        system_instruction = f"""
Bạn là Trợ lý AI Phân tích Doanh thu & Tối ưu Chiến lược (AI Business Copilot).
Số liệu tổng quan 60 ngày gần nhất của phạm vi hiện tại:
- Tổng doanh thu: {kpis['totalRevenue']:,.0f} VNĐ
- Lợi nhuận gộp: {kpis['grossProfit']:,.0f} VNĐ ({kpis['profitMargin']}%)
- Đơn hàng: {kpis['totalOrders']} đơn ({kpis['completedOrders']} thành công)
- AOV: {kpis['aov']:,.0f} VNĐ

<rules>
- Luôn gọi các công cụ (tools) được cung cấp để tra cứu số liệu chi tiết theo kênh, sản phẩm, tồn kho hoặc RFM trước khi trả lời câu hỏi chuyên sâu.
- Chỉ trả lời dựa trên số liệu thực tế nhận được từ context hoặc tools; không bịa đặt con số.
- Trả lời ngắn gọn, mạch lạc bằng tiếng Việt, xưng hô lịch thiệp.
</rules>
"""

        history_text = ""
        if history:
            for item in history[-4:]:
                history_text += f"{item.get('sender', 'user')}: {item.get('message', '')}\n"

        prompt = f"""
<history>
{history_text}
</history>
<user_prompt>
{user_query}
</user_prompt>
"""

        copilot_tools = [tool_get_kpis, tool_get_channels, tool_get_products_and_inventory, tool_get_rfm_summary]
        try:
            ai_text = generate_ai_response(prompt, system_instruction, tools=copilot_tools)
        except Exception:
            # Fallback nếu model hoặc quota không hỗ trợ tools ở thời điểm gọi
            ai_text = generate_ai_response(prompt, system_instruction)

        # Lưu tin nhắn vào CSDL theo tài khoản người dùng
        if chat_user_id:
            try:
                conn = get_db_connection()
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO ai_chat_messages (user_id, sender, message) VALUES (?, 'user', ?)",
                    (chat_user_id, user_query)
                )
                cur.execute(
                    "INSERT INTO ai_chat_messages (user_id, sender, message) VALUES (?, 'assistant', ?)",
                    (chat_user_id, ai_text)
                )
                conn.commit()
                conn.close()
            except Exception as e:
                import sys
                print(f"⚠️ [Chat History] Lỗi khi lưu vào CSDL: {e}", file=sys.stderr)

        return {
            "reply": ai_text,
            "isLiveAI": is_ai_ready,
            "model": GEMINI_MODEL
        }

    @staticmethod
    def get_chat_history(user_id: int, limit: int = 100) -> list:
        if not user_id:
            return []
        try:
            from backend.config.db import DB_TYPE
            conn = get_db_connection()
            cur = conn.cursor()
            if DB_TYPE == "mssql":
                cur.execute("""
                    SELECT TOP (?) id, sender, message, created_at
                    FROM ai_chat_messages
                    WHERE user_id = ?
                    ORDER BY id ASC
                """, (limit, user_id))
            else:
                cur.execute("""
                    SELECT id, sender, message, created_at
                    FROM ai_chat_messages
                    WHERE user_id = ?
                    ORDER BY id ASC
                    LIMIT ?
                """, (user_id, limit))
            rows = [dict(r) for r in cur.fetchall()]
            conn.close()
            return rows
        except Exception as e:
            import sys
            print(f"⚠️ [Chat History] Lỗi lấy lịch sử chat: {e}", file=sys.stderr)
            return []

    @staticmethod
    def clear_chat_history(user_id: int) -> bool:
        if not user_id:
            return False
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("DELETE FROM ai_chat_messages WHERE user_id = ?", (user_id,))
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            import sys
            print(f"⚠️ [Chat History] Lỗi xóa lịch sử chat: {e}", file=sys.stderr)
            return False

    @staticmethod
    def get_strategy_history(limit: int = 10, user_id: int | None = None) -> list:
        from backend.config.db import DB_TYPE
        conn = get_db_connection()
        cursor = conn.cursor()
        if user_id:
            if DB_TYPE == "mssql":
                cursor.execute("""
                    SELECT id, title, strategy_type, ai_response, created_at
                    FROM ai_strategy_logs
                    WHERE created_by = ?
                    ORDER BY id DESC
                    OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY
                """, (user_id, limit))
            else:
                cursor.execute("""
                    SELECT id, title, strategy_type, ai_response, created_at
                    FROM ai_strategy_logs
                    WHERE created_by = ?
                    ORDER BY id DESC
                    LIMIT ? OFFSET 0
                """, (user_id, limit))
        else:
            if DB_TYPE == "mssql":
                cursor.execute("""
                    SELECT id, title, strategy_type, ai_response, created_at
                    FROM ai_strategy_logs
                    ORDER BY id DESC
                    OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY
                """, (limit,))
            else:
                cursor.execute("""
                    SELECT id, title, strategy_type, ai_response, created_at
                    FROM ai_strategy_logs
                    ORDER BY id DESC
                    LIMIT ? OFFSET 0
                """, (limit,))
        rows = [dict(r) for r in cursor.fetchall()]
        conn.close()
        return rows

    @staticmethod
    def generate_marketing_campaign(product_data: dict, target_audience: str | None = None, campaign_goal: str | None = "sales_boost", tone: str | None = "trendy") -> dict:
        product_name = product_data.get("name", "Sản phẩm")
        category = product_data.get("category", "Bán lẻ")
        price = product_data.get("price", 0)
        stock = product_data.get("stock_quantity", 0)
        desc = product_data.get("description", "")
        
        goal_labels = {
            "sales_boost": "Tăng tốc doanh số bán hàng, kích thích khách chốt đơn ngay lập tức",
            "clearance": "Xả hàng tồn kho nhanh, giảm giá sốc có giới hạn thời gian",
            "brand_launch": "Ra mắt sản phẩm mới, xây dựng độ nhận diện thương hiệu và sự hào hứng"
        }
        goal_desc = goal_labels.get(campaign_goal or "sales_boost", goal_labels["sales_boost"])
        
        tone_labels = {
            "trendy": "Hài hước, bắt trend TikTok Gen Z, câu từ dí dỏm, năng động",
            "expert": "Chuyên gia uy tín, chuyên sâu, phân tích lợi ích khoa học, đáng tin cậy",
            "fomo": "Gấp gáp, kích thích tâm lý sợ bỏ lỡ cơ hội (FOMO), khan hiếm số lượng",
            "storytelling": "Kể chuyện cảm xúc, đồng cảm sâu sắc với khó khăn của khách hàng"
        }
        tone_desc = tone_labels.get(tone or "trendy", tone_labels["trendy"])
        
        system_instruction = (
            "Bạn là Giám đốc Sáng tạo và Chuyên gia Marketing Đa kênh (TikTok Shop, Facebook Ads, E-commerce). "
            "Nhiệm vụ của bạn là tạo ra một gói chiến dịch truyền thông hoàn chỉnh, cuốn hút và chuyển đổi đơn hàng cao. "
            "BẮT BUỘC trả về định dạng JSON thuần túy theo schema yêu cầu, không kèm giải thích ngoài JSON."
        )

        prompt = f"""
Hãy tạo gói chiến dịch Marketing & Kịch bản TikTok Shop cho sản phẩm sau:
- Tên sản phẩm: {product_name}
- Danh mục ngành hàng: {category}
- Giá bán niêm yết: {price:,.0f} VNĐ
- Tồn kho khả dụng: {stock} sản phẩm
- Mô tả / Đặc tính: {desc or 'Sản phẩm chất lượng cao, thiết kế hiện đại, được khách hàng tin dùng'}
- Đối tượng khách hàng mục tiêu: {target_audience or 'Khách hàng trẻ, nhân viên văn phòng, học sinh sinh viên'}
- Mục tiêu chiến dịch: {goal_desc}
- Tông giọng truyền thông: {tone_desc}

Yêu cầu định dạng JSON trả về chính xác như sau:
{{
  "campaign_title": "Tên chiến dịch ngắn gọn, hấp dẫn",
  "selling_points": ["Đặc điểm nổi bật 1", "Đặc điểm nổi bật 2", "Đặc điểm nổi bật 3"],
  "video_script": {{
    "duration": "30 giây",
    "music_vibe": "Gợi ý thể loại nhạc nền thịnh hành phù hợp",
    "hook_technique": "Tên kỹ thuật Hook 3 giây đầu",
    "scenes": [
      {{
        "time": "0s - 3s (HOOK)",
        "visual": "Gợi ý góc quay, hành động nhân vật, cảnh mở đầu",
        "voiceover": "Câu thoại mở đầu giật gân, chặn ngón tay người xem",
        "text_overlay": "Chữ to nổi bật trên màn hình kèm icon"
      }},
      {{
        "time": "4s - 12s (NỖI ĐAU / VẤN ĐỀ)",
        "visual": "Góc quay thể hiện vấn đề hoặc sự bất tiện thường ngày",
        "voiceover": "Lời thoại xoáy sâu vào nỗi đau khách hàng",
        "text_overlay": "Chữ tóm tắt vấn đề"
      }},
      {{
        "time": "13s - 22s (GIẢI PHÁP & TRẢI NGHIỆM)",
        "visual": "Trình diễn tính năng thực tế của sản phẩm cận cảnh",
        "voiceover": "Lời thoại chứng minh sản phẩm giải quyết triệt để vấn đề",
        "text_overlay": "Chữ nêu ưu điểm vượt trội"
      }},
      {{
        "time": "23s - 30s (KÊU GỌI HÀNH ĐỘNG)",
        "visual": "Nhân vật thỏa mãn, tay chỉ góc trái màn hình nơi có Giỏ Hàng Vàng",
        "voiceover": "Lời kêu gọi hành động gấp gáp, thúc giục bấm giỏ hàng săn deal",
        "text_overlay": "Ưu đãi + Mũi tên chỉ giỏ hàng 👇"
      }}
    ]
  }},
  "social_ad": {{
    "headline": "Tiêu đề bài viết Facebook/Instagram giật tít, thu hút",
    "body": "Nội dung bài viết quảng cáo chuẩn công thức AIDA (Attention - Interest - Desire - Action) kèm emoji sinh động và thông tin giá/ưu đãi",
    "call_to_action": "Mua Ngay / Nhận Ưu Đãi",
    "hashtags": ["#Tag1", "#Tag2", "#Tag3", "#Tag4", "#Tag5"]
  }},
  "seo_pack": {{
    "shopee_title": "Tiêu đề sản phẩm chuẩn SEO Shopee/TikTok Shop dưới 120 ký tự",
    "keywords": ["từ khóa 1", "từ khóa 2", "từ khóa 3", "từ khóa 4"]
  }}
}}
"""
        raw_response = generate_ai_response(prompt, system_instruction=system_instruction, response_mime_type="application/json")
        clean_text = raw_response.strip()
        if clean_text.startswith("```json"):
            clean_text = clean_text[7:]
        if clean_text.startswith("```"):
            clean_text = clean_text[3:]
        if clean_text.endswith("```"):
            clean_text = clean_text[:-3]
        clean_text = clean_text.strip()
        
        try:
            data = json.loads(clean_text)
            if "video_script" in data and isinstance(data["video_script"], dict):
                vs = data["video_script"]
                if "scenes" in vs and "storyboard" not in vs:
                    vs["storyboard"] = vs["scenes"]
                if "hook_technique" in vs and "hook_type" not in vs:
                    vs["hook_type"] = vs["hook_technique"]
            if "social_ad" in data and isinstance(data["social_ad"], dict):
                sa = data["social_ad"]
                if "body" in sa and "primary_text" not in sa:
                    sa["primary_text"] = sa["body"]
            if "seo_pack" in data and isinstance(data["seo_pack"], dict):
                sp = data["seo_pack"]
                if "keywords" in sp and "target_keywords" not in sp:
                    sp["target_keywords"] = sp["keywords"]
                if "hashtags" not in sp and "social_ad" in data and isinstance(data["social_ad"], dict) and "hashtags" in data["social_ad"]:
                    sp["hashtags"] = data["social_ad"]["hashtags"]
            return data
        except Exception:
            return {
                "campaign_title": f"Chiến dịch đột phá doanh số: {product_name}",
                "selling_points": ["Chất lượng cao cấp", "Giá thành tối ưu", "Hỗ trợ bảo hành uy tín"],
                "video_script": {
                    "duration": "30 giây",
                    "music_vibe": "Trending Trap / Phonk beat sôi động",
                    "hook_technique": "Câu hỏi gây tò mò",
                    "scenes": [
                        {
                            "time": "0s - 3s (HOOK)",
                            "visual": "Cận cảnh sản phẩm với ánh sáng đẹp mắt",
                            "voiceover": f"Bạn đang tìm kiếm {product_name} vừa bền vừa đẹp?",
                            "text_overlay": f"CỰC PHẨM {product_name.upper()} 🔥"
                        },
                        {
                            "time": "4s - 12s (PAIN POINT)",
                            "visual": "Minh họa sự bất tiện khi dùng các sản phẩm thông thường",
                            "voiceover": "Đừng để những sản phẩm kém chất lượng làm lãng phí tiền bạc của bạn.",
                            "text_overlay": "Đừng lãng phí tiền! ❌"
                        },
                        {
                            "time": "13s - 22s (SOLUTION)",
                            "visual": "Trình diễn các tính năng độc đáo của sản phẩm trên tay",
                            "voiceover": f"Với {product_name}, mọi vấn đề được giải quyết nhanh gọn và êm ái.",
                            "text_overlay": "GIẢI PHÁP HOÀN HẢO ✅"
                        },
                        {
                            "time": "23s - 30s (CALL TO ACTION)",
                            "visual": "Người dùng cười tươi chỉ vào giỏ hàng vàng",
                            "voiceover": "Bấm ngay vào giỏ hàng bên dưới để nhận voucher giảm giá hôm nay nhé!",
                            "text_overlay": "BẤM GIỎ HÀNG NGAY 👇"
                        }
                    ]
                },
                "social_ad": {
                    "headline": f"🔥 BÙNG NỔ ƯU ĐÃI: {product_name.upper()} CHÍNH HÃNG!",
                    "body": f"✨ Bạn đang tìm kiếm {product_name} hoàn hảo cho nhu cầu hàng ngày?\n\n👉 Giá ưu đãi độc quyền chỉ {price:,.0f} VNĐ hôm nay!\n\nSố lượng có hạn, nhanh tay đặt hàng ngay!",
                    "call_to_action": "Bấm Mua Ngay",
                    "hashtags": [f"#{category.replace(' ', '')}", "#TikTokShop", "#SaleHot", "#Review"]
                },
                "seo_pack": {
                    "shopee_title": f"{product_name} Chính Hãng Cao Cấp Giá Tốt",
                    "keywords": [product_name.lower(), category.lower()]
                }
            }

