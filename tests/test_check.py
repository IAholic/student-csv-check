import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from rowcheck.check import Rule, check_csv, check_value, load_rules  # noqa: E402
from rowcheck.__main__ import main  # noqa: E402


class RuleFileTests(unittest.TestCase):
    def test_load_scores_rules(self):
        rules = load_rules(ROOT / "rules" / "scores.rules")
        self.assertEqual([r.name for r in rules], ["name", "subject", "score", "exam_date", "seat"])
        score = rules[2]
        self.assertTrue(score.required)
        self.assertEqual((score.minimum, score.maximum), (0.0, 100.0))
        self.assertEqual(rules[1].choices, ["语文", "数学", "英语"])
        self.assertFalse(rules[4].required)

    def test_bad_rule_raises(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.rules"
            p.write_text("score: number\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_rules(p)
            p.write_text("name str\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_rules(p)


class ValueTests(unittest.TestCase):
    def test_int_conversion(self):
        rule = Rule("seat", "int", required=True, minimum=1)
        self.assertEqual(check_value(rule, " 3 "), (3, []))
        self.assertEqual(check_value(rule, "3.5")[1], ["应该是整数，实际是 '3.5'"])
        self.assertEqual(check_value(rule, "0")[1], ["不能小于 1，实际是 0"])

    def test_optional_blank_ok_required_blank_bad(self):
        self.assertEqual(check_value(Rule("seat", "int"), ""), (None, []))
        self.assertEqual(check_value(Rule("score", "float", required=True), "  "), (None, ["不能为空"]))

    def test_float_rejects_nan_and_inf(self):
        rule = Rule("score", "float", required=True)
        self.assertTrue(check_value(rule, "nan")[1])
        self.assertTrue(check_value(rule, "inf")[1])
        self.assertEqual(check_value(rule, "91.5"), (91.5, []))

    def test_date(self):
        rule = Rule("d", "date", required=True)
        self.assertEqual(check_value(rule, "2026-12-20"), (date(2026, 12, 20), []))
        self.assertTrue(check_value(rule, "2026-13-01")[1])
        self.assertTrue(check_value(rule, "2026/12/20")[1])

    def test_boundaries_are_inclusive(self):
        rule = Rule("score", "float", required=True, minimum=0, maximum=100)
        self.assertEqual(check_value(rule, "0")[1], [])
        self.assertEqual(check_value(rule, "100")[1], [])
        self.assertTrue(check_value(rule, "100.5")[1])


class CsvTests(unittest.TestCase):
    def test_sample_rows(self):
        rules = load_rules(ROOT / "rules" / "scores.rules")
        results, notes = check_csv(ROOT / "data" / "scores.csv", rules)
        self.assertEqual(notes, [])
        self.assertEqual(len(results), 10)
        bad_lines = [r.line_no for r in results if r.errors]
        self.assertEqual(bad_lines, [3, 4, 5, 6, 7, 8, 9, 11])
        row4 = results[2]
        self.assertEqual([name for name, _ in row4.errors], ["name", "score"])

    def test_missing_column_reported(self):
        rules = load_rules(ROOT / "rules" / "scores.rules")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.csv"
            p.write_text("name,subject,exam_date\n小明,数学,2026-12-20\n", encoding="utf-8")
            results, notes = check_csv(p, rules)
            self.assertIn("缺少列: score", notes)
            self.assertEqual(results[0].errors, [("score", "整列缺失")])

    def test_exit_codes(self):
        self.assertEqual(main([str(ROOT / "data" / "scores.csv"), str(ROOT / "rules" / "scores.rules")]), 1)
        self.assertEqual(main(["no-such.csv", str(ROOT / "rules" / "scores.rules")]), 2)


if __name__ == "__main__":
    unittest.main()
