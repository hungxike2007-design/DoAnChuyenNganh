import sqlite3
from contextlib import closing

from backend.modules.ai import gemini_service
from backend.modules.ai.quotas import channel_targets
from backend.modules.dashboard import analytics_service


def test_quotas_round_without_losing_revenue_or_orders():
    channels = [
        {"channel": name, "total_revenue": 100, "completed_count": n, "aov": 100 / n}
        for name, n in (("A", 1), ("B", 2), ("C", 3))
    ]
    result = channel_targets(channels, 1_000_001, 23)
    assert sum(row["targetRevenue"] for row in result) == 1_000_001
    assert sum(row["targetOrders"] for row in result) == 23
    assert [row["targetOrders"] for row in result] == [4, 8, 11]
    assert channel_targets([], 100, 10) == []


def test_optional_marketing_price(monkeypatch):
    monkeypatch.setattr(gemini_service, "generate_ai_response", lambda *args, **kw: "")
    campaign = gemini_service.GeminiService.generate_marketing_campaign(
        {"name": "Áo khoác", "category": None, "price": None}
    )
    assert "Liên hệ" in campaign["social_ad"]["body"]


def test_history_returns_latest_messages_in_conversation_order(tmp_path, monkeypatch):
    db = tmp_path / "chat.sqlite"
    def connect():
        conn = sqlite3.connect(db)
        conn.row_factory = sqlite3.Row
        return conn

    with closing(connect()) as conn:
        conn.executescript("""
            CREATE TABLE ai_chat_messages(id INTEGER PRIMARY KEY, user_id, sender, message, created_at);
            INSERT INTO ai_chat_messages(user_id, message) VALUES (1, 'A'), (1, 'B'), (2, 'C'), (1, 'D');
        """)
    monkeypatch.setattr(gemini_service, "get_db_connection", connect)
    monkeypatch.setattr("backend.config.db.DB_TYPE", "sqlite")
    history = gemini_service.GeminiService.get_chat_history(1, 2)
    assert [row["message"] for row in history] == ["B", "D"]


def test_planning_period_and_completed_orders(monkeypatch):
    service = analytics_service.AnalyticsService
    periods = []

    def kpis(days, user_id=None):
        periods.append(days)
        return dict(totalRevenue=0, grossProfit=0, profitMargin=0, completedOrders=0, aov=0)

    monkeypatch.setattr(service, "get_kpis", kpis)
    monkeypatch.setattr(service, "get_top_products", lambda *a, **kw: [])
    monkeypatch.setattr(service, "get_inventory_alerts", lambda *a, **kw: [])
    monkeypatch.setattr(service, "get_channel_breakdown", lambda *a, **kw: [])
    assert service.get_planning_baseline(30)["baselineDays"] == 30
    assert periods == [30]


def test_channel_revenue_excludes_incomplete_orders(monkeypatch):
    db = sqlite3.connect(":memory:")
    db.row_factory = lambda cursor, row: dict(zip([col[0] for col in cursor.description], row))
    db.executescript("""
        CREATE TABLE orders(id INTEGER PRIMARY KEY, channel, status, net_amount, order_date DEFAULT CURRENT_TIMESTAMP);
        INSERT INTO orders(channel, status, net_amount) VALUES ('Web', 'completed', 300), ('Web', 'cancelled', 100);
    """)
    monkeypatch.setattr(analytics_service, "get_db_connection", lambda: db)
    row = analytics_service.AnalyticsService.get_channel_breakdown(30)[0]
    assert (row["total_revenue"], row["completed_count"], row["order_count"]) == (300, 1, 2)

