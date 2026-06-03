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

from engines.pc_engine import Engine as PCEngine


class PCEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = ROOT / "data" / "test_tmp" / uuid4().hex
        self.tmp_dir.mkdir(parents=True, exist_ok=True)
        self.base_file = self.tmp_dir / "base.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "P&C"
        sheet.append(["", "RAZAO - DESCRICAO DA CONTA", "", "", "", "CONTA COSIF", "Valor"])
        sheet.append(["", "RECEITAS OPERACIONAIS", "", "", "", "7100000000000000000000000", "=IF($F2<>\"\",1,0)"])
        sheet.append(["", "RENDAS 711", "", "", "", "7111000000000000000000000", "=IF($F3<>\"\",1,0)"])
        sheet.append(["", "RENDAS 712", "", "", "", "7121000000000000000000000", "=IF($F4<>\"\",1,0)"])
        sheet.append(["", "TOTAL DAS RECEITAS", "", "", "", "7000000000000000000000000", "=SUM(G2:G4)"])
        workbook.save(self.base_file)
        workbook.close()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_inserts_group_7_revenue_account_in_numeric_order(self) -> None:
        result = PCEngine("P&C").simulate(
            base_file=self.base_file,
            balancete_file=self.base_file,
            treatments=[{
                "account": "7115000000000000000000000",
                "description": "Nova receita operacional",
                "destination": "P&C",
                "group": "receitas_grupo_7",
            }],
            session={"_include_rows": True},
        )

        self.assertEqual(result["status"], "PC_INSERTION_ENGINE_VALIDATED")
        self.assertEqual(result["updated_totals"]["insert_row"], 4)
        self.assertEqual(result["updated_totals"]["formula_copied"], True)
        self.assertEqual(result["updated_totals"]["style_copied"], True)
        self.assertEqual(result["formulas_replaced_by_values"], 0)
        self.assertEqual(result["write_validated_released"], False)
        inserted = result["rows"][3]
        self.assertEqual(inserted[5]["value"], "7115000000000000000000000")
        self.assertEqual(inserted[1]["value"], "Nova receita operacional")
        self.assertTrue(inserted[6]["formula"])
        self.assertIn("$F4", inserted[6]["formula_text"])
        self.assertEqual(result["rows"][4][5]["value"], "7121000000000000000000000")

    def test_unsupported_pc_group_stays_pending(self) -> None:
        result = PCEngine("P&C").simulate(
            base_file=self.base_file,
            balancete_file=self.base_file,
            treatments=[{
                "account": "7115000000000000000000000",
                "description": "Nova receita sem grupo seguro",
                "destination": "P&C",
                "group": "deducoes",
            }],
            session={"_include_rows": True},
        )

        self.assertEqual(result["status"], "PC_INSERTION_ENGINE_PENDING_RULE")
        self.assertEqual(result["inserted_accounts"], [])
        self.assertEqual(result["updated_totals"]["unsupported_destinations_count"], 1)


if __name__ == "__main__":
    unittest.main()
