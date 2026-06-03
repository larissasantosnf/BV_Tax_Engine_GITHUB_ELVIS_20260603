from __future__ import annotations

import re


class InternalEomonthRules:
    family = "internal_eomonth"

    @staticmethod
    def is_supported(formula: str, dependencies: list[str]) -> bool:
        if dependencies:
            return False
        text = str(formula or "").upper().replace(" ", "")
        if "!" in text or ":" in text:
            return False
        return re.fullmatch(r"=EOMONTH\(\$?[A-Z]{1,3}\$?\d+,-?\d+\)", text) is not None
