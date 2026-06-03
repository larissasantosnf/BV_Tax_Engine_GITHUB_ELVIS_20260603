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

from engines.ct_engine import Engine


class CtEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = ROOT / "data" / "test_tmp" / uuid4().hex
        self.tmp_dir.mkdir(parents=True, exist_ok=True)
        self.base_file = self.tmp_dir / "base.xlsx"
        workbook = Workbook()
        workbook.active.title = "CT"
        workbook["CT"]["B1"] = "Conta"
        workbook["CT"]["C1"] = "Descricao"
        workbook.save(self.base_file)
        workbook.close()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_ct_is_viewer_validator_and_does_not_insert_treatments(self) -> None:
        result = Engine("CT").simulate(
            base_file=self.base_file,
            balancete_file=self.base_file,
            treatments=[{"destination": "CT", "account": "999", "description": "Nao inserir"}],
            session={},
        )

        self.assertEqual(result["status"], "CT_VIEWER_VALIDATOR_CLASSIFIED")
        self.assertEqual(result["inserted_accounts"], [])
        self.assertEqual(result["rows_before"], result["rows_after"])
        self.assertEqual(result["updated_totals"]["treatment_destination_enabled"], False)
        self.assertIn("CT nao esta liberada", result["pending_rules"][0])
        self.assertEqual(result["write_validated_released"], False)
        self.assertEqual(result["formulas_replaced_by_values"], 0)


if __name__ == "__main__":
    unittest.main()
