from __future__ import annotations

from typing import Any

from engine.lalur.lalur_formula_catalog import LalurFormulaCatalog


class LalurCoverageReport:
    def __init__(
        self,
        catalog: LalurFormulaCatalog,
        covered_cells: set[str],
        pending: list[dict[str, Any]],
    ) -> None:
        self.catalog = catalog
        self.covered_cells = covered_cells
        self.pending = pending

    def to_dict(self) -> dict[str, Any]:
        family_totals = self.catalog.family_totals()
        covered_by_family: dict[str, int] = {}
        for record in self.catalog.records:
            if record.cell in self.covered_cells:
                covered_by_family[record.family] = covered_by_family.get(record.family, 0) + 1

        pending_by_family = {
            family: total - covered_by_family.get(family, 0)
            for family, total in family_totals.items()
            if total - covered_by_family.get(family, 0) > 0
        }
        covered_total = len(self.covered_cells)
        total = self.catalog.total_formulas
        return {
            "total_formulas": total,
            "total_coberto_motor": covered_total,
            "total_pendente": len(self.pending),
            "percentual_cobertura": round((covered_total / total) * 100, 2) if total else 0,
            "familias_cobertas": sorted(family for family, count in covered_by_family.items() if count),
            "familias_ainda_nao_migradas": sorted(pending_by_family),
            "por_familia": {
                family: {
                    "total": total_count,
                    "coberto": covered_by_family.get(family, 0),
                    "pendente": pending_by_family.get(family, 0),
                }
                for family, total_count in sorted(family_totals.items())
            },
        }

