"""Reference tables."""

from __future__ import annotations

import unittest

from anesthesiacalc import codes


class BaseUnitTests(unittest.TestCase):
    def test_table_is_not_empty(self):
        self.assertGreater(len(codes.BASE_UNITS), 50)

    def test_every_code_is_five_digits(self):
        for code in codes.BASE_UNITS:
            self.assertEqual(len(code), 5, code)
            self.assertTrue(code.isdigit(), code)

    def test_every_value_is_positive(self):
        for code, value in codes.BASE_UNITS.items():
            self.assertGreater(value, 0, code)

    def test_lookup_is_case_and_space_tolerant(self):
        self.assertEqual(codes.base_units(" 00541 "), codes.BASE_UNITS["00541"])
        self.assertEqual(codes.base_units("00541"), 15)

    def test_unknown_code_is_none(self):
        self.assertIsNone(codes.base_units("99999"))
        self.assertIsNone(codes.base_units(""))

    def test_all_base_units_is_sorted(self):
        listed = codes.all_base_units()
        self.assertEqual(listed, sorted(listed))
        self.assertEqual(len(listed), len(codes.BASE_UNITS))


class StatusTests(unittest.TestCase):
    def test_six_status_codes(self):
        self.assertEqual(sorted(codes.PHYSICAL_STATUS), ["P1", "P2", "P3", "P4", "P5", "P6"])

    def test_lookup(self):
        self.assertIn("healthy", codes.physical_status("p1").lower())
        self.assertIsNone(codes.physical_status("P9"))
        self.assertIsNone(codes.physical_status(""))

    def test_every_status_has_a_description(self):
        for code, text in codes.PHYSICAL_STATUS.items():
            self.assertTrue(text.strip(), code)


class ModifierTests(unittest.TestCase):
    def test_common_modifiers_are_known(self):
        for modifier in ("AA", "QK", "QX", "QY", "QZ", "AD", "G8", "G9", "23", "47", "LT", "RT", "50"):
            self.assertIsNotNone(codes.modifier_label(modifier), modifier)

    def test_unknown_modifier_is_none(self):
        self.assertIsNone(codes.modifier_label("ZZ"))
        self.assertIsNone(codes.modifier_label(""))

    def test_split_modifiers_handles_commas_and_spaces(self):
        self.assertEqual(codes.split_modifiers(" aa, qk "), ["AA", "QK"])
        self.assertEqual(codes.split_modifiers("AA;QK"), ["AA", "QK"])
        self.assertEqual(codes.split_modifiers(""), [])
        self.assertEqual(codes.split_modifiers(None), [])

    def test_split_modifiers_drops_empty_parts(self):
        self.assertEqual(codes.split_modifiers("AA,,QK,"), ["AA", "QK"])

    def test_medical_direction_detection(self):
        self.assertTrue(codes.is_medical_direction(["QK", "QX"]))
        self.assertTrue(codes.is_medical_direction(["qy"]))
        self.assertFalse(codes.is_medical_direction(["AA"]))
        self.assertFalse(codes.is_medical_direction([]))

    def test_medical_direction_modifiers_are_all_known(self):
        for modifier in codes.MEDICAL_DIRECTION_MODIFIERS:
            self.assertIsNotNone(codes.modifier_label(modifier), modifier)

    def test_time_rules_listed(self):
        self.assertEqual(codes.TIME_RULES, ("ceil", "nearest", "exact"))


if __name__ == "__main__":
    unittest.main()
