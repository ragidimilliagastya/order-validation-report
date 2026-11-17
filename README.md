# Order Validation Report

A small, dependency-free Python app (3.10+) that reads customer orders from CSV or JSON, validates every record, summarizes the results, and exports a clear report plus a file of rejected rows.

## Project structure

```
order_report/
├── main.py             CLI entry point (argparse, logging, exit codes)
├── models.py           Order dataclass, FieldError / InvalidRecord / ValidationResult, constants
├── loader.py           read_csv(), read_json(), load_records() dispatcher by file extension
├── validator.py        one function per field rule, validate_record(), validate_all()
├── summarizer.py       pure functions that compute the summary figures
├── reporter.py         render/write txt, md, json reports and rejected_records.csv
├── test_app.py         unittest suite (31 tests)
├── sample_orders.csv   24 rows: 13 valid, 11 invalid
└── README.md
```

## Run it

```bash
python main.py sample_orders.csv                       # txt report in ./output
python main.py sample_orders.csv --format md           # Markdown report
python main.py orders.json --format json --output-dir reports
```

| Argument | Meaning |
|---|---|
| `input` | path to a `.csv` or `.json` file |
| `--output-dir` | folder for output files (created if missing; default `output`) |
| `--format` | `txt` (default), `md` or `json` |

Outputs: `report.<format>` and `rejected_records.csv` (the `row` number, the original fields, and an `errors` column).

Exit codes: `0` success, `1` input problem (missing/unreadable/empty/unsupported/malformed file or bad CSV headers), `2` bad command-line arguments, `3` output could not be written. Invalid *records* do not cause a non-zero exit; they are reported and the run continues.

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
| unit_price | required, positive number, at most 2 decimal places |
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

From the project folder:

```bash
python -m unittest -v
```

## Assumptions

- **Row numbers** count data rows starting at 1, not counting the CSV header.
- **Revenue** = quantity × unit_price over valid, non-cancelled orders. Cancelled orders appear in the status breakdown with 0.00 revenue. **Average order value** divides by the number of those revenue orders.
- **Top customers** are grouped by name, case-insensitively, using revenue orders only.
- **Duplicates:** the first occurrence of an `order_id` stays valid; later ones are rejected.
- **Status** is matched case-insensitively (`SHIPPED` is accepted and stored as `shipped`).
- A CSV with missing, unexpected or duplicated header columns is rejected as a whole. A CSV row with extra values is rejected as a single invalid record.
- Files must be UTF-8 (a BOM is fine). `rejected_records.csv` is always written, header only when nothing was rejected.
- "Not in the future" is checked against the machine's current date.

## Adapting to a different dataset

1. **Fields and model:** edit `FIELDS` (and `VALID_STATUSES`) and the `Order` dataclass in `models.py`.
2. **Rules:** add or change a `validate_<field>()` function in `validator.py` (each returns `(parsed_value, error_message_or_None)`) and register it in the `rules` tuple inside `validate_record()`.
3. **Summary:** adjust the functions in `summarizer.py`; they only read `Order` objects.
4. **Report:** update the table helpers (`_status_table`, `_customer_table`, ...) in `reporter.py`.
5. Update `sample_orders.csv` and the tests to match.
