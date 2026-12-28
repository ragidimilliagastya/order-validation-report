"""Pure functions that turn validation results into summary data."""
from __future__ import annotations

from collections import Counter, defaultdict
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Sequence

from .models import VALID_STATUSES, InvalidRecord, Order, ValidationResult

CENT = Decimal("0.01")
EXCLUDED_STATUS = "cancelled"  # counted in status breakdown, but earns no revenue


def money(value: Decimal) -> Decimal:
    """Round to cents."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def revenue_orders(orders: Sequence[Order]) -> list[Order]:
    """Orders that count towards revenue (valid and not cancelled)."""
    return [order for order in orders if order.status != EXCLUDED_STATUS]


def total_revenue(orders: Sequence[Order]) -> Decimal:
    """Sum of quantity * unit_price over revenue orders."""
    return money(sum((o.total for o in revenue_orders(orders)), Decimal("0")))


def average_order_value(orders: Sequence[Order]) -> Decimal:
    """Total revenue divided by the number of revenue orders (0 if none)."""
    counted = revenue_orders(orders)
    if not counted:
        return Decimal("0.00")
    return money(total_revenue(orders) / len(counted))


def validity_rate(valid_count: int, total_count: int) -> float:
    """Percentage of records that passed validation, to one decimal place."""
    return round(100 * valid_count / total_count, 1) if total_count else 0.0


def breakdown_by_status(orders: Sequence[Order]) -> list[dict[str, Any]]:
    """Order count and revenue per status (cancelled orders contribute 0 revenue)."""
    rows = []
    for status in VALID_STATUSES:
        group = [o for o in orders if o.status == status]
        revenue = Decimal("0") if status == EXCLUDED_STATUS else sum((o.total for o in group), Decimal("0"))
        rows.append({"status": status, "orders": len(group), "revenue": money(revenue)})
    return rows


def top_customers(orders: Sequence[Order], limit: int = 3) -> list[dict[str, Any]]:
    """Customers ranked by revenue (names matched case-insensitively)."""
    totals: dict[str, Decimal] = defaultdict(Decimal)
    counts: Counter[str] = Counter()
    names: dict[str, str] = {}
    for order in revenue_orders(orders):
        key = order.customer_name.casefold()
        names.setdefault(key, order.customer_name)
        totals[key] += order.total
        counts[key] += 1
    ranked = sorted(totals, key=lambda key: (-totals[key], names[key]))[:limit]
    return [
        {"customer": names[key], "orders": counts[key], "revenue": money(totals[key])}
        for key in ranked
    ]


def error_frequency(invalid_records: Sequence[InvalidRecord]) -> list[dict[str, Any]]:
    """Validation errors counted per field, most common first."""
    counts = Counter(error.field for item in invalid_records for error in item.errors)
    ordered = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    return [{"field": name, "count": count} for name, count in ordered]


def summarize(result: ValidationResult) -> dict[str, Any]:
    """Build the full summary used by the reporter."""
    orders = result.valid_orders
    return {
        "overview": {
            "total_records": result.total_records,
            "valid_count": len(orders),
            "invalid_count": len(result.invalid_records),
            "validity_rate": validity_rate(len(orders), result.total_records),
            "revenue_order_count": len(revenue_orders(orders)),
            "total_revenue": total_revenue(orders),
            "average_order_value": average_order_value(orders),
        },
        "by_status": breakdown_by_status(orders),
        "top_customers": top_customers(orders),
        "error_frequency": error_frequency(result.invalid_records),
    }
