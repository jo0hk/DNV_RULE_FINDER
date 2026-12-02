"""
tests/test_guard.py — LLM이 뽑은 입력값을 문장과 대조하는 안전장치(guard.py) 검증

실행:  python -m unittest discover -s tests
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import calc  # noqa: E402
import guard  # noqa: E402
from formulas.hull import GRADE_REH  # noqa: E402


class Numbers(unittest.TestCase):
    def test_units_and_separators(self):
        self.assertEqual(guard.numbers("P = 0.15 N/mm2, panel 2,400 x 800 mm, span 3.2m, 120 kPa, L = 180"),
                         [(0.15, "n/mm2"), (2400, None), (800, "mm"), (3.2, "m"), (120, "kpa"), (180, None)])

    def test_unit_spellings(self):
        for text, unit in [("5 kN/m²", "kn/m2"), ("5 kN/m^2", "kn/m2"), ("5 MPa", "mpa"), ("5 metres", "m"), ("a 180-m ship", "m"),
                           ("5 bar", "bar"), ("5 N / mm2", "n/mm2")]:
            self.assertEqual(guard.numbers(text)[0][1], unit, text)

    def test_digits_in_names_are_not_values(self):
        self.assertEqual(guard.numbers("D36 and AH32 plates, R1, AC-II, pressure in kN/m2"), [])
        self.assertEqual(guard.numbers("E40 steel, AH-36, R2"), [])

    def test_negative_and_symbols(self):
        self.assertEqual(guard.numbers("stress -80 N/mm2, CB=0.82, TSC + 4.6 m"), [(80, "n/mm2"), (0.82, None), (4.6, "m")])


class Grades(unittest.TestCase):
    def test_every_grade_of_table_1(self):
        for grade, reh in GRADE_REH.items():
            text = f"grade {grade} plating" if len(grade) == 1 else f"{grade} plating"
            self.assertEqual(set(guard.steel_grades(text).values()), {reh}, text)

    def test_spellings(self):
        for text, reh in [("AH36 plates", 355), ("DH 32", 315), ("NV E40", 390), ("NV D steel", 235), ("plates in A steel", 235), ("E36Z35 plate", 355),
                          ("mild steel", 235), ("normal strength steel", 235), ("B-grade", 235), ("steel d36", 355)]:
            self.assertEqual(set(guard.steel_grades(text).values()), {reh}, text)

    def test_not_a_grade(self):
        for text in ["a 36 mm plate", "B = 32 m", "breadth B 32 m", "AC-I, R2", "a ship with L = 240 m", "a steel deck", "A steel ship"]:
            self.assertEqual(guard.steel_grades(text), {}, text)

    def test_wrong_reh_is_replaced_by_table_value(self):
        args, notes = guard.check("Bottom plating in D36, L = 225 m", "min_plate_thickness",
                                  {"location": "shell_bottom", "length": 225, "reh": 315})
        self.assertEqual(args["reh"], 355)
        self.assertIn("read 315", notes[0])

    def test_reh_left_out_by_llm_is_filled_from_grade(self):
        args, _ = guard.check("k for A32 steel", "material_factor", {})
        self.assertEqual(args["reh"], 315)

    def test_correct_reh_gives_no_note(self):
        self.assertEqual(guard.check("k for A32 steel", "material_factor", {"reh": 315}), ({"reh": 315}, []))

    def test_several_grades(self):
        text = "Upgraded from grade A to D32. k?"
        self.assertEqual(guard.check(text, "material_factor", {"reh": 315})[0]["reh"], 315)
        with self.assertRaises(guard.Rejected):
            guard.check(text, "material_factor", {"reh": 355})

    def test_grade_and_yield_stress_disagree(self):
        with self.assertRaises(guard.Rejected):
            guard.check("A36 steel with yield stress 315 N/mm2", "material_factor", {"reh": 315})


class Profiles(unittest.TestCase):
    def test_spellings(self):
        for text, profile in [("T-profile", "flat_or_T"), ("a flat bar", "flat_or_T"), ("tee section", "flat_or_T"), ("T bar", "flat_or_T"),
                              ("bulb flat", "bulb"), ("HP 200x10", "bulb"), ("inverted angle", "L"), ("angle (L) profile", "L"),
                              ("L-bar", "L"), ("unsymmetrical profile", "L")]:
            self.assertEqual(guard.profiles(text), [profile], text)

    def test_angle_of_plating_is_not_a_profile(self):
        self.assertEqual(guard.profiles("angle between web and plating 75 degrees"), [])

    def stiffener(self, text, **extra):
        args = {"pressure": 150, "spacing": 750, "span": 3.2, "reh": 355, **extra}
        return guard.check(text + " spacing 750 mm, span 3.2 m, 150 kN/m2, ReH 355", "stiffener_section_modulus", args)

    def test_wrong_profile_is_replaced(self):
        args, notes = self.stiffener("T-profile,", profile="bulb")
        self.assertEqual(args["profile"], "flat_or_T")
        self.assertEqual(len(notes), 1)

    def test_invented_profile_is_rejected(self):
        with self.assertRaises(guard.Rejected):
            self.stiffener("Longitudinal,", profile="bulb")


class InventedNumbers(unittest.TestCase):
    PLATE = {"panel_length": 2400, "panel_breadth": 800, "pressure": 150, "reh": 235}

    def rejected(self, text, name, args):
        with self.assertRaises(guard.Rejected) as caught:
            guard.check(text, name, args)
        return caught.exception.names

    def test_unit_conversion_is_accepted(self):
        for text in ["0.15 N/mm2, 2.4 m x 0.8 m, mild steel", "150 kPa, 2400 x 800 mm, grade A", "1.5 bar, 240 cm by 80 cm, ReH 235",
                     "0.15 MPa, panel 2,400 mm long and 0.8 m wide, ReH 235 N/mm2"]:
            guard.check(text, "plate_lateral_pressure", self.PLATE)

    def test_missing_number(self):
        self.assertEqual(self.rejected("L = 180 m, B = 30 m, mild steel", "hull_girder_min_modulus",
                                       {"length": 180, "breadth": 30, "block_coefficient": 0.5, "reh": 235}), ["block_coefficient"])

    def test_yield_stress_not_stated(self):
        self.assertEqual(self.rejected("150 kN/m2, panel 2400 x 800 mm", "plate_lateral_pressure", self.PLATE), ["reh"])

    def test_one_number_cannot_support_two_inputs(self):
        self.assertEqual(self.rejected("150 kN/m2, spacing 800 mm, mild steel", "plate_lateral_pressure",
                                       {**self.PLATE, "panel_length": 800}), ["panel_breadth"])
        guard.check("150 kN/m2, square panel of 800 mm, mild steel", "plate_lateral_pressure", {**self.PLATE, "panel_length": 800})
        guard.check("150 kN/m2, panel 800 x 800 mm, mild steel", "plate_lateral_pressure", {**self.PLATE, "panel_length": 800})

    def test_number_with_another_kind_of_unit_is_not_evidence(self):
        self.assertEqual(self.rejected("spacing 800 mm, A36, 150 mm flange", "plate_lateral_pressure",
                                       {"panel_breadth": 800, "pressure": 150, "reh": 355}), ["pressure"])

    def test_zero_stress_needs_no_number(self):
        guard.check("150 kN/m2, 2400 x 800 mm, mild steel", "plate_lateral_pressure", {**self.PLATE, "sigma_hg": 0})

    def test_invented_stress(self):
        self.assertEqual(self.rejected("150 kN/m2, 2400 x 800 mm, mild steel", "plate_lateral_pressure",
                                       {**self.PLATE, "sigma_hg": 90}), ["sigma_hg"])

    def test_rejection_reaches_the_caller(self):
        out = calc.solve("L = 180 m, B = 30 m, mild steel", caller=lambda *_: {
            "name": "hull_girder_min_modulus", "args": {"length": 180, "breadth": 30, "block_coefficient": 0.5, "reh": 235}})
        self.assertEqual((out["status"], out["by"], out["missing"]), ("refused", "guard", ["block_coefficient"]))

    def test_note_reaches_the_result(self):
        out = calc.solve("k for D36", caller=lambda *_: {"name": "material_factor", "args": {"reh": 315}})
        self.assertAlmostEqual(out["result"].value, 0.72)
        self.assertTrue(any("Table 1" in note for note in out["result"].notes))


if __name__ == "__main__":
    unittest.main()
