# Order Validation Report

A small, dependency-free Python app (3.10+) that reads customer orders from CSV or JSON, validates every record, summarizes the results, and exports a clear report plus a file of rejected rows.

## Submission scope

**This repository submits the Order Validation Report Python CLI only.**
Pennywise is a separate Personal Finance Tracker project, now maintained in its
[own repository](https://github.com/ragidimilliagastya/personal-finance-tracker).
Use that link when submitting the finance project. Older commits here contain the
previous finance subfolder; the current branch intentionally separates the projects.

## Project structure

The files below are relative to the repository root (there is no extra outer Python package folder):

```text
.
|-- .github/workflows/tests.yml  Tests and installed-CLI check
|-- order_validation/           Installable Python package
|   |-- __init__.py
|   |-- __main__.py             python -m order_validation
|   |-- main.py                 argparse CLI and pipeline
|   |-- models.py               Order and validation dataclasses
|   |-- loader.py               CSV/JSON input
|   |-- validator.py            Field and record validation
|   |-- summarizer.py           Summary calculations
|   `-- reporter.py             TXT/Markdown/JSON and rejection exports
|-- main.py                     Backward-compatible script launcher
|-- pyproject.toml              Package and order-report command definition
|-- test_app.py                 34 core tests
|-- test_packaging.py           2 cross-directory CLI regression tests
|-- sample_orders.csv           24 rows: 13 valid, 11 invalid
|-- .gitignore
`-- README.md
```

## Install once; run from any folder

The application has no runtime dependencies. Installing it uses pip/setuptools to
register the package and its console command. From the repository root:

```bash
python -m venv .venv
# Activate: .venv\Scripts\Activate.ps1 (PowerShell), or source .venv/bin/activate (Linux/macOS)
python -m pip install .
```

With that environment active, change to any directory and run either command:

```bash
order-report /absolute/path/to/sample_orders.csv --format json --output-dir reports
python -m order_validation /absolute/path/to/sample_orders.csv --format md
```

On Windows, quote full paths containing spaces. Without activation, use the full
path to `.venv/Scripts/order-report.exe` or `.venv/Scripts/python.exe`.
Input/output paths resolve against the current working directory, not the source
folder. The absolute script launcher also works without installation:

```bash
python /absolute/path/to/repository/main.py /absolute/path/to/sample_orders.csv
```

## Run it

```bash
python main.py sample_orders.csv                       # txt report in ./output
python main.py sample_orders.csv --format md           # Markdown report
python main.py orders.json --format json --output-dir reports
python main.py orders.csv --strict  # exit 4 if one or more records are invalid
```

| Argument | Meaning |
|---|---|
| `input` | path to a `.csv` or `.json` file |
| `--output-dir` | folder for output files (created if missing; default `output`) |
| `--format` | `txt` (default), `md` or `json` |
| `--strict` | return exit code `4` when any record is invalid (default remains exit `0`) |

Outputs: `report.<format>` and `rejected_records.csv` (the `row` number, the original fields, and an `errors` column).

Exit codes: `0` success, `1` input problem (missing/unreadable/empty/unsupported/malformed file or bad CSV headers), `2` bad command-line arguments, `3` output could not be written, `4` invalid records when `--strict` is used. By default invalid records are reported and the run exits successfully; `--strict` is intended for pipelines and still writes the reports before returning `4`.

## Input format

CSV header (exactly these columns, any order):

```
order_id,customer_name,email,order_date,quantity,unit_price,status
```

JSON: a list of objects with the same keys. Numbers may be JSON numbers or strings.

| Field | Rule |
|---|---|
| order_id | required, unique in the file (later duplicates are rejected) |
| customer_name | required, not blank after trimming |
| email | required, must look like `name@domain.tld` |
| order_date | required, real `YYYY-MM-DD` date, not in the future |
| quantity | required, positive whole number |
| unit_price | required, positive number, at most 2 decimal places; exponent notation (for example `1e3` or `1.25E+2`) is accepted when its numeric value is an exact number of cents |
| status | `pending`, `shipped`, `delivered` or `cancelled` |

Every invalid record lists **all** of its errors (row, field, message).

## Sample console output

```
Order Validation Report
Input: sample_orders.csv
Records: 24 read | 13 valid | 11 invalid (54.2% valid)
Revenue: 2,546.66 across 11 orders (average 231.51)
Top customers:
  1. Dmitri Ivanov - 1,200.00
  2. Bob Smith - 449.48
  3. Sam Wilson - 310.00
Most common errors: order_date (2), order_id (2), quantity (2)

Report written to:   output/report.txt
Rejected rows saved: output/rejected_records.csv
```

Per-row warnings (e.g. `WARNING: Row 7 rejected: email: ...`) go to stderr via `logging`.

## Run the tests

Install the package first as above, then run from the repository root:

```bash
python -m unittest discover -s . -p 'test_*.py' -v
```

## Assumptions

- **Row numbers** count data rows starting at 1, not counting the CSV header.
- **Revenue** = quantity × unit_price over valid, non-cancelled orders. Cancelled orders appear in the status breakdown with 0.00 revenue. **Average order value** divides by the number of those revenue orders.
- **Top customers** are grouped by name, case-insensitively, using revenue orders only.
- **Duplicates:** the first occurrence of an `order_id` stays valid; later ones are rejected.
- **Status** is matched case-insensitively (`SHIPPED` is accepted and stored as `shipped`).
- **Scientific notation:** unit prices accept `e`/`E` exponent notation when the resulting amount is positive and exactly representable to two decimal places; e.g. `1e3` is accepted as 1000, while `1e-3` is rejected for having more than two decimal places.
- A CSV with missing, unexpected or duplicated header columns is rejected as a whole. A CSV row with extra values is rejected as a single invalid record.
- Files must be UTF-8 (a BOM is fine). `rejected_records.csv` is always written, header only when nothing was rejected.
- "Not in the future" is checked against the machine's current date.

## Adapting to a different dataset

1. **Fields and model:** edit `FIELDS` (and `VALID_STATUSES`) and the `Order` dataclass in `order_validation/models.py`.
2. **Rules:** add or change a `validate_<field>()` function in `order_validation/validator.py` (each returns `(parsed_value, error_message_or_None)`) and register it in the `rules` tuple inside `validate_record()`.
3. **Summary:** adjust the functions in `order_validation/summarizer.py`; they only read `Order` objects.
4. **Report:** update the table helpers (`_status_table`, `_customer_table`, ...) in `order_validation/reporter.py`.
5. Update `sample_orders.csv` and the tests to match.
