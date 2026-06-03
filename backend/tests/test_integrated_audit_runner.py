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

from engine.integrated_audit_runner import IntegratedAuditRunner


class IntegratedAuditRunnerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = ROOT / "data" / "test_tmp" / uuid4().hex
        self.tmp_dir.mkdir(parents=True, exist_ok=True)
        self.base_file = self.tmp_dir / "base.xlsx"
        workbook = Workbook()
        workbook.active.title = "01"
        for name in ["02", "LAIR", "Lead", "LALUR"]:
            workbook.create_sheet(name)
        for sheet in workbook.worksheets:
            sheet["A1"] = f"{sheet.title} header"
            sheet["B2"] = 100
            sheet["C3"] = "=B2+1"
            sheet.merge_cells("D4:E4")
            sheet["D4"] = "merged"
        workbook["LALUR"]["B17"] = "12345678901234567890"
        workbook["LALUR"]["E17"] = "=IFERROR(VLOOKUP($B17,SEMESTRE01,20,FALSE),0)"
        workbook["LALUR"]["F17"] = '=IF($G$11="02",IFERROR(VLOOKUP($B17,SEMESTRE02,20,FALSE),0),0)'
        workbook.save(self.base_file)
        workbook.close()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_integrated_light_audit_uses_regions_samples_and_preserves_export(self) -> None:
        report = IntegratedAuditRunner(self.base_file, self.tmp_dir, timeout_seconds=10).run()

        self.assertEqual(report["mode"], "integrated_light_audit_only")
        self.assertEqual(report["execution_policy"]["full_workbook_scan"], False)
        self.assertTrue(report["summary"]["export_opened_without_error"])
        self.assertEqual(report["summary"]["formulas_replaced_by_values"], 0)
        for sheet_name in ["01", "02", "LAIR", "Lead", "LALUR"]:
            self.assertIn(sheet_name, report["sheet_reports"])
            self.assertEqual(report["sheet_reports"][sheet_name]["source"], "live_workbook_xml")
            self.assertGreaterEqual(len(report["sheet_reports"][sheet_name]["regions_checked"]), 1)


if __name__ == "__main__":
    unittest.main()
