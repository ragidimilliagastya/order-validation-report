"""Unit tests. Run from the project folder:  python -m unittest -v"""
import contextlib
import csv
import io
import json
import logging
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest import mock

from order_validation import loader
from order_validation import main as cli
from order_validation import reporter
from order_validation import summarizer
from order_validation import validator
from order_validation.models import RawRecord

TODAY = date(2026, 11, 16)
SAMPLE = Path(__file__).parent / "sample_orders.csv"


def make_record(row: int = 1, **overrides: str) -> RawRecord:
    data = {
        "order_id": "A1", "customer_name": "Ann Lee", "email": "ann@example.com",
        "order_date": "2026-01-01", "quantity": "2", "unit_price": "10.00", "status": "pending",
    }
    data.update(overrides)
    return RawRecord(row, data)


def error_fields(**overrides: str) -> set[str]:
    _, errors = validator.validate_record(make_record(**overrides), TODAY)
    return {e.field for e in errors}


class QuietLogsMixin:
    def setUp(self):
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)


class ValidatorTests(QuietLogsMixin, unittest.TestCase):
    def test_valid_record_becomes_typed_order(self):
        order, errors = validator.validate_record(make_record(status="SHIPPED"), TODAY)
        self.assertEqual(errors, [])
        self.assertEqual(order.quantity, 2)
        self.assertEqual(order.unit_price, Decimal("10.00"))
        self.assertEqual(order.status, "shipped")
        self.assertEqual(order.total, Decimal("20.00"))

    def test_order_id_required(self):
        self.assertEqual(error_fields(order_id="  "), {"order_id"})

    def test_customer_name_required_after_trim(self):
        self.assertEqual(error_fields(customer_name="   "), {"customer_name"})

    def test_email_rules(self):
        for bad in ("", "plain", "a@b", "a b@c.com", "@c.com"):
            self.assertEqual(error_fields(email=bad), {"email"}, bad)

    def test_date_rules(self):
        for bad in ("", "2026-1-5", "05/01/2026", "2026-02-30", "2026-11-17"):
            self.assertEqual(error_fields(order_date=bad), {"order_date"}, bad)
        self.assertEqual(error_fields(order_date="2026-11-16"), set())  # today is allowed

    def test_quantity_rules(self):
        for bad in ("", "0", "-3", "2.5", "abc"):
            self.assertEqual(error_fields(quantity=bad), {"quantity"}, bad)

    def test_price_rules(self):
        for bad in ("", "abc", "0", "-5", "19.999", "$5", "1e-3", "1e999999"):
            self.assertEqual(error_fields(unit_price=bad), {"unit_price"}, bad)
        for good in ("10", "10.5", "10.50", "0.01", "1e3", "1.25E+2"):
            self.assertEqual(error_fields(unit_price=good), set(), good)

    def test_scientific_notation_price_is_exact_decimal(self):
        order, errors = validator.validate_record(make_record(unit_price="1e3"), TODAY)
        self.assertEqual(errors, [])
        self.assertEqual(order.unit_price, Decimal("1E+3"))

    def test_status_rules(self):
        self.assertEqual(error_fields(status="refunded"), {"status"})
        self.assertEqual(error_fields(status=""), {"status"})

    def test_all_errors_are_collected(self):
        _, errors = validator.validate_record(
            make_record(7, email="nope", quantity="-1", status="x"), TODAY
        )
        self.assertEqual({e.field for e in errors}, {"email", "quantity", "status"})
        self.assertTrue(all(e.row == 7 for e in errors))

    def test_duplicate_order_ids(self):
        records = [make_record(1), make_record(2), make_record(3, order_id="B2")]
        result = validator.validate_all(records, TODAY)
        self.assertEqual(len(result.valid_orders), 2)
        self.assertEqual(len(result.invalid_records), 1)
        bad = result.invalid_records[0]
        self.assertEqual(bad.record.row, 2)
        self.assertIn("first seen on row 1", bad.errors[0].message)

    def test_unexpected_exception_does_not_crash_run(self):
        with mock.patch("order_validation.validator.validate_record", side_effect=RuntimeError("boom")):
            result = validator.validate_all([make_record(1), make_record(2, order_id="B")], TODAY)
        self.assertEqual(len(result.invalid_records), 2)
        self.assertEqual(result.invalid_records[0].errors[0].field, "record")


class SummaryTests(QuietLogsMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        records = [
            make_record(1, order_id="A1", customer_name="Ann Lee", quantity="2", unit_price="10.00", status="delivered"),
            make_record(2, order_id="A2", customer_name="ann lee", quantity="1", unit_price="5.50", status="pending"),
            make_record(3, order_id="B1", customer_name="Bob Roy", quantity="3", unit_price="100.00", status="shipped"),
            make_record(4, order_id="C1", customer_name="Cy Dow", quantity="4", unit_price="25.00", status="cancelled"),
            make_record(5, order_id="B1"),  # duplicate -> invalid
        ]
        self.result = validator.validate_all(records, TODAY)
        self.summary = summarizer.summarize(self.result)

    def test_overview(self):
        o = self.summary["overview"]
        self.assertEqual((o["total_records"], o["valid_count"], o["invalid_count"]), (5, 4, 1))
        self.assertEqual(o["validity_rate"], 80.0)
        self.assertEqual(o["revenue_order_count"], 3)
        self.assertEqual(o["total_revenue"], Decimal("325.50"))
        self.assertEqual(o["average_order_value"], Decimal("108.50"))

    def test_by_status(self):
        rows = {r["status"]: r for r in self.summary["by_status"]}
        self.assertEqual(rows["delivered"]["revenue"], Decimal("20.00"))
        self.assertEqual(rows["cancelled"]["orders"], 1)
        self.assertEqual(rows["cancelled"]["revenue"], Decimal("0.00"))

    def test_top_customers_group_case_insensitively_and_skip_cancelled(self):
        top = self.summary["top_customers"]
        self.assertEqual([c["customer"] for c in top], ["Bob Roy", "Ann Lee"])
        self.assertEqual(top[1]["revenue"], Decimal("25.50"))
        self.assertEqual(top[1]["orders"], 2)

    def test_error_frequency(self):
        self.assertEqual(self.summary["error_frequency"], [{"field": "order_id", "count": 1}])

    def test_empty_result_is_safe(self):
        summary = summarizer.summarize(validator.validate_all([], TODAY))
        self.assertEqual(summary["overview"]["validity_rate"], 0.0)
        self.assertEqual(summary["overview"]["average_order_value"], Decimal("0.00"))


class LoaderTests(QuietLogsMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def write(self, name: str, text: str) -> Path:
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path

    def assert_load_error(self, path, fragment: str):
        with self.assertRaises(loader.LoadError) as ctx:
            loader.load_records(path)
        self.assertIn(fragment, str(ctx.exception))

    def test_missing_file(self):
        self.assert_load_error(self.tmp / "nope.csv", "not found")

    def test_directory_is_not_a_file(self):
        self.assert_load_error(self.tmp, "not a file")

    def test_unsupported_extension(self):
        self.assert_load_error(self.write("x.txt", "hello"), "Unsupported")

    def test_empty_files(self):
        self.assert_load_error(self.write("a.csv", ""), "empty")
        self.assert_load_error(self.write("b.json", ""), "empty")
        self.assert_load_error(self.write("c.csv", "order_id,customer_name,email,order_date,quantity,unit_price,status\n"), "no data rows")

    def test_malformed_json(self):
        self.assert_load_error(self.write("a.json", "[{"), "not valid JSON")

    def test_json_must_be_list(self):
        self.assert_load_error(self.write("a.json", '{"a": 1}'), "list of objects")

    def test_csv_missing_and_unexpected_headers(self):
        self.assert_load_error(self.write("a.csv", "order_id,email\n1,x\n"), "missing column")
        header = "order_id,customer_name,email,order_date,quantity,unit_price,status,bonus\n"
        self.assert_load_error(self.write("b.csv", header + "1,a,b,c,d,e,f,g\n"), "unexpected column")

    def test_binary_file_is_reported_as_unreadable(self):
        path = self.tmp / "bin.csv"
        path.write_bytes(b"\xff\xfe\x00\x80\x81")
        self.assert_load_error(path, "UTF-8")

    def test_reads_csv_and_json(self):
        csv_records = loader.load_records(SAMPLE)
        self.assertEqual(len(csv_records), 24)
        self.assertEqual(csv_records[0].row, 1)
        payload = [{"order_id": "J1", "customer_name": "Jo", "email": "j@x.com",
                    "order_date": "2026-01-01", "quantity": 2, "unit_price": 9.99, "status": "pending"}, "oops"]
        records = loader.load_records(self.write("ok.json", json.dumps(payload)))
        self.assertEqual(records[0].data["quantity"], "2")
        self.assertEqual(records[0].data["unit_price"], "9.99")
        self.assertEqual(records[1].data["order_id"], "")  # non-object row survives, will be rejected

    def test_extra_values_in_a_csv_row_are_flagged(self):
        header = "order_id,customer_name,email,order_date,quantity,unit_price,status\n"
        path = self.write("a.csv", header + "A1,Ann,a@x.com,2026-01-01,1,5.00,pending,surprise\n")
        result = validator.validate_all(loader.load_records(path), TODAY)
        self.assertEqual(result.invalid_records[0].errors[0].field, "row")


class ReporterAndCliTests(QuietLogsMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "nested" / "out"  # does not exist yet

    def run_cli(self, *args: str) -> tuple[int, str]:
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = cli.main(list(args))
        return code, buffer.getvalue()

    def test_each_format_is_written(self):
        for fmt, marker in (("txt", "SUMMARY"), ("md", "## Summary"), ("json", '"summary"')):
            code, stdout = self.run_cli(str(SAMPLE), "--output-dir", str(self.out), "--format", fmt)
            self.assertEqual(code, 0)
            text = (self.out / f"report.{fmt}").read_text(encoding="utf-8")
            self.assertIn(marker, text)
            self.assertIn("13 valid", stdout)

    def test_json_report_is_valid_json(self):
        self.run_cli(str(SAMPLE), "--output-dir", str(self.out), "--format", "json")
        data = json.loads((self.out / "report.json").read_text(encoding="utf-8"))
        self.assertEqual(data["summary"]["valid_count"], 13)
        self.assertEqual(len(data["invalid_records"]), 11)

    def test_rejected_csv_has_errors_column(self):
        self.run_cli(str(SAMPLE), "--output-dir", str(self.out))
        with (self.out / "rejected_records.csv").open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 11)
        self.assertIn("email:", rows[0]["errors"])
        self.assertEqual(rows[0]["row"], "7")

    def test_bad_input_returns_nonzero_exit_code(self):
        self.assertEqual(self.run_cli(str(self.out / "missing.csv"), "--output-dir", str(self.out))[0], 1)

    def test_strict_mode_returns_nonzero_for_invalid_records_after_writing_reports(self):
        code, stdout = self.run_cli(str(SAMPLE), "--output-dir", str(self.out), "--strict")
        self.assertEqual(code, cli.EXIT_INVALID_RECORDS)
        self.assertIn("13 valid", stdout)
        self.assertTrue((self.out / "report.txt").exists())
        self.assertTrue((self.out / "rejected_records.csv").exists())

    def test_default_mode_keeps_success_exit_for_invalid_records(self):
        code, _ = self.run_cli(str(SAMPLE), "--output-dir", str(self.out))
        self.assertEqual(code, cli.EXIT_OK)

    def test_unwritable_output_dir_returns_nonzero(self):
        blocker = self.out.parent
        blocker.mkdir(parents=True)
        (blocker / "file").write_text("x")
        code, _ = self.run_cli(str(SAMPLE), "--output-dir", str(blocker / "file" / "sub"))
        self.assertEqual(code, 3)


if __name__ == "__main__":
    unittest.main()
