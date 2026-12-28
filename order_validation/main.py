"""Command-line entry point: load -> validate -> summarize -> export."""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

from .loader import LoadError, load_records
from .reporter import FORMATS, build_report, render_console_summary, write_rejected_csv, write_report
from .summarizer import summarize
from .validator import validate_all

EXIT_OK = 0
EXIT_INPUT_ERROR = 1
EXIT_OUTPUT_ERROR = 3  # (argparse itself exits with 2 for bad arguments)
EXIT_INVALID_RECORDS = 4

log = logging.getLogger("order_report")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description="Validate order records and export a report.")
    parser.add_argument("input", help="path to a .csv or .json file of orders")
    parser.add_argument("--output-dir", default="output", help="folder for report files (default: output)")
    parser.add_argument("--format", choices=FORMATS, default="txt", help="report format (default: txt)")
    parser.add_argument(
        "--strict", action="store_true",
        help="return a non-zero exit code when any input record is invalid",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the pipeline and return a process exit code."""
    args = parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    try:
        records = load_records(args.input)
    except LoadError as exc:
        log.error("%s", exc)
        return EXIT_INPUT_ERROR

    result = validate_all(records)
    summary = summarize(result)
    report = build_report(
        summary, result, Path(args.input).name, datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )

    output_dir = Path(args.output_dir)
    try:
        report_path = write_report(report, args.format, output_dir)
        rejected_path = write_rejected_csv(result.invalid_records, output_dir)
    except OSError as exc:
        log.error("Could not write output to '%s': %s", output_dir, exc.strerror or exc)
        return EXIT_OUTPUT_ERROR

    print(render_console_summary(report))
    print(f"\nReport written to:   {report_path}")
    print(f"Rejected rows saved: {rejected_path}")
    if args.strict and result.invalid_records:
        return EXIT_INVALID_RECORDS
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
