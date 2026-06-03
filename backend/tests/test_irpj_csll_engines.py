from __future__ import annotations

from pathlib import Path
import shutil
import sys
import unittest
from uuid import uuid4

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.csll_engine import Engine as CsllEngine
from engines.irpj_engine import Engine as IrpjEngine


class IrpjCsllEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = ROOT / "data" / "test_tmp" / uuid4().hex
        self.tmp_dir.mkdir(parents=True, exist_ok=True)
        self.base_file = self.tmp_dir / "base.xlsx"
        workbook = Workbook()
        workbook.active.title = "IRPJ"
        workbook["IRPJ"]["A1"] = "IRPJ"
        workbook.create_sheet("CSLL")
        workbook["CSLL"]["A1"] = "CSLL"
        workbook.save(self.base_file)
        workbook.close()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_irpj_is_viewer_input_and_blocks_treatment_insert(self) -> None:
        result = IrpjEngine("IRPJ").simulate(
            base_file=self.base_file,
            balancete_file=self.base_file,
            treatments=[{"destination": "IRPJ", "account": "999"}],
            session={},
        )

        self.assertEqual(result["status"], "IRPJ_VIEWER_INPUT_CLASSIFIED")
        self.assertEqual(result["inserted_accounts"], [])
        self.assertEqual(result["rows_before"], result["rows_after"])
        self.assertEqual(result["updated_totals"]["treatment_destination_enabled"], False)
        self.assertIn("IRPJ nao esta liberada", result["pending_rules"][0])
        self.assertEqual(result["write_validated_released"], False)
        self.assertEqual(result["formulas_replaced_by_values"], 0)

    def test_csll_is_viewer_input_and_blocks_treatment_insert(self) -> None:
        result = CsllEngine("CSLL").simulate(
            base_file=self.base_file,
            balancete_file=self.base_file,
            treatments=[{"destination": "CSLL", "account": "999"}],
            session={},
        )

        self.assertEqual(result["status"], "CSLL_VIEWER_INPUT_CLASSIFIED")
        self.assertEqual(result["inserted_accounts"], [])
        self.assertEqual(result["rows_before"], result["rows_after"])
        self.assertEqual(result["updated_totals"]["treatment_destination_enabled"], False)
        self.assertIn("CSLL nao esta liberada", result["pending_rules"][0])
        self.assertEqual(result["write_validated_released"], False)
        self.assertEqual(result["formulas_replaced_by_values"], 0)


if __name__ == "__main__":
    unittest.main()
