from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.pc_pgto_engine import Engine


class PcPgtoEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base_file = (
            Path(__file__).resolve().parents[1]
            / "data"
            / "uploads"
            / "0d92cc7717df41c2b330083f9ca62b30_BV_-_IRCSPC_-_26-04_v2_1.xlsm"
        )

    def test_pc_pgto_blocks_automatic_insertion(self) -> None:
        result = Engine("P&C PGTO").simulate(
            base_file="dummy.xlsx",
            balancete_file="dummy.xlsx",
            treatments=[{"destination": "P&C PGTO", "account": "123"}],
            session={
                "_include_rows": False,
                "_sheet_models": {
                    "P&C PGTO": {
                        "sheet_name": "P&C PGTO",
                        "exists": True,
                        "rows": [],
                        "max_row": 84,
                        "max_column": 15,
                    }
                },
            },
        )

        self.assertEqual(result["status"], "PC_PGTO_ENGINE_DIAGNOSED")
        self.assertEqual(result["inserted_accounts"], [])
        self.assertIn("P&C PGTO nao esta liberada", result["pending_rules"][0])
        self.assertFalse(result["updated_totals"]["append_generic_enabled"])
        self.assertFalse(result["write_validated_released"])
        self.assertEqual(result["formulas_replaced_by_values"], 0)

    def test_pc_pgto_summary_mode_skips_heavy_formula_diagnostic(self) -> None:
        result = Engine("P&C PGTO").simulate(
            base_file=self.base_file,
            balancete_file=self.base_file,
            treatments=[],
            session={
                "month": 4,
                "year": 2026,
                "_include_rows": False,
                "pc_pgto_inputs": {
                    "pis_fonte_04": 100,
                    "cofins_darf_04": 600,
                },
            },
        )

        flow = result["updated_totals"]["manual_payment_input_flow"]
        diagnostic = result["updated_totals"]["formula_diagnostic"]
        self.assertEqual(flow["status"], "PC_PGTO_MANUAL_INPUT_FLOW_VALIDATED")
        self.assertEqual(flow["applied_count"], 2)
        self.assertEqual(diagnostic["status"], "PC_PGTO_DIAGNOSTIC_SKIPPED_IN_FAST_VIEW_MODE")
        self.assertTrue(diagnostic["fast_metadata_mode"])
        self.assertEqual(diagnostic["array_formula_count"], 0)

    def test_pc_pgto_applies_active_month_payment_inputs_in_memory(self) -> None:
        result = Engine("P&C PGTO").simulate(
            base_file=self.base_file,
            balancete_file=self.base_file,
            treatments=[],
            session={
                "month": 4,
                "year": 2026,
                "_include_rows": True,
                "_evaluate_partial_formulas": True,
                "_timeout_seconds": 180,
                "pc_pgto_inputs": {
                    "pis_fonte_04": 100,
                    "pis_dcomp_04": 200,
                    "pis_darf_04": 300,
                    "cofins_fonte_04": 400,
                    "cofins_dcomp_04": 500,
                    "cofins_darf_04": 600,
                },
            },
        )

        flow = result["updated_totals"]["manual_payment_input_flow"]
        diagnostic = result["updated_totals"]["formula_diagnostic"]
        partial = result["updated_totals"]["partial_formula_validation"]
        self.assertEqual(flow["status"], "PC_PGTO_MANUAL_INPUT_FLOW_VALIDATED")
        self.assertEqual(flow["applied_count"], 6)
        self.assertEqual(flow["preserved_count"], 0)
        self.assertEqual({item["destination_cell"] for item in flow["fields"]}, {
            "P&C PGTO!F17",
            "P&C PGTO!G17",
            "P&C PGTO!H17",
            "P&C PGTO!F49",
            "P&C PGTO!G49",
            "P&C PGTO!H49",
        })
        self.assertEqual(diagnostic["array_formula_count"], 24)
        self.assertEqual(diagnostic["array_validated_count"], 24)
        self.assertEqual(diagnostic["array_pending_count"], 0)
        self.assertEqual(diagnostic["array_divergent_count"], 0)
        self.assertEqual(partial["divergent_count"], 0)
        self.assertEqual(result["status"], "PC_PGTO_COMPARE_ONLY_COMPLETE")
        self.assertEqual(partial["pending_count"], 0)
        self.assertEqual(partial["validated"], 130)
        self.assertEqual(partial["formula_reference_context"]["today_source"], "workbook_cache.P&C PGTO!B74")
        self.assertFalse(flow["official_workbook_written"])
        self.assertFalse(flow["export_generated"])

        row_17 = result["rows"][16]
        f17 = next(cell for cell in row_17 if cell["address"] == "F17")
        self.assertEqual(f17["value"], 100)
        self.assertEqual(f17["origin"], "manual_payment_input_applied")


if __name__ == "__main__":
    unittest.main()
