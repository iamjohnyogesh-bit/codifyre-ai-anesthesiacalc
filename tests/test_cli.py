"""Command line behaviour, exit codes and the example file."""

from __future__ import annotations

import contextlib
import csv
import datetime as dt
import io
import json
import os
import pathlib
import sys
import tempfile
import unittest

from anesthesiacalc import __version__, codes
from anesthesiacalc.calc import build_report
from anesthesiacalc.cli import build_parser, main

HEADER = ["case_id", "cpt", "minutes", "modifiers", "physical_status", "qualifying",
          "extra_units", "base_units", "conversion_factor", "note"]
CLEAN = ["A1", "00541", "50", "AA", "P2", "", "", "", "21.50", ""]
BAD = ["A2", "99999", "0", "AA", "P2", "", "", "", "21.50", ""]
WARN = ["A3", "01967", "45", "QK", "P3", "", "", "", "21.50", ""]


class CliCase(unittest.TestCase):
    def write(self, rows):
        handle = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8", newline="")
        writer = csv.writer(handle)
        writer.writerow(HEADER)
        writer.writerows(rows)
        handle.close()
        self.addCleanup(os.unlink, handle.name)
        return handle.name

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()


class ParserTests(unittest.TestCase):
    def test_defaults(self):
        args = build_parser().parse_args(["cases.csv"])
        self.assertEqual(args.format, "text")
        self.assertEqual(args.time_rule, "ceil")
        self.assertEqual(args.fail_on, "error")
        self.assertFalse(args.quiet)
        self.assertIsNone(args.conversion_factor)

    def test_version_flag(self):
        with self.assertRaises(SystemExit) as caught, contextlib.redirect_stdout(io.StringIO()):
            build_parser().parse_args(["--version"])
        self.assertEqual(caught.exception.code, 0)

    def test_bad_time_rule_rejected(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            build_parser().parse_args(["cases.csv", "--time-rule", "guess"])


class ExitCodeTests(CliCase):
    def test_clean_exits_zero(self):
        code, out, _ = self.run_cli(self.write([CLEAN]), "--as-of", "2026-12-30", "--conversion-factor", "21.5")
        self.assertEqual(code, 0)
        self.assertIn("ready to bill", out)

    def test_error_exits_one(self):
        code, _, _ = self.run_cli(self.write([BAD]), "--as-of", "2026-12-30")
        self.assertEqual(code, 1)

    def test_warning_only_exits_zero(self):
        code, _, _ = self.run_cli(self.write([WARN]), "--as-of", "2026-12-30")
        self.assertEqual(code, 0)

    def test_fail_on_warning_exits_one(self):
        code, _, _ = self.run_cli(self.write([WARN]), "--as-of", "2026-12-30", "--fail-on", "warning")
        self.assertEqual(code, 1)

    def test_fail_on_never_exits_zero(self):
        code, _, _ = self.run_cli(self.write([BAD]), "--as-of", "2026-12-30", "--fail-on", "never")
        self.assertEqual(code, 0)

    def test_missing_file_exits_two(self):
        code, _, err = self.run_cli("/nope/missing.csv")
        self.assertEqual(code, 2)
        self.assertIn("anesthesiacalc: error:", err)

    def test_no_argument_exits_two(self):
        code, _, err = self.run_cli()
        self.assertEqual(code, 2)
        self.assertIn("cases CSV is required", err)

    def test_bad_as_of_exits_two(self):
        code, _, err = self.run_cli(self.write([CLEAN]), "--as-of", "yesterday")
        self.assertEqual(code, 2)
        self.assertIn("unrecognised date", err)

    def test_bad_conversion_factor_exits_two(self):
        code, _, err = self.run_cli(self.write([CLEAN]), "--conversion-factor", "abc")
        self.assertEqual(code, 2)
        self.assertIn("conversion factor", err)

    def test_missing_column_exits_two(self):
        handle = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8", newline="")
        handle.write("case_id,minutes\nA1,50\n")
        handle.close()
        self.addCleanup(os.unlink, handle.name)
        code, _, err = self.run_cli(handle.name)
        self.assertEqual(code, 2)
        self.assertIn("missing column", err)


class OutputTests(CliCase):
    def test_json_parses(self):
        code, out, _ = self.run_cli(self.write([BAD]), "--as-of", "2026-12-30", "--format", "json")
        payload = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(payload["totals"]["cases"], 1)

    def test_csv_header(self):
        _, out, _ = self.run_cli(self.write([BAD]), "--as-of", "2026-12-30", "--format", "csv")
        self.assertTrue(out.startswith("case_id,cpt,minutes"))

    def test_quiet_prints_nothing(self):
        _, out, _ = self.run_cli(self.write([BAD]), "--as-of", "2026-12-30", "--quiet")
        self.assertEqual(out, "")

    def test_html_written(self):
        target = pathlib.Path(tempfile.mkdtemp()) / "dashboard.html"
        code, out, _ = self.run_cli(self.write([CLEAN]), "--as-of", "2026-12-30", "--html", str(target))
        self.assertEqual(code, 0)
        self.assertIn("<!DOCTYPE html>", target.read_text(encoding="utf-8"))
        self.assertIn("dashboard written to", out)

    def test_html_write_failure_exits_two(self):
        code, _, err = self.run_cli(self.write([CLEAN]), "--html", "/nope/dir/dash.html")
        self.assertEqual(code, 2)
        self.assertIn("could not write", err)

    def test_time_rule_changes_the_units(self):
        _, ceil_out, _ = self.run_cli(self.write([CLEAN]), "--as-of", "2026-12-30", "--format", "json")
        _, exact_out, _ = self.run_cli(self.write([CLEAN]), "--as-of", "2026-12-30", "--format", "json",
                                      "--time-rule", "exact")
        self.assertNotEqual(json.loads(ceil_out)["totals"]["units"], json.loads(exact_out)["totals"]["units"])

    def test_list_base_units(self):
        code, out, _ = self.run_cli("--list-base-units")
        self.assertEqual(code, 0)
        self.assertIn("00541", out)
        self.assertEqual(len(out.strip().splitlines()), len(codes.BASE_UNITS))

    def test_version_constant_is_semver(self):
        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")


class ExampleTests(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(__file__).resolve().parent.parent

    def test_example_script_writes_a_file_that_loads(self):
        import subprocess

        script = self.root / "examples" / "make_example.py"
        target = self.root / "examples" / "cases.csv"
        result = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, cwd=str(self.root))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(target.exists())

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main([str(target), "--as-of", "2026-12-30", "--conversion-factor", "21.50"])
        text = out.getvalue()
        self.assertEqual(code, 1)
        for phrase in ("no base units", "no anesthesia time", "contradict", "over eight hours"):
            self.assertIn(phrase, text)

    def test_example_covers_every_rule(self):
        sys.path.insert(0, str(self.root / "examples"))
        try:
            import make_example
        finally:
            sys.path.pop(0)
        columns = [name.lower() for name in make_example.COLUMNS]
        rows = [dict(zip(columns, values)) for values in make_example.ROWS]
        from anesthesiacalc.calc import RULE_LABEL

        fired = set()
        for factor in (21.5, None):
            report = build_report(rows, as_of=dt.date(2026, 12, 30), conversion_factor=factor)
            fired |= {rule for rule, _, _ in report.by_rule()}
        self.assertEqual(set(RULE_LABEL) - fired, set())

    def test_example_uses_known_codes(self):
        sys.path.insert(0, str(self.root / "examples"))
        try:
            import make_example
        finally:
            sys.path.pop(0)
        known = [row[1] for row in make_example.ROWS if row[1] in codes.BASE_UNITS]
        self.assertGreaterEqual(len(known), 8)


if __name__ == "__main__":
    unittest.main()
