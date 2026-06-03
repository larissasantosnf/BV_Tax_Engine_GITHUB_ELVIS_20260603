from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.vc1_engine import Engine as Vc1Engine
from engines.vc2_engine import Engine as Vc2Engine


class VcEnginesTests(unittest.TestCase):
    def test_vc1_blocks_automatic_insertion(self) -> None:
        result = Vc1Engine("VC1").simulate(
            base_file="dummy.xlsx",
            balancete_file="dummy.xlsx",
            treatments=[{"destination": "VC1", "account": "123"}],
            session={
                "_include_rows": False,
                "_sheet_models": {
                    "VC1": {
                        "sheet_name": "VC1",
                        "exists": True,
                        "rows": [],
                        "max_row": 56,
                        "max_column": 20,
                    }
                },
            },
        )

        self.assertEqual(result["status"], "VC1_ENGINE_DIAGNOSED")
        self.assertEqual(result["inserted_accounts"], [])
        self.assertIn("VC1 nao esta liberada", result["pending_rules"][0])
        self.assertFalse(result["write_validated_released"])
        self.assertEqual(result["formulas_replaced_by_values"], 0)

    def test_vc2_blocks_automatic_insertion(self) -> None:
        result = Vc2Engine("VC2").simulate(
            base_file="dummy.xlsx",
            balancete_file="dummy.xlsx",
            treatments=[{"destination": "VC2", "account": "123"}],
            session={
                "_include_rows": False,
                "_sheet_models": {
                    "VC2": {
                        "sheet_name": "VC2",
                        "exists": True,
                        "rows": [],
                        "max_row": 50,
                        "max_column": 19,
                    }
                },
            },
        )

        self.assertEqual(result["status"], "VC2_ENGINE_DIAGNOSED")
        self.assertEqual(result["inserted_accounts"], [])
        self.assertIn("VC2 nao esta liberada", result["pending_rules"][0])
        self.assertFalse(result["write_validated_released"])
        self.assertEqual(result["formulas_replaced_by_values"], 0)


if __name__ == "__main__":
    unittest.main()
