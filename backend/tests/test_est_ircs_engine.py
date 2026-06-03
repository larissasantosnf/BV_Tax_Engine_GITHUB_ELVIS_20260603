from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.est_ircs_engine import Engine


class EstIrcsEngineTests(unittest.TestCase):
    def test_est_ircs_blocks_automatic_insertion(self) -> None:
        engine = Engine("EST-IRCS")
        result = engine.simulate(
            base_file="dummy.xlsx",
            balancete_file="dummy.xlsx",
            treatments=[{"destination": "EST-IRCS", "account": "123"}],
            session={
                "_include_rows": False,
                "_sheet_models": {
                    "EST-IRCS": {
                        "sheet_name": "EST-IRCS",
                        "exists": True,
                        "rows": [],
                        "max_row": 367,
                        "max_column": 26,
                    }
                },
            },
        )

        self.assertEqual(result["status"], "EST_IRCS_ENGINE_DIAGNOSED")
        self.assertEqual(result["inserted_accounts"], [])
        self.assertIn("EST-IRCS nao esta liberada", result["pending_rules"][0])
        self.assertFalse(result["write_validated_released"])
        self.assertEqual(result["formulas_replaced_by_values"], 0)


if __name__ == "__main__":
    unittest.main()
