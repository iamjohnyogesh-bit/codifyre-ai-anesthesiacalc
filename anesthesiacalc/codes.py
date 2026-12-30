"""Reference tables for anesthesia coding.

The base-unit table below is a starting point of commonly published Medicare
base units. Payer contracts differ, so every value can be overridden per case
on the input file, and the tool says when it used its own table instead of
your override.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

# Typical Medicare base units. Override per case with the base_units column.
BASE_UNITS: Dict[str, int] = {
    "00100": 5, "00102": 6, "00104": 4, "00120": 5, "00140": 4, "00142": 5,
    "00160": 5, "00170": 5, "00190": 5, "00192": 7,
    "00300": 7, "00320": 6, "00326": 6, "00350": 9,
    "00400": 4, "00404": 7, "00406": 9, "00450": 5, "00470": 6, "00474": 8,
    "00500": 8, "00520": 5, "00530": 4, "00532": 5,
    "00540": 12, "00541": 15, "00542": 12, "00546": 13, "00548": 15,
    "00550": 7, "00560": 10, "00562": 15,
    "00600": 8, "00620": 8, "00630": 7, "00670": 10,
    "00700": 4, "00730": 5, "00750": 4, "00790": 7,
    "00800": 5, "00810": 6, "00820": 5, "00840": 6, "00860": 6,
    "00902": 6, "00910": 5, "00920": 5,
    "01112": 6, "01120": 8, "01130": 8, "01140": 9, "01150": 9, "01160": 6,
    "01170": 8, "01173": 12,
    "01200": 5, "01210": 8, "01214": 9, "01220": 6, "01230": 8, "01250": 6,
    "01260": 6, "01270": 8,
    "01360": 6, "01380": 5,
    "01400": 5, "01402": 6, "01420": 5, "01430": 6, "01440": 7, "01462": 5,
    "01470": 6, "01480": 5, "01490": 5,
    "01500": 7, "01520": 6,
    "01610": 5, "01620": 5, "01630": 6, "01650": 6, "01670": 5, "01680": 5,
    "01700": 5, "01710": 6, "01730": 5, "01740": 6, "01760": 8, "01770": 7,
    "01780": 5,
    "01810": 6, "01820": 6, "01830": 6, "01840": 6, "01850": 5, "01860": 6,
    "01916": 5, "01920": 7, "01922": 9, "01924": 7, "01926": 12,
    "01930": 7, "01932": 8, "01935": 7, "01936": 7,
    "01951": 3, "01952": 4, "01958": 5, "01960": 5, "01961": 5, "01962": 4,
    "01963": 4, "01965": 3, "01966": 5, "01967": 5, "01968": 5, "01969": 6,
    "01990": 5, "01991": 5, "01992": 6, "01996": 3, "01999": 3,
}

PHYSICAL_STATUS: Dict[str, str] = {
    "P1": "A normal healthy patient",
    "P2": "A patient with mild systemic disease",
    "P3": "A patient with severe systemic disease",
    "P4": "A patient with severe systemic disease that is a constant threat to life",
    "P5": "A moribund patient who is not expected to survive without the operation",
    "P6": "A declared brain-dead patient whose organs are being removed",
}

# Modifiers that mean something to an anesthesia claim. Anything else is a
# warning, not an error, because local payer modifiers exist.
ANESTHESIA_MODIFIERS: Dict[str, str] = {
    "AA": "Anesthesia performed personally by the anesthesiologist",
    "AD": "Medical supervision by a physician: more than four concurrent procedures",
    "QK": "Medical direction of two, three or four concurrent procedures",
    "QX": "CRNA service with medical direction by a physician",
    "QY": "Medical direction of one CRNA by an anesthesiologist",
    "QZ": "CRNA service without medical direction by a physician",
    "GC": "This service was performed in part by a resident under the direction of a teaching physician",
    "G8": "Monitored anesthesia care for deep complex, complicated or markedly invasive surgical procedure",
    "G9": "Monitored anesthesia care for a patient who has a history of severe cardiopulmonary disease",
    "23": "Unusual anesthesia",
    "47": "Anesthesia by surgeon",
    "53": "Discontinued procedure",
    "59": "Distinct procedural service",
    "73": "Discontinued outpatient procedure before anesthesia",
    "74": "Discontinued outpatient procedure after anesthesia",
    "76": "Repeat procedure by same physician",
    "77": "Repeat procedure by another physician",
    "78": "Unplanned return to the operating room",
    "79": "Unrelated procedure or service during the postoperative period",
    "LT": "Left side",
    "RT": "Right side",
    "50": "Bilateral procedure",
    "P1": "Physical status 1",
    "P2": "Physical status 2",
    "P3": "Physical status 3",
    "P4": "Physical status 4",
    "P5": "Physical status 5",
    "P6": "Physical status 6",
}

# Modifiers that mean the anesthesiologist medically directed the case, so the
# case is billed at the medical-direction rate (half the units) rather than
# personally performed.
MEDICAL_DIRECTION_MODIFIERS = ("QK", "QY", "QX", "AD")

TIME_RULES = ("ceil", "nearest", "exact")


def base_units(code: str) -> Optional[int]:
    return BASE_UNITS.get((code or "").strip().upper())


def physical_status(code: str) -> Optional[str]:
    return PHYSICAL_STATUS.get((code or "").strip().upper())


def modifier_label(code: str) -> Optional[str]:
    return ANESTHESIA_MODIFIERS.get((code or "").strip().upper())


def is_medical_direction(modifiers) -> bool:
    return any((modifier or "").strip().upper() in MEDICAL_DIRECTION_MODIFIERS for modifier in modifiers)


def split_modifiers(raw: str) -> List[str]:
    return [part.strip().upper() for part in (raw or "").replace(";", ",").split(",") if part.strip()]


def all_base_units() -> List[Tuple[str, int]]:
    return sorted(BASE_UNITS.items())
