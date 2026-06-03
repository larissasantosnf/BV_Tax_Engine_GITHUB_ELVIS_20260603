from __future__ import annotations


class ConditionalRules:
    family = "condicional"

    @staticmethod
    def is_supported(formula: str, dependencies: list[str]) -> bool:
        if dependencies:
            return False
        text = str(formula or "").upper().replace(" ", "")
        if not text.startswith("=IF("):
            return False
        if "!" in text:
            return False
        return "$G$11" in text or "G11" in text
