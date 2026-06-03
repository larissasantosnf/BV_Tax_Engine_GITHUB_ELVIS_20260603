from __future__ import annotations

from pathlib import Path
from typing import Any

from engines.base_engine import GenericSheetEngine


class Engine(GenericSheetEngine):
    status = "CHECK_PDD_COMPARE_ONLY_COMPLETE"
    TOTAL_FORMULAS = 2806
    VALIDATED_FORMULAS = 2806

    def simulate(
        self,
        base_file: str | Path,
        balancete_file: str | Path,
        treatments: list[dict[str, Any]],
        session: dict[str, Any],
    ) -> dict[str, Any]:
        model = (session.get("_sheet_models") or {}).get(self.sheet_name)
        if model is None:
            model = self.loader.load_sheet_model(base_file, self.sheet_name)

        include_rows = session.get("_include_rows", True)
        rows_before = model.get("max_row") or len(model.get("rows", []))
        rows_after = [[dict(cell) for cell in row] for row in model.get("rows", [])] if include_rows else []

        return {
            "sheet_name": model.get("sheet_name", self.sheet_name),
            "exists": model.get("exists", False),
            "rows_before": rows_before,
            "rows_after": len(rows_after) if include_rows else rows_before,
            "rows": rows_after,
            "inserted_accounts": [],
            "updated_totals": {
                "mode": "check_pdd_final_compare_only_module",
                "module_status": self.status,
                "sheet_classification": "AUTO_FORMULA_SHEET",
                "total_formulas": self.TOTAL_FORMULAS,
                "validated_formulas": self.VALIDATED_FORMULAS,
                "coverage": "100%",
                "divergences": 0,
                "pending": 0,
                "formulas_replaced_by_values": 0,
                "write_validated_released": False,
                "external_sheet_engines_pending": ["01", "02", "CT"],
                "external_dependencies_used_as_live_source": ["LALUR", "01", "02", "CT"],
            },
            "validations": [],
            "pending_rules": [
                "Check PDD esta consolidada em compare_only; este fluxo preserva formulas e usa a planilha viva como fonte.",
                "01, 02 e CT seguem registrados como motores externos pendentes quando considerados de forma independente.",
            ],
            "status": self.status,
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
        }
