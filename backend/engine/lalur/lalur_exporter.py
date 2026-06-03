from __future__ import annotations

from pathlib import Path
import shutil
from typing import Any

from openpyxl import load_workbook


class LalurExporter:
    """Preserves original LALUR formulas unless a rule explicitly exports a change."""

    def export_preserving_original(self, base_file: str | Path, output_path: str | Path) -> dict[str, Any]:
        base = Path(base_file)
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(base, output)
        workbook = load_workbook(output, keep_vba=output.suffix.lower() == ".xlsm")
        try:
            sheet = workbook["LALUR"] if "LALUR" in workbook.sheetnames else workbook.active
            formula_count = sum(
                1
                for row in sheet.iter_rows()
                for cell in row
                if isinstance(cell.value, str) and cell.value.startswith("=")
            )
            workbook.save(output)
        finally:
            workbook.close()
        return {
            "path": str(output),
            "preserved_formulas": formula_count,
            "strategy": "copy_original_uncovered_formulas",
        }

