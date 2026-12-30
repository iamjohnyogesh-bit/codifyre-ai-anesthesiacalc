"""Parsing, unit maths and the per-case rules."""

from __future__ import annotations

import csv
import datetime as dt
import os
import tempfile
import unittest

from anesthesiacalc import codes
from anesthesiacalc.calc import (
    ERROR, WARNING, CaseError, build_case, build_report, parse_date, parse_minutes,
    parse_number, read_rows, time_units,
)

AS_OF = dt.date(2026, 12, 30)

CLEAN = {
    "case_id": "A1", "cpt": "00541", "minutes": "50", "modifiers": "AA",
    "physical_status": "P2", "qualifying": "", "extra_units": "",
    "base_units": "", "conversion_factor": "21.50", "note": "",
}


def row(**overrides):
    data = dict(CLEAN)
    data.update(overrides)
    return data


def rules(case):
    return [finding.rule for finding in case.findings]


class ParseTests(unittest.TestCase):
    def test_number_plain(self):
        self.assertEqual(parse_number("21.5"), 21.5)

    def test_number_with_dollar_and_comma(self):
        self.assertEqual(parse_number(" $1,234.50 "), 1234.5)

    def test_number_blank_raises(self):
        with self.assertRaises(ValueError):
            parse_number("")

    def test_minutes_plain(self):
        self.assertEqual(parse_minutes("45"), 45.0)

    def test_minutes_decimal(self):
        self.assertEqual(parse_minutes("45.5"), 45.5)

    def test_minutes_clock_range(self):
        self.assertEqual(parse_minutes("09:15-10:05"), 50.0)

    def test_minutes_clock_range_across_midnight(self):
        self.assertEqual(parse_minutes("23:40-00:10"), 30.0)

    def test_minutes_junk_raises(self):
        with self.assertRaises(ValueError):
            parse_minutes("about an hour")

    def test_minutes_empty_raises(self):
        with self.assertRaises(ValueError):
            parse_minutes("")

    def test_date_iso(self):
        self.assertEqual(parse_date("2026-12-30"), AS_OF)

    def test_date_us(self):
        self.assertEqual(parse_date("12/30/2026"), AS_OF)

    def test_date_junk_raises(self):
        with self.assertRaises(ValueError):
            parse_date("today")


class TimeUnitTests(unittest.TestCase):
    def test_ceil_one_unit_per_started_quarter(self):
        self.assertEqual(time_units(1), 1.0)
        self.assertEqual(time_units(15), 1.0)
        self.assertEqual(time_units(16), 2.0)
        self.assertEqual(time_units(45), 3.0)
        self.assertEqual(time_units(46), 4.0)

    def test_zero_minutes_is_zero_units(self):
        self.assertEqual(time_units(0), 0.0)

    def test_negative_minutes_is_zero_units(self):
        self.assertEqual(time_units(-10), 0.0)

    def test_nearest_uses_the_eight_minute_threshold(self):
        self.assertEqual(time_units(7, "nearest"), 0.0)
        self.assertEqual(time_units(8, "nearest"), 1.0)
        self.assertEqual(time_units(22, "nearest"), 1.0)
        self.assertEqual(time_units(23, "nearest"), 2.0)

    def test_exact_is_a_decimal(self):
        self.assertEqual(time_units(23, "exact"), 1.53)
        self.assertEqual(time_units(60, "exact"), 4.0)

    def test_unknown_rule_raises(self):
        with self.assertRaises(ValueError):
            time_units(30, "roundish")


class CleanCaseTests(unittest.TestCase):
    def build(self, **overrides):
        report = build_report([], as_of=AS_OF, conversion_factor=21.5)
        return build_case(row(**overrides), report)

    def test_clean_case_has_no_findings(self):
        case = self.build()
        self.assertEqual(rules(case), [])
        self.assertTrue(case.clean)

    def test_units_add_up(self):
        case = self.build()
        self.assertEqual(case.base_units, 15.0)
        self.assertEqual(case.time_units, 4.0)
        self.assertEqual(case.total_units, 19.0)

    def test_payment_uses_the_billed_units(self):
        case = self.build()
        self.assertAlmostEqual(case.payment, 19 * 21.5, places=2)

    def test_base_units_come_from_the_table(self):
        self.assertTrue(self.build().base_units_from_table)

    def test_override_marks_itself(self):
        case = self.build(base_units="20")
        self.assertEqual(case.base_units, 20.0)
        self.assertFalse(case.base_units_from_table)

    def test_physical_status_joins_the_modifiers(self):
        case = self.build()
        self.assertIn("P2", case.modifiers)


class CaseRuleTests(unittest.TestCase):
    def build(self, **overrides):
        report = build_report([], as_of=AS_OF, conversion_factor=21.5)
        return build_case(row(**overrides), report)

    def test_missing_cpt_errors(self):
        self.assertIn("bad_cpt", rules(self.build(cpt="")))

    def test_short_cpt_errors(self):
        self.assertIn("bad_cpt", rules(self.build(cpt="541")))

    def test_non_numeric_cpt_errors(self):
        self.assertIn("bad_cpt", rules(self.build(cpt="0054A")))

    def test_unknown_cpt_errors_with_a_hint(self):
        case = self.build(cpt="99999")
        self.assertIn("no_base_units", rules(case))
        self.assertIn("base_units", " ".join(f.message for f in case.findings))

    def test_bad_base_override_errors(self):
        self.assertIn("base_bad", rules(self.build(base_units="abc")))

    def test_bad_minutes_errors(self):
        self.assertIn("bad_minutes", rules(self.build(minutes="long")))

    def test_zero_minutes_errors(self):
        self.assertIn("no_time", rules(self.build(minutes="0")))

    def test_short_case_warns(self):
        self.assertIn("short_time", rules(self.build(minutes="4")))

    def test_five_minutes_is_not_short(self):
        self.assertNotIn("short_time", rules(self.build(minutes="5")))

    def test_long_case_warns(self):
        self.assertIn("long_time", rules(self.build(minutes="500")))

    def test_eight_hours_is_not_long(self):
        self.assertNotIn("long_time", rules(self.build(minutes="480")))

    def test_missing_status_warns(self):
        self.assertIn("status_missing", rules(self.build(physical_status="")))

    def test_unknown_status_warns(self):
        self.assertIn("status_unknown", rules(self.build(physical_status="P9")))

    def test_unknown_status_is_not_added_as_a_modifier(self):
        self.assertNotIn("P9", self.build(physical_status="P9").modifiers)

    def test_unknown_modifier_warns(self):
        self.assertIn("modifier_unknown", rules(self.build(modifiers="AA,ZZ")))

    def test_aa_with_medical_direction_errors(self):
        self.assertIn("modifier_conflict", rules(self.build(modifiers="AA,QK")))

    def test_qz_with_medical_direction_errors(self):
        self.assertIn("modifier_conflict", rules(self.build(modifiers="QZ,QY")))

    def test_aa_alone_is_fine(self):
        self.assertNotIn("modifier_conflict", rules(self.build(modifiers="AA")))

    def test_bad_qualifying_code_warns(self):
        self.assertIn("qual_bad", rules(self.build(qualifying="99")))

    def test_qualifying_codes_add_a_unit_each(self):
        case = self.build(qualifying="99100,99140")
        self.assertEqual(case.qual_units, 2.0)
        self.assertEqual(case.total_units, 21.0)

    def test_bad_extra_units_warns(self):
        self.assertIn("extra_bad", rules(self.build(extra_units="lots")))

    def test_extra_units_add_up(self):
        self.assertEqual(self.build(extra_units="3").total_units, 22.0)

    def test_medical_direction_halves_the_units(self):
        case = self.build(modifiers="QK,QX")
        self.assertEqual(case.total_units, 19.0)
        self.assertEqual(case.directed_units, 9.5)
        self.assertEqual(case.billed_units(), 9.5)
        self.assertIn("medical_direction", rules(case))

    def test_medical_direction_pays_half(self):
        case = self.build(modifiers="QK")
        self.assertAlmostEqual(case.payment, 9.5 * 21.5, places=2)

    def test_bad_row_conversion_factor_warns(self):
        self.assertIn("cf_bad", rules(self.build(conversion_factor="abc")))

    def test_row_conversion_factor_beats_the_file_default(self):
        case = self.build(conversion_factor="20")
        self.assertAlmostEqual(case.payment, 19 * 20, places=2)

    def test_no_conversion_factor_warns_and_leaves_payment_empty(self):
        report = build_report([], as_of=AS_OF, conversion_factor=None)
        case = build_case(row(conversion_factor=""), report)
        self.assertIn("cf_missing", rules(case))
        self.assertIsNone(case.payment)

    def test_note_is_kept(self):
        self.assertEqual(self.build(note="check this").note, "check this")


class ReportTests(unittest.TestCase):
    def build(self, rows=None):
        rows = rows or [
            row(),
            row(case_id="A2", cpt="99999", minutes="0"),
            row(case_id="A3", minutes="20"),
        ]
        return build_report(rows, as_of=AS_OF, conversion_factor=21.5)

    def test_case_count(self):
        self.assertEqual(len(self.build().cases), 3)

    def test_counts(self):
        counts = self.build().counts()
        self.assertEqual(counts[ERROR], 2)
        self.assertEqual(counts[WARNING], 0)

    def test_ready_false_with_errors(self):
        self.assertFalse(self.build().ready())

    def test_clean_cases(self):
        self.assertEqual([c.case_id for c in self.build().clean_cases()], ["A1", "A3"])

    def test_cases_with_error(self):
        self.assertEqual([c.case_id for c in self.build().cases_with(ERROR)], ["A2"])

    def test_total_minutes(self):
        self.assertEqual(self.build().total_minutes(), 70.0)

    def test_total_units(self):
        self.assertEqual(self.build().total_units(), 19.0 + 0.0 + 17.0)

    def test_total_payment(self):
        self.assertAlmostEqual(self.build().total_payment(), (19 + 0 + 17) * 21.5, places=2)

    def test_total_payment_is_none_when_a_case_has_none(self):
        report = build_report([row(conversion_factor=""), row(case_id="A2")], as_of=AS_OF)
        self.assertIsNone(report.total_payment())

    def test_by_rule_is_sorted(self):
        by_rule = self.build().by_rule()
        self.assertEqual(by_rule, sorted(by_rule))

    def test_sorted_cases_worst_first(self):
        self.assertEqual(self.build().sorted_cases()[0].case_id, "A2")

    def test_duplicate_case_id_warns(self):
        report = build_report([row(), row()], as_of=AS_OF, conversion_factor=21.5)
        self.assertEqual(rules(report.cases[1]).count("duplicate_case"), 1)

    def test_missing_case_id_is_a_problem(self):
        report = build_report([row(case_id="")], as_of=AS_OF)
        self.assertEqual(len(report.problems), 1)

    def test_empty_report_is_ready(self):
        report = build_report([], as_of=AS_OF)
        self.assertTrue(report.ready())
        self.assertEqual(report.total_units(), 0.0)
        self.assertIsNone(report.total_payment())

    def test_nearest_rule_reaches_the_cases(self):
        report = build_report([row(minutes="22")], as_of=AS_OF, time_rule="nearest", conversion_factor=21.5)
        self.assertEqual(report.cases[0].time_units, 1.0)


class ReadRowsTests(unittest.TestCase):
    def write(self, text):
        handle = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8", newline="")
        handle.write(text)
        handle.close()
        self.addCleanup(os.unlink, handle.name)
        return handle.name

    def test_reads_and_lowercases(self):
        path = self.write("Case_ID,CPT,Minutes\nA1,00541,50\n")
        rows = read_rows(path)
        self.assertEqual(rows[0]["case_id"], "A1")

    def test_blank_rows_skipped(self):
        path = self.write("case_id,cpt,minutes\nA1,00541,50\n,,\n")
        self.assertEqual(len(read_rows(path)), 1)

    def test_missing_column_raises(self):
        path = self.write("case_id,minutes\nA1,50\n")
        with self.assertRaises(CaseError) as caught:
            read_rows(path)
        self.assertIn("cpt", str(caught.exception))

    def test_empty_file_raises(self):
        with self.assertRaises(CaseError):
            read_rows(self.write(""))

    def test_bom_is_stripped(self):
        path = self.write("\ufeffcase_id,cpt,minutes\nA1,00541,50\n")
        self.assertEqual(read_rows(path)[0]["case_id"], "A1")

    def test_round_trip_with_writer(self):
        handle = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8", newline="")
        writer = csv.writer(handle)
        writer.writerow(["case_id", "cpt", "minutes"])
        writer.writerow(["A1", "00541", "50"])
        handle.close()
        self.addCleanup(os.unlink, handle.name)
        report = build_report(read_rows(handle.name), as_of=AS_OF, conversion_factor=21.5)
        self.assertEqual(len(report.cases), 1)


if __name__ == "__main__":
    unittest.main()
