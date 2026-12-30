import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import build_row, predict


class ChurnAppTests(unittest.TestCase):
    def test_build_row_fills_defaults(self):
        row = build_row({})
        self.assertEqual(set(row), set(predict({})["row"]))

    def test_new_month_to_month_fiber_is_high_risk(self):
        out = predict({"tenure": 1, "MonthlyCharges": 95, "Contract": "Month-to-month",
                       "InternetService": "Fiber optic", "TechSupport": "No",
                       "PaymentMethod": "Electronic check"})
        self.assertEqual(out["level"], "high")
        self.assertGreater(out["proba"], 0.6)
        self.assertTrue(out["reasons"])

    def test_long_tenure_two_year_is_lower_risk(self):
        out = predict({"tenure": 68, "MonthlyCharges": 25, "Contract": "Two year",
                       "InternetService": "DSL", "TechSupport": "Yes",
                       "PaymentMethod": "Credit card (automatic)"})
        self.assertLess(out["proba"], 0.3)
        self.assertEqual(out["level"], "low")

    def test_probability_is_bounded(self):
        for tenure in (0, 12, 72):
            p = predict({"tenure": tenure})["proba"]
            self.assertGreaterEqual(p, 0.0)
            self.assertLessEqual(p, 1.0)

    def test_monthly_charge_passes_through(self):
        self.assertEqual(predict({"MonthlyCharges": 88.5})["monthly"], 88.5)


if __name__ == "__main__":
    unittest.main()
