from __future__ import annotations

import re


class InternalDateRules:
    family = "internal_date"

    @staticmethod
    def is_supported(formula: str, dependencies: list[str]) -> bool:
        if dependencies:
            return False
        text = str(formula or "").upper().replace(" ", "")
        if "!" in text or ":" in text:
            return False
        return re.fullmatch(r"=DATE\((YEAR\(\$?[A-Z]{1,3}\$?\d+\)|-?\d+),-?\d+,-?\d+\)", text) is not None
