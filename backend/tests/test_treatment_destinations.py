from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import TREATMENT_DESTINATIONS
from core.account_detector import AccountDetector
from core.treatment_engine import TreatmentEngine


class TreatmentDestinationTests(unittest.TestCase):
    def test_only_operational_destinations_are_accepted(self) -> None:
        self.assertEqual(TREATMENT_DESTINATIONS, ["Lead", "ISS", "LALUR", "Ignorar"])

        decisions = [
            {"account": "1", "destination": "Lead"},
            {"account": "2", "destination": "ISS"},
            {"account": "4", "destination": "LALUR"},
            {"account": "5", "destination": "Ignorar"},
        ]
        self.assertEqual(TreatmentEngine().validate_decisions(decisions), [])

        invalid = [
            {"account": "6", "destination": "CT"},
            {"account": "7", "destination": "OFD"},
            {"account": "8", "destination": "P&C PGTO"},
            {"account": "9", "destination": "P&C"},
        ]
        errors = TreatmentEngine().validate_decisions(invalid)
        self.assertEqual(len(errors), 4)

    def test_account_detector_does_not_suggest_non_operational_destinations(self) -> None:
        suggestions = AccountDetector._suggest_destinations("6161520000000000001000000")

        self.assertEqual(suggestions, ["LEAD"])
        self.assertNotIn("CT", suggestions)
        self.assertNotIn("OFD", suggestions)
        self.assertNotIn("P&C", suggestions)

    def test_account_detector_suggests_groups_by_destination(self) -> None:
        self.assertEqual(
            AccountDetector._suggest_groups("6161520000000000001000000"),
            {"Lead": "6161520000000000001000000"},
        )
        self.assertEqual(
            AccountDetector._suggest_groups("7171000000000000000000000"),
            {"ISS": "717"},
        )
        self.assertEqual(AccountDetector._suggest_groups("8174500000000000005000000"), {})


if __name__ == "__main__":
    unittest.main()
