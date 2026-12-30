"""Work out anesthesia units, and the money, one case at a time."""

from __future__ import annotations

import csv
import datetime as dt
import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from . import codes

ERROR = "error"
WARNING = "warning"
SEVERITIES = (ERROR, WARNING)

REQUIRED_COLUMNS = ("case_id", "cpt", "minutes")
KNOWN_COLUMNS = (
    "case_id", "cpt", "minutes", "modifiers", "physical_status", "qualifying",
    "extra_units", "base_units", "conversion_factor", "note",
)

RULE_LABEL = {
    "bad_cpt": "the CPT code does not look like an anesthesia code",
    "no_base_units": "no base units for this CPT",
    "bad_minutes": "minutes that will not parse",
    "no_time": "a case with no anesthesia time",
    "short_time": "a case under five minutes",
    "long_time": "a case over eight hours",
    "status_missing": "no physical status",
    "status_unknown": "physical status not P1 to P6",
    "modifier_unknown": "a modifier this tool does not know",
    "modifier_conflict": "modifiers that contradict each other",
    "qual_bad": "a qualifying circumstance that will not parse",
    "extra_bad": "extra units that will not parse",
    "base_bad": "a base-units override that will not parse",
    "cf_bad": "a conversion factor that will not parse",
    "cf_missing": "no conversion factor, so no payment was worked out",
    "duplicate_case": "the same case id twice",
    "medical_direction": "a medically directed case",
}

QUALIFYING = ("99100", "99116", "99135", "99140")


class CaseError(ValueError):
    """Raised when the case file cannot be read."""


DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%Y/%m/%d", "%m-%d-%Y")


def parse_date(value: str) -> dt.date:
    text = (value or "").strip()
    if not text:
        raise ValueError("empty date")
    for fmt in DATE_FORMATS:
        try:
            return dt.datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unrecognised date {text!r}, use YYYY-MM-DD")


def parse_number(value: str) -> float:
    text = (value or "").strip().replace(",", "").replace("$", "")
    if not text:
        raise ValueError("empty number")
    return float(text)


def parse_minutes(value: str) -> float:
    """Accept 45, 45.5 and clock ranges like 09:15-10:05."""
    text = (value or "").strip()
    if not text:
        raise ValueError("empty minutes")
    if ":" in text and "-" in text:
        start, _, end = text.partition("-")
        try:
            start_minutes = _clock(start.strip())
            end_minutes = _clock(end.strip())
        except ValueError:
            raise ValueError(f"{text!r} is not a clock range")
        if end_minutes < start_minutes:
            end_minutes += 24 * 60
        return float(end_minutes - start_minutes)
    return parse_number(text)


def _clock(text: str) -> int:
    hours, _, minutes = text.partition(":")
    return int(hours) * 60 + int(minutes or 0)


def time_units(minutes: float, rule: str = "ceil") -> float:
    """Turn anesthesia minutes into time units under one of the usual rules."""
    if rule not in codes.TIME_RULES:
        raise ValueError(f"unknown time rule {rule!r}, expected one of {', '.join(codes.TIME_RULES)}")
    if minutes <= 0:
        return 0.0
    if rule == "ceil":
        return float(math.ceil(minutes / 15.0))
    if rule == "nearest":
        whole = int(minutes // 15)
        remainder = minutes - whole * 15
        return float(whole + (1 if remainder >= 8 else 0))
    return round(minutes / 15.0, 2)


@dataclass
class Finding:
    severity: str
    rule: str
    message: str

    def __post_init__(self) -> None:
        if self.severity not in SEVERITIES:
            raise ValueError(f"unknown severity {self.severity!r}")

    @property
    def label(self) -> str:
        return RULE_LABEL.get(self.rule, self.rule)


@dataclass
class Case:
    case_id: str
    cpt: str = ""
    minutes: float = 0.0
    modifiers: List[str] = field(default_factory=list)
    physical_status: str = ""
    qualifying: List[str] = field(default_factory=list)
    extra_units: float = 0.0
    base_units: float = 0.0
    base_units_from_table: bool = False
    time_units: float = 0.0
    qual_units: float = 0.0
    total_units: float = 0.0
    directed_units: Optional[float] = None
    conversion_factor: Optional[float] = None
    payment: Optional[float] = None
    note: str = ""
    findings: List[Finding] = field(default_factory=list)

    @property
    def errors(self) -> List[Finding]:
        return [finding for finding in self.findings if finding.severity == ERROR]

    @property
    def warnings(self) -> List[Finding]:
        return [finding for finding in self.findings if finding.severity == WARNING]

    @property
    def clean(self) -> bool:
        return not self.findings

    @property
    def medical_direction(self) -> bool:
        return codes.is_medical_direction(self.modifiers)

    def billed_units(self) -> float:
        """What gets billed: half the units when the case was medically directed."""
        if self.directed_units is not None:
            return self.directed_units
        return self.total_units


@dataclass
class Report:
    as_of: dt.date
    cases: List[Case] = field(default_factory=list)
    problems: List[str] = field(default_factory=list)
    time_rule: str = "ceil"
    conversion_factor: Optional[float] = None

    def counts(self) -> Dict[str, int]:
        counts = {severity: 0 for severity in SEVERITIES}
        for case in self.cases:
            for finding in case.findings:
                counts[finding.severity] += 1
        return counts

    def by_rule(self) -> List[Tuple[str, str, int]]:
        tally: Counter = Counter()
        severity_of: Dict[str, str] = {}
        for case in self.cases:
            for finding in case.findings:
                tally[finding.rule] += 1
                severity_of[finding.rule] = finding.severity
        return sorted((rule, severity_of[rule], count) for rule, count in tally.items())

    def clean_cases(self) -> List[Case]:
        return [case for case in self.cases if case.clean]

    def cases_with(self, severity: str) -> List[Case]:
        return [case for case in self.cases if any(f.severity == severity for f in case.findings)]

    def ready(self) -> bool:
        return not any(case.errors for case in self.cases)

    def total_minutes(self) -> float:
        return round(sum(case.minutes for case in self.cases), 2)

    def total_units(self) -> float:
        return round(sum(case.billed_units() for case in self.cases), 2)

    def total_payment(self) -> Optional[float]:
        payments = [case.payment for case in self.cases if case.payment is not None]
        if not payments or len(payments) != len(self.cases):
            return None
        return round(sum(payments), 2)

    def sorted_cases(self) -> List[Case]:
        return sorted(self.cases, key=lambda case: (-len(case.errors), -len(case.warnings), case.case_id))


def build_case(row: Dict[str, str], report: Report) -> Case:
    case = Case(case_id=(row.get("case_id") or "").strip())
    findings = case.findings

    cpt = (row.get("cpt") or "").strip().upper()
    case.cpt = cpt
    if not cpt:
        findings.append(Finding(ERROR, "bad_cpt", "no CPT code"))
    elif not (len(cpt) == 5 and cpt.isdigit()):
        findings.append(Finding(ERROR, "bad_cpt", f"CPT {cpt!r} is not a five digit code"))

    override_raw = (row.get("base_units") or "").strip()
    if override_raw:
        try:
            case.base_units = parse_number(override_raw)
            if case.base_units < 0:
                raise ValueError("negative")
        except ValueError:
            findings.append(Finding(ERROR, "base_bad", f"base units {override_raw!r} is not a number"))
            case.base_units = 0.0
    elif cpt and len(cpt) == 5 and cpt.isdigit():
        table_value = codes.base_units(cpt)
        if table_value is None:
            findings.append(Finding(
                ERROR, "no_base_units",
                f"CPT {cpt} is not in the base-unit table; pass base_units on the row",
            ))
        else:
            case.base_units = float(table_value)
            case.base_units_from_table = True

    minutes_raw = (row.get("minutes") or "").strip()
    try:
        case.minutes = parse_minutes(minutes_raw)
    except ValueError:
        findings.append(Finding(ERROR, "bad_minutes", f"minutes {minutes_raw!r} is not a number or a clock range"))
        case.minutes = 0.0
    if case.minutes <= 0:
        findings.append(Finding(ERROR, "no_time", "a case needs anesthesia time above zero"))
    elif case.minutes < 5:
        findings.append(Finding(WARNING, "short_time", f"{case.minutes:g} minutes is under the five minute minimum most payers use"))
    elif case.minutes > 8 * 60:
        findings.append(Finding(WARNING, "long_time", f"{case.minutes:g} minutes is over eight hours; check the time was not doubled"))

    case.time_units = time_units(case.minutes, report.time_rule)

    status = (row.get("physical_status") or "").strip().upper()
    case.physical_status = status
    if not status:
        findings.append(Finding(WARNING, "status_missing", "no physical status modifier"))
    elif codes.physical_status(status) is None:
        findings.append(Finding(WARNING, "status_unknown", f"physical status {status!r} is not P1 to P6"))

    modifiers = codes.split_modifiers(row.get("modifiers", ""))
    if status and codes.physical_status(status) is not None and status not in modifiers:
        modifiers = modifiers + [status]
    case.modifiers = modifiers
    for modifier in modifiers:
        if codes.modifier_label(modifier) is None:
            findings.append(Finding(WARNING, "modifier_unknown", f"modifier {modifier!r} is not in the anesthesia modifier list"))
    if "AA" in modifiers and codes.is_medical_direction(modifiers):
        findings.append(Finding(
            ERROR, "modifier_conflict",
            "AA (personally performed) cannot be billed with a medical direction modifier",
        ))
    if "QZ" in modifiers and codes.is_medical_direction(modifiers):
        findings.append(Finding(
            ERROR, "modifier_conflict",
            "QZ (no medical direction) cannot be billed with a medical direction modifier",
        ))

    qualifying_raw = (row.get("qualifying") or "").strip()
    qualifying = [part.strip().upper() for part in qualifying_raw.replace(";", ",").split(",") if part.strip()]
    case.qualifying = qualifying
    for code in qualifying:
        if not (len(code) == 5 and code.isdigit()):
            findings.append(Finding(WARNING, "qual_bad", f"qualifying circumstance {code!r} is not a five digit code"))
    case.qual_units = float(sum(1 for code in qualifying if code.isdigit() and len(code) == 5))

    extra_raw = (row.get("extra_units") or "").strip()
    if extra_raw:
        try:
            case.extra_units = parse_number(extra_raw)
        except ValueError:
            findings.append(Finding(WARNING, "extra_bad", f"extra units {extra_raw!r} is not a number"))
            case.extra_units = 0.0

    case.total_units = round(case.base_units + case.time_units + case.qual_units + case.extra_units, 2)
    if case.medical_direction:
        case.directed_units = round(case.total_units / 2.0, 2)
        findings.append(Finding(
            WARNING, "medical_direction",
            f"medically directed: billed at half the units, {case.directed_units:g} instead of {case.total_units:g}",
        ))

    cf_raw = (row.get("conversion_factor") or "").strip()
    conversion_factor: Optional[float] = None
    if cf_raw:
        try:
            conversion_factor = parse_number(cf_raw)
        except ValueError:
            findings.append(Finding(WARNING, "cf_bad", f"conversion factor {cf_raw!r} is not a number"))
            conversion_factor = report.conversion_factor
    elif report.conversion_factor is not None:
        conversion_factor = report.conversion_factor
    case.conversion_factor = conversion_factor
    if conversion_factor is None:
        findings.append(Finding(
            WARNING, "cf_missing", "no conversion factor, so no payment was worked out for this case",
        ))
    else:
        case.payment = round(case.billed_units() * conversion_factor, 2)

    case.note = (row.get("note") or "").strip()
    return case


def read_rows(path: str) -> List[Dict[str, str]]:
    with open(path, "r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise CaseError(f"{path} is empty")
        names = [name.strip().lower() for name in reader.fieldnames]
        missing = [name for name in REQUIRED_COLUMNS if name not in names]
        if missing:
            raise CaseError(
                f"{path} is missing column(s): {', '.join(missing)}. "
                f"Needed at least: {', '.join(REQUIRED_COLUMNS)}. Useful: {', '.join(KNOWN_COLUMNS)}"
            )
        rows = []
        for raw in reader:
            row = {}
            for key, value in raw.items():
                if isinstance(value, list):
                    value = " ".join(part for part in value if part)
                row[(key or "").strip().lower()] = value or ""
            if not any(value.strip() for value in row.values()):
                continue
            rows.append(row)
        return rows


def build_report(
    rows: Sequence[Dict[str, str]],
    as_of: Optional[dt.date] = None,
    time_rule: str = "ceil",
    conversion_factor: Optional[float] = None,
) -> Report:
    report = Report(as_of=as_of or dt.date.today(), time_rule=time_rule, conversion_factor=conversion_factor)
    seen: Counter = Counter()
    for index, row in enumerate(rows, start=2):
        case_id = (row.get("case_id") or "").strip()
        if not case_id:
            report.problems.append(f"row {index}: no case_id")
            continue
        seen[case_id] += 1
        case = build_case(row, report)
        if seen[case_id] > 1:
            case.findings.append(Finding(WARNING, "duplicate_case", f"case id {case_id} appears more than once"))
        report.cases.append(case)
    return report
