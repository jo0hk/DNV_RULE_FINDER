"""
tests/test_answer_calc.py — 답변 생성(rag.generate)에 공식 엔진의 계산 결과가 들어가는지 확인. LLM은 부르지 않는다

실행:  python -m unittest discover -s tests
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import calc  # noqa: E402
import rag  # noqa: E402

CHUNK = {"text": "DNV-RU-SHIP Pt.3 Ch.6 Sec.3 [1.1] | path\nThe net thickness shall not be less than ...",
         "meta": {"edition": "July 2025", "page": 315, "ref": "DNV-RU-SHIP Pt.3 Ch.6 Sec.3 [1.1]"}}
QUESTION = "Minimum net thickness of bottom shell plating, rule length 180 m, A32 steel?"


def outcome(name, **args):
    return calc.solve(QUESTION, caller=lambda *_: {"name": name, "args": args})


class CalcBlock(unittest.TestCase):
    def test_calculated(self):
        block = rag.calc_block(outcome("min_plate_thickness", location="shell_bottom", length=180, reh=315))
        self.assertIn("[Verified calculation by the rule formula engine]", block)
        self.assertIn("t = 10.06 mm", block)              # 결과
        self.assertIn("Ch.6 Sec.3 [1.1.1]", block)        # 근거 조항
        self.assertIn("a + b L2 sqrt(k)", block)          # 단계

    def test_refused(self):
        block = rag.calc_block({"status": "refused", "is_calculation": True, "reason": "C_B missing",
                                "missing": ["block_coefficient"]})
        self.assertIn("not performed: C_B missing (missing: block_coefficient)", block)

    def test_not_a_calculation_or_failed(self):
        self.assertEqual(rag.calc_block(None), "")
        self.assertEqual(rag.calc_block({"status": "refused", "is_calculation": False, "reason": "general question"}), "")
        self.assertEqual(rag.calc_block({"status": "error", "reason": "timeout"}), "")


class Generate(unittest.TestCase):
    def sent(self, calc_outcome):
        with mock.patch.object(rag, "chat", return_value="answer") as chat:
            self.assertEqual(rag.generate(QUESTION, [CHUNK], None, calc_outcome), "answer")
        system, user = chat.call_args[0]
        return system, user

    def test_calculation_goes_before_the_excerpts(self):
        system, user = self.sent(outcome("min_plate_thickness", location="shell_bottom", length=180, reh=315))
        self.assertLess(user.index("[Verified calculation"), user.index("[DNV rule excerpts]"))
        self.assertIn("Do not recalculate", system)

    def test_without_calculation_the_message_is_unchanged(self):
        _, user = self.sent(None)
        self.assertNotIn("Verified calculation", user)
        self.assertEqual(user, f"[Input sentence]\n{QUESTION}\n\n[DNV rule excerpts]{rag.excerpts([CHUNK])}")


if __name__ == "__main__":
    unittest.main()
