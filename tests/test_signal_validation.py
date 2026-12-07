import unittest

from signal_research.__main__ import load_registry
from signal_research.validation import SELECTED, VALIDATION


class SignalValidationTests(unittest.TestCase):
    def test_validation_scores_the_three_signals_that_passed_development(self):
        registry = load_registry().set_index("signal")
        self.assertEqual(len(VALIDATION), 72)
        self.assertEqual((VALIDATION[0].date().isoformat(), VALIDATION[-1].date().isoformat()),
                         ("2015-01-31", "2020-12-31"))
        self.assertTrue(set(SELECTED) <= set(registry.index))


if __name__ == "__main__":
    unittest.main()
