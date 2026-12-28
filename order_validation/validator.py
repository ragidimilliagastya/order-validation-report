"""Field-level and record-level validation rules."""
from __future__ import annotations

import logging
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable, Optional

from .models import (
    EXTRA_KEY,
    VALID_STATUSES,
    FieldError,
    InvalidRecord,
    Order,
    RawRecord,
    ValidationResult,
)

log = logging.getLogger(__name__)

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
INTEGER_PATTERN = re.compile(r"^[+-]?\d+$")
NUMBER_PATTERN = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")
CENT = Decimal("0.01")
MISSING = "required value is missing"

# Every rule returns (parsed_value, error_message). error_message is None when valid.
RuleResult = tuple[Any, Optional[str]]


def validate_order_id(raw: str) -> RuleResult:
    """Order id: required (uniqueness is checked across rows in validate_all)."""
    value = raw.strip()
    return (value, None) if value else (None, MISSING)


def validate_customer_name(raw: str) -> RuleResult:
    """Customer name: required, non-empty after trimming."""
    value = raw.strip()
    return (value, None) if value else (None, MISSING)


def validate_email(raw: str) -> RuleResult:
    """Email: required, must look like name@domain.tld."""
    value = raw.strip()
    if not value:
        return None, MISSING
    if not EMAIL_PATTERN.match(value):
        return None, f"'{value}' is not a valid email address"
    return value, None


def validate_order_date(raw: str, today: date) -> RuleResult:
    """Order date: required, real YYYY-MM-DD date, not in the future."""
    value = raw.strip()
    if not value:
        return None, MISSING
    if not DATE_PATTERN.match(value):
        return None, f"'{value}' must use the YYYY-MM-DD format"
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None, f"'{value}' is not a real calendar date"
    if parsed > today:
        return None, f"{value} is in the future"
    return parsed, None


def validate_quantity(raw: str) -> RuleResult:
    """Quantity: required positive whole number."""
    value = raw.strip()
    if not value:
        return None, MISSING
    if not INTEGER_PATTERN.match(value):
        return None, f"'{value}' must be a whole number"
    number = int(value)
    if number <= 0:
        return None, f"must be a positive integer, got {number}"
    return number, None


def validate_unit_price(raw: str) -> RuleResult:
    """Unit price: required positive decimal, optionally in exponent notation, at most 2 cents."""
    value = raw.strip()
    if not value:
        return None, MISSING
    if not NUMBER_PATTERN.match(value):
        return None, f"'{value}' is not a number"
    try:
        amount = Decimal(value)
    except InvalidOperation:
        return None, f"'{value}' is not a number"
    if amount <= 0:
        return None, f"must be greater than zero, got {value}"
    try:
        has_extra_decimals = amount != amount.quantize(CENT)
    except InvalidOperation:
        return None, f"'{value}' is too large"
    if has_extra_decimals:
        return None, f"'{value}' has more than 2 decimal places"
    return amount, None


def validate_status(raw: str) -> RuleResult:
    """Status: one of the allowed statuses (case-insensitive, stored lowercase)."""
    value = raw.strip().lower()
    if not value:
        return None, MISSING
    if value not in VALID_STATUSES:
        return None, f"'{raw.strip()}' must be one of: {', '.join(VALID_STATUSES)}"
    return value, None


def validate_record(
    record: RawRecord, today: date | None = None
) -> tuple[Optional[Order], list[FieldError]]:
    """Validate every field of one record, collecting ALL errors.

    Returns (Order, []) when valid, or (None, [errors...]) when not.
    """
    today = today or date.today()
    rules = (
        ("order_id", validate_order_id),
        ("customer_name", validate_customer_name),
        ("email", validate_email),
        ("order_date", lambda raw: validate_order_date(raw, today)),
        ("quantity", validate_quantity),
        ("unit_price", validate_unit_price),
        ("status", validate_status),
    )

    values: dict[str, Any] = {}
    errors: list[FieldError] = []
    for name, rule in rules:
        parsed, message = rule(record.data.get(name, ""))
        if message:
            errors.append(FieldError(record.row, name, message))
        else:
            values[name] = parsed

    if record.data.get(EXTRA_KEY):
        errors.append(FieldError(record.row, "row", "has more values than the header has columns"))

    if errors:
        return None, errors
    return Order(row=record.row, **values), []


def _check_duplicate(record: RawRecord, first_seen: dict[str, int]) -> Optional[FieldError]:
    """Return an error if this order_id appeared on an earlier row; else remember it."""
    order_id = record.data.get("order_id", "").strip()
    if not order_id:
        return None
    if order_id in first_seen:
        return FieldError(
            record.row, "order_id", f"duplicate of order_id first seen on row {first_seen[order_id]}"
        )
    first_seen[order_id] = record.row
    return None


def validate_all(records: Iterable[RawRecord], today: date | None = None) -> ValidationResult:
    """Validate all records. One bad record never stops the run."""
    today = today or date.today()
    result = ValidationResult()
    first_seen: dict[str, int] = {}

    for record in records:
        try:
            order, errors = validate_record(record, today)
        except Exception as exc:  # noqa: BLE001 - a bad record must never crash the run
            order, errors = None, [FieldError(record.row, "record", f"unexpected error: {exc}")]

        duplicate = _check_duplicate(record, first_seen)
        if duplicate:
            errors.append(duplicate)

        if errors or order is None:
            log.warning("Row %d rejected: %s", record.row, "; ".join(str(e) for e in errors))
            result.invalid_records.append(InvalidRecord(record, errors))
        else:
            result.valid_orders.append(order)
    return result
