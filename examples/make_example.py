"""Write a small file of anesthesia cases with one of every problem in it.

    python examples/make_example.py
    python -m anesthesiacalc examples/cases.csv --conversion-factor 21.50 --as-of 2026-12-30
"""

from __future__ import annotations

import csv
import pathlib

COLUMNS = [
    "case_id", "cpt", "minutes", "modifiers", "physical_status",
    "qualifying", "extra_units", "base_units", "conversion_factor", "note",
]

# A1 to A3 are clean: personally performed, medically directed, and a short
# MAC case with a qualifying circumstance. A4 onwards each carry a problem a
# biller meets: a CPT with no base units, no time, an unknown physical status,
# modifiers that contradict each other, a modifier nobody knows, an override
# that is not a number, a duplicate case id, a long case, and a case paid at
# the file conversion factor.
ROWS = [
    ["A1", "00541", "09:15-10:05", "AA", "P2", "99100", "", "", "21.50", "CABG, personally performed"],
    ["A2", "01967", "45", "QK,QX", "P3", "", "", "", "21.50", "labor epidural, medically directed"],
    ["A3", "00810", "22", "AA,G8", "P2", "", "", "", "21.50", "colonoscopy with MAC"],

    ["A4", "99999", "30", "AA", "P2", "", "", "", "21.50", "code not in the table"],

    ["A5", "00400", "0", "AA", "P1", "", "", "", "21.50", "no anesthesia time recorded"],

    ["A6", "01402", "95", "AA", "P9", "", "", "", "21.50", "physical status typed wrong"],

    ["A7", "00630", "70", "AA,QK", "P3", "", "", "", "21.50", "personally performed and medically directed"],

    ["A8", "00790", "40", "AA,ZZ", "P2", "", "", "", "21.50", "modifier nobody uses"],

    ["A9", "01230", "120", "AA", "P2", "99100,99140", "", "abc", "21.50", "base units override is not a number"],

    ["A1", "00541", "50", "AA", "P2", "", "", "", "21.50", "same case id again"],

    ["A10", "01630", "35", "AA", "P2", "", "2", "", "", "extra units, paid at the file conversion factor"],

    ["A11", "01112", "600", "AA", "P3", "", "", "", "21.50", "ten hours, check the time"],

    ["A12", "01992", "30", "AA", "", "", "", "", "21.50", "no physical status recorded"],

    ["A13", "00300", "3", "AA", "P2", "", "", "", "21.50", "three minutes of anesthesia"],

    ["A14", "00A41", "60", "AA", "P2", "", "", "", "21.50", "CPT typed wrong"],

    ["A15", "01402", "90", "AA", "P2", "99", "", "", "21.50", "qualifying circumstance typed short"],

    ["A16", "01402", "90", "AA", "P2", "", "lots", "", "21.50", "extra units is not a number"],

    ["A17", "01402", "about an hour", "AA", "P2", "", "", "", "21.50", "minutes typed as words"],

    ["A18", "01402", "90", "AA", "P2", "", "", "", "twenty", "conversion factor typed as words"],
]


def main() -> int:
    target = pathlib.Path(__file__).with_name("cases.csv")
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(COLUMNS)
        writer.writerows(ROWS)
    print(f"wrote {target} ({len(ROWS)} rows, {len(set(row[0] for row in ROWS))} case ids)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
