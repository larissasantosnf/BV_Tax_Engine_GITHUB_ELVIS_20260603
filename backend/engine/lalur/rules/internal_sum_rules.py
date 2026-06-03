from __future__ import annotations

import re


class InternalSumRules:
    family = "soma_subtotal"

    @classmethod
    def is_supported(cls, formula: str, dependencies: list[str]) -> bool:
        if dependencies:
            return False
        text = str(formula or "").upper().replace(" ", "")
        if "!" in text:
            return False
        if not ("SUM(" in text or re.search(r"\$?[A-Z]{1,3}\$?\d+", text)):
            return False
        allowed = re.sub(r"\$?[A-Z]{1,3}\$?\d+", "CELL", text)
        allowed = re.sub(r"\d+(?:[\.,]\d+)?", "NUM", allowed)
        return re.fullmatch(r"=[A-Z0-9_,+\-*/().:&]+", allowed) is not None
