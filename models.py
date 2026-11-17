"""Data models and shared constants for the order validation app."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

# Columns every input record is expected to have, in report/CSV order.
FIELDS: tuple[str, ...] = (
    "order_id",
    "customer_name",
    "email",
    "order_date",
    "quantity",
    "unit_price",
    "status",
)

VALID_STATUSES: tuple[str, ...] = ("pending", "shipped", "delivered", "cancelled")

# Key used by the loader to flag CSV rows that have more values than headers.
EXTRA_KEY = "__extra__"


@dataclass(frozen=True)
class RawRecord:
    """One unvalidated input record. `row` is the 1-based data row number."""

    row: int
    data: dict[str, str]


@dataclass(frozen=True)
class Order:
    """A fully validated and typed order."""

    row: int
    order_id: str
    customer_name: str
    email: str
    order_date: date
    quantity: int
    unit_price: Decimal
    status: str

    @property
    def total(self) -> Decimal:
        """Order value: quantity * unit price."""
        return self.unit_price * self.quantity


@dataclass(frozen=True)
class FieldError:
    """A single validation problem found in one field of one row."""

    row: int
    field: str
    message: str

    def __str__(self) -> str:
        return f"{self.field}: {self.message}"


@dataclass
class InvalidRecord:
    """A rejected record together with every error found in it."""

    record: RawRecord
    errors: list[FieldError]


@dataclass
class ValidationResult:
    """Outcome of validating a whole file."""

    valid_orders: list[Order] = field(default_factory=list)
    invalid_records: list[InvalidRecord] = field(default_factory=list)

    @property
    def total_records(self) -> int:
        return len(self.valid_orders) + len(self.invalid_records)
