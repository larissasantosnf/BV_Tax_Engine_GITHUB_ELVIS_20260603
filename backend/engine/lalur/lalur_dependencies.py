from __future__ import annotations

import re
from typing import Any


LALUR_RULESET_VERSION = "2026-05-lalur-family-v1"

LALUR_DEPENDENCIES = [
    "01",
    "02",
    "CT",
    "OFD",
    "Check PDD",
    "IRPJ",
    "CSLL",
    "VC1",
    "VC2",
    "LAIR",
    "Doa",
]

DEPENDENCY_PATTERNS = {
    "SEMESTRE01": re.compile(r"\bSEMESTRE01\b|'01'!", re.IGNORECASE),
    "SEMESTRE02": re.compile(r"\bSEMESTRE02\b|'02'!", re.IGNORECASE),
    "CT": re.compile(r"(?:^|[^A-Z])CT!", re.IGNORECASE),
    "OFD": re.compile(r"\bOFD!", re.IGNORECASE),
    "Check PDD": re.compile(r"'?Check PDD'?!", re.IGNORECASE),
    "IRPJ": re.compile(r"\bIRPJ!", re.IGNORECASE),
    "CSLL": re.compile(r"\bCSLL!", re.IGNORECASE),
    "VC1": re.compile(r"\bVC1!", re.IGNORECASE),
    "VC2": re.compile(r"\bVC2!", re.IGNORECASE),
    "LAIR": re.compile(r"\bLAIR!", re.IGNORECASE),
    "Doa": re.compile(r"\bDoa!", re.IGNORECASE),
    "AA": re.compile(r"\bAA!", re.IGNORECASE),
}


class UnsupportedFormula(Exception):
    pass


def detect_dependencies(formula: str) -> list[str]:
    text = str(formula or "")
    return [name for name, pattern in DEPENDENCY_PATTERNS.items() if pattern.search(text)]


def estimate_impact(cell: str, formula: str, dependencies: list[str]) -> str:
    column = "".join(char for char in str(cell or "") if char.isalpha()).upper()
    if column in {"I", "K"} or {"IRPJ", "CSLL", "Check PDD"} & set(dependencies):
        return "alto"
    if column in {"E", "F", "G"} or {"SEMESTRE01", "SEMESTRE02", "CT", "OFD"} & set(dependencies):
        return "medio"
    if dependencies:
        return "medio"
    return "baixo"


def pending_formula_record(cell: str, formula: str, reason: str) -> dict[str, Any]:
    dependencies = detect_dependencies(formula)
    return {
        "cell": cell,
        "formula_original": formula,
        "motivo": reason,
        "dependencias_detectadas": dependencies,
        "impacto_estimado": estimate_impact(cell, formula, dependencies),
        "status": "pendente",
    }

