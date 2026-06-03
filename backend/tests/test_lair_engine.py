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

from engines.lair_engine import Engine


class LairEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = ROOT / "data" / "test_tmp" / uuid4().hex
        self.tmp_dir.mkdir(parents=True, exist_ok=True)
        self.base_file = self.tmp_dir / "base.xlsx"
        workbook = Workbook()
        workbook.active.title = "LALUR"
        workbook["LALUR"]["G10"] = 2026
        workbook["LALUR"]["G11"] = "01"
        lair = workbook.create_sheet("LAIR")
        for row in range(1, 24):
            lair.cell(row, 1).value = ""
        lair["B14"] = "100"
        lair["B16"] = "200"
        lair["B20"] = "300"
        lair["B21"] = "400"
        lair["C14"] = 1
        lair["C16"] = 2
        lair["C18"] = 3
        lair["H14"] = 0
        lair["H16"] = 0
        workbook.create_sheet("01")
        workbook.create_sheet("02")
        workbook.save(self.base_file)
        workbook.close()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_lair_uses_pc_dependency_rows_without_marking_cached_pc(self) -> None:
        pc_rows = [[{"value": ""} for _ in range(27)] for _ in range(261)]
        pc_rows[254][26]["value"] = 30
        pc_rows[260][26]["value"] = 40
        pc_rows[241][26]["value"] = 10
        pc_rows[245][26]["value"] = 20

        result = Engine("LAIR").simulate(
            base_file=self.base_file,
            balancete_file=self.base_file,
            treatments=[],
            session={
                "month": 4,
                "year": 2026,
                "_dependency_sheet_rows": {"P&C": pc_rows},
                "_dependency_sheet_status": {"P&C": "PC_INSERTION_ENGINE_VALIDATED"},
                "_dependency_sheet_source": {"P&C": "memory_engine_rows"},
            },
        )

        self.assertEqual(result["status"], "LAIR_VIEWER_CALCULATION_VALIDATED")
        self.assertEqual(result["pending_rules"], [])
        self.assertEqual(result["updated_totals"]["pc_dependency_status"], "PC_INSERTION_ENGINE_VALIDATED")
        self.assertEqual(result["updated_totals"]["pc_dependency_source"], "memory_engine_rows")
        self.assertEqual(result["write_validated_released"], False)
        self.assertEqual(result["formulas_replaced_by_values"], 0)


if __name__ == "__main__":
    unittest.main()
