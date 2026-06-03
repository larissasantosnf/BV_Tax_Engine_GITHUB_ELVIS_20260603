from __future__ import annotations

from datetime import date
from pathlib import Path
import sys
import unittest

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.lead_engine import LeadFormulaContext


class LeadEngineTests(unittest.TestCase):
    def test_lead_header_date_uses_selected_period_instead_of_stale_base_g8(self) -> None:
        tmp_dir = ROOT / "data" / "tmp_tests"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        path = tmp_dir / "lead_period.xlsx"

        workbook = Workbook()
        lalur = workbook.active
        lalur.title = "LALUR"
        lalur["G8"] = date(2026, 3, 31)
        workbook.create_sheet("Lead")
        workbook.save(path)
        workbook.close()

        context = LeadFormulaContext(path, path, {"month": 4, "year": 2026})
        try:
            self.assertEqual(context.sheet_value("LALUR", "G", 8), date(2026, 4, 30))
            self.assertEqual(
                context.evaluate('="Saldo do Balancete em "&TEXT(LALUR!G8,"DD/MM/YYYY")', [], {}),
                "Saldo do Balancete em 30/04/2026",
            )
            self.assertEqual(
                context.evaluate('="Apurado em "&TEXT(LALUR!G8,"DD/MM/YYYY")', [], {}),
                "Apurado em 30/04/2026",
            )
        finally:
            context.close()
            if path.exists():
                path.unlink()


if __name__ == "__main__":
    unittest.main()
