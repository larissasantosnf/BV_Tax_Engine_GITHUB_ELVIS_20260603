from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.prev_engine import Engine


class PrevEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base_file = Path(__file__).resolve().parents[1] / "data" / "uploads" / "0d92cc7717df41c2b330083f9ca62b30_BV_-_IRCSPC_-_26-04_v2_1.xlsm"

    def test_prev_blocks_automatic_insertion(self) -> None:
        result = Engine("PREV").simulate(
            base_file="dummy.xlsx",
            balancete_file="dummy.xlsx",
            treatments=[{"destination": "PREV", "account": "123"}],
            session={
                "_include_rows": False,
                "_sheet_models": {
                    "PREV": {
                        "sheet_name": "PREV",
                        "exists": True,
                        "rows": [],
                        "max_row": 28,
                        "max_column": 4,
                    }
                },
            },
        )

        self.assertEqual(result["status"], "PREV_ENGINE_DIAGNOSED")
        self.assertEqual(result["inserted_accounts"], [])
        self.assertIn("PREV nao esta liberada", result["pending_rules"][0])
        self.assertFalse(result["write_validated_released"])
        self.assertEqual(result["formulas_replaced_by_values"], 0)

    def test_prev_applies_manual_inputs_in_memory_and_preserves_missing_values(self) -> None:
        result = Engine("PREV").simulate(
            base_file=self.base_file,
            balancete_file=self.base_file,
            treatments=[],
            session={
                "_include_rows": True,
                "prev_inputs": {
                    "remuneracao_abril": 123456.78,
                },
            },
        )

        flow = result["updated_totals"]["manual_input_flow"]
        self.assertEqual(flow["status"], "PREV_MANUAL_INPUT_FLOW_VALIDATED")
        self.assertEqual(flow["applied_count"], 1)
        self.assertEqual(flow["preserved_count"], 11)
        april = next(item for item in flow["fields"] if item["field"] == "remuneracao_abril")
        january = next(item for item in flow["fields"] if item["field"] == "remuneracao_janeiro")
        self.assertEqual(april["destination_cell"], "PREV!C11")
        self.assertEqual(april["status"], "manual_input_applied")
        self.assertEqual(april["effective_value"], 123456.78)
        self.assertEqual(january["status"], "manual_input_preserved")
        self.assertFalse(flow["official_workbook_written"])
        self.assertFalse(flow["export_generated"])

        row_11 = result["rows"][10]
        c11 = next(cell for cell in row_11 if cell["address"] == "C11")
        d11 = next(cell for cell in row_11 if cell["address"] == "D11")
        self.assertEqual(c11["value"], 123456.78)
        self.assertEqual(c11["origin"], "manual_input_applied")
        self.assertAlmostEqual(d11["value"], 24691.356)
        self.assertEqual(d11["formula_display"], "simulated_value")


if __name__ == "__main__":
    unittest.main()
