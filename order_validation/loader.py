"""Read raw records from CSV or JSON files."""
from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import Any, Callable

from .models import EXTRA_KEY, FIELDS, RawRecord

log = logging.getLogger(__name__)


class LoadError(Exception):
    """Raised when the input file cannot be read or has an unusable structure."""


def _to_text(value: Any) -> str:
    """Convert any parsed cell/JSON value to text ('' for missing)."""
    return "" if value is None else str(value)


def _check_headers(headers: list[str], filename: str) -> None:
    """Ensure the CSV header row contains exactly the expected columns."""
    missing = [name for name in FIELDS if name not in headers]
    unexpected = [name for name in headers if name not in FIELDS]
    duplicated = sorted({name for name in headers if headers.count(name) > 1})
    problems = []
    if missing:
        problems.append(f"missing column(s): {', '.join(missing)}")
    if unexpected:
        problems.append(f"unexpected column(s): {', '.join(unexpected)}")
    if duplicated:
        problems.append(f"duplicated column(s): {', '.join(duplicated)}")
    if problems:
        raise LoadError(
            f"'{filename}' has an invalid header row ({'; '.join(problems)}). "
            f"Expected: {', '.join(FIELDS)}"
        )


def read_csv(path: Path) -> list[RawRecord]:
    """Read a CSV file into raw records (row numbers start at 1 after the header)."""
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, restkey=EXTRA_KEY, restval="")
        headers = reader.fieldnames
        if not headers:
            raise LoadError(f"'{path.name}' is empty: no header row found.")
        reader.fieldnames = [name.strip() for name in headers]
        _check_headers(reader.fieldnames, path.name)

        records: list[RawRecord] = []
        for index, row in enumerate(reader, start=1):
            data = {name: _to_text(row.get(name)) for name in FIELDS}
            if row.get(EXTRA_KEY):
                data[EXTRA_KEY] = "|".join(row[EXTRA_KEY])
            records.append(RawRecord(index, data))
    return records


def read_json(path: Path) -> list[RawRecord]:
    """Read a JSON file containing a list of order objects."""
    with path.open("r", encoding="utf-8") as handle:
        try:
            payload = json.load(handle)
        except json.JSONDecodeError as exc:
            raise LoadError(
                f"'{path.name}' is not valid JSON: {exc.msg} "
                f"(line {exc.lineno}, column {exc.colno})."
            ) from exc

    if not isinstance(payload, list):
        raise LoadError(f"'{path.name}' must contain a JSON list of objects at the top level.")

    records: list[RawRecord] = []
    for index, item in enumerate(payload, start=1):
        if isinstance(item, dict):
            data = {name: _to_text(item.get(name)) for name in FIELDS}
        else:
            log.warning("Row %d is not a JSON object; it will be rejected.", index)
            data = {name: "" for name in FIELDS}
        records.append(RawRecord(index, data))
    return records


READERS: dict[str, Callable[[Path], list[RawRecord]]] = {
    ".csv": read_csv,
    ".json": read_json,
}


def load_records(path: str | Path) -> list[RawRecord]:
    """Pick a reader by file extension and return raw records.

    Raises LoadError with a friendly message for any problem with the file.
    """
    path = Path(path)
    if not path.exists():
        raise LoadError(f"Input file not found: {path}")
    if not path.is_file():
        raise LoadError(f"Input path is not a file: {path}")

    reader = READERS.get(path.suffix.lower())
    if reader is None:
        supported = ", ".join(sorted(READERS))
        raise LoadError(f"Unsupported file type '{path.suffix}'. Supported types: {supported}")

    try:
        if path.stat().st_size == 0:
            raise LoadError(f"'{path.name}' is empty.")
        records = reader(path)
    except UnicodeDecodeError as exc:
        raise LoadError(f"'{path.name}' is not valid UTF-8 text.") from exc
    except csv.Error as exc:
        raise LoadError(f"'{path.name}' is malformed CSV: {exc}") from exc
    except OSError as exc:
        raise LoadError(f"Could not read '{path}': {exc.strerror or exc}") from exc

    if not records:
        raise LoadError(f"'{path.name}' contains no data rows.")
    return records
