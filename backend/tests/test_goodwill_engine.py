from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.goodwill_engine import Engine


class GoodwillEngineTests(unittest.TestCase):
    def test_goodwill_blocks_automatic_insertion(self) -> None:
        engine = Engine("Goodwill")
        result = engine.simulate(
            base_file="dummy.xlsx",
            balancete_file="dummy.xlsx",
            treatments=[{"destination": "Goodwill", "account": "123"}],
            session={
                "_include_rows": False,
                "_sheet_models": {
                    "Goodwill": {
                        "sheet_name": "Goodwill",
                        "exists": True,
                        "rows": [],
                        "max_row": 43,
                        "max_column": 28,
                    }
                },
            },
        )

        self.assertEqual(result["status"], "GOODWILL_ENGINE_DIAGNOSED")
        self.assertEqual(result["inserted_accounts"], [])
        self.assertIn("Goodwill nao esta liberada", result["pending_rules"][0])
        self.assertFalse(result["write_validated_released"])
        self.assertEqual(result["formulas_replaced_by_values"], 0)


if __name__ == "__main__":
    unittest.main()
