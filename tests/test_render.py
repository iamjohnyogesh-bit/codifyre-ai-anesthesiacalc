"""Text, JSON, CSV and HTML output."""

from __future__ import annotations

import datetime as dt
import json
import unittest

from anesthesiacalc.calc import build_report
from anesthesiacalc.render import build_html, money, render_csv, render_json, render_text, units

AS_OF = dt.date(2026, 12, 30)

ROWS = [
    {"case_id": "A1", "cpt": "00541", "minutes": "50", "modifiers": "AA", "physical_status": "P2",
     "conversion_factor": "21.50"},
    {"case_id": "A2", "cpt": "01967", "minutes": "45", "modifiers": "QK", "physical_status": "P3",
     "conversion_factor": "21.50"},
    {"case_id": "A3", "cpt": "99999", "minutes": "0", "modifiers": "AA", "physical_status": "P2",
     "conversion_factor": "21.50"},
]


def report():
    return build_report([dict(row) for row in ROWS], as_of=AS_OF, conversion_factor=21.5)


class FormatTests(unittest.TestCase):
    def test_money(self):
        self.assertEqual(money(1234.5), "$1,234.50")

    def test_money_none(self):
        self.assertEqual(money(None), "n/a")

    def test_units_drops_trailing_zeros(self):
        self.assertEqual(units(4.0), "4")
        self.assertEqual(units(9.5), "9.5")
        self.assertEqual(units(0.0), "0")


class TextTests(unittest.TestCase):
    def setUp(self):
        self.text = render_text(report())

    def test_header(self):
        self.assertIn("anesthesiacalc", self.text)
        self.assertIn("time rule: ceil", self.text)

    def test_totals(self):
        self.assertIn("3 cases", self.text)
        self.assertIn("billed units", self.text)

    def test_payment_line(self):
        self.assertIn("$21.50 a unit", self.text)

    def test_verdict(self):
        self.assertIn("fix the errors first", self.text)

    def test_breakdown_shows_the_sum(self):
        self.assertIn("base 15 + time 4", self.text)

    def test_medical_direction_is_shown(self):
        self.assertIn("directed", self.text)

    def test_clean_report_reads_ready(self):
        clean = render_text(build_report([dict(ROWS[0])], as_of=AS_OF, conversion_factor=21.5))
        self.assertIn("ready to bill", clean)
        self.assertIn("1 clean case\n", clean)

    def test_no_conversion_factor_is_explained(self):
        no_rate = dict(ROWS[0], conversion_factor="")
        text = render_text(build_report([no_rate], as_of=AS_OF))
        self.assertIn("no conversion factor", text)


class JsonTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads(render_json(report()))

    def test_tool_and_version(self):
        self.assertEqual(self.payload["tool"], "anesthesiacalc")
        self.assertRegex(self.payload["version"], r"^\d+\.\d+\.\d+$")

    def test_totals(self):
        totals = self.payload["totals"]
        self.assertEqual(totals["cases"], 3)
        self.assertEqual(totals["errors"], 2)
        self.assertFalse(totals["ready"])

    def test_case_fields(self):
        case = next(c for c in self.payload["cases"] if c["case_id"] == "A1")
        self.assertEqual(case["base_units"], 15.0)
        self.assertEqual(case["billed_units"], 19.0)
        self.assertEqual(case["payment"], 408.5)

    def test_directed_case(self):
        case = next(c for c in self.payload["cases"] if c["case_id"] == "A2")
        self.assertEqual(case["directed_units"], 4.0)
        self.assertEqual(case["billed_units"], 4.0)

    def test_findings_are_listed(self):
        case = next(c for c in self.payload["cases"] if c["case_id"] == "A3")
        self.assertIn("no_base_units", [f["rule"] for f in case["findings"]])

    def test_by_rule_shape(self):
        for entry in self.payload["by_rule"]:
            self.assertEqual(set(entry), {"rule", "severity", "count"})

    def test_stable_output(self):
        self.assertEqual(render_json(report()), render_json(report()))


class CsvTests(unittest.TestCase):
    def setUp(self):
        self.rows = [line.split(",") for line in render_csv(report()).splitlines()]

    def test_header(self):
        self.assertEqual(self.rows[0][0], "case_id")
        self.assertIn("billed_units", self.rows[0])

    def test_one_row_per_case(self):
        self.assertEqual(len(self.rows) - 1, 3)

    def test_units_column(self):
        row = next(row for row in self.rows[1:] if row[0] == "A1")
        self.assertEqual(row[8], "19")


class HtmlTests(unittest.TestCase):
    def setUp(self):
        self.html = build_html(report(), source="cases.csv", generated_at=dt.datetime(2026, 12, 30, 21, 50))

    def test_complete_document(self):
        self.assertTrue(self.html.startswith("<!DOCTYPE html>"))
        self.assertIn("</html>", self.html)

    def test_theme_is_inlined(self):
        self.assertIn("--accent", self.html)
        self.assertIn(".page{max-width", self.html)

    def test_toggle_is_wired(self):
        self.assertIn('id="theme-toggle"', self.html)
        self.assertIn("codifyre-anesthesiacalc-theme", self.html)

    def test_cards(self):
        for label in ("Cases", "Billed units", "Payment", "Verdict"):
            self.assertIn(f'<div class="k">{label}</div>', self.html)

    def test_source_and_stamp(self):
        self.assertIn("cases.csv", self.html)
        self.assertIn("2026-12-30 21:50", self.html)

    def test_rules_table(self):
        self.assertIn("Findings by rule", self.html)
        self.assertIn("no_base_units", self.html)

    def test_escaping(self):
        dirty = build_report([{"case_id": "<script>x</script>", "cpt": "00541", "minutes": "50"}], as_of=AS_OF)
        html = build_html(dirty)
        self.assertNotIn("<script>x</script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_empty_report(self):
        self.assertIn("No cases in the file.", build_html(build_report([], as_of=AS_OF)))


if __name__ == "__main__":
    unittest.main()
