"""Command line entry point for anesthesiacalc."""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from typing import Optional, Sequence

from . import __version__, codes
from .calc import CaseError, build_report, parse_date, read_rows
from .render import build_html, render_csv, render_json, render_text

FAIL_LEVELS = ("error", "warning", "never")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anesthesiacalc",
        description="Work out anesthesia units and payment per case, and flag what will bounce.",
    )
    parser.add_argument("cases", nargs="?", help="CSV file of anesthesia cases, one row per case")
    parser.add_argument("--as-of", dest="as_of", metavar="YYYY-MM-DD",
                        help="treat this date as today (default: the real today)")
    parser.add_argument("--time-rule", choices=codes.TIME_RULES, default="ceil",
                        help="how minutes become time units: ceil (default), nearest, exact")
    parser.add_argument("--conversion-factor", metavar="DOLLARS",
                        help="your anesthesia conversion factor, so payment can be worked out")
    parser.add_argument("--format", choices=("text", "json", "csv"), default="text",
                        help="what to print to stdout (default: text)")
    parser.add_argument("--html", metavar="PATH",
                        help="also write a self-contained HTML dashboard to PATH")
    parser.add_argument("--fail-on", choices=FAIL_LEVELS, default="error",
                        help="exit 1 when a finding at this level exists (default: error)")
    parser.add_argument("--list-base-units", action="store_true",
                        help="print the base-unit table and exit")
    parser.add_argument("--quiet", action="store_true",
                        help="print nothing on success, only the exit code")
    parser.add_argument("--version", action="version", version=f"anesthesiacalc {__version__}")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_base_units:
        for code, units in codes.all_base_units():
            print(f"{code}  {units}")
        return 0

    if not args.cases:
        parser.print_usage(sys.stderr)
        print("anesthesiacalc: error: a cases CSV is required", file=sys.stderr)
        return 2

    try:
        as_of = parse_date(args.as_of) if args.as_of else dt.date.today()
    except ValueError as exc:
        print(f"anesthesiacalc: error: {exc}", file=sys.stderr)
        return 2

    conversion_factor = None
    if args.conversion_factor:
        try:
            conversion_factor = float(args.conversion_factor.replace(",", "").replace("$", ""))
            if conversion_factor <= 0:
                raise ValueError("not positive")
        except ValueError:
            print(f"anesthesiacalc: error: conversion factor {args.conversion_factor!r} is not a positive number",
                  file=sys.stderr)
            return 2

    try:
        rows = read_rows(args.cases)
    except (OSError, CaseError) as exc:
        print(f"anesthesiacalc: error: {exc}", file=sys.stderr)
        return 2

    report = build_report(rows, as_of=as_of, time_rule=args.time_rule, conversion_factor=conversion_factor)
    counts = report.counts()

    if not args.quiet:
        if args.format == "json":
            print(render_json(report))
        elif args.format == "csv":
            sys.stdout.write(render_csv(report))
        else:
            print(render_text(report))

    if args.html:
        try:
            with open(args.html, "w", encoding="utf-8") as handle:
                handle.write(build_html(report, source=args.cases))
        except OSError as exc:
            print(f"anesthesiacalc: error: could not write {args.html}: {exc}", file=sys.stderr)
            return 2
        if not args.quiet:
            print(f"\ndashboard written to {args.html}")

    if args.fail_on == "never":
        return 0
    if args.fail_on == "warning":
        return 1 if (counts.get("error", 0) or counts.get("warning", 0)) else 0
    return 1 if counts.get("error", 0) else 0
