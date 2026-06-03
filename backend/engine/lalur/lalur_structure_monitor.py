from __future__ import annotations

from typing import Any

from engine.lalur.lalur_expected_catalog import (
    EXPECTED_KEY_FORMULAS,
    EXPECTED_LALUR_FORMULA_TOTAL,
    EXPECTED_LALUR_MAX_ROW,
    EXPECTED_MAJOR_BLOCKS,
)
from engine.lalur.lalur_formula_catalog import LalurFormulaCatalog


class LalurStructureMonitor:
    def __init__(self, rows: list[list[dict[str, Any]]], catalog: LalurFormulaCatalog, max_row: int) -> None:
        self.rows = rows
        self.catalog = catalog
        self.max_row = max_row

    def inspect(self) -> dict[str, Any]:
        alerts = []
        unmapped_rows = self._unmapped_rows()
        changed_key_formulas = self._changed_key_formulas()

        if self.max_row != EXPECTED_LALUR_MAX_ROW:
            alerts.append({
                "type": "row_count_changed",
                "severity": "warn",
                "message": f"LALUR atual tem {self.max_row} linha(s); catálogo esperado tem {EXPECTED_LALUR_MAX_ROW}.",
                "expected": EXPECTED_LALUR_MAX_ROW,
                "actual": self.max_row,
            })
        if self.catalog.total_formulas != EXPECTED_LALUR_FORMULA_TOTAL:
            alerts.append({
                "type": "formula_count_changed",
                "severity": "warn",
                "message": f"LALUR atual tem {self.catalog.total_formulas} fórmula(s); catálogo esperado tem {EXPECTED_LALUR_FORMULA_TOTAL}.",
                "expected": EXPECTED_LALUR_FORMULA_TOTAL,
                "actual": self.catalog.total_formulas,
            })
        for item in changed_key_formulas:
            alerts.append({
                "type": "key_formula_changed",
                "severity": "warn",
                "message": f"Fórmula chave alterada em {item['cell']}.",
                **item,
            })
        for row in unmapped_rows[:50]:
            alerts.append({
                "type": "linha_nova_nao_mapeada",
                "severity": "warn",
                "message": f"Linha {row['row']} existe fora do catálogo esperado e será preservada sem cálculo Python.",
                **row,
            })

        return {
            "expected_max_row": EXPECTED_LALUR_MAX_ROW,
            "actual_max_row": self.max_row,
            "expected_formula_total": EXPECTED_LALUR_FORMULA_TOTAL,
            "actual_formula_total": self.catalog.total_formulas,
            "major_blocks": EXPECTED_MAJOR_BLOCKS,
            "changed_key_formulas": changed_key_formulas,
            "unmapped_rows": unmapped_rows,
            "alerts": alerts,
        }

    def _changed_key_formulas(self) -> list[dict[str, Any]]:
        formulas = {record.cell.upper(): record.formula for record in self.catalog.records}
        changed = []
        for cell, expected in EXPECTED_KEY_FORMULAS.items():
            actual = formulas.get(cell.upper())
            if actual is None:
                changed.append({"cell": cell, "expected": expected, "actual": None, "status": "formula_ausente"})
            elif self._normalize_formula(actual) != self._normalize_formula(expected):
                changed.append({"cell": cell, "expected": expected, "actual": actual, "status": "formula_alterada"})
        return changed

    def _unmapped_rows(self) -> list[dict[str, Any]]:
        if len(self.rows) <= EXPECTED_LALUR_MAX_ROW:
            return []
        result = []
        for row_number, row in enumerate(self.rows[EXPECTED_LALUR_MAX_ROW:], start=EXPECTED_LALUR_MAX_ROW + 1):
            values = [cell.get("value") for cell in row[:14] if cell.get("value") not in (None, "")]
            formulas = [cell.get("formula_text") for cell in row[:14] if cell.get("formula_text")]
            if values or formulas:
                result.append({
                    "row": row_number,
                    "non_empty_cells": len(values),
                    "formula_cells": len(formulas),
                    "sample": values[:5],
                    "status": "linha_nova_nao_mapeada",
                })
        return result

    @staticmethod
    def _normalize_formula(formula: str) -> str:
        return str(formula or "").replace(" ", "").upper()

