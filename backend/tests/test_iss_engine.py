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

from engines.iss_engine import Engine as ISSEngine


class ISSEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = ROOT / "data" / "test_tmp" / uuid4().hex
        self.tmp_dir.mkdir(parents=True, exist_ok=True)
        self.base_file = self.tmp_dir / "base.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "ISS"
        sheet.append(["", "COSIF", "DESCRICAO", "SERVICO", "", "Atual", "", "Anterior", "Dif"])
        sheet.append(["", "7171000000000000000000000", "Conta 717 A", "150801000.05875", "", '=ROUND(-IFERROR(VLOOKUP($B2,INDIRECT("SEMESTRE"&LALUR!$G$11),21,FALSE),0),2)', "", 0, "=H2-F2"])
        sheet.append(["", "7179000000000000000000000", "Conta 717 Z", "150801000.05875", "", '=ROUND(-IFERROR(VLOOKUP($B3,INDIRECT("SEMESTRE"&LALUR!$G$11),21,FALSE),0),2)', "", 0, "=H3-F3"])
        sheet.append(["", "7191000000000000000000000", "Conta 719", "150801000.05875", "", '=ROUND(-IFERROR(VLOOKUP($B4,INDIRECT("SEMESTRE"&LALUR!$G$11),21,FALSE),0),2)', "", 0, "=H4-F4"])
        sheet["B2"].style = sheet["B3"].style
        workbook.save(self.base_file)
        workbook.close()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_inserts_717_account_in_numeric_order_copying_formula_shape(self) -> None:
        result = ISSEngine("ISS").simulate(
            base_file=self.base_file,
            balancete_file=self.base_file,
            treatments=[{
                "account": "7175000000000000000000000",
                "description": "Nova conta 717",
                "destination": "ISS",
                "group": "717",
            }],
            session={"_include_rows": True},
        )

        self.assertEqual(result["status"], "ISS_INSERTION_ENGINE_VALIDATED")
        self.assertEqual(result["updated_totals"]["insert_row"], 3)
        self.assertEqual(result["updated_totals"]["formula_copied"], True)
        self.assertEqual(result["updated_totals"]["style_copied"], True)
        self.assertEqual(result["formulas_replaced_by_values"], 0)
        self.assertEqual(result["write_validated_released"], False)
        inserted = result["rows"][2]
        self.assertEqual(inserted[1]["value"], "7175000000000000000000000")
        self.assertEqual(inserted[2]["value"], "Nova conta 717")
        self.assertTrue(inserted[5]["formula"])
        self.assertIn("$B3", inserted[5]["formula_text"])
        self.assertEqual(result["rows"][3][1]["value"], "7179000000000000000000000")

    def test_non_717_iss_treatment_stays_pending(self) -> None:
        result = ISSEngine("ISS").simulate(
            base_file=self.base_file,
            balancete_file=self.base_file,
            treatments=[{
                "account": "7195000000000000000000000",
                "description": "Conta fora 717",
                "destination": "ISS",
                "group": "719",
            }],
            session={"_include_rows": True},
        )

        self.assertEqual(result["status"], "ISS_INSERTION_ENGINE_PENDING_RULE")
        self.assertEqual(result["inserted_accounts"], [])
        self.assertEqual(result["updated_totals"]["unsupported_destinations_count"], 1)


if __name__ == "__main__":
    unittest.main()
