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

from engines.aa_engine import Engine as AAEngine


class AAMonthlyEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = ROOT / "data" / "test_tmp" / uuid4().hex
        self.tmp_dir.mkdir(parents=True, exist_ok=True)
        self.base_file = self.tmp_dir / "base.xlsx"
        self.balancete_file = self.tmp_dir / "balancete.xlsx"
        self._create_base_workbook()
        self._create_balancete_workbook()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_aa_rebuilds_from_active_01_and_preserves_formula_columns(self) -> None:
        result = AAEngine("AA").simulate(
            base_file=self.base_file,
            balancete_file=self.balancete_file,
            treatments=[],
            session={
                "month": 4,
                "year": 2026,
                "period_context": {"active_sheet": "01", "inactive_sheet": "02"},
                "_include_rows": True,
            },
        )

        self.assertEqual(result["status"], "AA_MONTHLY_ENGINE_VALIDATED")
        self.assertTrue(result["hidden_operational_sheet"])
        self.assertTrue(result["visible_a_a_sheet_ignored"])
        self.assertEqual(result["updated_totals"]["source_active_sheet"], "01")
        self.assertEqual(result["updated_totals"]["range_used_by_lalur"], "AA!C:W")
        self.assertEqual(result["formulas_replaced_by_values"], 0)
        self.assertEqual(result["write_validated_released"], False)

        row = result["rows"][1]
        self.assertEqual(row[2]["value"], "1234567890123456789012345")
        self.assertIsInstance(row[2]["value"], str)
        self.assertEqual(row[12]["value"], "1234567890123")
        self.assertEqual(row[18]["value"], 100.0)
        self.assertEqual(row[19]["value"], 20.0)
        self.assertEqual(row[20]["value"], 5.0)
        self.assertEqual(row[21]["value"], 115.0)
        self.assertEqual(row[22]["value"], 15.0)
        for index in (12, 18, 19, 20, 21, 22):
            self.assertTrue(row[index]["formula"])
            self.assertTrue(str(row[index]["formula_text"]).startswith("="))

    def test_aa_uses_active_02_for_second_semester_context(self) -> None:
        result = AAEngine("AA").simulate(
            base_file=self.base_file,
            balancete_file=self.balancete_file,
            treatments=[],
            session={
                "month": 7,
                "year": 2026,
                "period_context": {"active_sheet": "02", "inactive_sheet": "01"},
                "_include_rows": False,
            },
        )

        self.assertEqual(result["status"], "AA_MONTHLY_ENGINE_VALIDATED")
        self.assertEqual(result["updated_totals"]["source_active_sheet"], "02")
        self.assertEqual(result["updated_totals"]["cache_comparison"], "pending_until_export_or_official_monthly_aa_available")

    def _create_base_workbook(self) -> None:
        workbook = Workbook()
        workbook.active.title = "LALUR"
        workbook.create_sheet("01")
        workbook.create_sheet("02")
        aa_sheet = workbook.create_sheet("AA")
        aa_sheet.sheet_state = "hidden"
        workbook.create_sheet("A A")
        for sheet_name in ("01", "02", "AA"):
            sheet = workbook[sheet_name]
            for column in range(1, 24):
                sheet.cell(1, column, f"H{column}")
        workbook.save(self.base_file)
        workbook.close()

    def _create_balancete_workbook(self) -> None:
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "BV"
        sheet.append([
            "Agência",
            "Descrição",
            "Conta contábil",
            "Identificador ativo (A) / Passivo (P)",
            "Ident. grau c. contábil",
            "Saldo anterior",
            "Sinal Saldo anterior",
            "Valor Débito",
            "Valor crédito",
            "Saldo atual",
            "Sinal Saldo atual",
            "Tipo de conta",
            "Ignorada",
        ])
        sheet.append([
            "001",
            "Conta teste",
            "1234567890123456789012345",
            "A",
            8,
            100,
            "D",
            20,
            5,
            115,
            "D",
            "A",
            "x",
        ])
        workbook.save(self.balancete_file)
        workbook.close()


if __name__ == "__main__":
    unittest.main()
