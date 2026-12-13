"""Phân bổ số nguyên theo phần dư lớn nhất để bảo toàn tổng chỉ tiêu."""
from math import floor


def _allocate(total: int, weights: list[float]) -> list[int]:
    weight_sum = sum(weights)
    if not weight_sum:
        return [0] * len(weights)
    exact = [total * w / weight_sum for w in weights]
    result = [floor(x) for x in exact]
    priority = sorted(range(len(weights)), key=lambda i: exact[i] - result[i], reverse=True)
    for i in priority[:total - sum(result)]:
        result[i] += 1
    return result


def channel_targets(channels: list[dict], revenue: float, orders: int) -> list[dict]:
    weights = [max(0, ch["total_revenue"]) for ch in channels]
    if not sum(weights):
        return []
    counts = [ch["completed_count"] if weight else 0 for ch, weight in zip(channels, weights)]
    amounts = _allocate(round(revenue), weights)
    quantities = _allocate(orders, counts)
    shares = _allocate(1000, weights)
    return [
        {
            "channel": ch["channel"],
            "sharePercent": shares[i] / 10,
            "targetRevenue": amounts[i],
            "targetOrders": quantities[i],
            "currentAov": ch["aov"],
        }
        for i, ch in enumerate(channels)
    ]
