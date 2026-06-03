from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

from engine.lalur.lalur_dependencies import detect_dependencies


@dataclass(frozen=True)
class FormulaRecord:
    cell: str
    row: int
    column: str
    formula: str
    family: str
    dependencies: tuple[str, ...]


class LalurFormulaCatalog:
    PERIOD_CELLS = {"G8", "G9", "G10", "G11"}

    def __init__(self, records: list[FormulaRecord]) -> None:
        self.records = records

    @classmethod
    def from_rows(cls, rows: list[list[dict[str, Any]]]) -> "LalurFormulaCatalog":
        records: list[FormulaRecord] = []
        for row in rows:
            for cell in row:
                formula = cell.get("formula_text")
                if not formula:
                    continue
                address = str(cell.get("address") or "")
                records.append(
                    FormulaRecord(
                        cell=address,
                        row=cls._row_number(address),
                        column=cls._column_name(address),
                        formula=str(formula),
                        family=cls.classify(address, str(formula)),
                        dependencies=tuple(detect_dependencies(str(formula))),
                    )
                )
        return cls(records)

    @classmethod
    def classify(cls, cell: str, formula: str) -> str:
        text = formula.upper()
        if cell.upper() in cls.PERIOD_CELLS:
            return "parametros_periodo"
        if "VLOOKUP" in text and ("SEMESTRE01" in text or "'01'!" in text):
            return "busca_semestre_01"
        if "VLOOKUP" in text and ("SEMESTRE02" in text or "'02'!" in text):
            return "busca_semestre_02"
        if "INDIRECT" in text and "SEMESTRE" in text:
            return "busca_semestre_dinamica"
        if "VLOOKUP" in text:
            return "vlookup_contabil"
        if "IFERROR" in text:
            return "iferror"
        if re.search(r"\bIF\(", text):
            return "condicional"
        if "SUMIF" in text:
            return "soma_condicional"
        if "SUM(" in text or "ROUND(SUM" in text:
            return "soma_subtotal"
        if cls._is_internal_arithmetic(formula):
            return "soma_subtotal"
        if any(dep in text for dep in ("IRPJ!", "CSLL!", "CHECK PDD")):
            return "conciliacao"
        if any(dep in text for dep in ("CT!", "OFD!", "VC1!", "VC2!", "LAIR!", "DOA!")):
            return "dependencia_especial"
        return "outra_formula"

    @property
    def total_formulas(self) -> int:
        return len(self.records)

    def family_totals(self) -> dict[str, int]:
        totals: dict[str, int] = {}
        for record in self.records:
            totals[record.family] = totals.get(record.family, 0) + 1
        return totals

    @staticmethod
    def _row_number(address: str) -> int:
        digits = "".join(char for char in address if char.isdigit())
        return int(digits or 0)

    @staticmethod
    def _column_name(address: str) -> str:
        return "".join(char for char in address if char.isalpha()).upper()

    @staticmethod
    def _is_internal_arithmetic(formula: str) -> bool:
        text = str(formula or "").upper().replace(" ", "")
        if "!" in text:
            return False
        if not re.search(r"\$?[A-Z]{1,3}\$?\d+", text):
            return False
        if re.search(r"\b[A-Z][A-Z0-9\.]*\s*\(", text):
            return False
        reduced = re.sub(r"\$?[A-Z]{1,3}\$?\d+", "CELL", text)
        reduced = re.sub(r"\d+(?:[\.,]\d+)?", "NUM", reduced)
        return re.fullmatch(r"=[A-Z0-9_,+\-*/().:&]+", reduced) is not None
