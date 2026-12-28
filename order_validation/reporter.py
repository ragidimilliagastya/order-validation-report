"""Render and write reports (txt / md / json) and the rejected-records CSV."""
from __future__ import annotations

import csv
import json
from decimal import Decimal
from pathlib import Path
from typing import Any, Sequence

from .models import FIELDS, InvalidRecord, ValidationResult

REPORT_TITLE = "Order Validation Report"
FORMATS = ("txt", "md", "json")


def money_text(value: Any) -> str:
    """Format a number as 1,234.50."""
    return f"{Decimal(str(value)):,.2f}"


def build_report(
    summary: dict[str, Any], result: ValidationResult, input_name: str, generated_at: str
) -> dict[str, Any]:
    """Assemble one dictionary that every renderer works from."""
    return {
        "title": REPORT_TITLE,
        "generated_at": generated_at,
        "input_file": input_name,
        "summary": summary["overview"],
        "by_status": summary["by_status"],
        "top_customers": summary["top_customers"],
        "error_frequency": summary["error_frequency"],
        "invalid_records": [
            {
                "row": item.record.row,
                "order_id": item.record.data.get("order_id", "").strip(),
                "errors": [{"field": e.field, "message": e.message} for e in item.errors],
            }
            for item in result.invalid_records
        ],
    }


# ---------- shared table pieces ----------

def _summary_rows(report: dict[str, Any]) -> list[tuple[str, str]]:
    s = report["summary"]
    return [
        ("Total records read", str(s["total_records"])),
        ("Valid records", str(s["valid_count"])),
        ("Invalid records", str(s["invalid_count"])),
        ("Validity rate", f"{s['validity_rate']}%"),
        ("Revenue (valid, non-cancelled)", money_text(s["total_revenue"])),
        ("Average order value", money_text(s["average_order_value"])),
    ]


def _status_table(report: dict[str, Any]) -> tuple[list[str], list[list[str]]]:
    rows = [[r["status"], str(r["orders"]), money_text(r["revenue"])] for r in report["by_status"]]
    return ["Status", "Orders", "Revenue"], rows


def _customer_table(report: dict[str, Any]) -> tuple[list[str], list[list[str]]]:
    rows = [
        [str(i), r["customer"], str(r["orders"]), money_text(r["revenue"])]
        for i, r in enumerate(report["top_customers"], start=1)
    ]
    return ["Rank", "Customer", "Orders", "Revenue"], rows


def _error_table(report: dict[str, Any]) -> tuple[list[str], list[list[str]]]:
    rows = [[r["field"], str(r["count"])] for r in report["error_frequency"]]
    return ["Field", "Errors"], rows


def _record_label(item: dict[str, Any]) -> str:
    return f"Row {item['row']}" + (f" ({item['order_id']})" if item["order_id"] else " (no order_id)")


# ---------- text ----------

def format_text_table(headers: list[str], rows: list[list[str]], right: Sequence[int] = ()) -> list[str]:
    """Render an aligned plain-text table; `right` lists right-aligned column indexes."""
    grid = [headers] + rows
    widths = [max(len(row[i]) for row in grid) for i in range(len(headers))]

    def line(row: list[str]) -> str:
        cells = [c.rjust(widths[i]) if i in right else c.ljust(widths[i]) for i, c in enumerate(row)]
        return "  " + "  ".join(cells).rstrip()

    return [line(headers), "  " + "  ".join("-" * w for w in widths)] + [line(r) for r in rows]


def render_txt(report: dict[str, Any]) -> str:
    """Render the report as plain text."""
    title = report["title"]
    lines = [title, "=" * len(title), f"Generated : {report['generated_at']}", f"Input file: {report['input_file']}", ""]

    lines += ["SUMMARY", "-------"]
    label_width = max(len(k) for k, _ in _summary_rows(report))
    lines += [f"  {k.ljust(label_width)} : {v}" for k, v in _summary_rows(report)]

    for heading, (headers, rows), right in (
        ("BY STATUS", _status_table(report), (1, 2)),
        ("TOP CUSTOMERS BY REVENUE", _customer_table(report), (0, 2, 3)),
        ("MOST COMMON VALIDATION ERRORS", _error_table(report), (1,)),
    ):
        lines += ["", heading, "-" * len(heading)]
        lines += format_text_table(headers, rows, right) if rows else ["  None"]

    invalid = report["invalid_records"]
    heading = f"INVALID RECORDS ({len(invalid)})"
    lines += ["", heading, "-" * len(heading)]
    if not invalid:
        lines.append("  None")
    for item in invalid:
        lines.append(f"  {_record_label(item)}")
        lines += [f"    - {e['field']}: {e['message']}" for e in item["errors"]]
    return "\n".join(lines) + "\n"


# ---------- markdown ----------

def _md_cell(text: str) -> str:
    return text.replace("|", "\\|")


def format_md_table(headers: list[str], rows: list[list[str]]) -> list[str]:
    """Render a Markdown table."""
    out = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    out += ["| " + " | ".join(_md_cell(c) for c in row) + " |" for row in rows]
    return out


def render_md(report: dict[str, Any]) -> str:
    """Render the report as Markdown."""
    lines = [
        f"# {report['title']}", "",
        f"- **Generated:** {report['generated_at']}",
        f"- **Input file:** `{report['input_file']}`", "",
        "## Summary", "",
    ]
    lines += format_md_table(["Metric", "Value"], [list(r) for r in _summary_rows(report)])

    for heading, (headers, rows) in (
        ("By status", _status_table(report)),
        ("Top customers by revenue", _customer_table(report)),
        ("Most common validation errors", _error_table(report)),
    ):
        lines += ["", f"## {heading}", ""]
        lines += format_md_table(headers, rows) if rows else ["_None_"]

    invalid = report["invalid_records"]
    lines += ["", f"## Invalid records ({len(invalid)})", ""]
    if not invalid:
        lines.append("_None_")
    for item in invalid:
        lines.append(f"- **{_record_label(item)}**")
        lines += [f"  - `{e['field']}`: {e['message']}" for e in item["errors"]]
    return "\n".join(lines) + "\n"


# ---------- json ----------

def _json_default(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    raise TypeError(f"Cannot serialise {type(value).__name__}")


def render_json(report: dict[str, Any]) -> str:
    """Render the report as pretty-printed JSON."""
    return json.dumps(report, indent=2, default=_json_default) + "\n"


# ---------- files and console ----------

RENDERERS = {"txt": render_txt, "md": render_md, "json": render_json}


def write_report(report: dict[str, Any], fmt: str, output_dir: Path) -> Path:
    """Write the report to <output_dir>/report.<fmt>, creating the folder if needed."""
    if fmt not in RENDERERS:
        raise ValueError(f"Unsupported format '{fmt}'. Choose from: {', '.join(FORMATS)}")
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"report.{fmt}"
    path.write_text(RENDERERS[fmt](report), encoding="utf-8")
    return path


def write_rejected_csv(invalid_records: Sequence[InvalidRecord], output_dir: Path) -> Path:
    """Write rejected rows (original data + errors) to <output_dir>/rejected_records.csv."""
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "rejected_records.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["row", *FIELDS, "errors"])
        writer.writeheader()
        for item in invalid_records:
            row = {name: item.record.data.get(name, "") for name in FIELDS}
            row["row"] = item.record.row
            row["errors"] = "; ".join(str(e) for e in item.errors)
            writer.writerow(row)
    return path


def render_console_summary(report: dict[str, Any]) -> str:
    """Short summary printed to the terminal."""
    s = report["summary"]
    lines = [
        report["title"],
        f"Input: {report['input_file']}",
        f"Records: {s['total_records']} read | {s['valid_count']} valid | "
        f"{s['invalid_count']} invalid ({s['validity_rate']}% valid)",
        f"Revenue: {money_text(s['total_revenue'])} across {s['revenue_order_count']} orders "
        f"(average {money_text(s['average_order_value'])})",
    ]
    if report["top_customers"]:
        lines.append("Top customers:")
        lines += [
            f"  {i}. {c['customer']} - {money_text(c['revenue'])}"
            for i, c in enumerate(report["top_customers"], start=1)
        ]
    if report["error_frequency"]:
        top = ", ".join(f"{e['field']} ({e['count']})" for e in report["error_frequency"][:3])
        lines.append(f"Most common errors: {top}")
    return "\n".join(lines)
