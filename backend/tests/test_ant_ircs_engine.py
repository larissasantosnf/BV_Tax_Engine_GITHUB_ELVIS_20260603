from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.ant_ircs_engine import Engine


class AntIrcsEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base_file = (
            Path(__file__).resolve().parents[1]
            / "data"
            / "uploads"
            / "0d92cc7717df41c2b330083f9ca62b30_BV_-_IRCSPC_-_26-04_v2_1.xlsm"
        )

    def test_ant_ircs_blocks_automatic_insertion(self) -> None:
        result = Engine("ANT-IRCS").simulate(
            base_file="dummy.xlsx",
            balancete_file="dummy.xlsx",
            treatments=[{"destination": "ANT-IRCS", "account": "123"}],
            session={
                "_include_rows": False,
                "_sheet_models": {
                    "ANT-IRCS": {
                        "sheet_name": "ANT-IRCS",
                        "exists": True,
                        "rows": [],
                        "max_row": 74,
                        "max_column": 17,
                    }
                },
            },
        )

        self.assertEqual(result["status"], "ANT_IRCS_ENGINE_DIAGNOSED")
        self.assertEqual(result["inserted_accounts"], [])
        self.assertIn("ANT-IRCS nao esta liberada", result["pending_rules"][0])
        self.assertFalse(result["write_validated_released"])
        self.assertEqual(result["formulas_replaced_by_values"], 0)

    def test_ant_ircs_summary_mode_skips_heavy_formula_diagnostic(self) -> None:
        result = Engine("ANT-IRCS").simulate(
            base_file=self.base_file,
            balancete_file=self.base_file,
            treatments=[],
            session={
                "month": 4,
                "year": 2026,
                "_include_rows": False,
                "ant_ircs_options": {
                    "irpj_opcao_04": "Estimativa",
                    "csll_opcao_04": "Estimativa",
                },
            },
        )

        flow = result["updated_totals"]["manual_option_flow"]
        diagnostic = result["updated_totals"]["formula_diagnostic"]
        self.assertEqual(flow["status"], "ANT_IRCS_MANUAL_OPTION_FLOW_VALIDATED")
        self.assertEqual(flow["applied_count"], 2)
        self.assertEqual(flow["preserved_count"], 22)
        self.assertEqual(diagnostic["status"], "ANT_IRCS_DIAGNOSTIC_SKIPPED_IN_FAST_VIEW_MODE")
        self.assertTrue(diagnostic["fast_metadata_mode"])
        self.assertEqual(diagnostic["array_formula_count"], 0)
        self.assertEqual(diagnostic["array_validated_count"], 0)
        self.assertEqual(diagnostic["array_pending_count"], 0)
        self.assertEqual(diagnostic["array_divergent_count"], 0)
        applied = [item for item in flow["options"] if item["status"] == "manual_option_applied"]
        self.assertEqual({item["selected_option_cell"] for item in applied}, {"ANT-IRCS!H17", "ANT-IRCS!I51"})
        self.assertTrue(all(item["is_active_month"] for item in applied))
        self.assertFalse(flow["official_workbook_written"])
        self.assertFalse(flow["export_generated"])


if __name__ == "__main__":
    unittest.main()
